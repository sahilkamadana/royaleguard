"""RoyaleGuard dashboard: an overview of everyone, and a page for each account."""

import os
from collections import Counter
from datetime import timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from royaleguard.features import gaps_in_minutes
from royaleguard.game_features import load_games
from royaleguard.player_data import load_player, open_database, parse_time

BLUE, ORANGE, GREEN, GRAY = "#338ced", "#e76624", "#00a888", "#75809a"
BLUES = [[0, "#1c2a44"], [1, "#9dc8f7"]]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def everyone_chart(players):
    """Each dot is an account: how much of the day they play, and their break."""
    chart = go.Figure()
    top, rest = players.head(20), players.iloc[20:]
    for name, group, color in (("Everyone else", rest, BLUE), ("Top 20 scores", top, ORANGE)):
        chart.add_scatter(
            x=group["active_hours_per_day"], y=group["longest_break_hours"],
            name=name, mode="markers", marker=dict(color=color, size=9, opacity=0.75),
            customdata=list(zip(group.index + 1, group["score"])),
            hovertemplate="Account %{customdata[0]}<br>Score %{customdata[1]:.0f}<br>"
                          "Plays in %{x:.1f} hours a day<br>"
                          "Longest break %{y:.1f} hours<extra></extra>",
        )
    chart.update_xaxes(title="Different hours played in per day")
    chart.update_yaxes(title="Typical longest break (hours)", rangemode="tozero")
    return chart


def labels_chart(labeled):
    """How I labeled the tool's top 20 compared with 20 random accounts."""
    chart = go.Figure()
    groups = {"random": "20 random", "top": "Tool's top 20"}
    for label, color in (("likely bot", ORANGE), ("unsure", GRAY), ("clear human", GREEN)):
        counts = [int(((labeled["group"] == g) & (labeled["label"] == label)).sum())
                  for g in groups]
        chart.add_bar(
            x=counts, y=list(groups.values()), name=label.capitalize(), orientation="h",
            marker_color=color, text=[count or "" for count in counts],
            textposition="inside", insidetextanchor="middle", textangle=0,
            insidetextfont_color="white",
            hovertemplate="%{y}<br>%{x} labeled " + label + "<extra></extra>",
        )
    chart.update_layout(barmode="stack", bargap=0.4, legend_traceorder="normal")
    chart.update_xaxes(title="Accounts", showgrid=False)
    return chart


def activity_chart(player):
    """24x7 grid: average games in each hour, counting only hours we watched."""
    played = Counter(t.replace(minute=0, second=0) for t in player["times"])
    games, watched = Counter(), Counter()
    hour = player["start"].replace(minute=0, second=0)
    while hour <= player["end"]:
        slot = (hour.weekday(), hour.hour)
        games[slot] += played[hour]
        watched[slot] += 1
        hour += timedelta(hours=1)
    grid = [
        [games[d, h] / watched[d, h] if watched[d, h] else None for h in range(24)]
        for d in range(7)
    ]
    busiest = max(value for row in grid for value in row if value is not None)
    chart = go.Figure(go.Heatmap(
        z=grid, x=list(range(24)), y=DAYS, colorscale=BLUES, xgap=2, ygap=2,
        zmin=0, zmax=max(busiest, 1),
        colorbar_title="Games", hoverongaps=False,
        hovertemplate="%{y} %{x}:00 UTC<br>%{z:.1f} games<extra></extra>",
    ))
    chart.update_yaxes(autorange="reversed", showgrid=False)
    chart.update_xaxes(title="Hour of day (UTC)", dtick=3, showgrid=False)
    return chart


def gap_chart(gaps):
    """Histogram of the time between matches, up to one hour."""
    chart = go.Figure(go.Histogram(
        x=[gap for gap in gaps if gap < 60], xbins=dict(start=0, end=60, size=2),
        marker_color=BLUE, hovertemplate="%{x} min<br>%{y} times<extra></extra>",
    ))
    chart.update_layout(bargap=0.1)
    chart.update_xaxes(title="Minutes between matches", range=[0, 60])
    chart.update_yaxes(title="How many times")
    return chart


def deck_chart(games):
    """Each dot is a game, on the row of the deck that was used."""
    chosen = [g for g in games if g["deck_selection"] == "collection" and g["deck"]]
    top_decks = [deck for deck, _ in Counter(g["deck"] for g in chosen).most_common(8)]
    rows = [f"Deck {n + 1}" for n in range(len(top_decks))] + ["Other decks"]
    names = dict(zip(top_decks, rows))
    chart = go.Figure(go.Scatter(
        x=[parse_time(g["time"]) for g in chosen],
        y=[names.get(g["deck"], "Other decks") for g in chosen],
        mode="markers", marker=dict(color=BLUE, size=8, opacity=0.6),
        hovertemplate="%{y}<br>%{x|%b %d, %H:%M} UTC<extra></extra>",
    ))
    chart.update_yaxes(categoryorder="array", categoryarray=rows[::-1])
    return chart


def show_chart(title, note, chart, height=320):
    """Draw one chart in its own card."""
    with st.container(border=True):
        st.subheader(title)
        st.caption(note)
        chart.update_layout(
            height=height, margin=dict(l=0, r=0, t=30, b=0),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
        )
        st.plotly_chart(chart)


def show_number(column, label, value, note):
    """Draw one big number in its own card."""
    with column.container(border=True):
        st.metric(label, value)
        st.caption(note)


def overview_page(db, players):
    battles = db.execute("SELECT COUNT(*) FROM battles").fetchone()[0]
    never_rest = int((players["longest_break_hours"] < 4).sum())
    cards = st.columns(4)
    show_number(cards[0], "Battles collected", f"{battles:,}", "From the official API")
    show_number(cards[1], "Accounts scored", len(players), "With enough history to judge")
    show_number(cards[2], "Barely rest", never_rest, "Typical longest break under 4 hours")
    show_number(cards[3], "Typical break", f"{players['longest_break_hours'].median():.1f} h",
                "The middle account's longest break")

    show_chart("Who stands out", "Each dot is one account. Bottom right means playing in most "
               "hours of the day with little rest.", everyone_chart(players), 420)

    if os.path.exists("data/labels.csv") and os.path.exists("data/label_sample.csv"):
        labeled = pd.read_csv("data/label_sample.csv").merge(
            pd.read_csv("data/labels.csv"), on="tag")
        bots = int((labeled["label"] == "likely bot").sum())
        show_chart("How the tool compared with my own labels",
                   f"I labeled {len(labeled)} accounts by hand without seeing their scores, "
                   f"and called {bots} of them a likely bot. The tool finds unusual accounts. "
                   "It doesn't prove who is a bot.", labels_chart(labeled), 240)

    with st.container(border=True):
        st.subheader("Accounts to review first")
        table = players.head(20)[["score", "battles_per_day", "longest_break_hours", "reasons"]]
        table.insert(0, "account", table.index + 1)
        st.dataframe(table, hide_index=True, column_config={
            "account": "Account",
            "score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100,
                                                     format="%.0f"),
            "battles_per_day": st.column_config.NumberColumn("Battles a day", format="%.0f"),
            "longest_break_hours": st.column_config.NumberColumn("Longest break (h)",
                                                                 format="%.1f"),
            "reasons": st.column_config.TextColumn("Why", width="large"),
        })


def account_page(db, players):
    left, right = st.columns(2)
    rank = left.number_input("Account number (1 = highest score)", 1, len(players), 1)
    typed = right.text_input("Or enter a player tag (hidden)", type="password")
    row = players.iloc[rank - 1]
    if typed:
        match = players[players["tag"] == "#" + typed.strip().lstrip("#").upper()]
        if match.empty:
            st.warning("We aren't tracking that player, or don't have enough data yet.")
            return
        row = match.iloc[0]

    player = load_player(db, row["tag"])
    games = load_games(db, row["tag"], player["start"])
    gaps = gaps_in_minutes(player["times"])
    typical = players.median(numeric_only=True)

    st.header(f"Account {row.name + 1} of {len(players)}")
    cards = st.columns(4)
    show_number(cards[0], "Suspicion score", f"{row['score']:.0f} / 100",
                f"Typical account: {typical['score']:.0f}")
    show_number(cards[1], "Battles per day", f"{row['battles_per_day']:.0f}",
                f"Typical account: {typical['battles_per_day']:.0f}")
    show_number(cards[2], "Longest break", f"{row['longest_break_hours']:.1f} h",
                f"Typical account: {typical['longest_break_hours']:.1f} h")
    deck = row["same_deck_share"]
    show_number(cards[3], "Favorite deck", "Unknown" if pd.isna(deck) else f"{deck:.0%}",
                f"Of their games. Typical account: {typical['same_deck_share']:.0%}")

    with st.container(border=True):
        st.subheader("Why this score")
        for reason in row["reasons"].split("; "):
            st.write("- " + reason[0].upper() + reason[1:])
        less_unusual = min((players["unusual"] < row["unusual"]).mean(), 0.99)
        st.write(f"- More unusual overall than {less_unusual:.0%} of accounts")

    show_chart("When they play", "Average games per hour. The darkest squares mean none. Empty "
               "space means we haven't watched that hour yet.", activity_chart(player))
    left, right = st.columns(2)
    long_gaps = sum(gap >= 60 for gap in gaps)
    with left:
        show_chart("Time between matches", "One tall spike would look like a machine. Gaps of "
                   f"an hour or more not shown: {long_gaps}.", gap_chart(gaps))
    with right:
        show_chart("Deck history", "Each dot is one game. Only decks the player chose.",
                   deck_chart(games))


st.set_page_config(page_title="RoyaleGuard", page_icon="🛡️", layout="wide")
st.title("🛡️ RoyaleGuard")
st.write("Behavior-based anomaly detection for Clash Royale. A high score means an account is "
         "**unusual and worth a look**, not that it's a proven bot.")

scores, features = pd.read_csv("data/scores.csv"), pd.read_csv("data/features.csv")
players = scores.merge(features, on="tag").sort_values("score", ascending=False)
players = players.reset_index(drop=True)
db = open_database()

overview, account = st.tabs(["Overview", "Look up an account"])
with overview:
    overview_page(db, players)
with account:
    account_page(db, players)