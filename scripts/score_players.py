"""Give every player a suspicion score, with reasons. Shows no results."""

import pandas as pd
from sklearn.ensemble import IsolationForest

FEATURES = [
    "battles_per_day",
    "active_hours_per_day",
    "longest_break_hours",
    "unevenness_all",
    "unevenness_in_session",
    "same_deck_share",
]


def check_rules(player):
    """Return (points, reasons). Strong signs are 2 points, weak ones 1."""
    points, reasons = 0, []
    if player["longest_break_hours"] < 4:
        points += 2
        reasons.append("rarely stops for even 4 hours")
    if player["unevenness_in_session"] < 0.2 and player["battles"] >= 50:
        points += 2
        reasons.append("games are spaced almost evenly")
    if player["active_hours_per_day"] > 16:
        points += 2
        reasons.append("plays in more than 16 different hours a day")
    if player["battles_per_day"] > 100:
        points += 1
        reasons.append("plays more than 100 battles a day")
    if player["same_deck_share"] >= 0.99:
        points += 1
        reasons.append("always uses the same deck")
    return points, "; ".join(reasons) or "no rule matched"


players = pd.read_csv("data/features.csv")
players = players[players["enough_data"] == 1].copy()

# Rules: checks a person can read
results = [check_rules(player) for _, player in players.iterrows()]
players["rule_points"] = [points for points, _ in results]
players["reasons"] = [reasons for _, reasons in results]

# Isolation Forest: how unusual is this player compared with everyone else?
numbers = players[FEATURES].fillna(players[FEATURES].median())
forest = IsolationForest(n_estimators=300, random_state=42).fit(numbers)
players["unusual"] = (-forest.score_samples(numbers)).round(4)

# Final score out of 100: half rules, half how unusual they rank
rule_part = players["rule_points"] / 8
unusual_part = players["unusual"].rank(pct=True)
players["score"] = (50 * rule_part + 50 * unusual_part).round(1)

columns = ["tag", "score", "rule_points", "unusual", "reasons"]
players.sort_values("score", ascending=False)[columns].to_csv(
    "data/scores.csv", index=False
)
print("Scored", len(players), "players. Results are hidden until you finish labeling.")