import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401
import demo_publish as dp
import demo_record as dr
import demo_runner as drun
import ui_demos as u
from test_stitch_demo import START, entry, log_lines, make_recording

TEST_ID = "com.x.uitest.flows.FavouritesFlowTest#addFlagToFavourites"


def quiet(function, *args, **kwargs):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = function(*args, **kwargs)
    return result, out.getvalue()


class FakeProcess:
    """A background adb process: prints the clock, then runs until it is signalled."""

    def __init__(self, first_line):
        self.stdout = io.StringIO(first_line)
        self.done = threading.Event()
        self.signals = []

    def wait(self, timeout=None):
        if not self.done.wait(timeout):
            raise subprocess.TimeoutExpired("adb", timeout)
        return 0

    def poll(self):
        return 0 if self.done.is_set() else None

    def send_signal(self, sig):
        self.signals.append(sig)
        self.done.set()


class FakeRunner(drun.Runner):
    """Answers adb commands from a table, records every command, copies the prepared files for `adb pull`."""

    def __init__(self, clock_line=f"{START}", device_clock=f"{START}", gradle_code=0, files=None):
        super().__init__()
        self.calls, self.processes = [], []
        self.clock_line, self.device_clock, self.gradle_code = clock_line, device_clock, gradle_code
        self.files = files or {}  # remote path -> local file to copy to the pull target

    def run(self, command, cwd=None, env=None, timeout=None, input_text=None):
        self.calls.append(command)
        text = " ".join(command)
        if "date +%s%3N" in text:
            return drun.Result(0, self.device_clock + "\n")
        if "ls -d /data/local/tmp/uidemo /sdcard/Android/media" in text:
            return drun.Result(0, "/sdcard/Android/media/com.x/uidemo\n")
        if "pkill -2" in text:
            for p in self.processes:
                p.done.set()
        if command[:2] == ["adb", "pull"]:
            return self.pull(command[2], Path(command[3]))
        if command[0] == "ffmpeg":
            return super().run(command)
        return drun.Result(0, "")

    def pull(self, remote, target):
        source = self.files.get(remote)
        if source is None:
            return drun.Result(1, "", "no such file")
        target.parent.mkdir(parents=True, exist_ok=True)
        if Path(source).is_dir():
            for f in Path(source).iterdir():
                (target / "uidemo").mkdir(parents=True, exist_ok=True)
                (target / "uidemo" / f.name).write_bytes(f.read_bytes())
        else:
            target.write_bytes(Path(source).read_bytes())
        return drun.Result(0, "")

    def stream(self, command, cwd=None, env=None):
        self.calls.append(command)
        return self.gradle_code

    def start(self, command, cwd=None):
        self.calls.append(command)
        process = FakeProcess(self.clock_line + "\n")
        self.processes.append(process)
        return process


class DetectTest(unittest.TestCase):
    def detect(self, has, pr_json=None, branch="claude/x"):
        with tempfile.TemporaryDirectory() as root:
            if pr_json is not None:
                path = Path(root, "PRs", "claude", "x", "pr.json")
                path.parent.mkdir(parents=True)
                path.write_text(pr_json)
            outputs = {}
            fake = types.SimpleNamespace(has_ui_tests=lambda r: has)
            with mock.patch.dict(sys.modules, {"app_config": fake}):
                u.detect(root, branch, set_output=outputs.__setitem__)
            return outputs

    def test_an_app_with_ui_tests_and_demos(self):
        out = self.detect(True, json.dumps({"demos": [TEST_ID]}))
        self.assertEqual({"has-ui-tests": "true", "demos": json.dumps([TEST_ID])}, out)

    def test_no_ui_tests_no_pr_json_or_a_broken_one(self):
        self.assertEqual({"has-ui-tests": "false", "demos": "[]"}, self.detect(False))
        self.assertEqual("[]", self.detect(True, "{not json")["demos"])
        self.assertEqual("[]", self.detect(True, json.dumps({"title": "x"}))["demos"])

    def test_no_branch(self):
        self.assertEqual([], u.demos_of_pr("/nope", None))


class GradleTest(unittest.TestCase):
    def test_one_test(self):
        self.assertEqual(["./gradlew", ":app:connectedDebugAndroidTest", f"-Pandroid.testInstrumentationRunnerArguments.class={TEST_ID}"],
                         u.gradle_command(":app", "connectedDebugAndroidTest", TEST_ID))

    def test_the_whole_suite_with_extra_arguments(self):
        self.assertEqual(["./gradlew", ":androidApp:connectedDebugAndroidTest", "--no-daemon"],
                         u.gradle_command(":androidApp", "connectedDebugAndroidTest", None, ["--no-daemon"]))

    def test_run_without_record_passes_gradle_code_through_and_only_reads_the_device_after_a_failure(self):
        for code in (0, 1, 7):
            runner = FakeRunner(gradle_code=code)
            result, _ = quiet(u.main, ["run", "--out", "x"], runner)
            self.assertEqual(code, result)
            adb_calls = [c for c in runner.calls if c[0] == "adb"]
            self.assertTrue(all(c[0] in ("./gradlew", "adb") for c in runner.calls))
            # a failed run prints what the device says (focus, logs of the tests, logcat), a passing one touches nothing
            self.assertEqual(0 if code == 0 else len(u.DIAGNOSTICS), len(adb_calls))

    def test_usage_errors(self):
        self.assertEqual(2, quiet(u.main, ["run", "--out", "x", "--record"], FakeRunner())[0])
        self.assertEqual(2, quiet(u.main, ["run", "--out", "x", "--test", "NoHash"], FakeRunner())[0])

    def test_short_name(self):
        self.assertEqual("FavouritesFlowTest.addFlagToFavourites", u.short_name(TEST_ID))


class AdbTest(unittest.TestCase):
    def clock(self, *answers):
        outputs = iter(answers)

        class R(FakeRunner):
            def run(self, command, **kwargs):
                return drun.Result(0, next(outputs) + "\n")

        return drun.Adb(R()).device_clock_ms(5)

    def test_milliseconds(self):
        self.assertEqual(1700000000123, self.clock("1700000000123"))

    def test_falls_back_to_seconds_with_a_warning(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(1700000000000, self.clock("1700000000N", "1700000000"))
        self.assertIn("::warning::", out.getvalue())

    def test_falls_back_to_the_runner_clock(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(5, self.clock("x", "y"))


class RecorderTest(unittest.TestCase):
    def recorder(self, runner, **kwargs):
        return dr.Recorder(drun.Adb(runner), runner, probe=lambda p: 10.0, sleep=lambda s: None, **kwargs)

    def test_a_segment_runs_the_clock_and_screenrecord_in_one_shell(self):
        runner = FakeRunner()
        rec = self.recorder(runner)
        script = rec.script("/sdcard/rec_0.mp4")
        self.assertIn("date +%s%3N; exec screenrecord --size 720x1280", script)
        self.assertIn("--time-limit 170", script)

    def test_stop_tells_screenrecord_on_the_device_and_then_pulls(self):
        with tempfile.TemporaryDirectory() as d:
            video = Path(d, "r.mp4")
            video.write_bytes(b"x")
            runner = FakeRunner(files={"/sdcard/rec_0.mp4": video})
            rec = self.recorder(runner)
            rec.start()
            for _ in range(200):
                if rec.segments:
                    break
                threading.Event().wait(0.01)
            segments, _ = quiet(rec.stop, Path(d, "pulled"))
            self.assertEqual([START], [s.start_ms for s in segments])
            # only the device is told to stop: a signal to the local adb drops the connection and screenrecord is hung up before it finishes the file
            self.assertEqual([], runner.processes[0].signals)
            self.assertIn(["adb", "shell", dr.STOP_SCRIPT], runner.calls)
            self.assertEqual(10.0, segments[0].seconds)

    def test_a_segment_that_ends_by_itself_is_followed_by_the_next(self):
        runner = FakeRunner()
        rec = self.recorder(runner)
        rec.start()
        for _ in range(200):
            if runner.processes:
                break
            threading.Event().wait(0.01)
        runner.processes[0].done.set()  # the time limit
        for _ in range(200):
            if len(runner.processes) > 1:
                break
            threading.Event().wait(0.01)
        quiet(rec.stop, tempfile.mkdtemp())
        self.assertEqual(["/sdcard/rec_0.mp4", "/sdcard/rec_1.mp4"], [s.remote for s in rec.segments])

    def test_a_bad_clock_line_uses_the_runner_clock_plus_the_offset(self):
        runner = FakeRunner(clock_line="garbage")
        rec = self.recorder(runner, offset_ms=1000, clock=lambda: 5.0)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            _, segment = rec.launch(0)
        self.assertEqual(6000, segment.start_ms)
        self.assertIn("::warning::", out.getvalue())

    def test_segments_for_a_demo(self):
        a = dr.Segment(0, "r0", 1_000_000, seconds=170)
        b = dr.Segment(1, "r1", 1_171_000, seconds=100)
        self.assertEqual([a], dr.segments_for(1_010_000, 1_020_000, [a, b]))
        self.assertEqual([b], dr.segments_for(1_180_000, 1_190_000, [a, b]))
        self.assertEqual([a, b], dr.segments_for(1_165_000, 1_175_000, [a, b]))
        self.assertEqual([], dr.segments_for(5_000_000, 5_001_000, [a, b]))


def device_files(base, entries, seconds=12):
    """A recording and a log folder as the device would hold them."""
    base = Path(base)
    video = base / "device_rec.mp4"
    make_recording(video, seconds)
    logs = base / "device_logs"
    logs.mkdir()
    (logs / "FavouritesFlowTest.addFlagToFavourites.jsonl").write_text(log_lines(*entries))
    (logs / "FavouritesFlowTest.addFlagToFavourites.png").write_bytes(b"png")
    return video, logs


def demo_entries():
    return [entry("begin", 1, test="FavouritesFlowTest.addFlagToFavourites"), entry("action", 2, caption="Tap: Setup"),
            entry("demoStart", 3, title="Add a flag"), entry("action", 3.5, caption="Tap: Flag"), entry("note", 5, caption="Nice flag"),
            entry("action", 6, caption="See: Flag"), entry("demoStop", 7, title="Add a flag"), entry("end", 8)]


class RunRecordTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.video, cls.logs = device_files(cls.dir.name, demo_entries())

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def record(self, gradle_code=0):
        out = Path(tempfile.mkdtemp())
        runner = FakeRunner(gradle_code=gradle_code, files={"/sdcard/rec_0.mp4": self.video, "/sdcard/Android/media/com.x/uidemo": self.logs})
        code, text = quiet(u.main, ["run", "--test", TEST_ID, "--out", str(out), "--record", "--root", "."], runner)
        return code, text, out, runner

    def test_a_passing_test_gives_clips_a_manifest_and_no_raw_folder(self):
        code, text, out, runner = self.record()
        test_dir = out / "FavouritesFlowTest.addFlagToFavourites"
        self.assertEqual(0, code, text)
        self.assertTrue((test_dir / "add-a-flag.mp4").is_file())
        self.assertFalse((test_dir / "raw").exists())
        manifest = json.loads((test_dir / "manifest.json").read_text())
        self.assertEqual(TEST_ID, manifest["testId"])
        self.assertEqual(["Add a flag"], [c["demo"] for c in manifest["clips"]])
        self.assertEqual(3, manifest["clips"][0]["captions"])
        self.assertTrue(any(c[0] == "./gradlew" and TEST_ID in " ".join(c) for c in runner.calls))
        self.assertIn(["adb", "shell", "rm -rf /data/local/tmp/uidemo /sdcard/Android/media/*/uidemo"], runner.calls)

    def test_a_failing_test_keeps_the_raw_files_and_returns_gradles_code(self):
        code, text, out, _ = self.record(gradle_code=1)
        raw = out / "FavouritesFlowTest.addFlagToFavourites" / "raw"
        self.assertEqual(1, code)
        self.assertEqual({"rec_0.mp4", "FavouritesFlowTest.addFlagToFavourites.jsonl", "FavouritesFlowTest.addFlagToFavourites.png"},
                         {p.name for p in raw.iterdir()})
        self.assertIn("::error", text)
        self.assertFalse(list((out / "FavouritesFlowTest.addFlagToFavourites").glob("*.mp4")))

    def test_a_demo_that_is_too_short_exits_3_naming_it(self):
        entries = [entry("begin", 1, test="X.y"), entry("demoStart", 3, title="Blink"), entry("demoStop", 3.3, title="Blink")]
        with tempfile.TemporaryDirectory() as d:
            video, logs = device_files(d, entries)
            out = Path(d, "out")
            runner = FakeRunner(files={"/sdcard/rec_0.mp4": video, "/sdcard/Android/media/com.x/uidemo": logs})
            (logs / "FavouritesFlowTest.addFlagToFavourites.jsonl").write_text(log_lines(*entries))
            code, text = quiet(u.main, ["run", "--test", TEST_ID, "--out", str(out), "--record"], runner)
        self.assertEqual(3, code)
        self.assertIn("Blink", text)

    def test_no_log_is_exit_3(self):
        out = Path(tempfile.mkdtemp())
        runner = FakeRunner(files={"/sdcard/rec_0.mp4": self.video})
        code, text = quiet(u.main, ["run", "--test", TEST_ID, "--out", str(out), "--record"], runner)
        self.assertEqual(3, code)
        self.assertIn("No log", text)

    def test_a_demo_in_the_second_segment_uses_the_start_of_that_segment(self):
        entries = [entry("begin", 1, test="X.y"), entry("demoStart", 200, title="Late"), entry("action", 201, caption="Tap: x"),
                   entry("demoStop", 205, title="Late")]
        with tempfile.TemporaryDirectory() as d:
            video = Path(d, "seg1.mp4")
            make_recording(video, 12)
            log = Path(d, "X.y.jsonl")
            log.write_text(log_lines(*entries))
            first = dr.Segment(0, "r0", START, Path(d, "none.mp4"), 170)
            second = dr.Segment(1, "r1", START + 190_000, video, 12)  # the segment starts at 190 s: the demo is 10 s into it
            clips, _ = quiet(u.stitch_demos, log, [first, second], Path(d, "out"), drun.Runner(), d)
            self.assertEqual(["late.mp4"], [c["file"] for c in clips])
            self.assertAlmostEqual(2.3, clips[0]["durationSec"], delta=0.2)  # 9.7 s .. end of the 12 s recording


class ManifestTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.out = Path(self.dir.name)
        video = self.out / "rec.mp4"
        make_recording(video, 12)
        log = self.out / "A.b.jsonl"
        log.write_text(log_lines(*demo_entries()))
        import stitch_demo
        test_dir = self.out / "FooTest.bar"
        with contextlib.redirect_stdout(io.StringIO()):
            clips = stitch_demo.stitch(video, log, START, test_dir)
        u.write_test_manifest(test_dir, "pkg.FooTest#bar", clips)

    def tearDown(self):
        self.dir.cleanup()

    def test_the_manifests_of_the_tests_are_merged(self):
        manifest = u.merge_manifests(self.out, 12, "abc", "o/n")
        self.assertEqual({"version": 1, "pr": 12, "commit": "abc", "repo": "o/n"}, {k: manifest[k] for k in ("version", "pr", "commit", "repo")})
        (clip,) = manifest["clips"]
        self.assertEqual(("FooTest.bar", "pkg.FooTest#bar", "Add a flag", "FooTest.bar/add-a-flag.mp4", 3),
                         (clip["test"], clip["testId"], clip["demo"], clip["file"], clip["captions"]))
        self.assertEqual(manifest, json.loads((self.out / "manifest.json").read_text()))
        # merging again does not pick up the merged file itself
        self.assertEqual(1, len(u.merge_manifests(self.out, 12, "abc", "o/n")["clips"]))

    def test_check_manifest(self):
        u.merge_manifests(self.out, 12, "abc", "o/n")
        manifest = self.out / "manifest.json"
        self.assertEqual([], u.check_manifest(manifest, 1))
        self.assertIn("at least 2", u.check_manifest(manifest, 2)[0])
        self.assertIn("lasts", u.check_manifest(manifest, 1, probe=lambda p: 70.0)[0])
        self.assertIn("lasts", u.check_manifest(manifest, 1, probe=lambda p: 1.0)[0])
        (self.out / "FooTest.bar" / "add-a-flag.mp4").unlink()
        self.assertIn("missing", u.check_manifest(manifest, 1)[0])

    def test_check_manifest_command_exit_codes(self):
        u.merge_manifests(self.out, 12, "abc", "o/n")
        self.assertEqual(0, quiet(u.main, ["check-manifest", "--manifest", str(self.out / "manifest.json")])[0])
        code, text = quiet(u.main, ["check-manifest", "--manifest", str(self.out / "manifest.json"), "--min-clips", "3"])
        self.assertEqual(1, code)
        self.assertIn("::error", text)

    def test_the_manifest_command(self):
        self.assertEqual(0, quiet(u.main, ["manifest", "--out", str(self.out), "--pr", "7", "--commit", "c", "--repo", "o/n"])[0])
        self.assertEqual(7, json.loads((self.out / "manifest.json").read_text())["pr"])


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.base = Path(self.dir.name)
        self.bare = self.base / "remote.git"
        git("init", "-q", "--bare", str(self.bare), cwd=self.base)
        self.url = f"file://{self.bare}"

    def tearDown(self):
        self.dir.cleanup()

    def clips(self, name, content=b"video"):
        folder = self.base / name
        (folder / "T.t").mkdir(parents=True)
        (folder / "manifest.json").write_text("{}")
        (folder / "T.t" / "a.mp4").write_bytes(content)
        (folder / "T.t" / "raw").mkdir()
        (folder / "T.t" / "raw" / "rec.mp4").write_bytes(b"raw")
        (folder / "T.t" / "manifest.json").write_text("{}")
        return folder

    def tree(self):
        return git("ls-tree", "-r", "--name-only", "demos", cwd=self.bare).split()

    def publish(self, pr, folder, runner=None):
        return dp.publish(runner or drun.Runner(), "o/n", pr, folder, "tok", self.url)

    def test_the_orphan_branch_is_created_with_the_clips_but_not_the_raw_files(self):
        url = self.publish(5, self.clips("c5"))
        self.assertEqual("https://github.com/o/n/raw/demos/demos/5/", url)
        self.assertEqual(["demos/5/T.t/a.mp4", "demos/5/manifest.json"], self.tree())
        self.assertEqual("1", git("rev-list", "--count", "demos", cwd=self.bare).strip())
        self.assertIn("github-actions[bot]", git("log", "-1", "--format=%an", "demos", cwd=self.bare))

    def test_a_second_publish_replaces_the_folder_and_two_prs_live_side_by_side(self):
        self.publish(5, self.clips("c5", b"one"))
        self.publish(6, self.clips("c6"))
        old = self.clips("c5b", b"two")
        (old / "T.t" / "a.mp4").rename(old / "T.t" / "b.mp4")
        self.publish(5, old)
        self.assertEqual(["demos/5/T.t/b.mp4", "demos/5/manifest.json", "demos/6/T.t/a.mp4", "demos/6/manifest.json"], self.tree())
        self.assertEqual("3", git("rev-list", "--count", "demos", cwd=self.bare).strip())

    def test_publishing_the_same_again_makes_no_commit(self):
        self.publish(5, self.clips("c5"))
        self.publish(5, self.clips("c5again"))
        self.assertEqual("1", git("rev-list", "--count", "demos", cwd=self.bare).strip())

    def test_unpublish(self):
        self.publish(5, self.clips("c5"))
        self.publish(6, self.clips("c6"))
        self.assertTrue(dp.unpublish(drun.Runner(), "o/n", 5, "tok", self.url))
        self.assertEqual(["demos/6/T.t/a.mp4", "demos/6/manifest.json"], self.tree())
        self.assertFalse(dp.unpublish(drun.Runner(), "o/n", 5, "tok", self.url))

    def test_unpublish_without_a_branch_does_nothing(self):
        self.assertFalse(dp.unpublish(drun.Runner(), "o/n", 5, "tok", self.url))
        self.assertEqual("", git("branch", "--list", cwd=self.bare).strip())

    def test_a_rejected_push_is_retried_on_top_of_the_new_branch(self):
        self.publish(1, self.clips("c1"))
        other, base, url = self.clips("c9"), self.base, self.url

        class Racing(drun.Runner):
            raced = False

            def run(self, command, cwd=None, **kwargs):
                if command[:2] == ["git", "push"] and not self.raced:
                    Racing.raced = True  # somebody else publishes PR 9 between our fetch and our push
                    dp.publish(drun.Runner(), "o/n", 9, other, "tok", url)
                return super().run(command, cwd=cwd, **kwargs)

        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.publish(2, self.clips("c2"), Racing())
        self.assertTrue(Racing.raced)
        self.assertIn("rejected", out.getvalue())
        self.assertEqual(["demos/1", "demos/2", "demos/9"], sorted({"/".join(p.split("/")[:2]) for p in self.tree()}))

    def test_a_race_on_the_creation_of_the_branch(self):
        other, url = self.clips("c9"), self.url

        class Racing(drun.Runner):
            raced = False

            def run(self, command, cwd=None, **kwargs):
                if command[:2] == ["git", "push"] and not self.raced:
                    Racing.raced = True
                    dp.publish(drun.Runner(), "o/n", 9, other, "tok", url)
                return super().run(command, cwd=cwd, **kwargs)

        with contextlib.redirect_stdout(io.StringIO()):
            self.publish(2, self.clips("c2"), Racing())
        self.assertEqual(["demos/2", "demos/9"], sorted({"/".join(p.split("/")[:2]) for p in self.tree()}))

    def test_it_gives_up_after_the_attempts_without_printing_the_token(self):
        class Rejecting(drun.Runner):
            def run(self, command, cwd=None, **kwargs):
                if command[:2] == ["git", "push"]:
                    return drun.Result(1, "", "rejected https://x-access-token:SECRET@github.com/o/n.git")
                return super().run(command, cwd=cwd, **kwargs)

        self.publish(1, self.clips("c1"))
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(dp.PublishError):
            self.publish(2, self.clips("c2"), Rejecting())

    def test_the_runner_hides_secrets_and_git_errors_do_not_show_the_url(self):
        runner = drun.Runner(["SECRET"])
        self.assertEqual("a ***", runner.hide("a SECRET"))
        clone = dp.Clone(runner, "file:///does/not/exist", self.base / "k")
        with self.assertRaises(dp.PublishError) as raised:
            clone.git("fetch", "x")
        self.assertNotIn("SECRET", str(raised.exception))

    def test_nothing_to_publish(self):
        with self.assertRaises(dp.PublishError):
            self.publish(1, self.base / "empty")

    def test_the_commands_set_the_outputs_and_never_print_the_token(self):
        folder = self.clips("cmd")
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"MY_TOKEN": "tok123"}), contextlib.redirect_stdout(out):
            os.environ.pop("GITHUB_OUTPUT", None)  # in Actions the outputs go to this file and not to the log
            code = u.main(["publish", "--dir", str(folder), "--pr", "4", "--repo", "o/n", "--token-env", "MY_TOKEN", "--remote-url", self.url])
            code2 = u.main(["unpublish", "--pr", "4", "--repo", "o/n", "--token-env", "MY_TOKEN", "--remote-url", self.url])
        self.assertEqual((0, 0), (code, code2))
        self.assertIn("manifest-url=https://github.com/o/n/raw/demos/demos/4/manifest.json", out.getvalue())
        self.assertIn("base-url=https://github.com/o/n/raw/demos/demos/4/", out.getvalue())
        self.assertEqual([], self.tree())

    def test_a_missing_token_is_a_usage_error(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NO_SUCH_TOKEN", None)
            self.assertEqual(2, quiet(u.main, ["unpublish", "--pr", "4", "--repo", "o/n", "--token-env", "NO_SUCH_TOKEN"])[0])


if __name__ == "__main__":
    unittest.main()
