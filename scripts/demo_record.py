"""Records the screen of the emulator in segments, because `screenrecord` stops after 180 s.

    recorder = Recorder(adb, runner, offset_ms)       # offset_ms = device clock - runner clock, for a segment whose own clock reading failed
    recorder.start()                                  # a background thread: screenrecord segment after segment, each at most 170 s
    ... run the test ...
    segments = recorder.stop(local_dir)               # stops, waits until the mp4 files are finished, pulls them: [Segment]

Each segment remembers the device clock at its own launch (`date` and `screenrecord` run in the same `adb shell`, a few ms apart). That is NOT
the time of its first frame: `screenrecord` needs 0.2-0.8 s (varying per run) to start its encoder, so the video starts later than the clock reading and
every caption would come too late. So the segment is **anchored to its end**: the device clock is read in the shell that stops `screenrecord`, and the
first frame is at `stop clock - duration of the file` (`anchor_to_end`). The launch clock stays as the fallback, and as a check: the first frame
cannot be before the launch or more than MAX_STARTUP_MS after it, else the end anchor is not believed. The lag measured on the last segment is applied
to the others (their end is not observed). The captions of a log, which uses the device clock, are then placed correctly in whichever segment a demo falls. The few hundred ms between two segments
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
SIZE = "720x1280"
BIT_RATE = 4_000_000
MAX_QUICK_FAILURES = 3
QUICK_SECONDS = 3
STOP_KILL = "pkill -2 screenrecord || kill -2 $(pidof screenrecord)"
STOP_SCRIPT = f"date +%s%3N; {STOP_KILL}"   # the clock first: the end of the video is the stop, and its first frame is `stop - duration`
MAX_STARTUP_MS = 3000   # an encoder start-up longer than this is not believed: the end anchor is dropped for the launch clock
EARLY_TOLERANCE_MS = 150  # a first frame this much BEFORE the launch is clock jitter between `date` and the file duration, not a time machine


@dataclass
class Segment:
    index: int
    remote: str
    start_ms: int          # the device clock of the first frame: the launch clock until `anchor_to_end` corrects it
    local: Path = None
    seconds: float = 0.0
    launch_ms: int = None  # the device clock when the segment was launched (what start_ms was before the correction)
    anchored: bool = False
    synced: bool = False

    def __post_init__(self):
        if self.launch_ms is None:
            self.launch_ms = self.start_ms

    @property
    def end_ms(self):
        return self.start_ms + int(self.seconds * 1000)


class Recorder:
    def __init__(self, adb, runner, offset_ms=0, size=SIZE, bit_rate=BIT_RATE, segment_seconds=SEGMENT_SECONDS,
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
        self.stop_clock_ms = None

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
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def interrupt(self):
        """`pkill -2 screenrecord` on the device: only that lets screenrecord write the end of the mp4. The local adb is NOT interrupted: it would
        drop the connection and the device would hang screenrecord up before it finished the file (the video then has no `moov` atom)."""
        with self.lock:
            self.stopping = True
        result = self.adb.shell(STOP_SCRIPT)
        first = (getattr(result, "stdout", "") or "").strip().splitlines()[:1]
        if first and re.fullmatch(r"\d{13}", first[0].strip()):
            self.stop_clock_ms = int(first[0].strip())
        else:
            print("::warning::The device clock could not be read when stopping the recording: the captions stay anchored to the start.", flush=True)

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
        self.anchor_to_end(pulled)
        return pulled

    def anchor_to_end(self, pulled):
        """Corrects `start_ms` of the segments from the end of the last one (see the module doc). Prints what it measured."""
        if not pulled:
            return
        last = pulled[-1]
        lag = measure_lag(last, self.stop_clock_ms)
        for segment in pulled:
            print(f"Timing: segment {segment.index} launch clock {segment.launch_ms}, file {segment.seconds:.3f} s", flush=True)
        if lag is None:
            print(f"Timing: not anchored to the end (stop clock {self.stop_clock_ms}, last file {last.seconds:.3f} s): the launch clocks are used.", flush=True)
            return
        for segment in pulled:
            segment.start_ms = segment.launch_ms + lag
            segment.anchored = True
        print(f"Timing: stop clock {self.stop_clock_ms}, the first frame of the last segment is {lag} ms after its launch: "
              f"start of every segment = launch + {lag} ms", flush=True)


def measure_lag(segment, stop_clock_ms):
    """Ms between the launch of a segment and its first frame, from the end: `(stop - duration) - launch`. None when there is no stop clock or the
    value is not believable (before the launch, or later than MAX_STARTUP_MS after it)."""
    if stop_clock_ms is None or segment.seconds <= 0:
        return None
    lag = stop_clock_ms - int(round(segment.seconds * 1000)) - segment.launch_ms
    if lag < -EARLY_TOLERANCE_MS or lag > MAX_STARTUP_MS:
        print(f"::warning::Segment {segment.index}: the end anchor gives a first frame {lag} ms after the launch, which is not believable.", flush=True)
        return None
    return max(0, lag)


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
