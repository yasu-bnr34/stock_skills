"""J-Quants V2 daily OHLCV price history fetcher."""

import re
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
import requests

from src.data.jquants_client.auth import get_api_key

_SUBSCRIPTION_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})\s*~\s*(\d{4}-\d{2}-\d{2})")

_DAILY_BARS_URL = "https://api.jquants.com/v2/equities/bars/daily"

_PERIOD_DAYS = {
    "1d": 5, "5d": 7, "1mo": 35, "3mo": 95,
    "6mo": 185, "1y": 370, "2y": 740, "5y": 1830,
}

# V2 response column mapping — prefer adjusted prices
_COL_MAP = {
    "AdjO": "Open", "AdjH": "High", "AdjL": "Low", "AdjC": "Close", "AdjVo": "Volume",
    "O": "Open", "H": "High", "L": "Low", "C": "Close", "Vo": "Volume",
}


def get_price_history(symbol: str, period: str = "1y") -> Optional[pd.DataFrame]:
    """Fetch OHLCV price history from J-Quants V2 API.

    Parameters
    ----------
    symbol : str
        Ticker symbol (e.g. "3824.F", "3824.S", or plain "3824").
    period : str
        yfinance-compatible period string (e.g. "1y", "6mo").

    Returns
    -------
    pd.DataFrame with columns Open/High/Low/Close/Volume, or None on error.
    """
    api_key = get_api_key()
    if not api_key:
        return None

    code_match = re.match(r"(\d{4})", symbol)
    if not code_match:
        return None
    # J-Quants V2 requires 5-digit codes (4-digit + class digit; common stock = "0")
    code = code_match.group(1) + "0"

    days = _PERIOD_DAYS.get(period, 370)
    end_date = datetime.today()
    start_date = end_date - timedelta(days=days)

    def _fetch(from_dt: datetime, to_dt: datetime) -> requests.Response:
        return requests.get(
            _DAILY_BARS_URL,
            params={
                "code": code,
                "from": from_dt.strftime("%Y%m%d"),
                "to": to_dt.strftime("%Y%m%d"),
            },
            headers={"x-api-key": api_key},
            timeout=15,
        )

    try:
        r = _fetch(start_date, end_date)

        # If end date exceeds subscription coverage, clamp to subscription end and retry
        if r.status_code == 400:
            m = _SUBSCRIPTION_DATE_RE.search(r.text)
            if m:
                sub_end = datetime.strptime(m.group(2), "%Y-%m-%d")
                if sub_end < end_date:
                    if start_date > sub_end:
                        print(f"[jquants_client] {symbol}: 要求期間がサブスクリプション範囲外です（上限: {sub_end.date()}）")
                        return None
                    r = _fetch(start_date, sub_end)

        r.raise_for_status()
        data = r.json()

        # V2 response key may vary; try common candidates
        quotes = data.get("bars") or data.get("daily_quotes") or data.get("data") or []
        if not quotes:
            print(f"[jquants_client] No data for {symbol} (code={code}): {list(data.keys())}")
            return None

        df = pd.DataFrame(quotes)
        date_col = next((c for c in ("Date", "date", "D") if c in df.columns), None)
        if date_col is None:
            print(f"[jquants_client] Unexpected columns: {list(df.columns)}")
            return None

        df[date_col] = pd.to_datetime(df[date_col])
        df = df.set_index(date_col).sort_index()

        # Use adjusted prices when available, otherwise raw prices
        adj_present = all(c in df.columns for c in ("AdjO", "AdjH", "AdjL", "AdjC", "AdjVo"))
        if adj_present:
            result = df[["AdjO", "AdjH", "AdjL", "AdjC", "AdjVo"]].rename(
                columns={"AdjO": "Open", "AdjH": "High", "AdjL": "Low", "AdjC": "Close", "AdjVo": "Volume"}
            )
        elif all(c in df.columns for c in ("O", "H", "L", "C", "Vo")):
            result = df[["O", "H", "L", "C", "Vo"]].rename(
                columns={"O": "Open", "H": "High", "L": "Low", "C": "Close", "Vo": "Volume"}
            )
        else:
            print(f"[jquants_client] Unexpected columns: {list(df.columns)}")
            return None

        return result.dropna(subset=["Close"])

    except requests.HTTPError as e:
        print(f"[jquants_client] HTTP error fetching {symbol}: {e} — {r.text[:200]}")
        return None
    except Exception as e:
        print(f"[jquants_client] Error fetching {symbol}: {e}")
        return None
