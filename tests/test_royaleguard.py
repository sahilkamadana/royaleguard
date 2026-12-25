"""Check the main pieces with small made-up examples where we know the answer."""

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from royaleguard.features import (
    coefficient_of_variation,
    gaps_in_minutes,
    longest_break_hours,
    session_gaps,
)
from royaleguard.game_features import same_deck_share, trophies_per_day, win_rate
from royaleguard.player_data import load_player, parse_time

START = datetime(2026, 1, 1, tzinfo=timezone.utc)
EIGHT_CARDS = "[1, 2, 3, 4, 5, 6, 7, 8]"


def minutes(*values):
    """Turn minutes after START into battle times."""
    return [START + timedelta(minutes=value) for value in values]


def game(deck="A", picked="collection", crowns=1, opponent_crowns=0, trophy_change=30):
    return {"deck": deck, "deck_selection": picked, "cards": EIGHT_CARDS, "crowns": crowns,
            "opponent_crowns": opponent_crowns, "trophy_change": trophy_change}


# Timing

def test_gaps_work_even_if_times_are_out_of_order():
    assert gaps_in_minutes(minutes(20, 0, 5)) == [5, 15]


def test_session_gaps_drop_long_breaks():
    assert session_gaps([5, 30, 31, 480]) == [5, 30]


def test_even_gaps_score_zero_and_messy_gaps_score_higher():
    assert coefficient_of_variation([5, 5, 5]) == 0
    assert coefficient_of_variation([2, 10, 4]) > 0.5


def test_too_little_data_gives_no_answer():
    assert coefficient_of_variation([5]) is None
    assert longest_break_hours(minutes(0, 5), START, START + timedelta(hours=5)) is None


def test_longest_break_finds_nightly_sleep():
    # One game every hour from 8:00 to 23:00, for three days: a 9-hour night
    times = [START + timedelta(days=d, hours=h) for d in range(3) for h in range(8, 24)]
    result = longest_break_hours(times, times[0], times[-1])
    assert 7 <= result <= 9


# Decks and results

def test_deck_share_ignores_decks_the_player_did_not_pick():
    games = [game("A"), game("A"), game("A"), game("B"), game("C", picked="draft")]
    assert same_deck_share(games) == 0.75


def test_a_draw_is_not_a_win():
    games = [game(crowns=3), game(crowns=1, opponent_crowns=1)]
    assert win_rate(games) == 0.5


def test_trophies_skip_modes_without_them():
    games = [game(trophy_change=30), game(trophy_change=-10), game(trophy_change=None)]
    assert trophies_per_day(games, days=2) == 10


# Loading from the database

@pytest.mark.parametrize("text", ["20260101T083000.000Z", "2026-01-01T08:30:00+00:00"])
def test_both_time_formats_are_read(text):
    assert parse_time(text) == START + timedelta(hours=8, minutes=30)


def test_old_battles_from_other_players_logs_are_skipped():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE battles (battle_id TEXT, battle_time TEXT);
        CREATE TABLE battle_participants (battle_id TEXT, player_tag TEXT);
        CREATE TABLE polls (run_id INTEGER, player_tag TEXT, poll_time TEXT,
                            battles_returned INTEGER, possible_gap INTEGER);
    """)
    # Battle 0 is old and came from someone else's log. Our first poll saw 1 and 2.
    for number, hours in enumerate([-500, 1, 2, 4]):
        time = (START + timedelta(hours=hours)).isoformat()
        db.execute("INSERT INTO battles VALUES (?, ?)", (str(number), time))
        db.execute("INSERT INTO battle_participants VALUES (?, 'TEST')", (str(number),))
    for run, hours, returned in ((1, 3, 2), (2, 5, 3)):
        time = (START + timedelta(hours=hours)).isoformat()
        db.execute("INSERT INTO polls VALUES (?, 'TEST', ?, ?, 0)", (run, time, returned))

    player = load_player(db, "TEST")
    assert player["times"] == minutes(60, 120, 240)
    assert load_player(db, "NOBODY") is None