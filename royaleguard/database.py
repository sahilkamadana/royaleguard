"""SQLite storage. All times are UTC text like 2026-01-31T12:00:00.000Z.

Because every time has the same format, text order is also time order.
Player names are never stored.
"""

import hashlib
import json
import sqlite3
from datetime import datetime, timezone

from royaleguard.config import DB_PATH, FULL_LOG_SIZE

SCHEMA = """
CREATE TABLE IF NOT EXISTS players (
    tag         TEXT PRIMARY KEY,
    source      TEXT NOT NULL,
    first_seen  TEXT NOT NULL,
    tracked     INTEGER NOT NULL DEFAULT 1,
    last_polled TEXT
);
CREATE TABLE IF NOT EXISTS battles (
    battle_id      TEXT PRIMARY KEY,
    battle_time    TEXT NOT NULL,
    type           TEXT,
    game_mode      TEXT,
    deck_selection TEXT  -- own deck ("collection"), or a draft or event deck
);
CREATE TABLE IF NOT EXISTS battle_participants (
    battle_id         TEXT NOT NULL,
    player_tag        TEXT NOT NULL,
    side              TEXT NOT NULL,
    crowns            INTEGER,
    starting_trophies INTEGER,
    trophy_change     INTEGER,
    elixir_leaked     REAL,
    deck_key          TEXT,
    cards_json        TEXT,
    PRIMARY KEY (battle_id, player_tag)
);
CREATE INDEX IF NOT EXISTS idx_participants_player
    ON battle_participants (player_tag);
CREATE TABLE IF NOT EXISTS collection_runs (
    run_id         INTEGER PRIMARY KEY,
    start_time     TEXT NOT NULL,
    end_time       TEXT,
    status         TEXT NOT NULL,
    players_polled INTEGER NOT NULL DEFAULT 0,
    new_battles    INTEGER NOT NULL DEFAULT 0,
    errors         INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS polls (
    run_id           INTEGER NOT NULL,
    player_tag       TEXT NOT NULL,
    poll_time        TEXT NOT NULL,
    battles_returned INTEGER NOT NULL,
    new_battles      INTEGER NOT NULL,
    possible_gap     INTEGER NOT NULL,
    PRIMARY KEY (run_id, player_tag)
);
"""


def connect(path=DB_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def format_time(moment):
    text = moment.astimezone(timezone.utc).isoformat(timespec="milliseconds")
    return text.replace("+00:00", "Z")


def utc_now():
    return format_time(datetime.now(timezone.utc))


def parse_battle_time(text):
    """Turn the API's 20260131T120000.000Z into 2026-01-31T12:00:00.000Z."""
    moment = datetime.strptime(text, "%Y%m%dT%H%M%S.%fZ")
    return format_time(moment.replace(tzinfo=timezone.utc))


def make_battle_id(battle):
    """Hash the time and sorted tags, so both players' logs give the same ID."""
    tags = sorted(p["tag"] for p in battle["team"] + battle["opponent"])
    text = "|".join([battle["battleTime"], *tags])
    return hashlib.sha256(text.encode()).hexdigest()


def save_battle(db, battle):
    """Save one battle. Return True if it was new, False if already saved."""
    battle_id = make_battle_id(battle)
    result = db.execute(
        "INSERT INTO battles VALUES (?, ?, ?, ?, ?) ON CONFLICT (battle_id) DO NOTHING",
        (
            battle_id,
            parse_battle_time(battle["battleTime"]),
            battle.get("type"),
            battle.get("gameMode", {}).get("name"),
            battle.get("deckSelection"),
        ),
    )
    if result.rowcount == 0:
        return False

    # "team" always means the player whose log we fetched, so it flips between
    # the two logs. Ordering the sides by tag gives A and B a fixed meaning.
    sides = sorted(
        [battle["team"], battle["opponent"]],
        key=lambda players: min((p["tag"] for p in players), default=""),
    )
    for side, players in zip("AB", sides):
        for player in players:
            save_participant(db, battle_id, side, player)
    return True


def save_participant(db, battle_id, side, player):
    cards = player.get("cards") or []
    db.execute(
        "INSERT INTO battle_participants VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            battle_id,
            player["tag"],
            side,
            player.get("crowns"),
            player.get("startingTrophies"),
            player.get("trophyChange"),
            player.get("elixirLeaked"),
            "-".join(str(card_id) for card_id in sorted(c["id"] for c in cards)),
            json.dumps([{"id": c["id"], "level": c.get("level")} for c in cards]),
        ),
    )


def save_poll(db, run_id, tag, poll_time, battles):
    """Save one player's battle log and return (new battles, possible gap).

    Everything here is one transaction: it is all saved, or none of it is.
    """
    with db:
        player = db.execute(
            "SELECT last_polled FROM players WHERE tag = ?", (tag,)
        ).fetchone()
        new_battles = sum(save_battle(db, battle) for battle in battles)
        gap = is_possible_gap(player["last_polled"], battles, new_battles)

        db.execute(
            "INSERT INTO polls VALUES (?, ?, ?, ?, ?, ?)",
            (run_id, tag, poll_time, len(battles), new_battles, gap),
        )
        db.execute("UPDATE players SET last_polled = ? WHERE tag = ?", (poll_time, tag))
        db.execute(
            "UPDATE collection_runs SET players_polled = players_polled + 1,"
            " new_battles = new_battles + ? WHERE run_id = ?",
            (new_battles, run_id),
        )
    return new_battles, gap


def is_possible_gap(last_polled, battles, new_battles):
    """True if older battles may have dropped out of the log before we saw them."""
    if last_polled is None or len(battles) < FULL_LOG_SIZE:
        return False
    # An opponent's log may already have given us one of these battles. So also
    # check whether the whole log was played after our last poll.
    oldest = min(parse_battle_time(battle["battleTime"]) for battle in battles)
    return new_battles == len(battles) or oldest > last_polled


def add_player(db, tag, source):
    """Add a player to track. Do nothing if we already know them."""
    db.execute(
        "INSERT INTO players (tag, source, first_seen) VALUES (?, ?, ?)"
        " ON CONFLICT (tag) DO NOTHING",
        (tag, source, utc_now()),
    )


def stop_tracking(db, tag):
    with db:
        db.execute("UPDATE players SET tracked = 0 WHERE tag = ?", (tag,))


def tracked_tags(db):
    """Tracked players, in the order they were added."""
    rows = db.execute("SELECT tag FROM players WHERE tracked = 1 ORDER BY rowid")
    return [row["tag"] for row in rows]


def start_run(db):
    with db:
        result = db.execute(
            "INSERT INTO collection_runs (start_time, status) VALUES (?, 'running')",
            (utc_now(),),
        )
    return result.lastrowid


def add_error(db, run_id):
    with db:
        db.execute(
            "UPDATE collection_runs SET errors = errors + 1 WHERE run_id = ?", (run_id,)
        )


def finish_run(db, run_id, status):
    with db:
        db.execute(
            "UPDATE collection_runs SET end_time = ?, status = ? WHERE run_id = ?",
            (utc_now(), status, run_id),
        )
