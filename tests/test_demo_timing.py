import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import demo_timing as t

FPS = 30
W, H = 720, 1280


def write_clip(path, seconds, app_at, app_values, steps_at=None, kinds=None):
    """A synthetic clip: the screen is one flat gray that takes the next of `app_values` at each time of `app_at`; its timeline, next to it, has a step at each
    time of `steps_at` (of the given `kinds`, tap by default)."""
    frames = []
    for i in range(int(seconds * FPS)):
        now = i / FPS
        frames.append(bytes([app_values[sum(1 for x in app_at if now >= x)]]) * (W * H))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-crf", "18", str(path)], input=b"".join(frames), check=True)
    if steps_at is not None:
        kinds = kinds or ["tap"] * len(steps_at)
        steps = [{"startMs": round(t * 1000), "endMs": round(t * 1000) + 100, "kind": k, "caption": "x"} for t, k in zip(steps_at, kinds)]
        Path(path).with_suffix(".json").write_text(json.dumps({"version": 1, "steps": steps}))


class ProblemsTest(unittest.TestCase):
    def test_a_good_clip(self):
        self.assertEqual([], t.problems([1.3, 3.0], [1.0, 2.8], b"\x20" * 100, 6.0))

    def test_the_picture_before_the_first_step_means_late_steps(self):
        found = t.problems([0.8], [1.4], b"\x20" * 100, 6.0)
        self.assertEqual(1, len(found))
        self.assertIn("late", found[0])

    def test_a_component_appearing_well_before_its_highlight_is_not_a_late_step(self):
        self.assertEqual([], t.problems([0.87, 3.0], [1.64], b"\x20" * 100, 6.0, highlights=[(1.64, 2.64)]))
        # Just before the step it is still a late timeline, and so is any early change before a step with no highlight
        self.assertTrue(t.problems([1.2], [1.64], b"\x20" * 100, 6.0, highlights=[(1.64, 2.64)]))
        self.assertTrue(t.problems([0.87], [1.64], b"\x20" * 100, 6.0))

    def test_a_change_while_a_component_is_highlighted_fails(self):
        self.assertIn("highlighted", " ".join(t.problems([1.5], [1.0], b"\x20" * 100, 6.0, highlights=[(1.0, 2.0)])))

    def test_a_small_lag_is_tolerated(self):
        self.assertEqual([], t.problems([0.9], [1.0], b"\x20" * 100, 6.0))
        self.assertEqual([], t.problems([0.86], [1.0], b"\x20" * 100, 6.0))
        self.assertTrue(t.problems([0.8], [1.0], b"\x20" * 100, 6.0))

    def test_a_picture_change_just_before_a_later_step(self):
        found = t.problems([1.2, 3.0], [1.0, 3.5], b"\x20" * 100, 6.0)
        self.assertEqual(1, len(found))

    def test_a_change_long_before_a_step_is_not_a_lag(self):
        self.assertEqual([], t.problems([1.2, 2.0], [1.0, 3.5], b"\x20" * 100, 6.0))

    def test_a_blank_last_frame(self):
        self.assertIn("blank", " ".join(t.problems([1.2], [1.0], b"\xff" * 100, 6.0)))

    def test_the_final_state_is_held(self):
        self.assertIn("held", " ".join(t.problems([1.2, 5.5], [1.0], b"\x20" * 100, 6.0)))

    def test_no_step_at_all(self):
        self.assertTrue(t.problems([1.2], [], b"\x20" * 100, 6.0))

    def test_groups_join_an_animation(self):
        self.assertEqual([1.0, 3.0], t.groups([1.0, 1.03, 1.1, 3.0]))


class MeasureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.base = Path(cls.dir.name)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def clip(self, name, **kwargs):
        path = self.base / f"{name}.mp4"
        write_clip(path, **kwargs)
        return path

    def manifest(self, name, clip):
        (self.base / f"{name}.manifest.json").write_text(json.dumps({"clips": [{"demo": "D", "test": "T", "file": clip.name}]}))
        return self.base / f"{name}.manifest.json"

    def check(self, name, **kwargs):
        clip = self.clip(name, **kwargs)
        with contextlib.redirect_stdout(io.StringIO()):
            return t.check_manifest(self.manifest(name, clip))

    def test_a_clip_with_the_step_first_and_a_held_end_passes(self):
        self.assertEqual([], self.check("good", seconds=5, app_at=[1.2, 3.0], app_values=[100, 160, 60], steps_at=[1.0, 2.8]))

    def test_a_clip_without_a_timeline_is_an_error(self):
        with self.assertRaises(RuntimeError) as raised:
            self.check("none", seconds=5, app_at=[1.2], app_values=[100, 160])
        self.assertIn("no timeline", str(raised.exception))

    def test_a_see_first_demo_is_measured_from_its_first_changing_step(self):
        self.assertEqual([], t.problems([2.6], [0.5, 2.5], b"\x20" * 100, 6.0, first_action=2.5))
        self.assertTrue(t.problems([2.6], [0.5, 2.5], b"\x20" * 100, 6.0))
        self.assertEqual([], self.check("seefirst", seconds=5, app_at=[2.6], app_values=[100, 160], steps_at=[0.5, 2.5], kinds=["assert", "tap"]))
        self.assertTrue(self.check("seefirst_tap", seconds=5, app_at=[2.6], app_values=[100, 160], steps_at=[0.5, 2.5], kinds=["tap", "tap"]))

    def test_a_blinking_cursor_does_not_break_the_held_end(self):
        self.assertEqual([], t.problems([1.2, 4.6], [1.0], b"\x20" * 100, 5.0, big_changes=[1.2]))

    def test_steps_that_start_late_fail(self):
        found = self.check("late", seconds=5, app_at=[0.8, 3.0], app_values=[100, 160, 60], steps_at=[1.4, 3.0])
        self.assertTrue(any("late" in p for p in found), found)

    def test_a_clip_that_ends_on_a_blank_window_fails(self):
        found = self.check("blank", seconds=5, app_at=[1.2, 4.2], app_values=[100, 160, 255], steps_at=[1.0])
        self.assertTrue(any("blank" in p for p in found), found)
        self.assertTrue(any("held" in p for p in found), found)


if __name__ == "__main__":
    unittest.main()
