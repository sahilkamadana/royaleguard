"""A small client for the official Clash Royale API."""

import os
import time
from urllib.parse import quote

import requests
from dotenv import load_dotenv

BASE_URL = "https://api.clashroyale.com/v1"
TIMEOUT_SECONDS = 10
MIN_SECONDS_BETWEEN_REQUESTS = 2

ERROR_MESSAGES = {
    403: "Access denied: the API key is wrong, or it is not allowed from this IP address.",
    404: "Not found: check the player tag or the endpoint path.",
    429: "Rate limited: too many requests, wait before trying again.",
    503: "Service unavailable: the API is probably down for maintenance.",
}


class ApiError(Exception):
    """A failed API call. status is None if no usable response came back."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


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
        """Make one GET request and return the parsed JSON."""
        self._wait_for_turn()

        # "from None" hides the original error, because its text includes the
        # full URL and therefore the player tag.
        try:
            response = self.session.get(
                BASE_URL + path, params=params, timeout=TIMEOUT_SECONDS
            )
        except requests.Timeout:
            raise ApiError(f"No response within {TIMEOUT_SECONDS} seconds.") from None
        except requests.RequestException:
            raise ApiError("Could not connect to the API.") from None
        finally:
            self.last_request_finished = time.monotonic()

        if response.status_code != 200:
            message = ERROR_MESSAGES.get(response.status_code, "Unexpected API error.")
            raise ApiError(message, response.status_code)

        return response.json()

    def _wait_for_turn(self):
        """Sleep if the previous request finished less than 2 seconds ago."""
        if self.last_request_finished is not None:
            elapsed = time.monotonic() - self.last_request_finished
            if elapsed < MIN_SECONDS_BETWEEN_REQUESTS:
                time.sleep(MIN_SECONDS_BETWEEN_REQUESTS - elapsed)


def encode_tag(tag):
    """Make a player tag safe to use in a URL: #ABC becomes %23ABC."""
    return quote(tag.strip(), safe="")
