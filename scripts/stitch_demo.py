"""Cuts the demos of a UI test out of a screen recording and burns the captions of the test log into them.

    python3 scripts/stitch_demo.py --video rec.mp4 --log Class.method.jsonl --record-start-ms 1700000000000 --out clips/
    from stitch_demo import stitch
    clips = stitch(video, log_path, record_start_ms, out_dir)

The log is written by the Kotlin `UiTestRule` on the device (one JSON object per line, `epochMs` is the device clock, see
docs/ui-tests.md). Only what lies between a `demoStart` and its `demoStop` is kept, so the setup of a test is trimmed. Per demo,
`<slug of the title>.mp4` is written to the output folder: padded by 0.3 s on both sides (clamped to the recording), re-encoded
(frame accurate, and a constant frame rate, because `screenrecord` records a variable one), scaled to a width of 720, h264/yuv420p,
`faststart`. Every `action`, `note` and `system` entry between the two is a caption, shown from its own time to the time of the next
entry (the last one until `demoStop`). A clip over 60 s or under 2 s (padding included) is an error naming the demo and the test.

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
import unicodedata
from dataclasses import dataclass
from pathlib import Path

PADDING_SECONDS = 0.3
MIN_SECONDS = 2.0
MAX_SECONDS = 60.0
WIDTH = 720
FPS = 30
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


def clip_window(demo, record_start_ms, recording_seconds, padding=PADDING_SECONDS):
    """(start, end) in seconds of the recording: demoStart..demoStop padded on both sides and clamped to the recording."""
    start = max(0.0, (demo.start_ms - record_start_ms) / 1000 - padding)
    end = min(recording_seconds, (demo.stop_ms - record_start_ms) / 1000 + padding)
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
    """Writes the text of each caption to its own file (no trailing newline), returns the paths."""
    paths = []
    for index, caption in enumerate(captions):
        path = Path(folder) / f"caption_{index}.txt"
        path.write_text(caption.text, encoding="utf-8")
        paths.append(path)
    return paths


def quote(value):
    """A filtergraph option value in single quotes (a `'` inside is closed, escaped and opened again)."""
    return "'" + str(value).replace("'", "'\\''") + "'"


def font_size(text, width):
    """The size of the font, smaller for a long caption so that it fits the width (about 0.6 of the size per character)."""
    return max(14, min(32, int((width - 40) / (0.6 * max(len(text), 1)))))


STYLES = {
    # kind: (font colour, box colour, y position)
    "action": ("white", "black@0.65", "h-text_h-h*0.08"),
    "note": ("0xA8D8FF", "black@0.65", "h-text_h-h*0.08"),
    "system": ("0xFFE082", "0x4A148C@0.8", "h*0.06"),
}


def drawtext(caption, path, font, width):
    """The drawtext filter of one caption: reads the text from the file, no `%` expansion, shown only between its times."""
    colour, box, y = STYLES.get(caption.kind, STYLES["action"])
    return (f"drawtext=fontfile={quote(font)}:textfile={quote(path)}:expansion=none:fontsize={font_size(caption.text, width)}"
            f":fontcolor={colour}:box=1:boxcolor={box}:boxborderw=12:x={quote('max(10,(w-text_w)/2)')}:y={quote(y)}"
            f":enable={quote(f'between(t,{caption.start:.3f},{caption.end:.3f})')}")


def build_filter(captions, paths, font, width=WIDTH, fps=FPS):
    """The video filter: constant frame rate, scaled to the width (an even height), then one drawtext per caption."""
    parts = [f"fps={fps}", f"scale={width}:-2", "format=yuv420p"]
    parts += [drawtext(c, p, font, width) for c, p in zip(captions, paths)]
    return ",".join(parts)


def encode_command(video, start, duration, filter_graph, out, fps=FPS):
    """The ffmpeg command: input seeking with a re-encode is frame accurate."""
    return ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(video),
            "-an", "-vf", filter_graph, "-r", str(fps), "-fps_mode", "cfr", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]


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
    return probe_seconds(out), len(captions)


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
