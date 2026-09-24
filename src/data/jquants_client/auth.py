"""J-Quants API V2 authentication.

V2 uses API key via x-api-key header with no expiry — no token exchange needed.
Set JQUANTS_API_KEY from the J-Quants dashboard.
"""

import os


def is_configured() -> bool:
    """Return True if JQUANTS_API_KEY is set."""
    return bool(os.getenv("JQUANTS_API_KEY"))


def get_api_key() -> str | None:
    """Return the J-Quants API key."""
    return os.getenv("JQUANTS_API_KEY") or None


# V1 compat alias used by history.py
def get_id_token() -> str | None:
    return get_api_key()
