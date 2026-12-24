"""Measure what a player does in games: decks, wins and trophies."""

import json
from collections import Counter

from royaleguard.player_data import parse_time


def load_games(db, tag, start):
    """Load a player's games since `start`, with both sides' crowns."""
    rows = db.execute(
        """
        SELECT b.battle_time, b.deck_selection, me.deck_key, me.cards_json,
               me.crowns, me.trophy_change,
               (SELECT MAX(them.crowns) FROM battle_participants AS them
                WHERE them.battle_id = me.battle_id AND them.side != me.side)
        FROM battle_participants AS me
        JOIN battles AS b USING (battle_id)
        WHERE me.player_tag = ?
        """,
        (tag,),
    ).fetchall()
    names = ("time", "deck_selection", "deck", "cards", "crowns",
             "trophy_change", "opponent_crowns")
    games = [dict(zip(names, row)) for row in rows]
    return [game for game in games if parse_time(game["time"]) >= start]


def same_deck_share(games):
    """Share of games played with the favorite deck. 1.0 means always the same."""
    decks = [
        game["deck"]
        for game in games
        if game["deck_selection"] == "collection"  # the player picked this deck
        and game["cards"]
        and len(json.loads(game["cards"])) == 8  # skip special multi-deck modes
    ]
    if not decks:
        return None
    times_used = Counter(decks).most_common(1)[0][1]
    return times_used / len(decks)


def win_rate(games):
    """Share of games won. A draw does not count as a win."""
    results = [
        game["crowns"] > game["opponent_crowns"]
        for game in games
        if game["crowns"] is not None and game["opponent_crowns"] is not None
    ]
    return sum(results) / len(results) if results else None


def trophies_per_day(games, days):
    """Average trophies gained or lost per day, in modes that have trophies."""
    changes = [g["trophy_change"] for g in games if g["trophy_change"] is not None]
    return sum(changes) / days if changes and days else None