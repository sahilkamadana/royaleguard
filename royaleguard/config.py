"""Settings for the collector, kept in one place."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "royaleguard.db"
LOG_PATH = DATA_DIR / "collector.log"

POLL_MINUTES = 30
MAX_TRACKED_PLAYERS = 500
REQUEST_GAP_SECONDS = 2
MAX_LEADERBOARD_PLAYERS = 100

# Busy players' logs usually hold 30 battles, though we have seen 31. A log with
# at least this many may have pushed older battles out.
FULL_LOG_SIZE = 30
