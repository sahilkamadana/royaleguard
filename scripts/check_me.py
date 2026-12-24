"""Show my own features, to check them against how I really play."""

import os
from collections import Counter
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from royaleguard.features import (
    coefficient_of_variation,
    gaps_in_minutes,
    longest_break_hours,
    session_gaps,
)
from royaleguard.game_features import (
    load_games,
    same_deck_share,
    trophies_per_day,
    win_rate,
)
from royaleguard.player_data import load_player, open_database

MY_TIMEZONE = ZoneInfo("America/New_York")


def show(label, value):
    """Print one result, or say so when there isn't enough data."""
    print(f"  {label}:", "not enough data" if value is None else round(value, 2))


load_dotenv()
my_tag = "#" + os.environ["MY_PLAYER_TAG"].strip().lstrip("#").upper()
db = open_database()
me = load_player(db, my_tag)

if me is None:
    print("No battles saved for you yet.")
else:
    times, start, end = me["times"], me["start"], me["end"]
    gaps = gaps_in_minutes(times)
    hours_watched = (end - start).total_seconds() / 3600
    games = load_games(db, my_tag, start)
    play_hours = Counter(t.astimezone(MY_TIMEZONE).hour for t in times)

    print("My numbers")
    show("battles", len(times))
    show("hours covered", hours_watched)
    show("battles per day", len(times) / hours_watched * 24 if hours_watched else None)
    show("typical longest break (hours)", longest_break_hours(times, start, end))
    show("unevenness, all gaps", coefficient_of_variation(gaps))
    show("unevenness, in session", coefficient_of_variation(session_gaps(gaps)))
    show("same-deck share", same_deck_share(games))
    show("win rate", win_rate(games))
    show("trophies per day", trophies_per_day(games, hours_watched / 24))
    show("possible gaps in our data", me["possible_gaps"])
    print("  last battle:", times[-1].astimezone(MY_TIMEZONE).strftime("%a %b %d, %I:%M %p"))
    print("  how decks were picked:", dict(Counter(g["deck_selection"] for g in games)))
    print("  battles by hour of day:")
    for hour in sorted(play_hours):
        print(f"    {hour:02d}:00  {'#' * play_hours[hour]}")