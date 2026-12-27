"""Publishes the clips of a PR to the branch `demos` of the app repo, and removes them when the PR closes.

    publish(runner, repo, pr, directory, token)     # demos/<pr>/ of the branch is replaced by the manifest.json, the mp4 files and their timelines (`.json` next to each mp4) of `directory`
    unpublish(runner, repo, pr, token)              # demos/<pr>/ is removed (nothing happens when the branch or the folder is missing)

The branch is an orphan branch: it shares no history with `main`, so no clip ever ends up in the history of the app's code. It is
created by the first publish. Two PRs publish in parallel, so a push that is rejected is retried: the branch is fetched again and the
change is made again on top of it (a different `demos/<pr>/` never conflicts, so there is no rebase to resolve). The token is only in the
clone URL, which is never printed, and is masked in the output.
"""

import shutil
import tempfile
from pathlib import Path

BRANCH = "demos"
ATTEMPTS = 5
IDENTITY = ["-c", "user.name=github-actions[bot]", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com"]
PUBLISHED_SUFFIXES = (".mp4",)  # and the timeline of each: the .json beside an mp4 of the same name


class PublishError(Exception):
    pass


def base_url(repo, pr):
    return f"https://github.com/{repo}/raw/{BRANCH}/demos/{pr}/"


def remote_url(repo, token):
    return f"https://x-access-token:{token}@github.com/{repo}.git"


class Clone:
    """A temporary clone of the `demos` branch, worked with through a runner."""

    def __init__(self, runner, url, folder):
        self.runner, self.url, self.folder = runner, url, Path(folder)

    def git(self, *args, check=True):
        result = self.runner.run(["git", *args], cwd=str(self.folder))
        if check and not result.ok:
            message = self.runner.hide(f"git {args[0]} failed: {result.stderr.strip() or result.stdout.strip()}")
            raise PublishError(message[:600])
        return result

    def open(self):
        """Fetches the branch and checks it out; returns False when the branch does not exist (an orphan branch is started instead)."""
        self.folder.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q")
        self.git("remote", "add", "origin", self.url)
        fetched = self.git("fetch", "-q", "--depth", "1", "origin", BRANCH, check=False)
        if fetched.ok:
            self.git("checkout", "-q", "-B", BRANCH, "FETCH_HEAD")
            return True
        self.git("checkout", "-q", "--orphan", BRANCH)
        return False

    def reset_to_remote(self):
        self.git("fetch", "-q", "--depth", "1", "origin", BRANCH)
        self.git("reset", "-q", "--hard", "FETCH_HEAD")

    def commit_and_push(self, message):
        """Commits what changed (nothing: returns True without a push) and pushes; returns False when the push was rejected."""
        self.git("add", "-A")
        if self.git("diff", "--cached", "--quiet", check=False).ok and self.git("rev-parse", "-q", "--verify", "HEAD", check=False).ok:
            return True
        self.git(*IDENTITY, "commit", "-q", "-m", message)
        return self.git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", check=False).ok


def files_to_publish(directory):
    """The manifest.json at the top, the mp4 files outside of `raw` folders and the timeline `.json` beside each: what a viewer needs, no logs, no recordings."""
    directory = Path(directory)
    found = [directory / "manifest.json"] if (directory / "manifest.json").is_file() else []
    clips = sorted(p for p in directory.rglob("*") if p.suffix in PUBLISHED_SUFFIXES and "raw" not in p.relative_to(directory).parts)
    for clip in clips:
        found.append(clip)
        if clip.with_suffix(".json").is_file():
            found.append(clip.with_suffix(".json"))
    return found


def replace_folder(clone, pr, directory):
    target = clone.folder / "demos" / str(pr)
    shutil.rmtree(target, ignore_errors=True)
    for source in files_to_publish(directory):
        destination = target / source.relative_to(directory)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def remove_folder(clone, pr):
    shutil.rmtree(clone.folder / "demos" / str(pr), ignore_errors=True)


def push_with_retries(clone, change, message, attempts=ATTEMPTS):
    for attempt in range(1, attempts + 1):
        change()
        if clone.commit_and_push(message):
            return
        print(f"::warning::The push to {BRANCH} was rejected (attempt {attempt} of {attempts}); fetching it again.", flush=True)
        clone.reset_to_remote()
    raise PublishError(f"The push to {BRANCH} was rejected {attempts} times.")


def publish(runner, repo, pr, directory, token, url=None):
    """Replaces demos/<pr>/ of the branch with the clips of `directory`. Returns the base URL of the clips."""
    if not files_to_publish(directory):
        raise PublishError(f"Nothing to publish in {directory}: no manifest.json or mp4.")
    with tempfile.TemporaryDirectory() as folder:
        clone = Clone(runner, url or remote_url(repo, token), folder)
        clone.open()
        push_with_retries(clone, lambda: replace_folder(clone, pr, directory), f"Demos of PR {pr}")
    return base_url(repo, pr)


def unpublish(runner, repo, pr, token, url=None):
    """Removes demos/<pr>/ from the branch. Returns whether something was removed."""
    with tempfile.TemporaryDirectory() as folder:
        clone = Clone(runner, url or remote_url(repo, token), folder)
        if not clone.open() or not (clone.folder / "demos" / str(pr)).exists():
            return False
        push_with_retries(clone, lambda: remove_folder(clone, pr), f"Remove the demos of PR {pr}")
    return True
