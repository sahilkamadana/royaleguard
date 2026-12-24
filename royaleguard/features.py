"""Turn a player's battle times into numbers that describe how they play."""

from datetime import timedelta
from statistics import mean, median, pstdev

SESSION_BREAK_MINUTES = 30


def gaps_in_minutes(times):
    """Minutes between each battle and the next one."""
    times = sorted(times)
    return [(b - a).total_seconds() / 60 for a, b in zip(times, times[1:])]


def session_gaps(gaps):
    """Keep only the gaps inside a play session, not the long breaks."""
    return [gap for gap in gaps if gap <= SESSION_BREAK_MINUTES]


def coefficient_of_variation(gaps):
    """How uneven the gaps are. Near 0 means very regular, like a machine."""
    if len(gaps) < 2 or mean(gaps) == 0:
        return None
    return pstdev(gaps) / mean(gaps)


def longest_break_hours(times, start, end):
    """Typical longest break, in hours, across every 24-hour window."""
    longest_breaks = []
    window_start = start
    while window_start + timedelta(hours=24) <= end:
        window_end = window_start + timedelta(hours=24)
        inside = [t for t in times if window_start <= t <= window_end]
        points = [window_start] + inside + [window_end]
        longest_breaks.append(max(gaps_in_minutes(points)) / 60)
        window_start += timedelta(hours=1)
    return median(longest_breaks) if longest_breaks else None