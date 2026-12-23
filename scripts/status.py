"""Print a summary of the database. Never prints player tags or names.

Run from anywhere with: .venv/bin/python scripts/status.py
"""

import sys
from pathlib import Path

# Let this script import the royaleguard package from the project folder.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from royaleguard.config import DB_PATH
from royaleguard.database import connect


def main():
    if not DB_PATH.exists():
        sys.exit("No database yet. Run the collector first.")
    db = connect()

    def value(query):
        return db.execute(query).fetchone()[0]

    print(f"Players tracked: {value('SELECT COUNT(*) FROM players WHERE tracked = 1')}")
    sources = db.execute(
        "SELECT source, COUNT(*) FROM players WHERE tracked = 1 GROUP BY source"
    )
    for source, count in sources:
        print(f"  {source}: {count}")

    print(f"Battles saved: {value('SELECT COUNT(*) FROM battles')}")
    print(f"  Oldest: {value('SELECT MIN(battle_time) FROM battles')}")
    print(f"  Newest: {value('SELECT MAX(battle_time) FROM battles')}")

    run = db.execute(
        "SELECT * FROM collection_runs ORDER BY run_id DESC LIMIT 1"
    ).fetchone()
    if run:
        print(f"Last run: {run['status']}")
        print(f"  Started: {run['start_time']}")
        print(f"  Ended: {run['end_time']}")
        print(f"  Players polled: {run['players_polled']}")
        print(f"  New battles: {run['new_battles']}")
        print(f"  Errors: {run['errors']}")

    print(f"Errors in all runs: {value('SELECT TOTAL(errors) FROM collection_runs'):.0f}")
    print(f"Possible gaps: {value('SELECT COUNT(*) FROM polls WHERE possible_gap = 1')}")
    db.close()


if __name__ == "__main__":
    main()
