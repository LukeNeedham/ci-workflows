"""Ties a screen recording to the device clock with the flash that the test library shows before every demo (a clapperboard, as in a film).

The video has no clock: its frames are counted from 0 s, and the device clock of its first frame is unknown (the encoder starts 0.1-0.9 s after
`screenrecord` is launched, differently every time). So before each demo the test makes the whole screen magenta for 200 ms and logs a `flash` entry whose
`epochMs` is the device clock at which the flash was drawn. This script finds the flash in the video, by its colour (no AI, no guessing, no tuning to the app):
a frame is a flash frame when most of its pixels are magenta. The first flash frame is at video time `c`; the log says the flash was drawn at `T`, and it is on
the display FLASH_LATENCY_MS later; so the first frame of the video is at `T + FLASH_LATENCY_MS - c`. Each flash gives that number; they all agree to a frame
when it is right, and the median of the biggest group of agreeing ones is the start (a flash of the log that is paired with a flash of the wrong demo gives a
number seconds away, and is out-voted).

    python3 scripts/demo_sync.py rec_0.mp4 --flashes 1700000010000 1700000020000 --launch 1700000000000     # prints the start of the video, device clock ms

Without a flash (a log of an older library version, a flash that could not be drawn) the start is the launch clock + FALLBACK_LAG_MS and a warning says that the
captions may be off by a few tenths of a second.
"""

import argparse
import statistics
import subprocess
import sys

FPS = 30
SIZE = (16, 28)             # the frames are looked at this small (width, height): the share of magenta pixels does not need more
FLASH_MIN, FLASH_MAX = 0.10, 0.60   # s: the length of a flash run that is believed (it lasts 0.2 s; an app screen that is magenta for seconds is not it)
FLASH_LATENCY_MS = 30       # the log is written when the flash is drawn; it is on the display about two frames later (not measured on a device: the
                            # self-test checks the result against the captions)
SHARE = 0.6                 # the share of the pixels of a frame that is magenta for the frame to be a flash frame: the status and navigation bars stay
                            # visible (the emulator measured 75% for a full flash) and no app screen is mostly magenta
AGREE_MS = 100              # starts this close are the same answer
START_WINDOW_MS = (-150, 4000)   # the first frame is this long after the launch of `screenrecord`, at the earliest and the latest
FALLBACK_LAG_MS = 500       # without a flash: six first frames were measured 130-520 ms after the launch


def is_flash_frame(frame):
    """A frame (RGB bytes) that is nearly all magenta (R and B high, G low: tolerant of the colour shifts of H.264)."""
    pixels = len(frame) // 3
    if not pixels:
        return False
    hits = sum(1 for i in range(0, len(frame) - 2, 3) if frame[i] > 150 and frame[i + 1] < 110 and frame[i + 2] > 150)
    return hits >= SHARE * pixels


def rgb_frames(video, fps=FPS, size=SIZE, run=subprocess.run):
    """The frames of the whole video at `fps`, scaled down, as RGB bytes."""
    result = run(["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf", f"fps={fps},scale={size[0]}:{size[1]}:flags=area,format=rgb24",
                  "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg cannot read {video}: {result.stderr.decode(errors='replace')[-300:]}")
    step = size[0] * size[1] * 3
    data = result.stdout
    return [data[i:i + step] for i in range(0, len(data) - step + 1, step)]


def magenta_share(frame):
    """The share (0-1) of the pixels of a frame that are magenta."""
    pixels = len(frame) // 3
    return sum(1 for i in range(0, len(frame) - 2, 3) if frame[i] > 150 and frame[i + 1] < 110 and frame[i + 2] > 150) / pixels if pixels else 0.0


def describe_frames(frames, fps=FPS):
    """For the log when no flash is found: the frame with the most magenta, how much, and its average colour."""
    if not frames:
        return "the video has no frames"
    best = max(range(len(frames)), key=lambda i: magenta_share(frames[i]))
    f = frames[best]
    n = len(f) // 3
    mean = tuple(round(sum(f[c::3]) / n) for c in range(3))
    return f"{len(frames)} frames ({len(frames) / fps:.1f} s), the most magenta is frame {best} ({best / fps:.2f} s): {magenta_share(f):.0%} of the pixels, average colour {mean}"


def flash_onsets(frames, fps=FPS):
    """Seconds of the video at which each flash began: the middle of the frame before the first flash frame and that frame (the flash appeared
    between the two). A run of flash frames shorter or longer than believable is not a flash."""
    onsets = []
    i = 0
    while i < len(frames):
        if is_flash_frame(frames[i]):
            j = i
            while j < len(frames) and is_flash_frame(frames[j]):
                j += 1
            if FLASH_MIN <= (j - i) / fps <= FLASH_MAX:
                onsets.append((i - 0.5) / fps if i > 0 else 0.0)
            i = j
        else:
            i += 1
    return onsets


def start_from_flashes(flash_times_ms, onsets, launch_ms, latency_ms=FLASH_LATENCY_MS):
    """(start_ms, agreeing, candidates) of the video: the device clock of its first frame. None when there is no flash in the log or in the video, or
    no pairing puts the start in the believable window after the launch. `flash_times_ms` are the `epochMs` of all the flash entries of the test."""
    low, high = launch_ms + START_WINDOW_MS[0], launch_ms + START_WINDOW_MS[1]
    candidates = sorted(t + latency_ms - c * 1000 for t in flash_times_ms for c in onsets if low <= t + latency_ms - c * 1000 <= high)
    if not candidates:
        return None
    best = max(candidates, key=lambda x: sum(1 for y in candidates if abs(y - x) <= AGREE_MS))
    group = [y for y in candidates if abs(y - best) <= AGREE_MS]
    return int(round(statistics.median(group))), len(group), len(candidates)


def sync_segments(segments, entries, flash_onsets_of=None, out=print):
    """Sets `start_ms` of each segment: from the flashes when there are some, else the launch clock + FALLBACK_LAG_MS. Prints what it did."""
    flash_times = [int(e["epochMs"]) for e in entries if e.get("kind") == "flash"]
    out(f"Sync: the log has {len(flash_times)} flash entries at {flash_times}")
    for segment in segments:
        found = None
        if flash_times:
            try:
                frames = rgb_frames(segment.local) if flash_onsets_of is None else None
                if frames is not None:
                    out(f"Sync: segment {segment.index}: {describe_frames(frames)}")
                onsets = flash_onsets_of(segment.local) if flash_onsets_of is not None else flash_onsets(frames)
            except RuntimeError as error:
                out(f"::warning::Sync: segment {segment.index} could not be read: {error}")
                onsets = []
            found = start_from_flashes(flash_times, onsets, segment.launch_ms)
        if found is None:
            segment.start_ms = segment.launch_ms + FALLBACK_LAG_MS
            why = "the log has no flash" if not flash_times else "no flash of the log was found in the video"
            out(f"::warning title=Captions may be off::Sync: segment {segment.index}: {why}; the first frame is taken to be {FALLBACK_LAG_MS} ms after the launch, "
                f"so the captions can be off by a few tenths of a second.")
            continue
        start, agreeing, candidates = found
        out(f"Sync: segment {segment.index}: the first frame is at {start} ({start - segment.launch_ms:+d} ms from the launch): "
            f"{agreeing} of {candidates} flash pairings agree")
        segment.start_ms = start
        segment.synced = True


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video")
    parser.add_argument("--flashes", nargs="+", type=int, required=True, help="the epochMs of the flash entries of the log")
    parser.add_argument("--launch", type=int, required=True, help="the device clock when screenrecord was launched")
    args = parser.parse_args(argv)
    onsets = flash_onsets(rgb_frames(args.video))
    print(f"flashes in the video at {onsets}")
    found = start_from_flashes(args.flashes, onsets, args.launch)
    print(found)
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
