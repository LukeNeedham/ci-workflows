"""Measures a finished demo clip and fails when its timing is wrong: the self-test (`library_ui_tests.yml`) runs it on the clips it records.

    python3 scripts/demo_timing.py check --manifest ui-out/demos/manifest.json [--max-lag 0.15]
    python3 scripts/demo_timing.py measure clip.mp4

A clip is just the screen, 720 px wide, and its timeline (`<slug>.json`, docs/ui-tests.md) holds the `startMs` of each step. Frames are read at FPS,
scaled down to gray, and the mean change from one frame to the next is taken. That gives the times when the **picture** changed, which are compared with
the **steps** of the timeline (the moment AppHub shows a caption or a highlight). Three things are asserted (`problems`):

  * the picture holds still while a component is highlighted (`highlight` of a step): no big change of it inside that window;
  * the clip starts on the screen BEFORE the first action: the first change of the picture comes after the first step, at most `max_lag` before it
    (a picture that changes before its step means the timeline runs late: the old bug of 0.2-0.8 s; a first step with a
    highlight waited for its component, so what changed more than `window` before it is that component appearing) and, for the same reason, no change of the
    picture is allowed to come just before any step (`max_lag`, and not more than `window` before it);
  * the first change of the picture is not later than `first_change_limit` after the first step (the step belongs to that action);
  * the clip does not end on a blank window: the last frame is not an empty white one, and the picture does not change during the last `hold` seconds
    (the final state is held, the teardown of the activity is not in the clip).
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from stitch_demo import FPS

APP_DIFF = 0.12        # mean gray change (0-255) between two frames of the app area that counts as "the picture changed"
MAX_LAG = 0.15         # s: a change of the picture may come at most this long before the `startMs` of its step
WINDOW = 0.6           # s: only a change within this long before a step is read as "that step is late"
FIRST_CHANGE_LIMIT = 2.0
HOLD_DIFF = 0.8        # the held end only fails on a change this big (a closing window, a new screen); a blinking cursor is not one
HOLD = 1.0             # s: the picture is still for the last HOLD seconds of the clip
BLANK_MEAN = 245       # a last frame this bright and flat is a blank white window
BLANK_SPREAD = 6
SMALL = (90, 160)      # the frames are analysed at this size (width, height) for the app area


def gray_frames(video, crop, size, fps=FPS, run=subprocess.run):
    """The frames of a region of the video as a list of bytes (gray, `size` pixels). `crop` is ffmpeg's `w:h:x:y`."""
    graph = f"fps={fps},crop={crop},scale={size[0]}:{size[1]},format=gray"
    result = run(["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf", graph, "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg cannot read {video}: {result.stderr.decode(errors='replace')[-300:]}")
    step = size[0] * size[1]
    data = result.stdout
    return [data[i:i + step] for i in range(0, len(data) - step + 1, step)]


def mean_diff(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / max(1, len(a))


def change_times(frames, threshold, fps=FPS):
    """Times (s) of the frames that differ from the one before by more than `threshold`."""
    return [i / fps for i in range(1, len(frames)) if mean_diff(frames[i - 1], frames[i]) > threshold]


def groups(times, gap=0.25):
    """The start of each burst of changes (changes closer than `gap` s are one event: an animation is one change)."""
    starts = []
    last = None
    for t in times:
        if last is None or t - last > gap:
            starts.append(t)
        last = t
    return starts


def is_blank(frame):
    """An empty white window: bright and flat."""
    mean = sum(frame) / len(frame)
    spread = max(frame) - min(frame)
    return mean >= BLANK_MEAN and spread <= BLANK_SPREAD


def problems(app_changes, step_starts, last_frame, seconds, max_lag=MAX_LAG, window=WINDOW, first_change_limit=FIRST_CHANGE_LIMIT, hold=HOLD, big_changes=None, first_action=None, highlights=()):
    """The timing problems of one clip, from the starts of the events of the picture and the `startMs` of the steps of its timeline (see the module doc). [] when it is fine."""
    found = []
    if not step_starts:
        return ["the timeline has no step"]
    first_step = step_starts[0]
    if app_changes:
        first = app_changes[0]
        # A step with a highlight starts only once its component is on screen and settled, so what brought it there changes the picture well before it
        waited = any(start == first_step for start, _ in highlights)
        if first < first_step - max_lag and (not waited or any(first_step - window <= t < first_step - max_lag for t in app_changes)):
            found.append(f"the picture changes at {first:.2f} s but the first step of the timeline only starts at {first_step:.2f} s "
                         f"({first_step - first:.2f} s late, limit {max_lag:.2f} s): the first action is not on screen before its step")
        elif first > (first_step if first_action is None else first_action) + first_change_limit:
            found.append(f"the first change of the picture ({first:.2f} s) is {first - (first_step if first_action is None else first_action):.2f} s after the first "
                         f"{'step' if first_action is None else 'step that changes something'}")
        for step in step_starts[1:]:
            late = [t for t in app_changes if step - window <= t < step - max_lag]
            if late:
                found.append(f"the picture changes at {late[0]:.2f} s, {step - late[0]:.2f} s before the step that starts at {step:.2f} s "
                             f"(limit {max_lag:.2f} s)")
    for start, end in highlights:
        moved = [t for t in (app_changes if big_changes is None else big_changes) if start + max_lag < t < end - max_lag]
        if moved:
            found.append(f"the picture changes at {moved[0]:.2f} s while a component is highlighted ({start:.2f} s to {end:.2f} s)")
    if last_frame is not None and is_blank(last_frame):
        found.append("the clip ends on a blank white frame")
    if any(t > seconds - hold for t in (app_changes if big_changes is None else big_changes)):
        found.append(f"the picture still changes in the last {hold:.1f} s: the final state is not held")
    return found


def timeline_steps(video):
    """The steps of the timeline written next to the clip (`<slug>.json`): a list of `{"startMs", "kind", ...}`. Raises RuntimeError when there is none."""
    path = Path(video).with_suffix(".json")
    if not path.is_file():
        raise RuntimeError(f"{video} has no timeline next to it ({path.name})")
    return json.loads(path.read_text(encoding="utf-8")).get("steps") or []


def measure(video, run=subprocess.run, fps=FPS):
    """(picture event starts, step starts, last frame, seconds, big changes, first changing step, highlight windows) of a clip: `big changes` are the starts of the changes of
    more than HOLD_DIFF, what the held end is checked against; the steps are the `startMs` of its timeline, in seconds."""
    app = gray_frames(video, "iw:ih:0:0", SMALL, fps, run)
    if not app:
        raise RuntimeError(f"{video} has no frames")
    steps = timeline_steps(video)
    # the first step that changes something: an assertion or a note changes nothing, so the first change of the picture belongs to a later step
    action = next((s["startMs"] / 1000 for s in steps if s.get("kind") not in ("assert", "note")), None)
    big = change_times(app, HOLD_DIFF, fps)
    highlights = [(s["highlight"]["startMs"] / 1000, s["highlight"]["endMs"] / 1000) for s in steps if "highlight" in s]
    return groups(change_times(app, APP_DIFF, fps)), [s["startMs"] / 1000 for s in steps], app[-1], len(app) / fps, big, action, highlights


def check_manifest(manifest, max_lag=MAX_LAG, run=subprocess.run, out=print):
    """Measures every clip of a manifest, prints the numbers, returns the list of problems (with the clip named)."""
    path = Path(manifest)
    found = []
    for clip in json.loads(path.read_text()).get("clips", []):
        where = f"'{clip.get('demo')}' of {clip.get('test')}"
        video = path.parent / clip["file"]
        app, bar, last, seconds, big, action, highlights = measure(video, run)
        out(f"Timing of {where}: {seconds:.2f} s; picture changes at {[round(t, 2) for t in app]}; steps at {[round(t, 2) for t in bar]}; big changes at {[round(t, 2) for t in big]}")
        found += [f"{where}: {p}" for p in problems(app, bar, last, seconds, max_lag, big_changes=big, first_action=action, highlights=highlights)]
    return found


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check")
    c.add_argument("--manifest", required=True)
    c.add_argument("--max-lag", type=float, default=MAX_LAG)
    m = sub.add_parser("measure")
    m.add_argument("clip")
    args = parser.parse_args(argv)
    if args.command == "measure":
        app, bar, last, seconds, _, _, _ = measure(args.clip)
        print(json.dumps({"seconds": round(seconds, 2), "pictureChanges": [round(t, 2) for t in app], "stepStarts": [round(t, 2) for t in bar],
                          "endsBlank": is_blank(last)}))
        return 0
    found = check_manifest(args.manifest, args.max_lag)
    for problem in found:
        print(f"::error title=Demo timing::{problem}", flush=True)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
