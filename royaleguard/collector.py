"""Poll every tracked player's battle log on a schedule.

Run from the project folder:
    .venv/bin/python -m royaleguard.collector
    .venv/bin/python -m royaleguard.collector --once --max-players 5

Logs show a player's position in the list, never their tag or name.
"""

import argparse
import logging
import os
import sys
import time

from royaleguard import database
from royaleguard.api_client import ApiError, ClashRoyaleClient
from royaleguard.config import LOG_PATH, POLL_MINUTES
from royaleguard.discovery import add_random_opponents, add_starting_players

log = logging.getLogger("collector")


def run_once(db, client, my_tag, max_players=None):
    """Do one full collection run and record how it ended."""
    run_id = database.start_run(db)
    log.info("Run %d started.", run_id)
    status = "failed"
    try:
        add_starting_players(db, client, my_tag)
        poll_players(db, client, run_id, max_players)
        # A short test run has seen too few battles to pick opponents fairly.
        if max_players is None:
            log.info("Added %d opponents to track.", add_random_opponents(db))
        status = "completed"
    except KeyboardInterrupt:
        status = "stopped"
        raise
    except ApiError as error:
        database.add_error(db, run_id)
        if error.status == 403:
            status = "access denied"
            log.error("Access denied (403). The API key or IP is probably wrong.")
        else:
            log.error("Run ended early: %s", error)
    finally:
        database.finish_run(db, run_id, status)
        log_summary(db, run_id)


def poll_players(db, client, run_id, max_players):
    tags = database.tracked_tags(db)[:max_players]
    for number, tag in enumerate(tags, start=1):
        label = f"Player {number}/{len(tags)}"
        try:
            poll_time = database.utc_now()
            battles = client.get_battlelog(tag)
            new_battles, gap = database.save_poll(db, run_id, tag, poll_time, battles)
        except ApiError as error:
            if error.status == 403:
                raise  # Every other player would fail too, so end the run.
            database.add_error(db, run_id)
            if error.status == 404:
                database.stop_tracking(db, tag)
                log.warning("%s: not found (404), no longer tracked.", label)
            else:
                log.warning("%s: skipped. %s", label, error)
        except Exception as error:
            # Log only the kind of error, because its text could include a tag.
            database.add_error(db, run_id)
            log.warning("%s: skipped, %s.", label, type(error).__name__)
        else:
            log.info(
                "%s: %d battles, %d new%s",
                label, len(battles), new_battles, ", possible gap" if gap else "",
            )


def log_summary(db, run_id):
    run = db.execute(
        "SELECT * FROM collection_runs WHERE run_id = ?", (run_id,)
    ).fetchone()
    log.info(
        "Run %d %s: %d players polled, %d new battles, %d errors.",
        run_id, run["status"], run["players_polled"], run["new_battles"], run["errors"],
    )


def run_forever(db, client, my_tag, max_players=None):
    while True:
        next_start = time.time() + POLL_MINUTES * 60
        run_once(db, client, my_tag, max_players)
        minutes_left = max(0, next_start - time.time()) / 60
        log.info("Next run in %.1f minutes.", minutes_left)
        # Short sleeps, so the clock is rechecked soon after the computer wakes.
        while time.time() < next_start:
            time.sleep(min(10, max(0, next_start - time.time())))


def set_up_logging():
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(message)s", datefmt="%Y-%m-%dT%H:%M:%SZ"
    )
    formatter.converter = time.gmtime  # UTC, like the database
    for handler in (logging.StreamHandler(), logging.FileHandler(LOG_PATH)):
        handler.setFormatter(formatter)
        log.addHandler(handler)
    log.setLevel(logging.INFO)


def positive_int(text):
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def main():
    parser = argparse.ArgumentParser(description="Collect Clash Royale battles.")
    parser.add_argument("--once", action="store_true", help="do one run, then exit")
    parser.add_argument(
        "--max-players", type=positive_int, help="poll only the first N players"
    )
    args = parser.parse_args()
    set_up_logging()

    try:
        client = ClashRoyaleClient()  # This also loads .env.
    except ValueError as error:
        sys.exit(str(error))
    my_tag = os.getenv("MY_PLAYER_TAG", "").strip()
    if not my_tag:
        sys.exit("MY_PLAYER_TAG is missing. Add it to your .env file.")

    db = database.connect()
    run = run_once if args.once else run_forever
    try:
        run(db, client, my_tag, args.max_players)
    except KeyboardInterrupt:
        log.info("Stopped with Ctrl+C.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
