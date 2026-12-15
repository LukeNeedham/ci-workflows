#!/usr/bin/env python3
"""Puts the Android jars of Robolectric where it looks for them, from a mirror that is not rate limited (docs/previews.md).

    python3 robolectric_mirror.py fetch [--list FILE] [--repo DIR] [--source URL ...]

The previews and the screenshots are rendered by Robolectric, which downloads an Android jar (about 150 MB) from Maven
Central the first time it runs. Maven Central rate limits the shared GitHub runners (`HTTP 429`), and every app and every
pull request needs that jar, so many runs hit the limit. This fetches the jars of scripts/screenshots/robolectric-jars.txt
first: from Google's public mirror of Maven Central, then from Maven Central itself, each checked against the SHA-512 that
is pinned in that file, into the local Maven repository (~/.m2/repository). Robolectric skips its own download for a jar that
is already there. It never fails the job: when no source works it only warns, and Robolectric then downloads the jar itself
(and scripts/gradle_retry.py repeats the render if that fails).
"""

import argparse
import hashlib
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

LIST = Path(__file__).resolve().parent / "screenshots" / "robolectric-jars.txt"
# Google's mirror of Maven Central first: it has the same files and no rate limit for the runners
SOURCES = ("https://maven-central.storage-download.googleapis.com/maven2", "https://repo1.maven.org/maven2")
ATTEMPTS = 3
DELAYS = (5, 15)
CHUNK = 1024 * 1024
SHA512 = re.compile(r"[0-9a-f]{128}")


def read_list(text):
    """The (version, sha512) of each jar in the list file; blank lines and # comments are skipped."""
    jars = []
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 2 or not SHA512.fullmatch(parts[1]):
            raise ValueError(f"line {number}: expected `<version> <sha512, 128 hex digits>`, got `{line}`")
        jars.append((parts[0], parts[1]))
    return jars


def jar_path(version):
    """Where the jar is in a Maven repository, as Robolectric names it."""
    return f"org/robolectric/android-all-instrumented/{version}/android-all-instrumented-{version}.jar"


def sha512_of(path):
    digest = hashlib.sha512()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url, destination, open_url=urllib.request.urlopen):
    """Saves the url to the destination. Returns the SHA-512 of what was saved."""
    digest = hashlib.sha512()
    with open_url(url, timeout=120) as response, open(destination, "wb") as file:
        for chunk in iter(lambda: response.read(CHUNK), b""):
            digest.update(chunk)
            file.write(chunk)
    return digest.hexdigest()


def fetch_one(version, sha512, repo, sources=SOURCES, open_url=urllib.request.urlopen, sleep=time.sleep):
    """Makes sure the jar is in the repository, checked against its SHA-512. Returns whether it is."""
    target = Path(repo) / jar_path(version)
    if target.is_file() and sha512_of(target) == sha512:
        print(f"{target.name} is in the repository already")
        return True
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    for source in sources:
        url = f"{source}/{jar_path(version)}"
        for attempt in range(1, ATTEMPTS + 1):
            try:
                found = download(url, partial, open_url)
            except OSError as e:
                print(f"::warning title=Robolectric jar::{url} failed ({e}), attempt {attempt} of {ATTEMPTS}")
                if attempt < ATTEMPTS:
                    sleep(DELAYS[min(attempt, len(DELAYS)) - 1])
                continue
            if found == sha512:
                os.replace(partial, target)
                print(f"Got {target.name} from {source}")
                return True
            print(f"::warning title=Robolectric jar::{url} is not the jar of the list (its SHA-512 is {found[:16]}...)")
            break
    partial.unlink(missing_ok=True)
    return False


def fetch(jars, repo, sources=SOURCES, open_url=urllib.request.urlopen, sleep=time.sleep):
    """Returns how many of the jars could not be fetched."""
    failed = 0
    for version, sha512 in jars:
        if not fetch_one(version, sha512, repo, sources, open_url, sleep):
            failed += 1
            print(f"::warning title=Robolectric jar::Could not fetch {version} from any mirror: Robolectric downloads it itself")
    return failed


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["fetch"])
    parser.add_argument("--list", default=str(LIST), help="the file that lists the jars")
    parser.add_argument("--repo", default=str(Path.home() / ".m2" / "repository"), help="the local Maven repository")
    parser.add_argument("--source", action="append", help="a Maven repository to get the jars from (repeat for more; default: the mirrors)")
    args = parser.parse_args()
    fetch(read_list(Path(args.list).read_text()), args.repo, tuple(args.source or SOURCES))
    # A jar that is missing is no failure here: Robolectric downloads it, and the render has its own retry


if __name__ == "__main__":
    main()
