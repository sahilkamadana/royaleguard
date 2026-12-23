"""Make the first four API calls, save the raw JSON, and print a safe summary.

Run from anywhere with: .venv/bin/python scripts/first_calls.py
The summary never prints player names or tags.
"""

import json
import os
import sys
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

# Let this script import the royaleguard package from the project folder.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from royaleguard.api_client import ApiError, ClashRoyaleClient

RAW_DIR = PROJECT_ROOT / "data" / "raw"


def save_json(name, data):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"{name}.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def count_items(data):
    """Count results: a list, a dict with an "items" list, or one single object."""
    if isinstance(data, list):
        return len(data)
    if "items" in data:
        return len(data["items"])
    return 1


def field_names(value, prefix=""):
    """Collect every field name, including nested ones like team[].cards[].id."""
    names = set()
    if isinstance(value, dict):
        for key, child in value.items():
            names.add(prefix + key)
            names |= field_names(child, prefix + key + ".")
    elif isinstance(value, list):
        for child in value:
            names |= field_names(child, prefix.removesuffix(".") + "[].")
    return names


def print_battlelog_summary(battles):
    print("\nBattle log")
    print(f"  Battles: {len(battles)}")
    if not battles:
        return

    # battleTime looks like 20260101T120000.000Z, so text order is time order.
    times = [battle["battleTime"] for battle in battles]
    print(f"  Oldest battleTime: {min(times)}")
    print(f"  Newest battleTime: {max(times)}")

    print("  Battle types:")
    for battle_type, count in Counter(b["type"] for b in battles).most_common():
        print(f"    {battle_type}: {count}")

    print("  Fields in the first battle:")
    for name in sorted(field_names(battles[0])):
        print(f"    {name}")


def main():
    load_dotenv()
    tag = os.getenv("MY_PLAYER_TAG", "").strip()
    if not tag:
        sys.exit("MY_PLAYER_TAG is missing. Add it to your .env file.")

    try:
        client = ClashRoyaleClient()
    except ValueError as error:
        sys.exit(str(error))

    top_10 = {"limit": 10}
    calls = {
        "player": lambda: client.get_player(tag),
        "battlelog": lambda: client.get_battlelog(tag),
        "global_rankings": lambda: client.get(
            "/locations/global/rankings/players", top_10
        ),
        "global_pathoflegend": lambda: client.get(
            "/locations/global/pathoflegend/players", top_10
        ),
    }

    print("Calls")
    battles = None
    for name, call in calls.items():
        try:
            data = call()
        except ApiError as error:
            status = error.status or "no response"
            print(f"  {name}: FAILED, status {status}. {error}")
            continue

        save_json(name, data)
        print(f"  {name}: status 200, items: {count_items(data)}")
        if name == "battlelog":
            battles = data

    if battles is not None:
        print_battlelog_summary(battles)


if __name__ == "__main__":
    main()
