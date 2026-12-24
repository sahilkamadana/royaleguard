"""Load one player's battle times from the database."""

import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from royaleguard.config import DB_PATH


def open_database():
    """Open read-only, so we can never disturb the collector."""
    address = Path(DB_PATH).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(address, uri=True, timeout=30)


def parse_time(text):
    """Turn saved UTC text into a real time Python can do math with."""
    digits = re.sub(r"\D", "", text)[:14]
    return datetime.strptime(digits, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)


def load_player(db, tag):
    """Return the battle times we fully cover for one player, or None."""
    polls = db.execute(
        "SELECT poll_time, battles_returned, possible_gap FROM polls "
        "WHERE player_tag = ? ORDER BY run_id",
        (tag,),
    ).fetchall()
    rows = db.execute(
        "SELECT battle_time FROM battles JOIN battle_participants USING (battle_id) "
        "WHERE player_tag = ?",
        (tag,),
    ).fetchall()
    if not polls or not rows:
        return None

    times = sorted(parse_time(row[0]) for row in rows)
    first_poll = parse_time(polls[0][0])
    first_count = polls[0][1]

    # The first poll gave us the player's latest battles at that moment.
    # Anything older came from an opponent's log, so it's incomplete: skip it.
    before = [t for t in times if t <= first_poll]
    after = [t for t in times if t > first_poll]
    covered = (before[-first_count:] if first_count else []) + after
    if not covered:
        return None

    return {
        "times": covered,
        "start": min(covered[0], first_poll),
        "end": parse_time(polls[-1][0]),
        "possible_gaps": sum(poll[2] for poll in polls),
    }