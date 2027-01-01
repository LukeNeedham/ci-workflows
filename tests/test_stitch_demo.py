import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import stitch_demo as s

START = 1_700_000_000_000
NASTY = "Tap: it's 100% \"ok\", [a];b=c\\d é ü\nnext"


def at(seconds):
    return START + int(seconds * 1000)


def log_lines(*entries):
    return "\n".join(json.dumps(e) for e in entries) + "\n"


def entry(kind, seconds, **fields):
    return {"kind": kind, "epochMs": at(seconds), **fields}


def ffprobe(path, *fields):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=" + ",".join(fields) + ":format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    return data["streams"][0], float(data["format"]["duration"])


def make_recording(path, seconds=16, size="1080x1920"):
    """A variable frame rate recording: every third frame is dropped, as screenrecord skips frames when nothing changes."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size={size}:rate=30:duration={seconds}",
                    "-vf", "select='mod(n,3)'", "-fps_mode", "vfr", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True)


def grab(video, seconds, path):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(seconds), "-i", str(video), "-frames:v", "1", str(path)], check=True)
    return Path(path).read_bytes()


class LogTest(unittest.TestCase):
    def entries(self):
        return [
            entry("begin", 1, test="FlowTest.favourite"),
            entry("system", 2, caption="System: Network offline"),
            entry("action", 3, caption="Tap: Setup"),
            entry("demoStart", 4, title="Favourite a fruit"),
            entry("action", 4.5, caption="Tap: Favourite button"),
            entry("note", 6, caption="Nice"),
            entry("action", 8, caption="See: Star"),
            entry("demoStop", 9.5, title="Favourite a fruit"),
            entry("action", 9.8, caption="Tap: after"),
            entry("demoStart", 10, title="Second: demo"),
            entry("action", 10.2, caption="Tap: Again"),
            entry("demoStop", 15.5, title="Second: demo"),
            entry("failure", 15.6, message="boom"),
            entry("end", 16),
        ]

    def test_demos_hold_only_the_entries_between_start_and_stop(self):
        demos = s.demos_in(self.entries())
        self.assertEqual(["Favourite a fruit", "Second: demo"], [d.title for d in demos])
        self.assertEqual(["Tap: Favourite button", "Nice", "See: Star"], [e["caption"] for e in demos[0].entries])

    def test_a_demo_that_is_not_stopped_is_dropped(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual([], s.demos_in([entry("demoStart", 1, title="x"), entry("action", 2, caption="a")]))

    def test_a_test_without_a_demo_has_no_demos(self):
        self.assertEqual([], s.demos_in([entry("begin", 1, test="A.b"), entry("action", 2, caption="a")]))

    def test_slugs(self):
        self.assertEqual("favourite-a-fruit", s.slugify("Favourite a fruit"))
        self.assertEqual("second-demo", s.slugify("Second: demo"))
        self.assertEqual("cafe", s.slugify("Café"))
        self.assertEqual("demo", s.slugify("日本"))
        self.assertEqual(["a-b", "a-b-2"], s.unique_slugs(["A b", "a-b"]))

    def test_the_window_of_a_clip(self):
        demo = s.demos_in(self.entries())[0]
        start, end = s.clip_window(demo, START, 16)
        self.assertAlmostEqual(3.5, start)  # 0.5 s before demoStart: the screen before the first action
        self.assertAlmostEqual(9.35, end)   # 0.15 s before demoStop: the activity is closed right after it

    def test_steps_run_to_the_next_entry_and_the_last_to_the_end_of_the_clip(self):
        demo = s.demos_in(self.entries())[0]
        steps = s.steps_of(demo, START, 3500, 5850)
        self.assertEqual([("action", "Tap: Favourite button", 1000, 2500), ("note", "Nice", 2500, 4500), ("action", "See: Star", 4500, 5850)],
                         [(x["kind"], x["caption"], x["startMs"], x["endMs"]) for x in steps])

    def test_the_window_is_clamped_to_the_recording(self):
        start, end = s.clip_window(s.Demo("d", at(10), at(17), []), START, 16)
        self.assertAlmostEqual(9.5, start)
        self.assertEqual(16, end)  # clamped to the recording
        self.assertEqual((0.0, 2.3), s.clip_window(s.Demo("d", at(0.1), at(3), []), START, 2.3))

    def test_a_caption_is_one_line(self):
        self.assertEqual("a b c", s.one_line("a\nb\t c\x00"))


class StepsTest(unittest.TestCase):
    def demo(self, *entries):
        return s.Demo("d", at(4), at(9.5), list(entries))

    def test_the_kind_is_the_one_the_log_gives_and_old_logs_get_action(self):
        demo = self.demo(entry("action", 4.5, caption="Long press: Card", action="longPress"), entry("action", 5, caption="Tap: old"),
                         entry("system", 6, caption="System: Network offline"), entry("note", 7, caption="Hello"))
        self.assertEqual(["longPress", "action", "system", "note"], [x["kind"] for x in s.steps_of(demo, START, 3500, 6000)])

    def test_times_are_remapped_to_the_first_frame_of_the_clip(self):
        demo = self.demo(entry("action", 4.5, caption="Tap: a", action="tap"))
        (step,) = s.steps_of(demo, START, 3500, 6000)
        self.assertEqual((1000, 6000), (step["startMs"], step["endMs"]))

    def test_tag_and_bounds_pass_through_and_only_when_the_log_has_them(self):
        bounds = {"left": 0.05, "top": 0.31, "right": 0.95, "bottom": 0.42}
        demo = self.demo(entry("action", 4.5, caption="Tap: a", action="tap", tag="Page.a", bounds=bounds),
                         entry("system", 6, caption="System: Network offline"))
        first, second = s.steps_of(demo, START, 3500, 8000)
        self.assertEqual(("Page.a", bounds), (first["tag"], first["bounds"]))
        self.assertNotIn("tag", second)
        self.assertNotIn("bounds", second)

    def test_the_highlight_runs_from_the_start_of_the_step_to_the_action_and_needs_bounds(self):
        bounds = {"left": 0.1, "top": 0.2, "right": 0.9, "bottom": 0.3}
        demo = self.demo(entry("action", 4.5, caption="Tap: a", action="tap", bounds=bounds, highlightEndEpochMs=at(5.5)),
                         entry("action", 7, caption="Tap: b", action="tap", highlightEndEpochMs=at(8)))
        first, second = s.steps_of(demo, START, 3500, 10000)
        self.assertEqual({"startMs": 1000, "endMs": 2000}, first["highlight"])
        self.assertNotIn("highlight", second)

    def test_bounds_are_clamped_and_a_bad_bounds_is_left_out(self):
        self.assertEqual({"left": 0.0, "top": 0.5, "right": 1.0, "bottom": 1.0}, s.bounds_of({"bounds": {"left": -0.2, "top": 0.5, "right": 1.4, "bottom": 1}}))
        for bad in ({"left": 0.1}, {"left": "a", "top": 0, "right": 1, "bottom": 1}, [0, 0, 1, 1], None):
            self.assertIsNone(s.bounds_of({"bounds": bad}))
        self.assertIsNone(s.bounds_of({}))

    def test_an_entry_without_caption_text_is_no_step(self):
        demo = self.demo(entry("action", 4.5, caption="  \n ", action="tap"), entry("action", 5, action="tap"), entry("action", 6, caption="Tap: b", action="tap"))
        self.assertEqual(["Tap: b"], [x["caption"] for x in s.steps_of(demo, START, 3500, 6000)])

    def test_the_end_of_a_step_is_the_start_of_the_next_and_the_steps_do_not_overlap(self):
        demo = self.demo(entry("action", 4.5, caption="a"), entry("note", 5.25, caption="b"), entry("action", 8, caption="c"))
        steps = s.steps_of(demo, START, 3500, 6000)
        self.assertEqual([1000, 1750, 4500], [x["startMs"] for x in steps])
        self.assertEqual([1750, 4500, 6000], [x["endMs"] for x in steps])
        self.assertTrue(all(isinstance(x["startMs"], int) and isinstance(x["endMs"], int) for x in steps))

    def test_a_step_of_no_length_is_dropped_and_times_are_clamped_to_the_clip(self):
        demo = self.demo(entry("action", 3, caption="before"), entry("action", 3.2, caption="same time"), entry("action", 9, caption="after the end"))
        steps = s.steps_of(demo, START, 3500, 5000)
        self.assertEqual(["same time"], [x["caption"] for x in steps])  # "before" and "same time" both start at 0: the first has no length; the last starts at the end
        self.assertEqual((0, 5000), (steps[0]["startMs"], steps[0]["endMs"]))

    def test_a_caption_is_one_line(self):
        self.assertEqual("a b c", s.one_line("a\nb\t c\x00"))
        self.assertEqual("Tap: it's 100% \"ok\", [a];b=c\\d é ü next", s.one_line(NASTY))

    def test_the_filter_has_no_text_and_no_bar(self):
        graph = s.build_filter()
        self.assertEqual("fps=30,scale=720:-2,format=yuv420p", graph)
        for word in ("drawtext", "pad", "font"):
            self.assertNotIn(word, graph)
        self.assertFalse(hasattr(s, "BAR_HEIGHT"))


class StitchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.base = Path(cls.dir.name)
        cls.video = cls.base / "rec.mp4"
        make_recording(cls.video)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def stitch(self, entries, name, **kwargs):
        log = self.base / f"{name}.jsonl"
        log.write_text(log_lines(*entries))
        with contextlib.redirect_stdout(io.StringIO()):
            return s.stitch(self.video, log, START, self.base / name, **kwargs)

    def two_demos(self, first_caption="Tap: Favourite button"):
        return [
            entry("begin", 1, test="FlowTest.favourite"),
            entry("system", 2, caption="System: Network offline"),
            entry("action", 3, caption="Tap: Setup"),
            entry("demoStart", 4, title="Favourite a fruit"),
            entry("action", 4.5, caption=first_caption),
            entry("note", 6, caption="Nice"),
            entry("system", 7, caption="System: Font size large"),
            entry("action", 8, caption="See: Star"),
            entry("demoStop", 9.5, title="Favourite a fruit"),
            entry("action", 9.8, caption="Tap: after"),
            entry("demoStart", 10, title="Second: demo"),
            entry("action", 10.2, caption="Tap: Again"),
            entry("demoStop", 15.5, title="Second: demo"),
            entry("failure", 15.6, message="boom"),
            entry("end", 16),
        ]

    def test_the_recording_is_variable_frame_rate(self):
        stream, _ = ffprobe(self.video, "r_frame_rate", "avg_frame_rate")
        self.assertNotEqual(stream["r_frame_rate"], stream["avg_frame_rate"])

    def test_two_demos_become_two_clips(self):
        clips = self.stitch(self.two_demos(), "two", )
        self.assertEqual(["favourite-a-fruit.mp4", "second-demo.mp4"], [c["file"] for c in clips])
        self.assertEqual([4, 1], [c["steps"] for c in clips])
        self.assertEqual(["favourite-a-fruit.json", "second-demo.json"], [c["timeline"] for c in clips])
        first, second = (self.base / "two" / c["file"] for c in clips)
        stream, duration = ffprobe(first, "width", "height", "r_frame_rate", "avg_frame_rate", "codec_name", "pix_fmt")
        self.assertAlmostEqual(5.85, duration, delta=0.15)
        self.assertAlmostEqual(5.85, clips[0]["durationSec"], delta=0.15)
        self.assertEqual((720, "h264", "yuv420p", "30/1", "30/1"),
                         (stream["width"], stream["codec_name"], stream["pix_fmt"], stream["r_frame_rate"], stream["avg_frame_rate"]))
        self.assertEqual(0, stream["height"] % 2)
        self.assertEqual(1280, stream["height"])  # just the screen: 1080x1920 scaled to 720 wide, no bar
        _, second_duration = ffprobe(second, "width")
        self.assertAlmostEqual(5.85, second_duration, delta=0.15)  # 9.5 s .. demoStop - 0.15

    def test_the_mp4_is_faststart(self):
        self.stitch(self.two_demos(), "fast")
        head = (self.base / "fast" / "favourite-a-fruit.mp4").read_bytes()[:4096]
        self.assertLess(head.find(b"moov"), head.find(b"mdat") if b"mdat" in head else 10 ** 9)
        self.assertGreaterEqual(head.find(b"moov"), 0)

    def timeline(self, name, clip="favourite-a-fruit"):
        return json.loads((self.base / name / f"{clip}.json").read_text(encoding="utf-8"))

    def test_the_timeline_is_written_next_to_each_clip(self):
        self.stitch(self.two_demos(NASTY), "tl")
        timeline = self.timeline("tl")
        self.assertEqual(1, timeline["version"])
        self.assertEqual(("FlowTest.favourite", "Favourite a fruit"), (timeline["test"], timeline["demo"]))
        self.assertEqual({"width": 720, "height": 1280}, {k: timeline["video"][k] for k in ("width", "height")})
        stream, duration = ffprobe(self.base / "tl" / "favourite-a-fruit.mp4", "width")
        self.assertEqual(round(duration * 1000), timeline["video"]["durationMs"])
        self.assertEqual(["Tap: it's 100% \"ok\", [a];b=c\\d é ü next", "Nice", "System: Font size large", "See: Star"], [x["caption"] for x in timeline["steps"]])
        self.assertEqual([1000, 2500, 3500, 4500], [x["startMs"] for x in timeline["steps"]])
        self.assertEqual([2500, 3500, 4500, timeline["video"]["durationMs"]], [x["endMs"] for x in timeline["steps"]])

    def test_the_steps_obey_the_contract(self):
        self.stitch(self.two_demos(), "contract")
        for name in ("favourite-a-fruit", "second-demo"):
            timeline = self.timeline("contract", name)
            end = timeline["video"]["durationMs"]
            previous = 0
            for step in timeline["steps"]:
                self.assertTrue(0 <= step["startMs"] < step["endMs"] <= end, step)
                self.assertGreaterEqual(step["startMs"], previous)
                previous = step["endMs"]

    def test_kinds_tags_and_bounds_come_from_the_log(self):
        bounds = {"left": 0.1, "top": 0.2, "right": 0.9, "bottom": 0.3}
        entries = [entry("begin", 1, test="FlowTest.kinds"), entry("demoStart", 4, title="Kinds"),
                   entry("action", 4.5, caption="Tap: Card", action="tap", tag="Page.card", bounds=bounds),
                   entry("action", 6, caption="Go back", action="back"), entry("system", 7, caption="System: Network offline"),
                   entry("demoStop", 9.5, title="Kinds")]
        self.stitch(entries, "kinds")
        tap, back, system = self.timeline("kinds", "kinds")["steps"]
        self.assertEqual(("tap", "Page.card", bounds), (tap["kind"], tap["tag"], tap["bounds"]))
        self.assertEqual("back", back["kind"])
        self.assertNotIn("bounds", back)
        self.assertEqual("system", system["kind"])
        self.assertNotIn("tag", system)

    def test_the_clip_is_the_plain_screen_with_nothing_drawn_on_it(self):
        with_text = self.stitch(self.two_demos(NASTY), "plain_a")
        without = self.stitch([e for e in self.two_demos() if e["kind"] not in ("action", "note", "system")], "plain_b")
        self.assertEqual(2, len(with_text))
        self.assertEqual([], [x for x in self.timeline("plain_b")["steps"]])
        for second in (0.3, 1.5, 3.0):
            self.assertEqual(grab(self.base / "plain_a" / "favourite-a-fruit.mp4", second, self.base / "a.png"),
                             grab(self.base / "plain_b" / "favourite-a-fruit.mp4", second, self.base / "b.png"))

    def test_a_test_without_a_demo_gives_no_clip(self):
        self.assertEqual([], self.stitch([entry("begin", 1, test="A.b"), entry("action", 3, caption="Tap: x"), entry("end", 4)], "none"))

    def test_a_demo_under_two_seconds_fails_naming_the_demo(self):
        entries = [entry("begin", 1, test="FlowTest.short"), entry("demoStart", 3, title="Too quick"), entry("action", 3.2, caption="Tap: x"),
                   entry("demoStop", 4, title="Too quick")]
        with self.assertRaises(s.StitchError) as raised:
            self.stitch(entries, "short")
        self.assertIn("Too quick", str(raised.exception))
        self.assertIn("FlowTest.short", str(raised.exception))

    def test_a_demo_over_a_minute_fails(self):
        entries = [entry("begin", 1, test="FlowTest.long"), entry("demoStart", 0.5, title="Endless"), entry("demoStop", 70, title="Endless")]
        long_video = self.base / "long.mp4"
        make_recording(long_video, 72, "360x640")
        log = self.base / "long.jsonl"
        log.write_text(log_lines(*entries))
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(s.StitchError) as raised:
            s.stitch(long_video, log, START, self.base / "long")
        self.assertIn("Endless", str(raised.exception))
        self.assertIn("at most", str(raised.exception))

    def test_only_the_wanted_titles(self):
        clips = self.stitch(self.two_demos(), "only", titles={"Second: demo"})
        self.assertEqual(["second-demo.mp4"], [c["file"] for c in clips])

    def test_the_command_line_exits_3_when_a_demo_fails_and_0_with_json(self):
        short = self.base / "cli_short.jsonl"
        short.write_text(log_lines(entry("begin", 1, test="A.b"), entry("demoStart", 3, title="Quick"), entry("demoStop", 3.5, title="Quick")))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = s.main(["--video", str(self.video), "--log", str(short), "--record-start-ms", str(START), "--out", str(self.base / "cli1")])
        self.assertEqual(3, code)
        self.assertIn("::error", out.getvalue())
        good = self.base / "cli_good.jsonl"
        good.write_text(log_lines(*self.two_demos()))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = s.main(["--video", str(self.video), "--log", str(good), "--record-start-ms", str(START), "--out", str(self.base / "cli2")])
        self.assertEqual(0, code)
        clip = json.loads(out.getvalue()[out.getvalue().index("["):])[0]
        self.assertEqual(("favourite-a-fruit.mp4", "favourite-a-fruit.json"), (clip["file"], clip["timeline"]))


if __name__ == "__main__":
    unittest.main()
