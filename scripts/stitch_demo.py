"""Cuts the demos of a UI test out of a screen recording and burns the captions of the test log into them.

    python3 scripts/stitch_demo.py --video rec.mp4 --log Class.method.jsonl --record-start-ms 1700000000000 --out clips/
    from stitch_demo import stitch
    clips = stitch(video, log_path, record_start_ms, out_dir)

The log is written by the Kotlin `UiTestRule` on the device (one JSON object per line, `epochMs` is the device clock, see
docs/ui-tests.md). Only what lies between a `demoStart` and its `demoStop` is kept, so the setup of a test is trimmed. Per demo,
`<slug of the title>.mp4` is written to the output folder: starting 0.5 s before `demoStart` (the screen before the first action) and ending 0.15 s before `demoStop` (the activity is closed right after it, and a frame later is blank; the demo itself holds the last state on screen, see `UiDriver.demo`), clamped to the recording, re-encoded
(frame accurate, and a constant frame rate, because `screenrecord` records a variable one), scaled to a width of 720, h264/yuv420p,
`faststart`. Every `action`, `note` and `system` entry between the two is a step, shown from its own time to the time of the next
entry (the last one until `demoStop`), as white text, left aligned and numbered ("1. Tap: Credits button", "2. ..."), in a black bar **below**
the video: the captions never cover the app. The bar has the same height in every clip and for every step, big enough for two lines of the longest
caption, so the video is always the same size and never moves; a step with no text on is an empty bar. A clip over 60 s or under 4 s (padding included) is an error naming the demo and the test.

The captions are written to text files and read by `drawtext` with `textfile=` and `expansion=none`, so no character of a caption
(`: ' \\ % , [ ] ; = "`, unicode) can break the filter graph. Prints a JSON list
`[{"demo": title, "file": "<slug>.mp4", "durationSec": float, "captions": int}]`. Exit code 3 when a demo cannot be stitched.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unicodedata
from dataclasses import dataclass
from pathlib import Path

PADDING_SECONDS = 0.5   # before demoStart: the screen BEFORE the first action is on screen first (the tap's result must not be in frame 1)
TAIL_SECONDS = -0.15    # relative to demoStop: the clip ends this much BEFORE it. The activity is closed right after demoStop and the clip must not catch the first frame of
                        # that (the end anchor is exact only to a few tens of ms; the self-test saw a change in the last frame at 0.0)
MIN_SECONDS = 4.0
MAX_SECONDS = 60.0
WIDTH = 720
FPS = 30
BAR_HEIGHT = 112      # px, the black bar under the video: always this high, two lines of text at BAR_FONT_SIZE with room around them
BAR_FONT_SIZE = 28
BAR_MARGIN = 24       # px, left of the text; the first line starts BAR_MARGIN below the top of the bar
BAR_LINE_SPACING = 6
BAR_LINE_CHARS = 34   # characters of a line: the widest letters of DejaVu Sans at BAR_FONT_SIZE still fit in WIDTH - 2 * BAR_MARGIN
BAR_LINES = 2
CAPTION_KINDS = ("action", "note", "system")
FONT_ENV = "DEMO_FONT"
FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    "/Library/Fonts/Arial.ttf",
)
EXIT_STITCH_FAILED = 3


class StitchError(Exception):
    """A demo cannot be stitched (too short, too long, no font, ffmpeg failed): the message names the demo."""


@dataclass
class Caption:
    kind: str
    text: str
    start: float  # seconds in the clip
    end: float


@dataclass
class Demo:
    title: str
    start_ms: int
    stop_ms: int
    entries: list  # the caption entries (dicts of the log) between demoStart and demoStop


def parse_log(path):
    """The entries of a log file, in order. A line that is not JSON is skipped (a test killed in the middle of a write)."""
    entries = []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            print(f"::warning::Skipped a log line that is not JSON: {line[:80]}", flush=True)
            continue
        if isinstance(entry, dict) and "kind" in entry and "epochMs" in entry:
            entries.append(entry)
    return entries


def test_name(entries, fallback):
    """The `Class.method` of the `begin` entry, or the fallback."""
    for entry in entries:
        if entry["kind"] == "begin" and entry.get("test"):
            return entry["test"]
    return fallback


def demos_in(entries):
    """The demos of the log, each with the caption entries between its demoStart and demoStop. A demo that is never stopped
    (the test failed in it) has no clip and is left out."""
    demos = []
    current = None
    for entry in entries:
        kind = entry["kind"]
        if kind == "demoStart":
            if current is not None:
                print(f"::warning::Demo '{current.title}' was never stopped, no clip.", flush=True)
            current = Demo(entry.get("title", ""), int(entry["epochMs"]), 0, [])
        elif kind == "demoStop" and current is not None:
            current.stop_ms = int(entry["epochMs"])
            demos.append(current)
            current = None
        elif current is not None and kind in CAPTION_KINDS:
            current.entries.append(entry)
    if current is not None:
        print(f"::warning::Demo '{current.title}' was never stopped, no clip.", flush=True)
    return demos


def slugify(title):
    """`Favourite a fruit` -> `favourite-a-fruit`: ASCII letters and digits, the rest becomes one dash."""
    text = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "demo"


def unique_slugs(titles):
    """A slug per title; two titles that give the same slug get -2, -3 ... (the log promises unique titles, not unique slugs)."""
    seen = {}
    slugs = []
    for title in titles:
        slug = slugify(title)
        seen[slug] = seen.get(slug, 0) + 1
        slugs.append(slug if seen[slug] == 1 else f"{slug}-{seen[slug]}")
    return slugs


def one_line(text):
    """The caption as it is drawn: one line (a newline or a tab becomes a space), without control characters."""
    text = re.sub(r"\s+", " ", text)
    return "".join(c for c in text if unicodedata.category(c) != "Cc").strip()


def find_font(env=None, candidates=FONT_CANDIDATES, which=shutil.which, run=subprocess.run):
    """A font file for drawtext: $DEMO_FONT, then `fc-match`, then the usual paths. Raises StitchError when there is none."""
    env = os.environ if env is None else env
    wanted = env.get(FONT_ENV)
    if wanted:
        if Path(wanted).is_file():
            return wanted
        raise StitchError(f"The font of {FONT_ENV} does not exist: {wanted}")
    if which("fc-match"):
        try:
            result = run(["fc-match", "-f", "%{file}", "DejaVu Sans:style=Book"], capture_output=True, text=True, timeout=20)
            if result.returncode == 0 and Path(result.stdout.strip()).is_file():
                return result.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    raise StitchError(f"No font found for the captions. Install one (`sudo apt-get install fonts-dejavu-core`) or set {FONT_ENV} to a .ttf file.")


def probe_seconds(video):
    """The duration of a video file, by ffprobe."""
    result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video)],
                            capture_output=True, text=True)
    try:
        return float(result.stdout.strip())
    except ValueError:
        raise StitchError(f"ffprobe cannot read {video}: {result.stderr.strip()[:300]}")


def clip_window(demo, record_start_ms, recording_seconds, padding=PADDING_SECONDS, tail=TAIL_SECONDS):
    """(start, end) in seconds of the recording: demoStart..demoStop, `padding` earlier and `tail` later, clamped to the recording."""
    start = max(0.0, (demo.start_ms - record_start_ms) / 1000 - padding)
    end = min(recording_seconds, (demo.stop_ms - record_start_ms) / 1000 + tail)
    return start, end


def captions_of(demo, record_start_ms, clip_start, clip_end):
    """The captions of a demo with their times in the clip: from the entry's own time to the next entry, the last to demoStop."""
    captions = []
    entries = [e for e in demo.entries if one_line(str(e.get("caption", "")))]
    stop = (demo.stop_ms - record_start_ms) / 1000 - clip_start
    for index, entry in enumerate(entries):
        start = (int(entry["epochMs"]) - record_start_ms) / 1000 - clip_start
        end = (int(entries[index + 1]["epochMs"]) - record_start_ms) / 1000 - clip_start if index + 1 < len(entries) else stop
        start, end = max(0.0, start), min(clip_end - clip_start, end)
        if end > start:
            captions.append(Caption(entry["kind"], one_line(str(entry["caption"])), start, end))
    return captions


def write_caption_files(captions, folder):
    """Writes the text of each step (numbered from 1, in the lines of the bar) to its own file (no trailing newline), returns the paths."""
    paths = []
    for index, caption in enumerate(captions):
        path = Path(folder) / f"caption_{index}.txt"
        path.write_text(bar_text(index + 1, caption.text), encoding="utf-8")
        paths.append(path)
    return paths


def quote(value):
    """A filtergraph option value in single quotes (a `'` inside is closed, escaped and opened again)."""
    return "'" + str(value).replace("'", "'\\''") + "'"


def bar_text(number, text):
    """The text of a step in the bar: `N. text`, in lines of at most BAR_LINE_CHARS characters, at most BAR_LINES of them (the end of a longer
    one is cut with `...`). Never longer than the bar holds, whatever the caption says."""
    lines = textwrap.wrap(f"{number}. {text}", width=BAR_LINE_CHARS, break_long_words=True, break_on_hyphens=False) or [f"{number}."]
    if len(lines) > BAR_LINES:
        lines = lines[:BAR_LINES]
        lines[-1] = lines[-1][:BAR_LINE_CHARS - 3].rstrip() + "..."
    return "\n".join(lines)


def drawtext(caption, path, font):
    """The drawtext filter of one step: white, left aligned in the bar below the video, reads the text from the file (no `%` expansion), shown only
    between its times. It is made after the `pad` of build_filter, so `h` is the height of the video and the bar."""
    return (f"drawtext=fontfile={quote(font)}:textfile={quote(path)}:expansion=none:fontsize={BAR_FONT_SIZE}:line_spacing={BAR_LINE_SPACING}"
            f":fontcolor=white:x={BAR_MARGIN}:y={quote(f'h-{BAR_HEIGHT}+{BAR_MARGIN}')}"
            f":enable={quote(f'between(t,{caption.start:.3f},{caption.end:.3f})')}")


def build_filter(captions, paths, font, width=WIDTH, fps=FPS):
    """The video filter: constant frame rate, scaled to the width (an even height), a black bar of BAR_HEIGHT added below, then one drawtext per
    step. The bar is there with or without captions, so a clip always has the same size."""
    parts = [f"fps={fps}", f"scale={width}:-2", f"pad=iw:ih+{BAR_HEIGHT}:0:0:black", "format=yuv420p"]
    parts += [drawtext(c, p, font) for c, p in zip(captions, paths)]
    return ",".join(parts)


def encode_command(video, start, duration, filter_graph, out, fps=FPS):
    """The ffmpeg command: input seeking with a re-encode is frame accurate. `-t` is given on the output too: the self-test found clips 0.2-1.5 s
    longer than their window (they ended on the app closing), and the output limit makes the length certain whatever the input timestamps do."""
    return ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(video),
            "-an", "-vf", filter_graph, "-r", str(fps), "-fps_mode", "cfr", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-t", f"{duration:.3f}", "-movflags", "+faststart", str(out)]


def stitch_one(demo, name, video, recording_seconds, record_start_ms, out, font, width, padding, burn_captions, fps=FPS):
    """Writes the clip of one demo to `out`; returns (duration, number of captions)."""
    start, end = clip_window(demo, record_start_ms, recording_seconds, padding)
    duration = end - start
    where = f"demo '{demo.title}' of {name}"
    if duration < MIN_SECONDS:
        raise StitchError(f"The clip of {where} is {duration:.1f} s: a demo must last at least {MIN_SECONDS:.0f} s.")
    if duration > MAX_SECONDS:
        raise StitchError(f"The clip of {where} is {duration:.1f} s: a demo must last at most {MAX_SECONDS:.0f} s.")
    captions = captions_of(demo, record_start_ms, start, end) if burn_captions else []
    with tempfile.TemporaryDirectory() as folder:
        paths = write_caption_files(captions, folder)
        command = encode_command(video, start, duration, build_filter(captions, paths, font, width, fps), out, fps)
        result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise StitchError(f"ffmpeg failed for {where}: {result.stderr.strip()[-800:]}")
    # the exact times of the steps, for the timing check of the self-test (`demo_timing.py`); not published (only mp4 files and the manifest are)
    Path(out).with_suffix(".captions.json").write_text(json.dumps([{"text": c.text, "start": round(c.start, 3), "end": round(c.end, 3)} for c in captions]) + "\n")
    actual = probe_seconds(out)
    print(f"Clip window of '{demo.title}': {start:.2f} s to {end:.2f} s of the recording ({duration:.2f} s asked for, {actual:.2f} s written)", flush=True)
    return actual, len(captions)


def stitch(video, log_path, record_start_ms, out_dir, width=WIDTH, padding=PADDING_SECONDS, titles=None, burn_captions=True):
    """Writes `<slug>.mp4` to `out_dir` for each demo of the log (only those of `titles` when given); returns the list of
    `{"demo", "file", "durationSec", "captions"}`. Raises StitchError, naming the demo and the test, when one cannot be made."""
    entries = parse_log(log_path)
    name = test_name(entries, Path(log_path).stem)
    demos = demos_in(entries)
    slugs = unique_slugs([d.title for d in demos])
    wanted = [(d, s) for d, s in zip(demos, slugs) if titles is None or d.title in titles]
    if not wanted:
        return []
    font = find_font() if burn_captions else ""
    recording_seconds = probe_seconds(video)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    clips = []
    for demo, slug in wanted:
        print(f"::group::Stitch demo '{demo.title}' of {name}", flush=True)
        try:
            seconds, count = stitch_one(demo, name, video, recording_seconds, record_start_ms, Path(out_dir) / f"{slug}.mp4", font, width,
                                        padding, burn_captions)
        finally:
            print("::endgroup::", flush=True)
        clips.append({"demo": demo.title, "file": f"{slug}.mp4", "durationSec": round(seconds, 2), "captions": count})
    return clips


def main(argv):
    parser = argparse.ArgumentParser(description="Cuts the demos of a UI test out of a screen recording and burns the captions in.")
    parser.add_argument("--video", required=True)
    parser.add_argument("--log", required=True)
    parser.add_argument("--record-start-ms", required=True, type=int, help="the device clock (ms since epoch) at the first frame of the video")
    parser.add_argument("--out", required=True)
    parser.add_argument("--width", type=int, default=WIDTH)
    parser.add_argument("--padding", type=float, default=PADDING_SECONDS)
    args = parser.parse_args(argv)
    try:
        clips = stitch(args.video, args.log, args.record_start_ms, args.out, args.width, args.padding)
    except StitchError as error:
        print(f"::error title=Demo not stitched::{error}", flush=True)
        return EXIT_STITCH_FAILED
    print(json.dumps(clips, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
