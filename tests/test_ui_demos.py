import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401
import demo_publish as dp
import demo_record as dr
import demo_runner as drun
import ui_apks as ua
import ui_demos as u
from ui_apks import load as load_apks
from test_stitch_demo import START, entry, log_lines, make_recording

TEST_ID = "com.x.uitest.flows.FavouritesFlowTest#addFlagToFavourites"


def quiet(function, *args, **kwargs):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = function(*args, **kwargs)
    return result, out.getvalue()


def instrument_output(failed=False):
    """The raw output of `am instrument -r` for the one test of TEST_ID."""
    status, extra = (-2, "INSTRUMENTATION_STATUS: stack=java.lang.AssertionError: boom\n\tat com.x.Foo.bar(Foo.kt:1)\n") if failed else (0, "")
    block = "INSTRUMENTATION_STATUS: class=com.x.uitest.flows.FavouritesFlowTest\nINSTRUMENTATION_STATUS: test=addFlagToFavourites\n"
    return (block + "INSTRUMENTATION_STATUS_CODE: 1\n" + block + extra + f"INSTRUMENTATION_STATUS_CODE: {status}\n"
            "INSTRUMENTATION_RESULT: stream=\n\nTime: 1\n\nINSTRUMENTATION_CODE: -1\n")


def write_apks(folder, library=False):
    """A folder like the one `ui_demos.py assemble` makes."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "test.apk").write_bytes(b"t")
    entries = {"app": None, "test": {"file": "test.apk", "package": "com.x.test"}}
    if not library:
        (folder / "app.apk").write_bytes(b"a")
        entries["app"] = {"file": "app.apk", "package": "com.x"}
    (folder / "apks.json").write_text(json.dumps(entries))
    return folder


class FakeProcess:
    """A background adb process: prints the clock, then runs until it is signalled."""

    def __init__(self, first_line):
        self.stdout = io.StringIO(first_line)
        self.done = threading.Event()
        self.signals = []

    def wait(self, timeout=None):
        if not self.done.wait(timeout):
            raise subprocess.TimeoutExpired("adb", timeout)
        return 0

    def poll(self):
        return 0 if self.done.is_set() else None

    def send_signal(self, sig):
        self.signals.append(sig)
        self.done.set()


class FakeRunner(drun.Runner):
    """Answers adb commands from a table, records every command, copies the prepared files for `adb pull`."""

    def __init__(self, clock_line=f"{START}", device_clock=f"{START}", gradle_code=0, files=None, tests_fail=False):
        super().__init__()
        self.calls, self.processes = [], []
        self.clock_line, self.device_clock, self.gradle_code, self.tests_fail = clock_line, device_clock, gradle_code, tests_fail
        self.files = files or {}  # remote path -> local file to copy to the pull target

    def run(self, command, cwd=None, env=None, timeout=None, input_text=None):
        self.calls.append(command)
        text = " ".join(command)
        if "pkill -2" in text:
            for p in self.processes:
                p.done.set()
            return drun.Result(0, "")
        if "date +%s%3N" in text:
            return drun.Result(0, self.device_clock + "\n")
        if "ls -d /data/local/tmp/uidemo /sdcard/Android/media" in text:
            return drun.Result(0, "/sdcard/Android/media/com.x/uidemo\n")
        if command[:2] == ["adb", "pull"]:
            return self.pull(command[2], Path(command[3]))
        if command[0] == "ffmpeg":
            return super().run(command)
        return drun.Result(0, "")

    def pull(self, remote, target):
        source = self.files.get(remote)
        if source is None:
            return drun.Result(1, "", "no such file")
        target.parent.mkdir(parents=True, exist_ok=True)
        if Path(source).is_dir():
            for f in Path(source).iterdir():
                (target / "uidemo").mkdir(parents=True, exist_ok=True)
                (target / "uidemo" / f.name).write_bytes(f.read_bytes())
        else:
            target.write_bytes(Path(source).read_bytes())
        return drun.Result(0, "")

    def stream(self, command, cwd=None, env=None, capture=None):
        self.calls.append(command)
        if capture is not None:  # `adb shell am instrument`: the raw output of one test that passes (or fails)
            capture.append(instrument_output(failed=self.tests_fail))
            return 0
        return self.gradle_code

    def start(self, command, cwd=None):
        self.calls.append(command)
        process = FakeProcess(self.clock_line + "\n")
        self.processes.append(process)
        return process


class DetectTest(unittest.TestCase):
    def detect(self, has, pr_json=None, branch="claude/x"):
        with tempfile.TemporaryDirectory() as root:
            if pr_json is not None:
                path = Path(root, "PRs", "claude", "x", "pr.json")
                path.parent.mkdir(parents=True)
                path.write_text(pr_json)
            outputs = {}
            fake = types.SimpleNamespace(has_ui_tests=lambda r: has)
            with mock.patch.dict(sys.modules, {"app_config": fake}):
                u.detect(root, branch, set_output=outputs.__setitem__)
            return outputs

    def test_an_app_with_ui_tests_and_demos(self):
        out = self.detect(True, json.dumps({"demos": [TEST_ID]}))
        self.assertEqual({"has-ui-tests": "true", "demos": json.dumps([TEST_ID])}, out)

    def test_no_ui_tests_no_pr_json_or_a_broken_one(self):
        self.assertEqual({"has-ui-tests": "false", "demos": "[]"}, self.detect(False))
        self.assertEqual("[]", self.detect(True, "{not json")["demos"])
        self.assertEqual("[]", self.detect(True, json.dumps({"title": "x"}))["demos"])

    def test_no_branch(self):
        self.assertEqual([], u.demos_of_pr("/nope", None))


class RunTest(unittest.TestCase):
    def setUp(self):
        self.apks = tempfile.TemporaryDirectory()
        write_apks(self.apks.name)

    def tearDown(self):
        self.apks.cleanup()

    def run_it(self, *extra, tests_fail=False):
        runner = FakeRunner(tests_fail=tests_fail)
        result, text = quiet(u.main, ["run", "--out", "x", "--apks", self.apks.name, *extra], runner)
        return result, text, runner

    def test_no_gradle_runs_only_the_apks_are_installed_and_instrumented(self):
        result, _, runner = self.run_it()
        self.assertEqual(0, result)
        self.assertFalse(any(c[0] == "./gradlew" for c in runner.calls))
        installs = [c for c in runner.calls if c[:2] == ["adb", "install"]]
        self.assertEqual(["app.apk", "test.apk"], [Path(c[-1]).name for c in installs])
        instrument = next(c for c in runner.calls if "am instrument" in " ".join(c))
        self.assertEqual("am instrument -w -r com.x.test/androidx.test.runner.AndroidJUnitRunner", instrument[-1])

    def test_a_test_is_selected_with_the_class_argument(self):
        _, _, runner = self.run_it("--test", TEST_ID)
        instrument = next(c for c in runner.calls if "am instrument" in " ".join(c))
        self.assertIn(f"-e class '{TEST_ID}'", instrument[-1])

    def test_the_apps_are_removed_before_and_after_so_that_each_run_starts_fresh(self):
        _, _, runner = self.run_it()
        calls = [" ".join(c) for c in runner.calls]
        uninstalls = [i for i, c in enumerate(calls) if c.startswith("adb uninstall")]
        install = next(i for i, c in enumerate(calls) if c.startswith("adb install"))
        instrument = next(i for i, c in enumerate(calls) if "am instrument" in c)
        self.assertEqual(4, len(uninstalls))
        self.assertTrue(all(i < install for i in uninstalls[:2]) and all(i > instrument for i in uninstalls[2:]))

    def test_a_failing_test_is_exit_1_and_reads_the_device_after_it(self):
        result, text, runner = self.run_it(tests_fail=True)
        self.assertEqual(1, result)
        self.assertIn("::error title=UI test failed::com.x.uitest.flows.FavouritesFlowTest#addFlagToFavourites", text)
        self.assertIn("AssertionError: boom", text)
        # a failed run prints what the device says (focus, logs of the tests, logcat), a passing one touches nothing of it
        shells = [c for c in runner.calls if c[:2] == ["adb", "shell"] and "am instrument" not in c[-1]]
        self.assertEqual(len(u.DIAGNOSTICS) + 1, len(shells))  # + `pm list instrumentation`
        self.assertEqual(1, len([c for c in runner.calls if "pm list instrumentation" in " ".join(c)]))

    def test_a_folder_that_is_not_the_result_of_assemble_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as empty:
            result, text = quiet(u.main, ["run", "--out", "x", "--apks", empty], FakeRunner())
        self.assertEqual(2, result)
        self.assertIn("apks.json", text)

    def test_a_failed_install_stops_the_run_and_cleans_up(self):
        class NoInstall(FakeRunner):
            def run(self, command, **kw):
                if command[:2] == ["adb", "install"]:
                    self.calls.append(command)
                    return drun.Result(1, "", "INSTALL_FAILED_OLDER_SDK")
                return super().run(command, **kw)
        runner = NoInstall()
        result, text = quiet(u.main, ["run", "--out", "x", "--apks", self.apks.name], runner)
        self.assertEqual(1, result)
        self.assertIn("INSTALL_FAILED_OLDER_SDK", text)
        self.assertFalse(any("am instrument" in " ".join(c) for c in runner.calls))
        self.assertEqual(4, len([c for c in runner.calls if c[:2] == ["adb", "uninstall"]]))


class AssembleTest(unittest.TestCase):
    def build(self, library=False):
        root = tempfile.TemporaryDirectory()
        base = Path(root.name, "app", "build", "outputs", "apk")
        for folder, name, package in ((base / "debug", "app-debug.apk", "com.x"), (base / "androidTest" / "debug", "app-debug-androidTest.apk", "com.x.test")):
            folder.mkdir(parents=True)
            (folder / name).write_bytes(b"apk")
            (folder / "output-metadata.json").write_text(json.dumps({"version": 3, "applicationId": package}))
        self.addCleanup(root.cleanup)
        return root.name

    def test_one_gradle_run_builds_both_and_the_result_is_one_folder(self):
        root = self.build()
        out = Path(root, "ui-apks")
        runner = FakeRunner()
        code, _ = quiet(u.main, ["assemble", "--root", root, "--out", str(out)], runner)
        self.assertEqual(0, code)
        self.assertEqual([["./gradlew", ":app:assembleDebug", ":app:assembleDebugAndroidTest", "--build-cache"]], runner.calls)
        self.assertEqual({"app.apk", "test.apk", "apks.json"}, {p.name for p in out.iterdir()})
        apks = load_apks(out)
        self.assertEqual(("com.x", "com.x.test"), (apks.app_package, apks.test_package))

    def test_a_failing_gradle_is_its_exit_code(self):
        root = self.build()
        code, _ = quiet(u.main, ["assemble", "--root", root, "--out", f"{root}/o"], FakeRunner(gradle_code=7))
        self.assertEqual(7, code)

    def test_a_missing_apk_is_exit_1_with_a_message(self):
        with tempfile.TemporaryDirectory() as root:
            code, text = quiet(u.main, ["assemble", "--root", root, "--out", f"{root}/o"], FakeRunner())
        self.assertEqual(1, code)
        self.assertIn("No APK", text)

    def test_a_library_builds_only_its_test_apk(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        folder = Path(root.name, "common-uitest", "build", "outputs", "apk", "androidTest", "debug")
        folder.mkdir(parents=True)
        (folder / "common-uitest-debug-androidTest.apk").write_bytes(b"x")
        (folder / "output-metadata.json").write_text(json.dumps({"applicationId": "com.y.test"}))
        runner = FakeRunner()
        code, _ = quiet(u.main, ["assemble", "--root", root.name, "--module", ":common-uitest", "--library", "--out", f"{root.name}/o"], runner)
        self.assertEqual(0, code)
        self.assertEqual([["./gradlew", ":common-uitest:assembleDebugAndroidTest", "--build-cache"]], runner.calls)
        apks = load_apks(f"{root.name}/o")
        self.assertIsNone(apks.app)
        self.assertEqual("com.y.test", apks.test_package)

    def test_module_dir(self):
        self.assertEqual("app", ua.module_dir(":app"))
        self.assertEqual("feature/ui", ua.module_dir(":feature:ui"))
        self.assertEqual(".", ua.module_dir(""))

    def test_more_than_one_apk_is_not_guessed(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.apk").write_bytes(b"1")
            Path(d, "b.apk").write_bytes(b"2")
            Path(d, "c-unaligned.apk").write_bytes(b"3")
            with self.assertRaises(ua.ApkError):
                ua.find_apk(d)


    def test_usage_errors(self):
        self.assertEqual(2, quiet(u.main, ["run", "--out", "x", "--record"], FakeRunner())[0])
        self.assertEqual(2, quiet(u.main, ["run", "--out", "x", "--test", "NoHash"], FakeRunner())[0])

    def test_short_name(self):
        self.assertEqual("FavouritesFlowTest.addFlagToFavourites", u.short_name(TEST_ID))


class AdbTest(unittest.TestCase):
    def clock(self, *answers):
        outputs = iter(answers)

        class R(FakeRunner):
            def run(self, command, **kwargs):
                return drun.Result(0, next(outputs) + "\n")

        return drun.Adb(R()).device_clock_ms(5)

    def test_milliseconds(self):
        self.assertEqual(1700000000123, self.clock("1700000000123"))

    def test_falls_back_to_seconds_with_a_warning(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(1700000000000, self.clock("1700000000N", "1700000000"))
        self.assertIn("::warning::", out.getvalue())

    def test_falls_back_to_the_runner_clock(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(5, self.clock("x", "y"))


class RecorderTest(unittest.TestCase):
    def recorder(self, runner, **kwargs):
        return dr.Recorder(drun.Adb(runner), runner, probe=lambda p: 10.0, sleep=lambda s: None, **kwargs)

    def test_a_segment_runs_the_clock_and_screenrecord_in_one_shell(self):
        runner = FakeRunner()
        rec = self.recorder(runner, size="720x1600")
        script = rec.script("/sdcard/rec_0.mp4")
        self.assertIn("date +%s%3N; exec screenrecord --size 720x1600", script)
        self.assertIn("--time-limit 170", script)

    def size(self, wm_size):
        class R(FakeRunner):
            def run(self, command, **kwargs):
                return drun.Result(0, wm_size)

        with contextlib.redirect_stdout(io.StringIO()) as out:
            size = dr.recording_size(drun.Adb(R()))
        return size, out.getvalue()

    def test_the_recording_has_the_shape_of_the_screen(self):
        self.assertEqual(("720x1600", ""), self.size("Physical size: 1080x2400\n"))
        self.assertEqual("720x1560", self.size("Physical size: 1080x2340\n")[0])
        self.assertEqual("720x1280", self.size("Physical size: 1080x2400\nOverride size: 1080x1920\n")[0])

    def test_an_unreadable_screen_size_falls_back_with_a_warning(self):
        size, out = self.size("")
        self.assertEqual("720x1280", size)
        self.assertIn("::warning::", out)

    def test_stop_tells_screenrecord_on_the_device_and_then_pulls(self):
        with tempfile.TemporaryDirectory() as d:
            video = Path(d, "r.mp4")
            video.write_bytes(b"x")
            runner = FakeRunner(files={"/sdcard/rec_0.mp4": video})
            rec = self.recorder(runner)
            rec.start()
            for _ in range(200):
                if rec.segments:
                    break
                threading.Event().wait(0.01)
            segments, _ = quiet(rec.stop, Path(d, "pulled"))
            self.assertEqual([START], [s.start_ms for s in segments])  # the launch clock is kept until demo_sync.py finds the flash
            # only the device is told to stop: a signal to the local adb drops the connection and screenrecord is hung up before it finishes the file
            self.assertEqual([], runner.processes[0].signals)
            self.assertIn(["adb", "shell", dr.STOP_SCRIPT], runner.calls)
            self.assertEqual(10.0, segments[0].seconds)

    def test_a_segment_that_ends_by_itself_is_followed_by_the_next(self):
        runner = FakeRunner()
        rec = self.recorder(runner)
        rec.start()
        for _ in range(200):
            if runner.processes:
                break
            threading.Event().wait(0.01)
        runner.processes[0].done.set()  # the time limit
        for _ in range(200):
            if len(runner.processes) > 1:
                break
            threading.Event().wait(0.01)
        quiet(rec.stop, tempfile.mkdtemp())
        self.assertEqual(["/sdcard/rec_0.mp4", "/sdcard/rec_1.mp4"], [s.remote for s in rec.segments])

    def test_a_bad_clock_line_uses_the_runner_clock_plus_the_offset(self):
        runner = FakeRunner(clock_line="garbage")
        rec = self.recorder(runner, offset_ms=1000, clock=lambda: 5.0)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            _, segment = rec.launch(0)
        self.assertEqual(6000, segment.start_ms)
        self.assertIn("::warning::", out.getvalue())

    def test_segments_for_a_demo(self):
        a = dr.Segment(0, "r0", 1_000_000, seconds=170)
        b = dr.Segment(1, "r1", 1_171_000, seconds=100)
        self.assertEqual([a], dr.segments_for(1_010_000, 1_020_000, [a, b]))
        self.assertEqual([b], dr.segments_for(1_180_000, 1_190_000, [a, b]))
        self.assertEqual([a, b], dr.segments_for(1_165_000, 1_175_000, [a, b]))
        self.assertEqual([], dr.segments_for(5_000_000, 5_001_000, [a, b]))


def device_files(base, entries, seconds=12):
    """A recording and a log folder as the device would hold them."""
    base = Path(base)
    video = base / "device_rec.mp4"
    make_recording(video, seconds)
    logs = base / "device_logs"
    logs.mkdir()
    (logs / "FavouritesFlowTest.addFlagToFavourites.jsonl").write_text(log_lines(*entries))
    (logs / "FavouritesFlowTest.addFlagToFavourites.png").write_bytes(b"png")
    return video, logs


def demo_entries():
    return [entry("begin", 1, test="FavouritesFlowTest.addFlagToFavourites"), entry("action", 2, caption="Tap: Setup"),
            entry("demoStart", 3, title="Add a flag"), entry("action", 3.5, caption="Tap: Flag"), entry("note", 5, caption="Nice flag"),
            entry("action", 6, caption="See: Flag"), entry("demoStop", 7, title="Add a flag"), entry("end", 8)]


def synced_by_hand(segments, entries, **kwargs):
    """Stands in for demo_sync.sync_segments: the fixtures are recordings of a test pattern, with no flash in them."""
    for segment in segments:
        segment.synced = True


class RunRecordTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(u, "sync_segments", synced_by_hand)
        patcher.start()
        self.addCleanup(patcher.stop)

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.video, cls.logs = device_files(cls.dir.name, demo_entries())

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def record(self, tests_fail=False):
        out = Path(tempfile.mkdtemp())
        apks = write_apks(Path(tempfile.mkdtemp()))
        runner = FakeRunner(tests_fail=tests_fail, files={"/sdcard/rec_0.mp4": self.video, "/sdcard/Android/media/com.x/uidemo": self.logs})
        code, text = quiet(u.main, ["run", "--test", TEST_ID, "--out", str(out), "--record", "--apks", str(apks)], runner)
        return code, text, out, runner

    def test_a_passing_test_gives_clips_a_manifest_and_no_raw_folder(self):
        code, text, out, runner = self.record()
        test_dir = out / "FavouritesFlowTest.addFlagToFavourites"
        self.assertEqual(0, code, text)
        self.assertTrue((test_dir / "add-a-flag.mp4").is_file())
        self.assertFalse((test_dir / "raw").exists())
        manifest = json.loads((test_dir / "manifest.json").read_text())
        self.assertEqual(TEST_ID, manifest["testId"])
        self.assertEqual(["Add a flag"], [c["demo"] for c in manifest["clips"]])
        self.assertEqual(3, manifest["clips"][0]["steps"])
        self.assertEqual("add-a-flag.json", manifest["clips"][0]["timeline"])
        self.assertTrue((test_dir / "add-a-flag.json").is_file())
        self.assertTrue(any("am instrument" in " ".join(c) and TEST_ID in " ".join(c) for c in runner.calls))
        self.assertIn(["adb", "shell", "rm -rf /data/local/tmp/uidemo /sdcard/Android/media/*/uidemo"], runner.calls)

    def test_a_failing_test_keeps_the_raw_files_and_returns_1(self):
        code, text, out, _ = self.record(tests_fail=True)
        raw = out / "FavouritesFlowTest.addFlagToFavourites" / "raw"
        self.assertEqual(1, code)
        self.assertEqual({"rec_0.mp4", "FavouritesFlowTest.addFlagToFavourites.jsonl", "FavouritesFlowTest.addFlagToFavourites.png"},
                         {p.name for p in raw.iterdir()})
        self.assertIn("::error", text)
        self.assertFalse(list((out / "FavouritesFlowTest.addFlagToFavourites").glob("*.mp4")))

    def test_a_demo_that_is_too_short_exits_3_naming_it(self):
        entries = [entry("begin", 1, test="X.y"), entry("demoStart", 3, title="Blink"), entry("demoStop", 3.3, title="Blink")]
        with tempfile.TemporaryDirectory() as d:
            video, logs = device_files(d, entries)
            out = Path(d, "out")
            runner = FakeRunner(files={"/sdcard/rec_0.mp4": video, "/sdcard/Android/media/com.x/uidemo": logs})
            (logs / "FavouritesFlowTest.addFlagToFavourites.jsonl").write_text(log_lines(*entries))
            code, text = quiet(u.main, ["run", "--test", TEST_ID, "--out", str(out), "--record", "--apks", str(write_apks(Path(d, "apks")))], runner)
        self.assertEqual(3, code)
        self.assertIn("Blink", text)

    def test_no_log_is_exit_3(self):
        out = Path(tempfile.mkdtemp())
        runner = FakeRunner(files={"/sdcard/rec_0.mp4": self.video})
        code, text = quiet(u.main, ["run", "--test", TEST_ID, "--out", str(out), "--record", "--apks", str(write_apks(Path(tempfile.mkdtemp())))], runner)
        self.assertEqual(3, code)
        self.assertIn("No log", text)

    def test_a_recording_that_cannot_be_tied_to_the_log_by_a_flash_is_exit_3_and_has_no_fallback(self):
        mock.patch.stopall()
        out = Path(tempfile.mkdtemp())
        apks = write_apks(Path(tempfile.mkdtemp()))
        runner = FakeRunner(files={"/sdcard/rec_0.mp4": self.video, "/sdcard/Android/media/com.x/uidemo": self.logs})
        code, text = quiet(u.main, ["run", "--test", TEST_ID, "--out", str(out), "--record", "--apks", str(apks)], runner)
        self.assertEqual(3, code)
        self.assertIn("could not be tied to the log by the flash", text)
        self.assertIn("the log has no flash", text)
        self.assertFalse(list(Path(out).rglob("*.mp4")))

    def test_a_demo_in_the_second_segment_uses_the_start_of_that_segment(self):
        entries = [entry("begin", 1, test="X.y"), entry("demoStart", 200, title="Late"), entry("action", 201, caption="Tap: x"),
                   entry("demoStop", 205, title="Late")]
        with tempfile.TemporaryDirectory() as d:
            video = Path(d, "seg1.mp4")
            make_recording(video, 16)
            log = Path(d, "X.y.jsonl")
            log.write_text(log_lines(*entries))
            first = dr.Segment(0, "r0", START, Path(d, "none.mp4"), 170, synced=True)
            second = dr.Segment(1, "r1", START + 190_000, video, 16, synced=True)  # the segment starts at 190 s: the demo is 10 s into it
            clips, _ = quiet(u.stitch_demos, log, [first, second], Path(d, "out"), drun.Runner(), d)
            self.assertEqual(["late.mp4"], [c["file"] for c in clips])
            self.assertAlmostEqual(5.35, clips[0]["durationSec"], delta=0.2)  # 9.5 s .. demoStop at 15 s - 0.15


class ManifestTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.out = Path(self.dir.name)
        video = self.out / "rec.mp4"
        make_recording(video, 12)
        log = self.out / "A.b.jsonl"
        log.write_text(log_lines(*demo_entries()))
        import stitch_demo
        test_dir = self.out / "FooTest.bar"
        with contextlib.redirect_stdout(io.StringIO()):
            clips = stitch_demo.stitch(video, log, START, test_dir)
        u.write_test_manifest(test_dir, "pkg.FooTest#bar", clips)

    def tearDown(self):
        self.dir.cleanup()

    def test_the_manifests_of_the_tests_are_merged(self):
        manifest = u.merge_manifests(self.out, 12, "abc", "o/n")
        self.assertEqual({"version": 1, "pr": 12, "commit": "abc", "repo": "o/n"}, {k: manifest[k] for k in ("version", "pr", "commit", "repo")})
        (clip,) = manifest["clips"]
        self.assertEqual(("FooTest.bar", "pkg.FooTest#bar", "Add a flag", "FooTest.bar/add-a-flag.mp4", "FooTest.bar/add-a-flag.json", 3),
                         (clip["test"], clip["testId"], clip["demo"], clip["file"], clip["timeline"], clip["steps"]))
        self.assertEqual(manifest, json.loads((self.out / "manifest.json").read_text()))
        # merging again does not pick up the merged file itself
        self.assertEqual(1, len(u.merge_manifests(self.out, 12, "abc", "o/n")["clips"]))

    def test_check_manifest(self):
        u.merge_manifests(self.out, 12, "abc", "o/n")
        manifest = self.out / "manifest.json"
        self.assertEqual([], u.check_manifest(manifest, 1))
        self.assertIn("at least 2", u.check_manifest(manifest, 2)[0])
        self.assertIn("lasts", u.check_manifest(manifest, 1, probe=lambda p: 70.0)[0])
        self.assertIn("lasts", u.check_manifest(manifest, 1, probe=lambda p: 3.0)[0])
        (self.out / "FooTest.bar" / "add-a-flag.json").unlink()
        self.assertIn("timeline", u.check_manifest(manifest, 1)[0])
        (self.out / "FooTest.bar" / "add-a-flag.mp4").unlink()
        self.assertIn("missing", u.check_manifest(manifest, 1)[0])

    def test_check_manifest_command_exit_codes(self):
        u.merge_manifests(self.out, 12, "abc", "o/n")
        self.assertEqual(0, quiet(u.main, ["check-manifest", "--manifest", str(self.out / "manifest.json")])[0])
        code, text = quiet(u.main, ["check-manifest", "--manifest", str(self.out / "manifest.json"), "--min-clips", "3"])
        self.assertEqual(1, code)
        self.assertIn("::error", text)

    def test_the_manifest_command(self):
        self.assertEqual(0, quiet(u.main, ["manifest", "--out", str(self.out), "--pr", "7", "--commit", "c", "--repo", "o/n"])[0])
        self.assertEqual(7, json.loads((self.out / "manifest.json").read_text())["pr"])


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.base = Path(self.dir.name)
        self.bare = self.base / "remote.git"
        git("init", "-q", "--bare", str(self.bare), cwd=self.base)
        self.url = f"file://{self.bare}"

    def tearDown(self):
        self.dir.cleanup()

    def clips(self, name, content=b"video"):
        folder = self.base / name
        (folder / "T.t").mkdir(parents=True)
        (folder / "manifest.json").write_text("{}")
        (folder / "T.t" / "a.mp4").write_bytes(content)
        (folder / "T.t" / "a.json").write_text("{}")  # the timeline of the clip: published with it; the manifest of the test, beside it, is not
        (folder / "T.t" / "raw").mkdir()
        (folder / "T.t" / "raw" / "rec.mp4").write_bytes(b"raw")
        (folder / "T.t" / "manifest.json").write_text("{}")
        return folder

    def tree(self):
        return git("ls-tree", "-r", "--name-only", "demos", cwd=self.bare).split()

    def publish(self, pr, folder, runner=None):
        return dp.publish(runner or drun.Runner(), "o/n", pr, folder, "tok", self.url)

    def test_the_orphan_branch_is_created_with_the_clips_but_not_the_raw_files(self):
        url = self.publish(5, self.clips("c5"))
        self.assertEqual("https://github.com/o/n/raw/demos/demos/5/", url)
        self.assertEqual(["demos/5/T.t/a.json", "demos/5/T.t/a.mp4", "demos/5/manifest.json"], self.tree())
        self.assertEqual("1", git("rev-list", "--count", "demos", cwd=self.bare).strip())
        self.assertIn("github-actions[bot]", git("log", "-1", "--format=%an", "demos", cwd=self.bare))

    def test_a_second_publish_replaces_the_folder_and_two_prs_live_side_by_side(self):
        self.publish(5, self.clips("c5", b"one"))
        self.publish(6, self.clips("c6"))
        old = self.clips("c5b", b"two")
        (old / "T.t" / "a.mp4").rename(old / "T.t" / "b.mp4")
        (old / "T.t" / "a.json").rename(old / "T.t" / "b.json")
        self.publish(5, old)
        self.assertEqual(["demos/5/T.t/b.json", "demos/5/T.t/b.mp4", "demos/5/manifest.json", "demos/6/T.t/a.json", "demos/6/T.t/a.mp4", "demos/6/manifest.json"], self.tree())
        self.assertEqual("3", git("rev-list", "--count", "demos", cwd=self.bare).strip())

    def test_publishing_the_same_again_makes_no_commit(self):
        self.publish(5, self.clips("c5"))
        self.publish(5, self.clips("c5again"))
        self.assertEqual("1", git("rev-list", "--count", "demos", cwd=self.bare).strip())

    def test_unpublish(self):
        self.publish(5, self.clips("c5"))
        self.publish(6, self.clips("c6"))
        self.assertTrue(dp.unpublish(drun.Runner(), "o/n", 5, "tok", self.url))
        self.assertEqual(["demos/6/T.t/a.json", "demos/6/T.t/a.mp4", "demos/6/manifest.json"], self.tree())
        self.assertFalse(dp.unpublish(drun.Runner(), "o/n", 5, "tok", self.url))

    def test_unpublish_without_a_branch_does_nothing(self):
        self.assertFalse(dp.unpublish(drun.Runner(), "o/n", 5, "tok", self.url))
        self.assertEqual("", git("branch", "--list", cwd=self.bare).strip())

    def test_a_rejected_push_is_retried_on_top_of_the_new_branch(self):
        self.publish(1, self.clips("c1"))
        other, base, url = self.clips("c9"), self.base, self.url

        class Racing(drun.Runner):
            raced = False

            def run(self, command, cwd=None, **kwargs):
                if command[:2] == ["git", "push"] and not self.raced:
                    Racing.raced = True  # somebody else publishes PR 9 between our fetch and our push
                    dp.publish(drun.Runner(), "o/n", 9, other, "tok", url)
                return super().run(command, cwd=cwd, **kwargs)

        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.publish(2, self.clips("c2"), Racing())
        self.assertTrue(Racing.raced)
        self.assertIn("rejected", out.getvalue())
        self.assertEqual(["demos/1", "demos/2", "demos/9"], sorted({"/".join(p.split("/")[:2]) for p in self.tree()}))

    def test_a_race_on_the_creation_of_the_branch(self):
        other, url = self.clips("c9"), self.url

        class Racing(drun.Runner):
            raced = False

            def run(self, command, cwd=None, **kwargs):
                if command[:2] == ["git", "push"] and not self.raced:
                    Racing.raced = True
                    dp.publish(drun.Runner(), "o/n", 9, other, "tok", url)
                return super().run(command, cwd=cwd, **kwargs)

        with contextlib.redirect_stdout(io.StringIO()):
            self.publish(2, self.clips("c2"), Racing())
        self.assertEqual(["demos/2", "demos/9"], sorted({"/".join(p.split("/")[:2]) for p in self.tree()}))

    def test_it_gives_up_after_the_attempts_without_printing_the_token(self):
        class Rejecting(drun.Runner):
            def run(self, command, cwd=None, **kwargs):
                if command[:2] == ["git", "push"]:
                    return drun.Result(1, "", "rejected https://x-access-token:SECRET@github.com/o/n.git")
                return super().run(command, cwd=cwd, **kwargs)

        self.publish(1, self.clips("c1"))
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(dp.PublishError):
            self.publish(2, self.clips("c2"), Rejecting())

    def test_the_runner_hides_secrets_and_git_errors_do_not_show_the_url(self):
        runner = drun.Runner(["SECRET"])
        self.assertEqual("a ***", runner.hide("a SECRET"))
        clone = dp.Clone(runner, "file:///does/not/exist", self.base / "k")
        with self.assertRaises(dp.PublishError) as raised:
            clone.git("fetch", "x")
        self.assertNotIn("SECRET", str(raised.exception))

    def test_nothing_to_publish(self):
        with self.assertRaises(dp.PublishError):
            self.publish(1, self.base / "empty")

    def test_the_commands_set_the_outputs_and_never_print_the_token(self):
        folder = self.clips("cmd")
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"MY_TOKEN": "tok123"}), contextlib.redirect_stdout(out):
            os.environ.pop("GITHUB_OUTPUT", None)  # in Actions the outputs go to this file and not to the log
            code = u.main(["publish", "--dir", str(folder), "--pr", "4", "--repo", "o/n", "--token-env", "MY_TOKEN", "--remote-url", self.url])
            code2 = u.main(["unpublish", "--pr", "4", "--repo", "o/n", "--token-env", "MY_TOKEN", "--remote-url", self.url])
        self.assertEqual((0, 0), (code, code2))
        self.assertIn("manifest-url=https://github.com/o/n/raw/demos/demos/4/manifest.json", out.getvalue())
        self.assertIn("base-url=https://github.com/o/n/raw/demos/demos/4/", out.getvalue())
        self.assertEqual([], self.tree())

    def test_a_missing_token_is_a_usage_error(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NO_SUCH_TOKEN", None)
            self.assertEqual(2, quiet(u.main, ["unpublish", "--pr", "4", "--repo", "o/n", "--token-env", "NO_SUCH_TOKEN"])[0])


if __name__ == "__main__":
    unittest.main()
