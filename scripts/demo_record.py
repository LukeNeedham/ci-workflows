"""Records the screen of the emulator in segments, because `screenrecord` stops after 180 s.

    recorder = Recorder(adb, runner, offset_ms)       # offset_ms = device clock - runner clock, for a segment whose own clock reading failed
    recorder.start()                                  # a background thread: screenrecord segment after segment, each at most 170 s
    ... run the test ...
    segments = recorder.stop(local_dir)               # stops, waits until the mp4 files are finished, pulls them: [Segment]

Each segment remembers the device clock at its own launch (`date` and `screenrecord` run in the same `adb shell`, a few ms apart). That is NOT
the time of its first frame: `screenrecord` needs 0.1-0.9 s (varying per run) to start its encoder. The real start of a segment is found by
`demo_sync.py` from the flashes that the test library shows before each demo and logs (a clapperboard); until then `start_ms` is the launch clock. The few hundred ms between two segments
are lost from the recording (a known small inaccuracy: a demo that spans a boundary jumps there). `segments_for` picks, for a demo, the segment
that covers it, or the consecutive ones joined by ffmpeg (stream copy: all segments have the same codec parameters) with the start of the first.
"""

import re
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

SEGMENT_SECONDS = 170
WIDTH = 720                  # of the recording, as wide as the clips (stitch_demo.py)
FALLBACK_SIZE = "720x1280"   # only when the device does not say how big its screen is
BIT_RATE = 4_000_000
MAX_QUICK_FAILURES = 3
QUICK_SECONDS = 3
STOP_SCRIPT = "pkill -2 screenrecord || kill -2 $(pidof screenrecord)"


@dataclass
class Segment:
    index: int
    remote: str
    start_ms: int          # the device clock of the first frame: the launch clock until demo_sync.py finds the flash of the log in the video
    local: Path = None
    seconds: float = 0.0
    launch_ms: int = None  # the device clock when the segment was launched (what start_ms was before the correction)
    synced: bool = False
    unsynced_reason: str = ""

    def __post_init__(self):
        if self.launch_ms is None:
            self.launch_ms = self.start_ms

    @property
    def end_ms(self):
        return self.start_ms + int(self.seconds * 1000)


def recording_size(adb):
    """The `--size` of the recording: WIDTH wide and the shape of the device's screen. `screenrecord` adds black bars to a picture of another shape."""
    output = adb.shell("wm size").stdout
    # "Physical size: 1080x2400", and after it "Override size: ..." when the size was changed: the last one is what is on the screen
    sizes = re.findall(r"size: (\d+)x(\d+)", output)
    if not sizes or 0 in map(int, sizes[-1]):
        print(f"::warning::Could not read the screen size (got '{output.strip()[:200]}'): recording at {FALLBACK_SIZE}.", flush=True)
        return FALLBACK_SIZE
    width, height = map(int, sizes[-1])
    return f"{WIDTH}x{round(WIDTH * height / width / 2) * 2}"  # the encoder needs even numbers


class Recorder:
    def __init__(self, adb, runner, offset_ms=0, size=None, bit_rate=BIT_RATE, segment_seconds=SEGMENT_SECONDS,
                 clock=time.time, sleep=time.sleep, probe=None):
        self.adb, self.runner, self.offset_ms = adb, runner, offset_ms
        self.size, self.bit_rate, self.segment_seconds = size, bit_rate, segment_seconds
        self.clock, self.sleep = clock, sleep
        self.probe = probe
        self.segments = []
        self.stopping = False
        self.process = None
        self.lock = threading.Lock()
        self.thread = None
        self.gave_up = False

    def script(self, remote):
        """The shell script of a segment: the clock, then the recording (exec, so that `pkill` finds screenrecord and nothing else is left)."""
        return (f"date +%s%3N; exec screenrecord --size {self.size} --bit-rate {self.bit_rate} "
                f"--time-limit {self.segment_seconds} {remote}")

    def launch(self, index):
        """Starts a segment; returns (process, segment). The first line the process prints is the device clock."""
        remote = f"/sdcard/rec_{index}.mp4"
        host_ms = int(self.clock() * 1000)
        process = self.runner.start(self.adb.command("shell", self.script(remote)))
        first = (process.stdout.readline() or "").strip()
        start_ms = int(first) if re.fullmatch(r"\d{13}", first) else host_ms + self.offset_ms
        if not re.fullmatch(r"\d{13}", first):
            print(f"::warning::Segment {index} could not read the device clock (got '{first}'): using the runner clock.", flush=True)
        segment = Segment(index, remote, start_ms)
        print(f"Recording segment {index} to {remote}, device clock {start_ms}", flush=True)
        return process, segment

    def loop(self):
        index, quick = 0, 0
        while True:
            with self.lock:
                if self.stopping:
                    return
                self.process, segment = self.launch(index)
                self.segments.append(segment)
                process = self.process
            began = self.clock()
            process.wait()
            rest = process.stdout.read() if process.stdout else ""
            if rest.strip():
                print(f"screenrecord: {rest.strip()[:500]}", flush=True)
            quick = quick + 1 if self.clock() - began < QUICK_SECONDS and not self.stopping else 0
            if quick >= MAX_QUICK_FAILURES:
                self.gave_up = True
                print("::error title=Screen recording failed::screenrecord keeps ending at once; there will be no video.", flush=True)
                return
            index += 1

    def start(self):
        if self.size is None:
            self.size = recording_size(self.adb)
            print(f"Recording size {self.size}", flush=True)
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def interrupt(self):
        """`pkill -2 screenrecord` on the device: only that lets screenrecord write the end of the mp4. The local adb is NOT interrupted: it would
        drop the connection and the device would hang screenrecord up before it finished the file (the video then has no `moov` atom)."""
        with self.lock:
            self.stopping = True
        self.adb.shell(STOP_SCRIPT)

    def wait_finished(self, timeout=30):
        """Waits for the thread, then until no screenrecord runs on the device (the mp4 is finished when it exits)."""
        if self.thread is not None:
            self.thread.join(timeout)
        for _ in range(timeout):
            if not self.adb.shell("pidof screenrecord").stdout.strip():
                return True
            self.sleep(1)
        print("::warning::screenrecord is still running after the stop; killing it, the last segment may be damaged.", flush=True)
        self.adb.shell("pkill -9 screenrecord")
        return False

    def stop(self, local_dir):
        """Stops, waits and pulls the segments to `local_dir`. Returns the segments that could be pulled and read."""
        self.interrupt()
        if self.process is not None:
            try:
                self.process.wait(20)
            except subprocess.TimeoutExpired:
                self.process.terminate()
        self.wait_finished()
        Path(local_dir).mkdir(parents=True, exist_ok=True)
        pulled = []
        for segment in self.segments:
            target = Path(local_dir) / f"rec_{segment.index}.mp4"
            result = self.adb.pull(segment.remote, target)
            if not result.ok or not target.is_file():
                print(f"::warning::Could not pull {segment.remote}: {result.stderr.strip()[:200]}", flush=True)
                continue
            segment.local = target
            try:
                segment.seconds = self.probe(target)
            except Exception as error:  # a segment that was killed has no moov atom and cannot be read
                print(f"::warning::Segment {segment.index} is not a readable video: {error}", flush=True)
                continue
            pulled.append(segment)
        return pulled


def segments_for(start_ms, stop_ms, segments, padding_ms=500):
    """The segments that overlap the demo (padding included), in order."""
    low, high = start_ms - padding_ms, stop_ms + padding_ms
    return [s for s in segments if s.start_ms < high and s.end_ms > low]


def join(segments, out, runner):
    """One video of consecutive segments (ffmpeg concat, stream copy). Returns (path, start_ms of the first segment) or raises RuntimeError."""
    if len(segments) == 1:
        return segments[0].local, segments[0].start_ms
    listing = Path(str(out) + ".txt")
    listing.write_text("".join(f"file '{s.local.resolve()}'\n" for s in segments))
    result = runner.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(out)])
    if not result.ok:
        raise RuntimeError(f"ffmpeg could not join the segments: {result.stderr.strip()[-300:]}")
    return Path(out), segments[0].start_ms
