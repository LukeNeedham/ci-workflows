"""Tests for the wiring of the UI test workflows: they must cost an app without UI tests one cheap job and never block a merge.
Run: python3 -m unittest discover -s tests"""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401

import yaml

TOOLS = Path(__file__).resolve().parent.parent
WORKFLOWS = TOOLS / ".github" / "workflows"


def load(name):
    return yaml.safe_load((WORKFLOWS / f"{name}.yml").read_text())


class AndroidPr(unittest.TestCase):
    def test_the_ui_tests_run_only_for_a_kmp_pull_request_that_is_built(self):
        job = load("android_pr")["jobs"]["ui-tests"]
        for part in ("needs.config.outputs.generate == 'true'", "inputs.stack == 'kmp'", "github.event_name == 'pull_request'"):
            self.assertIn(part, job["if"])
        self.assertEqual("config", job["needs"])
        self.assertTrue(job["uses"].endswith("android_pr_ui_tests.yml@main"))
        self.assertEqual({"contents": "write", "pull-requests": "write"}, job["permissions"])

    def test_the_ui_tests_never_hold_back_the_automerge(self):
        self.assertNotIn("ui-tests", load("android_pr")["jobs"]["automerge"]["needs"])

    def test_the_workflow_has_no_new_input_for_the_apps(self):
        inputs = load("android_pr")[True]["workflow_call"]["inputs"]
        self.assertEqual(["stack"], list(inputs))

    def test_the_cleanup_removes_the_videos_and_cannot_fail(self):
        steps = load("android_pr")["jobs"]["cleanup"]["steps"]
        step = next(s for s in steps if "unpublish" in s.get("run", ""))
        self.assertTrue(step["continue-on-error"])
        self.assertIn("--pr", step["run"])


class UiTestsWorkflow(unittest.TestCase):
    def test_only_detect_runs_for_an_app_without_ui_tests(self):
        jobs = load("android_pr_ui_tests")["jobs"]
        self.assertEqual({"detect", "apks", "suite", "demos", "description-demos"}, set(jobs))
        self.assertNotIn("needs", jobs["detect"])
        for name in ("apks", "suite", "demos"):
            self.assertIn("needs.detect.outputs.has-ui-tests == 'true'", jobs[name]["if"], name)
        # the last job runs only when the demos were published, which only happens when the demos job ran
        self.assertIn("needs.demos.outputs.published == 'true'", jobs["description-demos"]["if"])

    def test_the_demos_wait_for_a_passing_suite_and_publish_only_from_the_same_repo(self):
        jobs = load("android_pr_ui_tests")["jobs"]
        self.assertIn("suite", jobs["demos"]["needs"])
        self.assertNotRegex(jobs["demos"]["if"], r"always\(\)|failure\(\)|cancelled\(\)")
        publish = next(s for s in jobs["demos"]["steps"] if s.get("id") == "publish")
        self.assertIn("SAME_REPO == 'true'", publish["if"])

    def test_a_newer_push_cancels_the_run_of_an_older_one(self):
        jobs = load("android_pr_ui_tests")["jobs"]
        for name in ("apks", "suite", "demos"):
            self.assertTrue(jobs[name]["concurrency"]["cancel-in-progress"], name)
        self.assertEqual(jobs["apks"]["concurrency"]["group"], jobs["suite"]["concurrency"]["group"])
        self.assertEqual(jobs["suite"]["concurrency"]["group"], jobs["demos"]["concurrency"]["group"])

    def test_gradle_runs_once_in_the_apks_job_and_the_passes_only_use_the_emulator(self):
        text = (WORKFLOWS / "android_pr_ui_tests.yml").read_text()
        jobs = load("android_pr_ui_tests")["jobs"]
        self.assertEqual(1, text.count("ui_demos.py\" assemble"))
        self.assertEqual(1, text.count("gradle/actions/setup-gradle"))
        self.assertEqual(1, text.count("actions/setup-java"))
        self.assertNotIn("./gradlew", text)
        self.assertEqual(["detect"], jobs["apks"]["needs"] if isinstance(jobs["apks"]["needs"], list) else [jobs["apks"]["needs"]])
        # the passes wait for the APKs, take them from the artifact, and do not check the code out
        self.assertIn("apks", jobs["suite"]["needs"])
        for name in ("suite", "demos"):
            uses = [step.get("uses", "") for step in jobs[name]["steps"]]
            self.assertTrue(any(u.startswith("actions/download-artifact") for u in uses), name)
            self.assertFalse(any(u.startswith(("actions/checkout", "actions/setup-java", "gradle/")) for u in uses), name)
        self.assertIn("--apks ui-apks", jobs["suite"]["steps"][-2]["with"]["script"])
        record = next(s for s in jobs["demos"]["steps"] if s.get("name") == "Record the demos")
        self.assertIn("--apks ui-apks", record["with"]["script"])

    def test_the_apks_artifact_is_the_hand_over_and_fails_the_job_when_it_is_empty(self):
        upload = next(s for s in load("android_pr_ui_tests")["jobs"]["apks"]["steps"] if s.get("uses", "").startswith("actions/upload-artifact"))
        self.assertEqual("ui-apks", upload["with"]["name"])
        self.assertEqual("error", upload["with"]["if-no-files-found"])

    def test_no_token_but_the_workflow_token_is_used(self):
        self.assertNotIn("secrets.", (WORKFLOWS / "android_pr_ui_tests.yml").read_text())


class Emulator(unittest.TestCase):
    def test_one_emulator_configuration_serves_the_apps_and_the_self_test(self):
        action = (TOOLS / ".github/actions/emulator/action.yml").read_text()
        for workflow in ("android_pr_ui_tests", "library_ui_tests"):
            self.assertIn("/actions/emulator", (WORKFLOWS / f"{workflow}.yml").read_text())
        self.assertEqual(3, action.count("reactivecircus/android-emulator-runner@v2"))
        self.assertEqual(3, len(re.findall(r"api-level: 34\n", action)))

    def test_a_boot_that_failed_is_repeated_once_and_a_test_never(self):
        steps = yaml.safe_load((TOOLS / ".github/actions/emulator/action.yml").read_text())["runs"]["steps"]
        warm = next(s for s in steps if s.get("id") == "warm-up")
        self.assertTrue(warm["continue-on-error"])
        again = next(s for s in steps if s.get("name") == "Boot the emulator again")
        self.assertIn("steps.warm-up.outcome == 'failure'", again["if"])
        self.assertTrue(again["with"]["force-avd-creation"])
        self.assertNotIn("continue-on-error", again)


class SelfTest(unittest.TestCase):
    def test_it_runs_the_sample_through_the_scripts_and_wants_three_clips(self):
        text = (WORKFLOWS / "library_ui_tests.yml").read_text()
        for part in ("assemble --module :common-uitest --library", "run --apks ui-apks --out", "SampleFlowTest#favouriteAFruitAndFindItAgain",
                     "SampleFlowTest#showTheBannerWhenOffline", "check-manifest", "--min-clips 3", "uses: ./.github/actions/emulator"):
            self.assertIn(part, text)

    def test_the_sample_runs_from_the_apks_like_an_app_does_without_gradle(self):
        jobs = load("library_ui_tests")["jobs"]
        self.assertEqual("apks", jobs["sample"]["needs"])
        uses = [step.get("uses", "") for step in jobs["sample"]["steps"]]
        self.assertFalse(any(u.startswith(("actions/setup-java", "gradle/")) for u in uses))
        self.assertTrue(any(u.startswith("actions/download-artifact") for u in uses))
        self.assertNotIn("--module", (WORKFLOWS / "library_ui_tests.yml").read_text().split("sample:")[1])


class LibraryRelease(unittest.TestCase):
    def test_both_modules_are_tested_and_published_with_one_version(self):
        text = (WORKFLOWS / "library_release.yml").read_text()
        self.assertIn(":common-uitest:compileDebugAndroidTestKotlin", text)
        self.assertIn(":common:publishAllPublicationsToStaticRepoRepository", text)
        self.assertIn(":common-uitest:publishAllPublicationsToStaticRepoRepository", text)

    def test_a_change_of_the_uitest_module_starts_the_library_workflows(self):
        for name in ("library_ci", "library_api", "library_auto_release"):
            self.assertIn("common-uitest/**", load(name)[True].get("pull_request", load(name)[True].get("push"))["paths"], name)


if __name__ == "__main__":
    unittest.main()
