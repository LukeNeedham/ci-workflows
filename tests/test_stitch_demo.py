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

    def test_captions_run_to_the_next_entry_and_the_last_to_the_stop(self):
        demo = s.demos_in(self.entries())[0]
        start, end = s.clip_window(demo, START, 16)
        self.assertAlmostEqual(3.5, start)  # 0.5 s before demoStart: the screen before the first action
        self.assertAlmostEqual(9.35, end)   # 0.15 s before demoStop: the activity is closed right after it
        times = [(c.text, round(c.start, 2), round(c.end, 2)) for c in s.captions_of(demo, START, start, end)]
        self.assertEqual([("Tap: Favourite button", 1.0, 2.5), ("Nice", 2.5, 4.5), ("See: Star", 4.5, 5.85)], times)

    def test_the_window_is_clamped_to_the_recording(self):
        start, end = s.clip_window(s.Demo("d", at(10), at(17), []), START, 16)
        self.assertAlmostEqual(9.5, start)
        self.assertEqual(16, end)  # clamped to the recording
        self.assertEqual((0.0, 2.3), s.clip_window(s.Demo("d", at(0.1), at(3), []), START, 2.3))

    def test_a_caption_is_one_line(self):
        self.assertEqual("a b c", s.one_line("a\nb\t c\x00"))


class FilterTest(unittest.TestCase):
    def test_every_special_character_is_in_the_text_file_and_not_in_the_filter(self):
        caption = s.Caption("action", s.one_line(NASTY), 0, 2)
        with tempfile.TemporaryDirectory() as folder:
            (path,) = s.write_caption_files([caption], folder)
            self.assertEqual("1. " + s.one_line(NASTY), path.read_text(encoding="utf-8").replace("\n", " "))
            graph = s.build_filter([caption], [path], "/f/Font.ttf")
        self.assertNotIn("100%", graph)
        self.assertNotIn("it's", graph)
        self.assertIn("textfile=", graph)
        self.assertIn("expansion=none", graph)
        self.assertTrue(graph.startswith(f"fps=30,scale=720:-2,pad=iw:ih+{s.BAR_HEIGHT}:0:0:black,format=yuv420p,drawtext="))

    def test_the_text_is_white_left_aligned_in_the_bar_below_the_video_for_every_kind(self):
        for kind in ("action", "note", "system"):
            graph = s.drawtext(s.Caption(kind, "a", 0, 1), "/t/a.txt", "/f.ttf")
            self.assertIn("fontcolor=white", graph)
            self.assertIn(f"x={s.BAR_MARGIN}:", graph)
            self.assertIn(f"y='h-{s.BAR_HEIGHT}+{s.BAR_MARGIN}'", graph)
            self.assertNotIn("box=1", graph)  # nothing is drawn over the video

    def test_the_bar_is_there_without_captions_and_a_step_is_numbered_from_one(self):
        self.assertIn("pad=", s.build_filter([], [], "/f.ttf"))
        self.assertEqual("1. Tap: Go", s.bar_text(1, "Tap: Go"))
        self.assertEqual("12. See: Go", s.bar_text(12, "See: Go"))

    def test_a_long_step_wraps_into_the_lines_of_the_bar_and_never_beyond(self):
        text = s.bar_text(3, "Scroll to: " + "W" * 40)
        self.assertLessEqual(len(text.splitlines()), s.BAR_LINES)
        self.assertTrue(all(len(line) <= s.BAR_LINE_CHARS for line in text.splitlines()))
        longest = "Type in: " + "x" * 40  # the longest caption a test can make
        self.assertNotIn("...", s.bar_text(99, longest))
        cut = s.bar_text(1, "word " * 60)
        self.assertEqual(s.BAR_LINES, len(cut.splitlines()))
        self.assertTrue(cut.endswith("..."))

    def test_quote_closes_and_reopens_for_a_quote(self):
        self.assertEqual("'a'\\''b'", s.quote("a'b"))

    def test_font_from_the_environment(self):
        with tempfile.NamedTemporaryFile(suffix=".ttf") as f:
            self.assertEqual(f.name, s.find_font({s.FONT_ENV: f.name}))
        with self.assertRaises(s.StitchError):
            s.find_font({s.FONT_ENV: "/nope/x.ttf"})

    def test_no_font_is_a_clear_error(self):
        with self.assertRaises(s.StitchError) as raised:
            s.find_font({}, candidates=(), which=lambda name: None)
        self.assertIn("DEMO_FONT", str(raised.exception))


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
        self.assertEqual([4, 1], [c["captions"] for c in clips])
        first, second = (self.base / "two" / c["file"] for c in clips)
        stream, duration = ffprobe(first, "width", "height", "r_frame_rate", "avg_frame_rate", "codec_name", "pix_fmt")
        self.assertAlmostEqual(5.85, duration, delta=0.15)
        self.assertAlmostEqual(5.85, clips[0]["durationSec"], delta=0.15)
        self.assertEqual((720, "h264", "yuv420p", "30/1", "30/1"),
                         (stream["width"], stream["codec_name"], stream["pix_fmt"], stream["r_frame_rate"], stream["avg_frame_rate"]))
        self.assertEqual(0, stream["height"] % 2)
        self.assertEqual(1280 + s.BAR_HEIGHT, stream["height"])
        _, second_duration = ffprobe(second, "width")
        self.assertAlmostEqual(5.85, second_duration, delta=0.15)  # 9.5 s .. demoStop - 0.15

    def test_the_mp4_is_faststart(self):
        self.stitch(self.two_demos(), "fast")
        head = (self.base / "fast" / "favourite-a-fruit.mp4").read_bytes()[:4096]
        self.assertLess(head.find(b"moov"), head.find(b"mdat") if b"mdat" in head else 10 ** 9)
        self.assertGreaterEqual(head.find(b"moov"), 0)

    def test_captions_are_burned_in(self):
        entries = self.two_demos(NASTY)
        with_captions = self.stitch(entries, "with")
        without = self.stitch(entries, "without", burn_captions=False)
        self.assertEqual(2, len(with_captions))
        self.assertEqual(0, without[0]["captions"])
        a = grab(self.base / "with" / "favourite-a-fruit.mp4", 1.5, self.base / "a.png")
        b = grab(self.base / "without" / "favourite-a-fruit.mp4", 1.5, self.base / "b.png")
        self.assertNotEqual(a, b)
        # before the first caption (0.8 s) the frames are equal
        self.assertEqual(grab(self.base / "with" / "favourite-a-fruit.mp4", 0.3, self.base / "c.png"),
                         grab(self.base / "without" / "favourite-a-fruit.mp4", 0.3, self.base / "d.png"))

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
        self.assertEqual("favourite-a-fruit.mp4", json.loads(out.getvalue()[out.getvalue().index("["):])[0]["file"])


if __name__ == "__main__":
    unittest.main()
