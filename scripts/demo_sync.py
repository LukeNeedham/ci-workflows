"""Finds when the first frame of a recording was captured on the device clock, by matching the log to the video itself.

The end anchor of `demo_record.py` (stop clock - duration of the file) is only good to about +-0.5 s: the self-test measured a first frame 1803 ms and
201 ms after the launch in two runs and pictures that came 0.4-0.6 s before or after their captions. The log knows, to the millisecond, when each tap
was *performed* (`epochMs`), and the video shows, to a frame, when the picture *changed*. The two are the same events, so the offset between the two
clocks is the one that makes them coincide:

    action_times_ms      the device clock of every tap, swipe, typed text, Back and system action of the log (not `See`: nothing changes)
    onsets               seconds from the start of the video at which the picture started to change (`demo_timing.groups` of the frame differences)
    start_ms             the device clock of the first frame: the candidate that puts the most taps on a change of the picture

`best_start` tries every candidate within SEARCH_MS of the prior (the launch clock + PRIOR_LAG_MS: the end anchor drifted by up to 1 s and is only the fallback) in frame steps, scores each by how many taps have
a change of the picture right after them, then moves to the median residual. It returns None when too few taps match (the clip has no usable changes):
the caller keeps the prior and says so. Pure functions, unit-tested with synthetic times; only `onsets_of` reads a video.
"""

import statistics

from demo_timing import APP_DIFF, SMALL, gray_frames, change_times, groups

SEARCH_MS = 1300          # the true start is within this of the prior
PRIOR_LAG_MS = 500        # the prior is the launch clock plus this: six first frames were measured 134-516 ms after it, while the end anchor was off by up to 1 s
EARLY_MS = 150            # a first frame cannot be before the launch (clock jitter aside)
STEP_MS = 1000 / 30       # one frame
EFFECT_DELAY = 0.10       # s: a tap shows on screen this long after it is logged (dispatch + one or two frames); the same for every action
MATCH = 0.30              # s: a change this close to where a tap should show counts as the tap's
MIN_MATCHED = 3           # fewer matched taps and the answer is not believed
MIN_SHARE = 0.5           # ... and fewer than this share of the taps that fall inside the video


def onsets_of(video, run=None):
    """Seconds from the start of the video at which its picture started to change."""
    kwargs = {} if run is None else {"run": run}
    frames = gray_frames(video, "iw:ih:0:0", SMALL, **kwargs)
    return groups(change_times(frames, APP_DIFF), gap=0.2)


def residual(action_ms, start_ms, onsets):
    """Seconds between the nearest change and where this action should show for a video that started at `start_ms`; None when none is near."""
    expected = (action_ms - start_ms) / 1000 + EFFECT_DELAY
    nearest = min(onsets, key=lambda c: abs(c - expected), default=None)
    if nearest is None or abs(nearest - expected) > MATCH:
        return None
    return nearest - expected


def score(actions_ms, start_ms, onsets):
    total = 0.0
    for action in actions_ms:
        r = residual(action, start_ms, onsets)
        if r is not None:
            total += 1 - abs(r) / MATCH
    return total


def best_start(actions_ms, onsets, prior_ms, seconds, search_ms=SEARCH_MS, earliest_ms=None):
    """(start_ms, matched, inside) for the video, or None. `seconds` is the length of the video: only the taps inside it count."""
    inside = [a for a in actions_ms if prior_ms - search_ms <= a <= prior_ms + seconds * 1000 + search_ms]
    if len(inside) < MIN_MATCHED or not onsets:
        return None
    best, best_score = None, 0.0
    steps = int(search_ms / STEP_MS)
    for k in sorted(range(-steps, steps + 1), key=abs):  # nearest to the prior first: it wins a tie
        candidate = prior_ms + k * STEP_MS
        if earliest_ms is not None and candidate < earliest_ms:
            continue
        s = score(inside, candidate, onsets)
        if s > best_score + 1e-9:
            best, best_score = candidate, s
    if best is None:
        return None
    residuals = [r for r in (residual(a, best, onsets) for a in inside) if r is not None]
    if len(residuals) < MIN_MATCHED or len(residuals) < MIN_SHARE * len(inside):
        return None
    refined = best - statistics.median(residuals) * 1000
    return int(round(refined)), len(residuals), len(inside)


def action_times(entries):
    """The device clock of every action of a log that changes the screen: `action` and `system` entries, not `See` (an assertion changes nothing)."""
    return [int(e["epochMs"]) for e in entries if e.get("kind") in ("action", "system") and not str(e.get("caption", "")).startswith("See")]


def sync_segments(segments, entries, onsets=onsets_of, out=print):
    """Sets `start_ms` of each segment to the matched start where there is one; the prior stays otherwise. Prints what it did."""
    actions = action_times(entries)
    for segment in segments:
        try:
            found = best_start(actions, onsets(segment.local), segment.launch_ms + PRIOR_LAG_MS, segment.seconds,
                               earliest_ms=segment.launch_ms - EARLY_MS)
        except RuntimeError as error:
            out(f"::warning::Sync: segment {segment.index} could not be read: {error}")
            found = None
        if found is None:
            out(f"Sync: segment {segment.index}: not enough taps matched a change of the picture, start stays {segment.start_ms} (anchor: end clock)")
            continue
        start, matched, inside = found
        out(f"Sync: segment {segment.index}: {matched} of {inside} taps match a change of the picture; the first frame is at {start} "
            f"({start - segment.start_ms:+d} ms from the end anchor, {start - segment.launch_ms:+d} ms from the launch)")
        segment.start_ms = start
        segment.synced = True
