import random
import unittest
from pathlib import Path

import _paths  # noqa: F401
import demo_record as dr
import demo_sync as sy

TRUE_START = 1_700_000_002_300  # the first frame of the video, on the device clock


def scenario(taps=(1.2, 3.0, 4.4, 6.1, 8.0, 9.3, 11.5), noise=0.03, spurious=(2.0, 7.0), seed=1):
    """Taps (device ms) and the changes of a picture that started at TRUE_START: each tap shows EFFECT_DELAY plus a little jitter later."""
    rnd = random.Random(seed)
    actions = [TRUE_START + int(t * 1000) for t in taps]
    onsets = sorted([t + sy.EFFECT_DELAY + rnd.uniform(-noise, noise) for t in taps] + list(spurious))
    return actions, onsets


class BestStartTest(unittest.TestCase):
    def test_finds_the_start_when_the_prior_is_half_a_second_early_or_late(self):
        actions, onsets = scenario()
        for error in (-700, -450, -100, 0, 300, 600, 900):
            start, matched, inside = sy.best_start(actions, onsets, TRUE_START + error, 14.0)
            self.assertAlmostEqual(TRUE_START, start, delta=60, msg=f"prior off by {error} ms")
            self.assertGreaterEqual(matched, 6)

    def test_a_first_frame_before_the_launch_is_not_a_candidate(self):
        actions, onsets = scenario()
        start, _, _ = sy.best_start(actions, onsets, TRUE_START + 500, 14.0, earliest_ms=TRUE_START - 100)
        self.assertGreaterEqual(start, TRUE_START - 150)

    def test_a_tap_with_no_change_does_not_hurt(self):
        actions, onsets = scenario()
        actions.append(TRUE_START + 5000)  # a tap that changed nothing
        start, _, _ = sy.best_start(actions, onsets, TRUE_START + 500, 14.0)
        self.assertAlmostEqual(TRUE_START, start, delta=60)

    def test_too_few_matches_gives_none(self):
        self.assertIsNone(sy.best_start([TRUE_START + 1000, TRUE_START + 2000], [1.1, 2.1], TRUE_START, 5.0))
        actions, _ = scenario()
        self.assertIsNone(sy.best_start(actions, [], TRUE_START, 14.0))
        self.assertIsNone(sy.best_start(actions, [50.0, 60.0, 70.0], TRUE_START, 14.0))  # nothing near where the taps should show

    def test_only_the_taps_inside_the_video_count(self):
        actions, onsets = scenario()
        actions += [TRUE_START + 500_000, TRUE_START + 501_000]  # in another segment
        start, matched, inside = sy.best_start(actions, onsets, TRUE_START + 400, 14.0)
        self.assertEqual(7, inside)
        self.assertAlmostEqual(TRUE_START, start, delta=60)

    def test_action_times_leave_out_the_assertions(self):
        entries = [{"kind": "begin", "epochMs": 1}, {"kind": "action", "epochMs": 2, "caption": "Tap: A"}, {"kind": "action", "epochMs": 3, "caption": "See: B"},
                   {"kind": "system", "epochMs": 4, "caption": "System: Network offline"}, {"kind": "note", "epochMs": 5, "caption": "x"},
                   {"kind": "action", "epochMs": 6, "caption": "See no: C"}]
        self.assertEqual([2, 4], sy.action_times(entries))


class OnsetsTest(unittest.TestCase):
    def test_the_changes_of_a_real_video_are_found(self):
        import tempfile
        from test_demo_timing import write_clip
        with tempfile.TemporaryDirectory() as d:
            video = Path(d, "v.mp4")
            write_clip(video, 4, [1.0, 2.5], [], [100, 160, 60], [0])
            found = sy.onsets_of(video)
        self.assertEqual(2, len(found))
        self.assertAlmostEqual(1.0, found[0], delta=0.07)
        self.assertAlmostEqual(2.5, found[1], delta=0.07)


class SyncSegmentsTest(unittest.TestCase):
    def test_the_start_of_each_segment_is_moved_or_kept(self):
        actions, onsets = scenario()
        entries = [{"kind": "action", "epochMs": a, "caption": "Tap: x"} for a in actions]
        good = dr.Segment(0, "r0", TRUE_START - 500, Path("a"), 14.0)
        empty = dr.Segment(1, "r1", TRUE_START + 600_000, Path("b"), 14.0)
        lines = []
        sy.sync_segments([good, empty], entries, onsets=lambda p: onsets if p.name == "a" else [], out=lines.append)
        self.assertAlmostEqual(TRUE_START, good.start_ms, delta=60)
        self.assertTrue(good.synced)
        self.assertEqual(TRUE_START + 600_000, empty.start_ms)
        self.assertFalse(empty.synced)
        self.assertEqual(2, len(lines))

    def test_an_unreadable_video_keeps_the_prior(self):
        def fail(path):
            raise RuntimeError("no moov atom")
        segment = dr.Segment(0, "r0", TRUE_START, Path("a"), 14.0)
        lines = []
        sy.sync_segments([segment], [{"kind": "action", "epochMs": TRUE_START, "caption": "Tap"}], onsets=fail, out=lines.append)
        self.assertEqual(TRUE_START, segment.start_ms)
        self.assertIn("warning", lines[0])


if __name__ == "__main__":
    unittest.main()
