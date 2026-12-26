"""The UI tests of an app and their demo videos: used by the PR job (android_pr.yml) and by the self-test of this repo.

    ui_demos.py detect --root DIR [--branch BRANCH]
    ui_demos.py assemble [--module :app] [--library] --out DIR [--gradle-args ...]
    ui_demos.py run [--test pkg.Class#method] --out DIR [--record] [--apks DIR]
    ui_demos.py manifest --out DIR --pr N --commit SHA --repo OWNER/NAME
    ui_demos.py check-manifest --manifest FILE [--min-clips 1]
    ui_demos.py publish --dir DIR --pr N --repo OWNER/NAME [--token-env GH_TOKEN] [--remote-url URL]
    ui_demos.py unpublish --pr N --repo OWNER/NAME [--token-env GH_TOKEN] [--remote-url URL]

`detect` sets the step outputs `has-ui-tests` and `demos` (the JSON array of `pr.json`). `assemble` builds the app APK and the test APK once, with Gradle,
into one folder (ui_apks.py); `run` needs only that folder, an emulator and adb (no Gradle, no JDK): it installs the APKs and runs `am instrument`
(ui_instrument.py). `run` without --record is the run of the whole suite (or of one test); with --record it records the screen, runs the one test
(--test is required), pulls the log and the recording and writes `OUT/<Class>.<method>/<slug>.mp4` for each demo of the test with a `manifest.json`;
`raw/` (recording, log, failure screenshot) is kept only when the test failed. Exit codes: 0 passed, 1 a test failed (or Gradle did), 2 usage,
3 the clips could not be stitched. A failing test is never repeated.
"""

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import ghactions
from demo_publish import PublishError, base_url, publish, unpublish
from demo_record import Recorder, join, segments_for
from demo_runner import Adb, Runner
from demo_sync import sync_segments
from ui_apks import ApkError, collect, gradle_command, load as load_apks
from ui_instrument import run_instrumentation
from stitch_demo import EXIT_STITCH_FAILED, StitchError, demos_in, parse_log, probe_seconds, stitch

DEFAULT_MODULE = ":app"
DEFAULT_APKS = "ui-apks"
MIN_CLIP_SECONDS = 4.0
MAX_CLIP_SECONDS = 60.0
MANIFEST_VERSION = 1
EXIT_USAGE = 2


def short_name(test_id):
    """`pkg.FooTest#bar` -> `FooTest.bar`, the name of the log file and of the folder of the test."""
    cls, _, method = test_id.partition("#")
    return f"{cls.rsplit('.', 1)[-1]}.{method}"


def pr_json_path(root, branch):
    return Path(root) / "PRs" / branch / "pr.json"


def demos_of_pr(root, branch):
    """The `demos` of the pr.json of the branch; [] when there is no file, no field or it cannot be read (the PR checks report that)."""
    if not branch:
        return []
    try:
        data = json.loads(pr_json_path(root, branch).read_text())
    except (OSError, ValueError):
        return []
    demos = data.get("demos") if isinstance(data, dict) else None
    return [d for d in demos if isinstance(d, str)] if isinstance(demos, list) else []


def detect(root, branch, set_output=ghactions.output):
    from app_config import has_ui_tests  # written next to this script; imported here so that the other commands do not need it
    found = bool(has_ui_tests(Path(root)))
    demos = demos_of_pr(root, branch)
    set_output("has-ui-tests", "true" if found else "false")
    set_output("demos", json.dumps(demos))
    return found, demos


DIAGNOSTICS = (
    ("What has the focus", "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp|mFocusedWindow'"),
    ("The logs of the tests", "for f in /data/local/tmp/uidemo/*.jsonl /sdcard/Android/media/*/uidemo/*.jsonl; do echo \"== $f\"; cat \"$f\"; done 2>/dev/null"),
    ("The log of the device, warnings and errors", "logcat -d -t 300 *:W | tail -n 150"),
)


def print_diagnostics(adb):
    """What the device says after a failed run, in the log of the job: the artifacts cannot always be read, and a failure of an emulator is
    often a window that has no focus or a dialog in the way. Best effort: nothing here can fail the run."""
    for title, script in DIAGNOSTICS:
        print(f"::group::{title}", flush=True)
        try:
            print(adb.shell(script, timeout=60).stdout, flush=True)
        except Exception as e:  # noqa: BLE001 - diagnostics must never hide the failure they describe
            print(f"(could not read it: {e})", flush=True)
        print("::endgroup::", flush=True)


def run_gradle(runner, command, root):
    print(f"::group::{' '.join(command)}", flush=True)
    try:
        return runner.stream(command, cwd=root)
    finally:
        print("::endgroup::", flush=True)


def assemble(args, runner):
    """Builds the two APKs and collects them into `--out`. Returns Gradle's exit code, 1 when the APKs are not where they should be."""
    code = run_gradle(runner, gradle_command(args.module, args.library, args.gradle_args), args.root)
    if code != 0:
        return code
    try:
        entries = collect(args.root, args.module, args.out, args.library)
    except ApkError as error:
        print(f"::error title=APKs::{error}", flush=True)
        return 1
    for name, entry in entries.items():
        print(f"{name}: {entry}", flush=True)
    return 0


def run_tests(args, runner):
    """Installs the APKs of `--apks` and runs the test (or the suite) on the emulator. 0 passed, 1 not, 2 when the folder is not a result of `assemble`."""
    try:
        apks = load_apks(args.apks)
    except ApkError as error:
        print(f"::error title=APKs::{error}", flush=True)
        return EXIT_USAGE
    return run_instrumentation(Adb(runner), apks, args.test)


def find_files(folder, suffix):
    return sorted(Path(folder).rglob(f"*{suffix}"))


def stitch_demos(log_path, segments, out_dir, runner, work):
    """Stitches each demo from the segment(s) of the recording that cover it. Returns the clips (list of dicts)."""
    entries = parse_log(log_path)
    clips = []
    for demo in demos_in(entries):
        print(describe_log_times(demo, entries), flush=True)
        covering = segments_for(demo.start_ms, demo.stop_ms, segments)
        if not covering:
            raise StitchError(f"No part of the recording covers demo '{demo.title}'.")
        try:
            video, start_ms = join(covering, Path(work) / f"joined_{covering[0].index}_{len(covering)}.mp4", runner)
        except RuntimeError as error:
            raise StitchError(f"demo '{demo.title}': {error}")
        clips += stitch(video, log_path, start_ms, out_dir, titles={demo.title})
    return clips


def describe_log_times(demo, entries, padding=0.5):
    """A line for the log: when the demo ends and when the test ends, in seconds of its clip (0 = padding before demoStart), so that a clip that shows the
    app closing before its end can be told from a log that stops late."""
    begin = demo.start_ms - int(padding * 1000)
    after = [(e["kind"], (int(e["epochMs"]) - begin) / 1000) for e in entries if e["kind"] in ("end", "failure") and int(e["epochMs"]) >= demo.stop_ms]
    steps = ", ".join(f"{(int(e['epochMs']) - begin) / 1000:.2f}" for e in demo.entries)
    return (f"Log of demo '{demo.title}' in clip seconds: steps at [{steps}], demoStop at {(demo.stop_ms - begin) / 1000:.2f}"
            + "".join(f", {kind} at {t:.2f}" for kind, t in after))


def write_test_manifest(test_dir, test_id, clips):
    manifest = {"test": short_name(test_id), "testId": test_id, "clips": clips}
    (Path(test_dir) / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def keep_raw(raw, pulled, recording_files):
    raw.mkdir(parents=True, exist_ok=True)
    for source in list(recording_files) + [p for p in find_files(pulled, ".jsonl")] + [p for p in find_files(pulled, ".png")]:
        target = raw / source.name
        target.write_bytes(source.read_bytes())


def record_test(args, runner, adb, recorder_factory=Recorder):
    """Records, runs the one test, pulls and stitches. Returns the exit code."""
    test_dir = Path(args.out) / short_name(args.test)
    test_dir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="uidemo_"))
    host_ms = int(time.time() * 1000)
    clock = adb.device_clock_ms(host_ms)
    print(f"Device clock {clock}, runner clock {host_ms}", flush=True)
    adb.clear_demo_dirs()
    recorder = recorder_factory(adb, runner, offset_ms=clock - host_ms, probe=probe_seconds)
    recorder.start()
    try:
        code = run_tests(args, runner)
    except BaseException:
        recorder.interrupt()  # never leave screenrecord running when the run itself blew up
        raise
    print("::group::Stop the recording and pull the files", flush=True)
    segments = recorder.stop(work / "rec")
    pulled = work / "device"
    for remote in adb.list_demo_dirs():
        adb.pull(remote, pulled)
    print("::endgroup::", flush=True)
    log = next((p for p in find_files(pulled, ".jsonl") if p.stem == short_name(args.test)), None) or next(iter(find_files(pulled, ".jsonl")), None)
    if code != 0:
        print(f"::error title=UI test failed::{args.test} failed (exit code {code}). The recording and the log are in the artifacts.", flush=True)
        keep_raw(test_dir / "raw", pulled, [s.local for s in segments])
        print_diagnostics(adb)
        return code
    return stitch_recorded(args, runner, test_dir, log, segments, work)


def stitch_recorded(args, runner, test_dir, log, segments, work):
    if log is None:
        print(f"::error title=No log::{args.test} wrote no log file under /data/local/tmp/uidemo or /sdcard/Android/media/<package>/uidemo (does it use UiTestRule?).", flush=True)
        return EXIT_STITCH_FAILED
    if not segments:
        print("::error title=No recording::The screen recording is empty or unreadable.", flush=True)
        return EXIT_STITCH_FAILED
    print("::group::Stitch the demos", flush=True)
    try:
        entries = parse_log(log)
        sync_segments(segments, entries)
        if getattr(args, "require_flash", False) and not all(s.synced for s in segments):
            print("::error title=No flash::The recording could not be tied to the log by the flash (--require-flash): the library does not log a flash, or it is not in the video.", flush=True)
            return EXIT_STITCH_FAILED
        clips = stitch_demos(log, segments, test_dir, runner, work)
    except StitchError as error:
        print(f"::error title=Demo not stitched::{args.test}: {error}", flush=True)
        return EXIT_STITCH_FAILED
    finally:
        print("::endgroup::", flush=True)
    write_test_manifest(test_dir, args.test, clips)
    print(f"{args.test}: {len(clips)} demo clip(s)", flush=True)
    return 0


def merge_manifests(out, pr, commit, repo):
    """The manifest of all tests under `out`: `{"version", "pr", "commit", "repo", "clips": [...]}`; `file` is relative to the manifest."""
    clips = []
    for path in sorted(Path(out).glob("*/manifest.json")):
        part = json.loads(path.read_text())
        for clip in part["clips"]:
            clips.append({"test": part["test"], "testId": part["testId"], "demo": clip["demo"], "file": f"{path.parent.name}/{clip['file']}",
                          "durationSec": clip["durationSec"], "captions": clip["captions"]})
    manifest = {"version": MANIFEST_VERSION, "pr": int(pr), "commit": commit, "repo": repo, "clips": clips}
    (Path(out) / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def check_manifest(path, min_clips=1, probe=probe_seconds):
    """The problems of a manifest: too few clips, a missing file, a clip outside 4..60 s. [] when it is fine."""
    path = Path(path)
    problems = []
    clips = json.loads(path.read_text()).get("clips", [])
    if len(clips) < min_clips:
        problems.append(f"The manifest has {len(clips)} clip(s), at least {min_clips} are required.")
    for clip in clips:
        where = f"'{clip.get('demo')}' of {clip.get('test')}"
        video = path.parent / clip.get("file", "")
        if not video.is_file():
            problems.append(f"The clip of {where} is missing: {clip.get('file')}.")
            continue
        seconds = probe(video)
        if not MIN_CLIP_SECONDS <= seconds <= MAX_CLIP_SECONDS:
            problems.append(f"The clip of {where} lasts {seconds:.1f} s, it must be {MIN_CLIP_SECONDS:.0f} to {MAX_CLIP_SECONDS:.0f} s.")
    return problems


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("detect")
    d.add_argument("--root", required=True)
    d.add_argument("--branch")
    r = sub.add_parser("run")
    r.add_argument("--test")
    r.add_argument("--out", required=True)
    r.add_argument("--record", action="store_true")
    r.add_argument("--require-flash", action="store_true", help="fail when a recording could not be tied to the log by its flash (the self-test of the library)")
    r.add_argument("--apks", default=DEFAULT_APKS, help="the folder that `assemble` made")
    a = sub.add_parser("assemble")
    a.add_argument("--out", required=True)
    a.add_argument("--root", default=".")
    a.add_argument("--module", default=DEFAULT_MODULE)
    a.add_argument("--library", action="store_true", help="the module is a library: only its test APK is built, and it is the whole app")
    a.add_argument("--gradle-args", nargs="*", default=[])
    m = sub.add_parser("manifest")
    m.add_argument("--out", required=True)
    m.add_argument("--pr", required=True, type=int)
    m.add_argument("--commit", required=True)
    m.add_argument("--repo", required=True)
    c = sub.add_parser("check-manifest")
    c.add_argument("--manifest", required=True)
    c.add_argument("--min-clips", type=int, default=1)
    for name in ("publish", "unpublish"):
        p = sub.add_parser(name)
        p.add_argument("--pr", required=True, type=int)
        p.add_argument("--repo", required=True)
        p.add_argument("--token-env", default="GH_TOKEN")
        p.add_argument("--remote-url")
        if name == "publish":
            p.add_argument("--dir", required=True)
    return parser


def command_run(args, runner):
    if args.record and not args.test:
        print("::error::--record needs --test (one test is recorded at a time).", flush=True)
        return EXIT_USAGE
    if args.test and "#" not in args.test:
        print(f"::error::--test must be 'package.Class#method', got '{args.test}'.", flush=True)
        return EXIT_USAGE
    if not args.record:
        code = run_tests(args, runner)
        if code != 0:
            print_diagnostics(Adb(runner))
        return code
    return record_test(args, runner, Adb(runner))


def command_publish(args, runner_factory):
    token = os.environ.get(args.token_env, "")
    if not token and not args.remote_url:
        print(f"::error::The environment variable {args.token_env} is empty.", flush=True)
        return EXIT_USAGE
    if token:
        print(f"::add-mask::{token}", flush=True)
    runner = runner_factory([token])
    try:
        if args.command == "publish":
            url = publish(runner, args.repo, args.pr, args.dir, token, args.remote_url)
            ghactions.output("base-url", url)
            ghactions.output("manifest-url", url + "manifest.json")
        else:
            removed = unpublish(runner, args.repo, args.pr, token, args.remote_url)
            print(f"Removed demos/{args.pr}/." if removed else f"No demos/{args.pr}/ to remove.")
    except PublishError as error:
        print(f"::error title=Demos not published::{error}", flush=True)
        return 1
    return 0


def main(argv, runner=None, runner_factory=lambda secrets: Runner(secrets)):
    args = build_parser().parse_args(argv)
    if args.command == "detect":
        detect(args.root, args.branch or os.environ.get("HEAD_REF") or os.environ.get("GITHUB_HEAD_REF"))
        return 0
    if args.command == "assemble":
        return assemble(args, runner or Runner())
    if args.command == "run":
        return command_run(args, runner or Runner())
    if args.command == "manifest":
        merge_manifests(args.out, args.pr, args.commit, args.repo)
        return 0
    if args.command == "check-manifest":
        problems = check_manifest(args.manifest, args.min_clips)
        for problem in problems:
            print(f"::error title=Demo clips::{problem}", flush=True)
        return 1 if problems else 0
    return command_publish(args, runner_factory)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
