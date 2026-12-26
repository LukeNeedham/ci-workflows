"""The two APKs that the UI tests install, built once and handed on as one folder (docs/ui-tests.md, "What CI does"):

    ui_demos.py assemble --module :app --out DIR [--library]

`assemble` runs Gradle for `<module>:assembleDebug` and `<module>:assembleDebugAndroidTest` (a library module has no app: only the second), and
copies what it made into DIR, under fixed names, with `apks.json` that says which package each is:

    DIR/app.apk        the app (absent for a library: its test APK is the whole of the tested code)
    DIR/test.apk       the instrumentation APK
    DIR/apks.json      {"app": {"file": "app.apk", "package": "com.x"} | null, "test": {"file": "test.apk", "package": "com.x.test"}}

The jobs that run the tests need no Gradle, no JDK: they download the folder and `ui_instrument.py` installs it. The packages come from the
`output-metadata.json` that the Android Gradle Plugin writes next to each APK.
"""

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

APKS_FILE = "apks.json"
APP_APK = "app.apk"
TEST_APK = "test.apk"
APP_TASK = "assembleDebug"
TEST_TASK = "assembleDebugAndroidTest"


class ApkError(Exception):
    """What the user of the script has to fix: no APK where Gradle should have put one, a folder that is not an `assemble` result."""


@dataclass(frozen=True)
class Apks:
    """Where the APKs are, and the package of each. `app` is None for a library."""
    app: Path
    app_package: str
    test: Path
    test_package: str


def module_dir(module):
    """`:app` -> `app`, `:feature:ui` -> `feature/ui`, `` -> `.`: the folder of a Gradle module, relative to the root of the project."""
    return "/".join(part for part in (module or "").split(":") if part) or "."


def gradle_command(module, library=False, extra=()):
    """`./gradlew :app:assembleDebug :app:assembleDebugAndroidTest --build-cache`: one Gradle run for both APKs."""
    prefix = f"{module}:" if module else ""
    tasks = ([] if library else [prefix + APP_TASK]) + [prefix + TEST_TASK]
    return ["./gradlew"] + tasks + ["--build-cache"] + list(extra)


def find_apk(folder):
    """The one APK in [folder] (an `unaligned` one is not it)."""
    found = sorted(p for p in Path(folder).glob("*.apk") if "unaligned" not in p.name)
    if not found:
        raise ApkError(f"No APK in {folder}: did Gradle build the module (is it the one with the tests)?")
    if len(found) > 1:
        raise ApkError(f"{len(found)} APKs in {folder}, which one is meant? " + ", ".join(p.name for p in found))
    return found[0]


def read_package(folder):
    """The `applicationId` in `<folder>/output-metadata.json`, or None when the file is not there or says nothing."""
    try:
        data = json.loads((Path(folder) / "output-metadata.json").read_text())
    except (OSError, ValueError):
        return None
    package = data.get("applicationId") if isinstance(data, dict) else None
    return package if isinstance(package, str) and package else None


def collect(root, module, out, library=False):
    """Copies the APKs of [module] built under [root] into [out]; writes and returns the content of apks.json."""
    build = Path(root) / module_dir(module) / "build" / "outputs" / "apk"
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    test_folder = build / "androidTest" / "debug"
    entries = {"app": None}
    if not library:
        app_folder = build / "debug"
        shutil.copyfile(find_apk(app_folder), out / APP_APK)
        entries["app"] = {"file": APP_APK, "package": read_package(app_folder)}
    shutil.copyfile(find_apk(test_folder), out / TEST_APK)
    entries["test"] = {"file": TEST_APK, "package": read_package(test_folder)}
    (out / APKS_FILE).write_text(json.dumps(entries, indent=2) + "\n")
    return entries


def load(folder):
    """The `Apks` that `collect` wrote to [folder]; ApkError when [folder] is not such a result."""
    folder = Path(folder)
    try:
        data = json.loads((folder / APKS_FILE).read_text())
    except (OSError, ValueError) as error:
        raise ApkError(f"{folder / APKS_FILE} cannot be read ({error}): the APKs of the tests are made by `ui_demos.py assemble`.")
    test = data.get("test") or {}
    app = data.get("app") or {}
    test_file = folder / test.get("file", TEST_APK)
    if not test_file.is_file():
        raise ApkError(f"The test APK {test_file} is missing.")
    app_file = folder / app["file"] if app.get("file") else None
    if app_file is not None and not app_file.is_file():
        raise ApkError(f"The app APK {app_file} is missing.")
    return Apks(app_file, app.get("package"), test_file, test.get("package"))
