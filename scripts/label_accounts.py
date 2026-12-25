"""Label accounts by hand, one at a time, without seeing tags or scores."""

import csv
import os
from collections import Counter
from datetime import timedelta

import pandas as pd
from dotenv import load_dotenv

from royaleguard.features import gaps_in_minutes
from royaleguard.game_features import load_games
from royaleguard.player_data import load_player, open_database

SAMPLE = "data/label_sample.csv"
LABELS = "data/labels.csv"
CHOICES = {"h": "clear human", "b": "likely bot", "u": "unsure"}


def make_sample():
    """Pick the 20 top-scored and 20 random other accounts, then shuffle."""
    load_dotenv()
    my_tag = "#" + os.environ["MY_PLAYER_TAG"].strip().lstrip("#").upper()
    scores = pd.read_csv("data/scores.csv")
    scores = scores[scores["tag"] != my_tag].sort_values("score", ascending=False)
    top = scores.head(20).assign(group="top")
    others = scores.iloc[20:].sample(20, random_state=42).assign(group="random")
    sample = pd.concat([top, others]).sample(frac=1, random_state=7)
    sample.to_csv(SAMPLE, index=False)


def draw_days(player):
    """One row per day, one column per hour. A dot means no games."""
    times, start, end = player["times"], player["start"], player["end"]
    played = Counter(t.replace(minute=0, second=0) for t in times)
    day = max(start, end - timedelta(days=7)).replace(hour=0, minute=0, second=0)
    print("  Games per hour, UTC (blank = not watched)")
    print("              0     6     12    18")
    while day <= end:
        line = ""
        for hour in range(24):
            slot = day + timedelta(hours=hour)
            if slot + timedelta(hours=1) <= start or slot > end:
                line += " "
            else:
                count = played[slot]
                line += "." if count == 0 else str(count) if count < 10 else "+"
        print(f"  {day:%a %b %d}  {line}")
        day += timedelta(days=1)


def draw_games(games):
    """The last 40 games: which deck, and win, loss or draw."""
    letters, decks, results = {}, "", ""
    for game in sorted(games, key=lambda g: g["time"])[-40:]:
        if game["deck_selection"] == "collection":
            number = letters.setdefault(game["deck"], len(letters))
            decks += chr(65 + number) if number < 26 else "?"
        else:
            decks += "-"
        mine, theirs = game["crowns"], game["opponent_crowns"]
        if mine is None or theirs is None:
            results += "?"
        else:
            results += "W" if mine > theirs else "L" if mine < theirs else "D"
    print("\n  Last 40 games, oldest to newest")
    print("  Decks (same letter = same deck, - = not their pick):", decks)
    print("  Results:", results)


def ask():
    """Ask for a label and a reason. Returns None to stop for now."""
    while True:
        choice = input("\n  h = human, b = likely bot, u = unsure, q = quit: ").strip().lower()
        if choice == "q":
            return None
        if choice in CHOICES:
            reason = input("  Short reason (or type back): ").strip()
            if reason and reason.lower() != "back":
                return CHOICES[choice], reason


if not os.path.exists(SAMPLE):
    make_sample()
tags = list(pd.read_csv(SAMPLE)["tag"])
done = set(pd.read_csv(LABELS)["tag"]) if os.path.exists(LABELS) else set()
db = open_database()

for number, tag in enumerate(tags, start=1):
    if tag in done:
        continue
    player = load_player(db, tag)
    print("\n" * 3 + f"ACCOUNT {number} of {len(tags)}\n")
    draw_days(player)
    gaps = gaps_in_minutes(player["times"][-41:])
    print("\n  Minutes between the last games:", " ".join(f"{gap:.0f}" for gap in gaps))
    draw_games(load_games(db, tag, player["start"]))

    answer = ask()
    if answer is None:
        break
    is_new = not os.path.exists(LABELS)
    with open(LABELS, "a", newline="") as file:
        writer = csv.writer(file)
        if is_new:
            writer.writerow(["tag", "label", "reason"])
        writer.writerow([tag, *answer])
    done.add(tag)

print(f"\nSaved. {len(done)} of {len(tags)} accounts labeled.")