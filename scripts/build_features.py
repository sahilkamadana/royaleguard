"""Turn every tracked player's battles into one row of numbers."""

import csv
from statistics import quantiles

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

OUTPUT = "data/features.csv"
MIN_BATTLES = 20
MIN_HOURS = 24


def build_row(db, tag):
    """All the features for one player, or None if we have no battles."""
    player = load_player(db, tag)
    if player is None:
        return None
    times, start, end = player["times"], player["start"], player["end"]
    hours = (end - start).total_seconds() / 3600
    if hours <= 0:
        return None
    days = hours / 24
    gaps = gaps_in_minutes(times)
    games = load_games(db, tag, start)
    active_hours = {(t.date(), t.hour) for t in times}  # hours with 1+ battle
    return {
        "tag": tag,
        "enough_data": int(len(times) >= MIN_BATTLES and hours >= MIN_HOURS),
        "battles": len(times),
        "hours_covered": hours,
        "possible_gaps": player["possible_gaps"],
        "battles_per_day": len(times) / days,
        "active_hours_per_day": len(active_hours) / days,
        "longest_break_hours": longest_break_hours(times, start, end),
        "unevenness_all": coefficient_of_variation(gaps),
        "unevenness_in_session": coefficient_of_variation(session_gaps(gaps)),
        "same_deck_share": same_deck_share(games),
        "win_rate": win_rate(games),
        "trophies_per_day": trophies_per_day(games, days),
    }


db = open_database()
tags = [row[0] for row in db.execute("SELECT tag FROM players WHERE tracked = 1")]
rows = [row for row in (build_row(db, tag) for tag in tags) if row]
if not rows:
    raise SystemExit("No battles saved yet.")

with open(OUTPUT, "w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

ready = [row for row in rows if row["enough_data"]]
print("players tracked:", len(tags))
print("players with battles:", len(rows))
print("players with enough data:", len(ready))
print(f"\n{'feature':<24}{'low 10%':>10}{'middle':>10}{'high 10%':>10}")
for name in list(rows[0])[5:]:  # skip the tag and bookkeeping columns
    values = [row[name] for row in ready if row[name] is not None]
    if len(values) >= 10:
        cuts = quantiles(values, n=10)
        print(f"{name:<24}{cuts[0]:>10.2f}{cuts[4]:>10.2f}{cuts[8]:>10.2f}")