import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import demo_record as dr
import demo_sync as sy

LAUNCH = 1_700_000_000_000
TRUE_START = LAUNCH + 420           # the first frame of the video, device clock
FLASH_ONSETS = [3.0, 14.0]          # video seconds at which the flashes begin (the first flash frame is a half frame later than the value)


def drawn_times(onsets=FLASH_ONSETS, start=TRUE_START, latency=sy.FLASH_LATENCY_MS):
    """What the log says for flashes that appeared at `onsets` of a video that started at `start`."""
    return [int(start + c * 1000 - latency) for c in onsets]


class StartTest(unittest.TestCase):
    def test_the_start_is_the_flash_in_the_log_minus_the_flash_in_the_video(self):
        start, agreeing, candidates = sy.start_from_flashes(drawn_times(), FLASH_ONSETS, LAUNCH)
        self.assertAlmostEqual(TRUE_START, start, delta=2)
        self.assertEqual(2, agreeing)

    def test_a_wrong_pairing_is_out_voted(self):
        start, agreeing, candidates = sy.start_from_flashes(drawn_times() + [LAUNCH + 3_500], FLASH_ONSETS + [1.0], LAUNCH)
        self.assertAlmostEqual(TRUE_START, start, delta=2)
        self.assertGreater(candidates, agreeing)

    def test_a_flash_of_another_segment_is_ignored(self):
        other = drawn_times([3.0], TRUE_START + 200_000)
        start, _, _ = sy.start_from_flashes(drawn_times() + other, FLASH_ONSETS, LAUNCH)
        self.assertAlmostEqual(TRUE_START, start, delta=2)

    def test_no_flash_gives_none(self):
        self.assertIsNone(sy.start_from_flashes([], FLASH_ONSETS, LAUNCH))
        self.assertIsNone(sy.start_from_flashes(drawn_times(), [], LAUNCH))
        self.assertIsNone(sy.start_from_flashes([LAUNCH + 60_000], [3.0], LAUNCH))  # the start would be a minute after the launch


def frame(rgb, pixels=16 * 28):
    return bytes(rgb) * pixels


class FramesTest(unittest.TestCase):
    def test_is_flash_frame(self):
        self.assertTrue(sy.is_flash_frame(frame((255, 0, 255))))
        self.assertTrue(sy.is_flash_frame(frame((235, 30, 240))))      # a shift by the codec
        self.assertFalse(sy.is_flash_frame(frame((255, 255, 255))))
        self.assertFalse(sy.is_flash_frame(frame((0, 0, 0))))
        self.assertFalse(sy.is_flash_frame(frame((255, 0, 0))))
        half = frame((255, 0, 255), 16 * 14) + frame((255, 255, 255), 16 * 14)
        self.assertFalse(sy.is_flash_frame(half))
        with_bars = frame((215, 2, 215), 16 * 21) + frame((30, 30, 30), 16 * 7)   # 75%: the status and navigation bars are not covered
        self.assertTrue(sy.is_flash_frame(with_bars))

    def test_onsets_of_runs_that_last_like_a_flash(self):
        off, on = frame((20, 20, 20)), frame((255, 0, 255))
        frames = [off] * 30 + [on] * 6 + [off] * 30 + [on] * 90 + [off] * 5 + [on] * 1 + [off] * 5
        onsets = sy.flash_onsets(frames)
        self.assertEqual(1, len(onsets))                                # a run of 3 s or of 1 frame is not a flash
        self.assertAlmostEqual(29.5 / 30, onsets[0])

    def test_a_flash_in_the_first_frame(self):
        self.assertEqual([0.0], sy.flash_onsets([frame((255, 0, 255))] * 6 + [frame((0, 0, 0))] * 5))

    def test_a_video_of_a_real_flash(self):
        with tempfile.TemporaryDirectory() as d:
            video = Path(d, "v.mp4")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                            "color=c=gray:s=360x640:r=30:d=4,drawbox=x=0:y=0:w=360:h=640:color=magenta:t=fill:enable='between(t,1.5,1.7)'",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)], check=True)
            onsets = sy.flash_onsets(sy.rgb_frames(video))
        self.assertEqual(1, len(onsets))
        self.assertAlmostEqual(1.5, onsets[0], delta=0.06)


class SyncSegmentsTest(unittest.TestCase):
    def entries(self):
        return [{"kind": "flash", "epochMs": t, "durationMs": "200"} for t in drawn_times()] + [{"kind": "action", "epochMs": LAUNCH + 9000, "caption": "Tap: x"}]

    def test_the_start_of_the_segment_is_set_from_the_flashes(self):
        segment = dr.Segment(0, "r0", LAUNCH, Path("a"), 20.0)
        lines = []
        sy.sync_segments([segment], self.entries(), flash_onsets_of=lambda p: FLASH_ONSETS, out=lines.append)
        self.assertAlmostEqual(TRUE_START, segment.start_ms, delta=2)
        self.assertTrue(segment.synced)
        self.assertIn("Sync: segment 0", lines[-1])

    def test_without_a_flash_in_the_log_the_estimate_is_used_with_a_warning(self):
        segment = dr.Segment(0, "r0", LAUNCH, Path("a"), 20.0)
        lines = []
        sy.sync_segments([segment], [{"kind": "action", "epochMs": LAUNCH + 1, "caption": "Tap"}], flash_onsets_of=lambda p: [], out=lines.append)
        self.assertEqual(LAUNCH + sy.FALLBACK_LAG_MS, segment.start_ms)
        self.assertFalse(segment.synced)
        self.assertIn("::warning", lines[-1])
        self.assertIn("no flash", lines[-1])

    def test_a_flash_in_the_log_but_not_in_the_video_uses_the_estimate(self):
        segment = dr.Segment(0, "r0", LAUNCH, Path("a"), 20.0)
        lines = []
        sy.sync_segments([segment], self.entries(), flash_onsets_of=lambda p: [], out=lines.append)
        self.assertEqual(LAUNCH + sy.FALLBACK_LAG_MS, segment.start_ms)
        self.assertIn("found in the video", lines[-1])

    def test_an_unreadable_video_uses_the_estimate(self):
        def fail(path):
            raise RuntimeError("no moov atom")
        segment = dr.Segment(0, "r0", LAUNCH, Path("a"), 20.0)
        lines = []
        sy.sync_segments([segment], self.entries(), flash_onsets_of=fail, out=lines.append)
        self.assertEqual(LAUNCH + sy.FALLBACK_LAG_MS, segment.start_ms)
        self.assertIn("could not be read", " ".join(lines))

    def test_each_segment_has_its_own_start(self):
        a = dr.Segment(0, "r0", LAUNCH, Path("a"), 20.0)
        b = dr.Segment(1, "r1", LAUNCH + 190_000, Path("b"), 20.0)
        entries = [{"kind": "flash", "epochMs": t} for t in drawn_times([3.0]) + drawn_times([3.0], LAUNCH + 190_300)]
        sy.sync_segments([a, b], entries, flash_onsets_of=lambda p: [3.0], out=lambda *_: None)
        self.assertAlmostEqual(TRUE_START, a.start_ms, delta=2)
        self.assertAlmostEqual(LAUNCH + 190_300, b.start_ms, delta=2)


if __name__ == "__main__":
    unittest.main()
