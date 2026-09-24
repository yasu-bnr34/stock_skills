#!/usr/bin/env python3
"""Daily Grok API trending stock screener for Japan market."""

import csv
import json
import math
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

# Windows のコンソール標準出力は既定で cp932 のため、ログ内の em dash(—) や
# ≥ / ⚠️ などをエンコードできず print がクラッシュする。stdout/stderr を UTF-8 化して回避する。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(_ROOT))

DATA_DIR = _ROOT / "data" / "grok_trending"
SIMULATOR_DB = _ROOT.parent / "investment_simulator" / "data" / "simulator.db"


def run_trending_screen(region: str = "jp", top_n: int = 20) -> list[dict]:
    """Run TrendingScreener via Grok API."""
    try:
        from src.data import yahoo_client
        from src.data import grok_client as gc

        if not gc.is_available():
            print("Error: XAI_API_KEY not set.", file=sys.stderr)
            return []

        from src.core.screening.trending_screener import TrendingScreener
        screener = TrendingScreener(yahoo_client, gc)
        results, _ctx = screener.screen(region=region, top_n=top_n)
        print(f"  Trending screener: {len(results)} stocks")
        return results
    except Exception as e:
        print(f"  Error: {e}", file=sys.stderr)
        return []


def save_files(results: list[dict], region: str) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d")

    payload = {"date": ts, "region": region, "results": results}
    for path in [DATA_DIR / f"{ts}_{region}.json", DATA_DIR / "latest.json"]:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    if results:
        csv_path = DATA_DIR / f"{ts}_{region}.csv"
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
            writer.writeheader()
            writer.writerows(results)
        print(f"  Saved CSV: {csv_path.name}")

    print(f"  Saved JSON: {ts}_{region}.json + latest.json")


# LLM(Grok)が生成した銘柄を無検証でsimulator.dbへINSERTするのを防ぐ最小ガード(KIK Phase6 m-2)。
# 実在確認(yfinance)は重いので行わず、シンボル書式と数値レンジの妥当性のみ検査する。
_TICKER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.\-]{0,11}$")


def _valid_symbol(sym) -> bool:
    return isinstance(sym, str) and bool(_TICKER_RE.match(sym.strip()))


def _sane_num(v, lo: float = 0.0, hi: float = 1e4):
    """有限かつ [lo, hi] の数値なら float を返し、範囲外/非数は None(=未設定)にする。"""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f) or f < lo or f > hi:
        return None
    return f


def save_sqlite(results: list[dict], region: str) -> None:
    if not SIMULATOR_DB.exists():
        return
    try:
        conn = sqlite3.connect(str(SIMULATOR_DB))
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS grok_trending (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fetched_at TEXT,
                region TEXT,
                symbol TEXT,
                name TEXT,
                reason TEXT,
                per REAL,
                pbr REAL,
                score REAL
            )
        """)
        ts = datetime.now().isoformat()
        inserted = 0
        skipped = 0
        for r in results:
            if not _valid_symbol(r.get("symbol")):
                skipped += 1
                continue
            cur.execute("""
                INSERT INTO grok_trending (fetched_at, region, symbol, name, reason, per, pbr, score)
                VALUES (?,?,?,?,?,?,?,?)
            """, (
                ts, region,
                r.get("symbol"), r.get("name"), r.get("reason"),
                _sane_num(r.get("per")), _sane_num(r.get("pbr")), _sane_num(r.get("value_score")),
            ))
            inserted += 1
        conn.commit()
        conn.close()
        print(f"  Saved {inserted} rows to simulator.db")
        if skipped:
            print(f"  Warning: skipped {skipped} rows with invalid symbol", file=sys.stderr)
    except Exception as e:
        print(f"  Warning: SQLite save failed: {e}", file=sys.stderr)


def save_gsheets(results: list[dict], region: str) -> None:
    try:
        import gspread
        from google.oauth2.service_account import Credentials

        creds_file = _ROOT.parent / "investment_screening_package" / "credentials.json"
        if not creds_file.exists():
            return

        scopes = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = Credentials.from_service_account_file(str(creds_file), scopes=scopes)
        client = gspread.authorize(creds)

        sheet = client.open("Investment Data").worksheet("Grokトレンド銘柄")
        ts = datetime.now().strftime("%Y-%m-%d")
        rows = [
            [ts, region, r.get("symbol"), r.get("name"), r.get("reason"), r.get("value_score")]
            for r in results
        ]
        sheet.append_rows(rows)
        print(f"  Google Sheets: appended {len(rows)} rows")
    except ImportError:
        pass
    except Exception as e:
        print(f"  Warning: Google Sheets failed: {e}", file=sys.stderr)


def main() -> int:
    print(f"[{datetime.now():%Y-%m-%d %H:%M}] Daily Grok trending screener started")
    region = "jp"
    results = run_trending_screen(region=region, top_n=20)
    if results:
        save_files(results, region)
        save_sqlite(results, region)
        save_gsheets(results, region)
    else:
        print("  No results.")
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
