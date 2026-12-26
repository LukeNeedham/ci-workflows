"""Measures a finished demo clip and fails when its timing is wrong: the self-test (`library_ui_tests.yml`) runs it on the clips it records.

    python3 scripts/demo_timing.py check --manifest ui-out/demos/manifest.json [--max-lag 0.15]
    python3 scripts/demo_timing.py measure clip.mp4

A clip is 720 px wide: the app on top and the black caption bar (BAR_HEIGHT px) below. Frames are read at FPS, scaled down to gray, and the mean change
from one frame to the next is taken separately in the app area and in the bar. That gives two lists of times: when the **picture** changed and when the
**caption** changed. Three things are asserted (`problems`):

  * the clip starts on the screen BEFORE the first action: the first change of the picture comes after the first caption, at most `max_lag` before it
    (a picture that changes before its caption means the captions run late: the old bug of 0.2-0.8 s) and, for the same reason, no change of the
    picture is allowed to come just before any caption (`max_lag`, and not more than `window` before it);
  * the first change of the picture is not later than `first_change_limit` after the first caption (the caption belongs to that action);
  * the clip does not end on a blank window: the last frame is not an empty white one, and the picture does not change during the last `hold` seconds
    (the final state is held, the teardown of the activity is not in the clip).
"""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from stitch_demo import BAR_HEIGHT, FPS, WIDTH

APP_DIFF = 0.12        # mean gray change (0-255) between two frames of the app area that counts as "the picture changed"
BAR_DIFF = 0.4         # the same for the caption bar (text on black: a change is large)
MAX_LAG = 0.15         # s: a change of the picture may come at most this long before the caption of its action
WINDOW = 0.6           # s: only a change within this long before a caption is read as "that caption is late"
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


def problems(app_changes, bar_changes, last_frame, seconds, max_lag=MAX_LAG, window=WINDOW, first_change_limit=FIRST_CHANGE_LIMIT, hold=HOLD, big_changes=None, first_action=None):
    """The timing problems of one clip, from the starts of the events of the picture and of the captions (see the module doc). [] when it is fine."""
    found = []
    if not bar_changes:
        return ["no caption was ever drawn (the bar never changed)"]
    first_caption = bar_changes[0]
    if app_changes:
        first = app_changes[0]
        if first < first_caption - max_lag:
            found.append(f"the picture changes at {first:.2f} s but the first caption only appears at {first_caption:.2f} s "
                         f"({first_caption - first:.2f} s late, limit {max_lag:.2f} s): the first action is not on screen before its caption")
        elif first > (first_caption if first_action is None else first_action) + first_change_limit:
            found.append(f"the first change of the picture ({first:.2f} s) is {first - (first_caption if first_action is None else first_action):.2f} s after the first "
                         f"{'caption' if first_action is None else 'step that changes something'}")
        for caption in bar_changes[1:]:
            late = [t for t in app_changes if caption - window <= t < caption - max_lag]
            if late:
                found.append(f"the picture changes at {late[0]:.2f} s, {caption - late[0]:.2f} s before the caption that appears at {caption:.2f} s "
                             f"(limit {max_lag:.2f} s)")
    if last_frame is not None and is_blank(last_frame):
        found.append("the clip ends on a blank white frame")
    if any(t > seconds - hold for t in (app_changes if big_changes is None else big_changes)):
        found.append(f"the picture still changes in the last {hold:.1f} s: the final state is not held")
    return found


def profile(frames, fps=FPS, bucket=0.1):
    """One character per `bucket` seconds for the log: how much the picture changed in it (the biggest frame-to-frame mean difference):
    `.` none, `1`-`9` more and more (1: under 0.12, 9: over 25), so that the log shows when the picture moves without the video."""
    per = max(1, round(bucket * fps))
    diffs = [0.0] + [mean_diff(frames[i - 1], frames[i]) for i in range(1, len(frames))]
    out = []
    for i in range(0, len(diffs), per):
        d = max(diffs[i:i + per])
        out.append("." if d < 0.02 else str(min(9, 1 + int(math.log2(d / 0.12 + 1) * 1.5))) if d >= 0.02 else ".")
    return "".join(out)


def frame_art(frames, index, title, size=SMALL, columns=36, rows=36):
    """A frame as text for the log (the pictures of a run cannot be downloaded from a session): a ramp of ten characters, dark to light."""
    index = max(0, min(len(frames) - 1, index))
    frame = frames[index]
    ramp = " .:-=+*#%@"[::-1]
    bw, bh = size[0] // columns, size[1] // rows
    lines = []
    for r in range(rows):
        line = ""
        for c in range(columns):
            block = [frame[(r * bh + y) * size[0] + c * bw + x] for y in range(bh) for x in range(bw)]
            line += ramp[min(9, sum(block) // len(block) * 10 // 256)]
        lines.append(line.rstrip())
    return f"Frame {title}:\n" + "\n".join(lines)


def known_captions(video):
    """The start of each step as the stitcher wrote it next to the clip, or None (then the bar is measured: a caption that replaces another of
    almost the same pixels can be missed)."""
    sidecar = Path(video).with_suffix(".captions.json")
    if not sidecar.is_file():
        return None
    return json.loads(sidecar.read_text())


def measure(video, run=subprocess.run, fps=FPS):
    """(app event starts, caption event starts, last frame of the app, seconds, big changes) of a clip: `big changes` are the starts of the changes of
    more than HOLD_DIFF, what the held end is checked against."""
    app_crop = f"{WIDTH}:ih-{BAR_HEIGHT}:0:0"
    bar_crop = f"{WIDTH}:{BAR_HEIGHT}:0:ih-{BAR_HEIGHT}"
    app = gray_frames(video, app_crop, SMALL, fps, run)
    bar = gray_frames(video, bar_crop, (90, 14), fps, run)
    if not app or not bar:
        raise RuntimeError(f"{video} has no frames")
    print(f"Picture profile of {Path(video).name}, one character per 0.1 s: {profile(app, fps)}", flush=True)
    known = known_captions(video)
    captions = [c["start"] for c in known] if known is not None else groups(change_times(bar, BAR_DIFF, fps))
    # the first step that changes something: a `See` changes nothing, so the first change of the picture belongs to a later step
    action = next((c["start"] for c in known if not c["text"].split(". ", 1)[-1].startswith("See")), None) if known else None
    big = change_times(app, HOLD_DIFF, fps)
    for t in big[:4] + [len(app) / fps - 0.05]:
        print(frame_art(app, int(t * fps), f"{Path(video).name} at {t:.2f} s"), flush=True)
    return groups(change_times(app, APP_DIFF, fps)), captions, app[-1], len(app) / fps, big, action


def check_manifest(manifest, max_lag=MAX_LAG, run=subprocess.run, out=print):
    """Measures every clip of a manifest, prints the numbers, returns the list of problems (with the clip named)."""
    path = Path(manifest)
    found = []
    for clip in json.loads(path.read_text()).get("clips", []):
        where = f"'{clip.get('demo')}' of {clip.get('test')}"
        video = path.parent / clip["file"]
        app, bar, last, seconds, big, action = measure(video, run)
        out(f"Timing of {where}: {seconds:.2f} s; picture changes at {[round(t, 2) for t in app]}; captions at {[round(t, 2) for t in bar]}; big changes at {[round(t, 2) for t in big]}")
        found += [f"{where}: {p}" for p in problems(app, bar, last, seconds, max_lag, big_changes=big, first_action=action)]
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
        app, bar, last, seconds, _, _ = measure(args.clip)
        print(json.dumps({"seconds": round(seconds, 2), "pictureChanges": [round(t, 2) for t in app], "captionChanges": [round(t, 2) for t in bar],
                          "endsBlank": is_blank(last)}))
        return 0
    found = check_manifest(args.manifest, args.max_lag)
    for problem in found:
        print(f"::error title=Demo timing::{problem}", flush=True)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
