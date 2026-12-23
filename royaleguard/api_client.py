"""A small client for the official Clash Royale API."""

import os
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote

import requests
from dotenv import load_dotenv

from royaleguard.config import REQUEST_GAP_SECONDS

BASE_URL = "https://api.clashroyale.com/v1"
TIMEOUT_SECONDS = 10
MAX_RETRIES = 4

ERROR_MESSAGES = {
    403: "Access denied: the API key is wrong, or it is not allowed from this IP address.",
    404: "Not found: check the player tag or the endpoint path.",
    429: "Rate limited: too many requests, wait before trying again.",
    503: "Service unavailable: the API is probably down for maintenance.",
}


class ApiError(Exception):
    """A failed API call. status is None if no usable response came back."""

    def __init__(self, message, status=None, can_retry=False, retry_after=None):
        super().__init__(message)
        self.status = status
        self.can_retry = can_retry
        self.retry_after = retry_after


class ClashRoyaleClient:
    def __init__(self):
        load_dotenv()
        api_key = os.getenv("CR_API_KEY", "").strip()
        if not api_key:
            raise ValueError("CR_API_KEY is missing. Add it to your .env file.")

        self.session = requests.Session()
        self.session.headers["Authorization"] = f"Bearer {api_key}"
        self.last_request_finished = None

    def get_player(self, tag):
        return self.get(f"/players/{encode_tag(tag)}")

    def get_battlelog(self, tag):
        return self.get(f"/players/{encode_tag(tag)}/battlelog")

    def get(self, path, params=None):
        """GET a path and return the parsed JSON, retrying temporary failures."""
        for attempt in range(MAX_RETRIES + 1):
            try:
                return self._get_once(path, params)
            except ApiError as error:
                if not error.can_retry or attempt == MAX_RETRIES:
                    raise
                time.sleep(retry_delay(attempt, error.retry_after))

    def _get_once(self, path, params):
        self._wait_for_turn()

        # "from None" hides the original error, because its text includes the
        # full URL and therefore the player tag.
        try:
            response = self.session.get(
                BASE_URL + path, params=params, timeout=TIMEOUT_SECONDS
            )
        except requests.Timeout:
            raise ApiError(
                f"No response within {TIMEOUT_SECONDS} seconds.", can_retry=True
            ) from None
        except requests.RequestException:
            raise ApiError("Could not connect to the API.", can_retry=True) from None
        finally:
            self.last_request_finished = time.monotonic()

        if response.status_code != 200:
            status = response.status_code
            raise ApiError(
                ERROR_MESSAGES.get(status, "Unexpected API error."),
                status,
                can_retry=status == 429 or status >= 500,
                retry_after=response.headers.get("Retry-After"),
            )

        try:
            return response.json()
        except ValueError:
            raise ApiError("The API sent a reply that is not valid JSON.") from None

    def _wait_for_turn(self):
        """Sleep if the previous request finished too recently."""
        if self.last_request_finished is not None:
            elapsed = time.monotonic() - self.last_request_finished
            if elapsed < REQUEST_GAP_SECONDS:
                time.sleep(REQUEST_GAP_SECONDS - elapsed)


def retry_delay(attempt, retry_after=None):
    """Seconds to wait before a retry: Retry-After if given, else 2, 4, 8, 16.

    The random extra stops many clients from all retrying at the same moment.
    """
    if retry_after:
        try:
            return max(0, float(retry_after))
        except ValueError:
            pass
        # Retry-After may also be a date instead of a number of seconds.
        try:
            wait = parsedate_to_datetime(retry_after) - datetime.now(timezone.utc)
            return max(0, wait.total_seconds())
        except (TypeError, ValueError):
            pass
    return 2 ** (attempt + 1) + random.uniform(0, 1)


def encode_tag(tag):
    """Make a player tag safe to use in a URL: #ABC becomes %23ABC."""
    return quote(tag.strip(), safe="")
