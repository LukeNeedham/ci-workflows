"""Cuts the demos of a UI test out of a screen recording and writes the timeline of each next to its clip.

    python3 scripts/stitch_demo.py --video rec.mp4 --log Class.method.jsonl --record-start-ms 1700000000000 --out clips/
    from stitch_demo import stitch
    clips = stitch(video, log_path, record_start_ms, out_dir)

The log is written by the Kotlin `UiTestRule` on the device (one JSON object per line, `epochMs` is the device clock, see
docs/ui-tests.md). Only what lies between a `demoStart` and its `demoStop` is kept, so the setup of a test is trimmed. Per demo,
`<slug of the title>.mp4` is written to the output folder: starting 0.5 s before `demoStart` (the screen before the first action) and ending 0.15 s before `demoStop` (the activity is closed right after it, and a frame later is blank; the demo itself holds the last state on screen, see `UiDriver.demo`), clamped to the recording, re-encoded
(frame accurate, and a constant frame rate, because `screenrecord` records a variable one), scaled to a width of 720, h264/yuv420p,
`faststart`. **The clip is just the screen**: nothing is drawn on it. Next to it, `<slug>.json` is its **timeline** (the contract between CI and AppHub, which draws the
captions and the highlights itself: docs/ui-tests.md, "The timeline of a clip"): the steps (every `action`, `note` and `system` entry between the two) with times in integer
milliseconds from the first frame of the clip, each until the next step (the last until the end of the clip), their kind, tag and bounds as the log has them, and the size and
length of the encoded video as ffprobe reads them. A clip over 60 s or under 4 s (padding included) is an error naming the demo and the test.

Prints a JSON list `[{"demo": title, "file": "<slug>.mp4", "timeline": "<slug>.json", "durationSec": float, "steps": int}]`. Exit code 3 when a demo cannot be stitched.
"""

import argparse
import json
import re
import subprocess
import sys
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
STEP_KINDS = ("action", "note", "system")
TIMELINE_VERSION = 1
EXIT_STITCH_FAILED = 3


class StitchError(Exception):
    """A demo cannot be stitched (too short, too long, ffmpeg failed): the message names the demo."""


@dataclass
class Demo:
    title: str
    start_ms: int
    stop_ms: int
    entries: list  # the step entries (dicts of the log) between demoStart and demoStop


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
    """The demos of the log, each with the step entries between its demoStart and demoStop. A demo that is never stopped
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
        elif current is not None and kind in STEP_KINDS:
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
    """The caption as it is shown: one line (a newline or a tab becomes a space), without control characters."""
    text = re.sub(r"\s+", " ", text)
    return "".join(c for c in text if unicodedata.category(c) != "Cc").strip()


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


def bounds_of(entry):
    """The `bounds` of a log entry as fractions of the display clamped to 0..1, or None when it has none (or not four numbers)."""
    raw = entry.get("bounds")
    if not isinstance(raw, dict):
        return None
    values = {}
    for key in ("left", "top", "right", "bottom"):
        value = raw.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        values[key] = round(min(1.0, max(0.0, float(value))), 4)
    return values


def steps_of(demo, record_start_ms, clip_start_ms, duration_ms):
    """The steps of a demo for its timeline: times in ms from the first frame of the clip, each step until the next one and the last until the end of
    the clip, clamped to the clip. An entry with no caption text is no step; a step that would last no time is dropped. `kind` is the kind the log gives
    an `action` (tap, longPress, ...; `action` for a log of an older library), `system` or `note`; `tag` and `bounds` only when the entry has them, and with bounds `highlight`, the times to draw them
    between (from the start of the step to `highlightEndEpochMs`, the moment of the action)."""
    entries = [e for e in demo.entries if one_line(str(e.get("caption", "")))]
    starts = [min(duration_ms, max(0, int(e["epochMs"]) - record_start_ms - clip_start_ms)) for e in entries]
    steps = []
    for index, entry in enumerate(entries):
        end = starts[index + 1] if index + 1 < len(entries) else duration_ms
        if end <= starts[index]:
            continue
        kind = entry["kind"] if entry["kind"] != "action" else (entry.get("action") or "action")
        step = {"startMs": starts[index], "endMs": end, "kind": str(kind), "caption": one_line(str(entry["caption"]))}
        if entry.get("tag"):
            step["tag"] = str(entry["tag"])
        bounds = bounds_of(entry)
        if bounds:
            step["bounds"] = bounds
            highlight_end = entry.get("highlightEndEpochMs")
            if isinstance(highlight_end, (int, float)) and not isinstance(highlight_end, bool):
                highlight_end = min(end, int(highlight_end) - record_start_ms - clip_start_ms)
                if highlight_end > starts[index]:
                    step["highlight"] = {"startMs": starts[index], "endMs": highlight_end}
        steps.append(step)
    return steps


def probe_video(video):
    """(width, height, duration in ms) of an encoded clip, by ffprobe."""
    result = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(video)],
                            capture_output=True, text=True)
    try:
        data = json.loads(result.stdout)
        stream = data["streams"][0]
        return int(stream["width"]), int(stream["height"]), round(float(data["format"]["duration"]) * 1000)
    except (ValueError, KeyError, IndexError):
        raise StitchError(f"ffprobe cannot read {video}: {result.stderr.strip()[:300]}")


def timeline_of(test, demo, video, record_start_ms, clip_start):
    """The timeline (docs/ui-tests.md) of the encoded clip `video`, which starts at `clip_start` s of the recording."""
    width, height, duration_ms = probe_video(video)
    steps = steps_of(demo, record_start_ms, round(clip_start * 1000), duration_ms)
    return {"version": TIMELINE_VERSION, "test": test, "demo": demo.title, "video": {"width": width, "height": height, "durationMs": duration_ms}, "steps": steps}


def build_filter(width=WIDTH, fps=FPS):
    """The video filter: constant frame rate and the width (an even height). The clip is just the screen."""
    return f"fps={fps},scale={width}:-2,format=yuv420p"


def encode_command(video, start, duration, filter_graph, out, fps=FPS):
    """The ffmpeg command: input seeking with a re-encode is frame accurate. `-t` is given on the output too: the self-test found clips 0.2-1.5 s
    longer than their window (they ended on the app closing), and the output limit makes the length certain whatever the input timestamps do."""
    return ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(video),
            "-an", "-vf", filter_graph, "-r", str(fps), "-fps_mode", "cfr", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-t", f"{duration:.3f}", "-movflags", "+faststart", str(out)]


def stitch_one(demo, name, video, recording_seconds, record_start_ms, out, width, padding, fps=FPS):
    """Writes the clip of one demo to `out` and its timeline next to it (`.json`); returns (duration, number of steps)."""
    start, end = clip_window(demo, record_start_ms, recording_seconds, padding)
    duration = end - start
    where = f"demo '{demo.title}' of {name}"
    if duration < MIN_SECONDS:
        raise StitchError(f"The clip of {where} is {duration:.1f} s: a demo must last at least {MIN_SECONDS:.0f} s.")
    if duration > MAX_SECONDS:
        raise StitchError(f"The clip of {where} is {duration:.1f} s: a demo must last at most {MAX_SECONDS:.0f} s.")
    result = subprocess.run(encode_command(video, start, duration, build_filter(width, fps), out, fps), capture_output=True, text=True)
    if result.returncode != 0:
        raise StitchError(f"ffmpeg failed for {where}: {result.stderr.strip()[-800:]}")
    timeline = timeline_of(name, demo, out, record_start_ms, start)
    Path(out).with_suffix(".json").write_text(json.dumps(timeline, indent=2) + "\n", encoding="utf-8")
    actual = timeline["video"]["durationMs"] / 1000
    print(f"Clip window of '{demo.title}': {start:.2f} s to {end:.2f} s of the recording ({duration:.2f} s asked for, {actual:.2f} s written, {len(timeline['steps'])} steps)", flush=True)
    return actual, len(timeline["steps"])


def stitch(video, log_path, record_start_ms, out_dir, width=WIDTH, padding=PADDING_SECONDS, titles=None):
    """Writes `<slug>.mp4` and its timeline `<slug>.json` to `out_dir` for each demo of the log (only those of `titles` when given); returns the list of
    `{"demo", "file", "timeline", "durationSec", "steps"}`. Raises StitchError, naming the demo and the test, when one cannot be made."""
    entries = parse_log(log_path)
    name = test_name(entries, Path(log_path).stem)
    demos = demos_in(entries)
    slugs = unique_slugs([d.title for d in demos])
    wanted = [(d, s) for d, s in zip(demos, slugs) if titles is None or d.title in titles]
    if not wanted:
        return []
    recording_seconds = probe_seconds(video)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    clips = []
    for demo, slug in wanted:
        print(f"::group::Stitch demo '{demo.title}' of {name}", flush=True)
        try:
            seconds, count = stitch_one(demo, name, video, recording_seconds, record_start_ms, Path(out_dir) / f"{slug}.mp4", width, padding)
        finally:
            print("::endgroup::", flush=True)
        clips.append({"demo": demo.title, "file": f"{slug}.mp4", "timeline": f"{slug}.json", "durationSec": round(seconds, 2), "steps": count})
    return clips


def main(argv):
    parser = argparse.ArgumentParser(description="Cuts the demos of a UI test out of a screen recording and writes the timeline of each.")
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
