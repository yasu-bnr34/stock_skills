"""J-Quants API client for Japanese regional exchange stocks (Fukuoka, Sapporo, etc.).

Provides OHLCV price history as a fallback when yfinance cannot fetch
local exchange symbols (.F, .S suffixes).

Requires environment variables:
    JQUANTS_EMAIL    : J-Quants account email
    JQUANTS_PASSWORD : J-Quants account password

Free plan provides ~12 weeks of history; paid plans extend to 2-10 years.
"""

from src.data.jquants_client.history import get_price_history  # noqa: F401
from src.data.jquants_client.auth import is_configured  # noqa: F401

__all__ = ["get_price_history", "is_configured"]
