"""Choose which players to track, and record where each one came from."""

from royaleguard.api_client import encode_tag
from royaleguard.config import MAX_LEADERBOARD_PLAYERS, MAX_TRACKED_PLAYERS
from royaleguard.database import add_player

# Tried in order. The trophy leaderboard can be empty, so there is a second one.
LEADERBOARDS = [
    "/locations/global/rankings/players",
    "/locations/global/pathoflegend/players",
]


def add_starting_players(db, client, my_tag):
    """Add my account, my clan's members and leaderboard players, once.

    All requests happen before anything is saved. If one fails, the table stays
    empty and the next run tries again from the beginning.
    """
    if count_players(db) > 0:
        return

    me = client.get_player(my_tag)
    clan_members = []
    if me.get("clan"):
        path = f"/clans/{encode_tag(me['clan']['tag'])}/members"
        clan_members = client.get(path)["items"]
    leaders = get_leaderboard(client)

    with db:
        add_player(db, me["tag"], "me")
        for player in clan_members:
            add_player(db, player["tag"], "clan")
        for player in leaders:
            add_player(db, player["tag"], "leaderboard")


def get_leaderboard(client):
    """Return players from the first leaderboard that is not empty."""
    for path in LEADERBOARDS:
        players = client.get(path, {"limit": MAX_LEADERBOARD_PLAYERS}).get("items", [])
        if players:
            return players[:MAX_LEADERBOARD_PLAYERS]
    return []


def add_random_opponents(db):
    """Fill the free places with random opponents. Return how many were added.

    Players we stopped tracking still count, so nobody replaces them and the
    group stays the same once it is full.
    """
    free_places = max(0, MAX_TRACKED_PLAYERS - count_players(db))
    rows = db.execute(
        """
        SELECT DISTINCT opponent.player_tag
        FROM battle_participants AS opponent
        JOIN battle_participants AS known
            ON known.battle_id = opponent.battle_id AND known.side != opponent.side
        JOIN players ON players.tag = known.player_tag
        WHERE opponent.player_tag NOT IN (SELECT tag FROM players)
        ORDER BY RANDOM()
        LIMIT ?
        """,
        (free_places,),
    ).fetchall()
    with db:
        for row in rows:
            add_player(db, row["player_tag"], "opponent")
    return len(rows)


def count_players(db):
    return db.execute("SELECT COUNT(*) FROM players").fetchone()[0]
