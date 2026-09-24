#!/usr/bin/env python3
"""Entry point for the watchlist skill."""

import csv
import json
import sys
import os
from datetime import date, datetime, timedelta

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))

from scripts.common import print_suggestions

WATCHLIST_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "data", "watchlists")

MIN_HOLD_DAYS = {
    "short": 3,
    "medium": 7,
    "testa": 7,
    "long": 30,
}

DEFAULT_CATEGORY = "medium"


def _ensure_dir():
    os.makedirs(WATCHLIST_DIR, exist_ok=True)


def _path(name):
    return os.path.join(WATCHLIST_DIR, f"{name}.json")


def _normalize_entry(entry):
    """Normalize legacy string entries to dict format."""
    if isinstance(entry, str):
        return {"symbol": entry, "category": DEFAULT_CATEGORY, "added_date": None}
    return entry


def _load(name):
    path = _path(name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    return [_normalize_entry(e) for e in raw]


def _save(name, entries):
    _ensure_dir()
    seen = {}
    for e in entries:
        sym = e["symbol"]
        if sym not in seen:
            seen[sym] = e
    deduped = sorted(seen.values(), key=lambda e: e["symbol"])
    with open(_path(name), "w", encoding="utf-8") as f:
        json.dump(deduped, f, indent=2, ensure_ascii=False)
    # Sync to Neo4j (view) -- graceful degradation
    try:
        from src.data.graph_store import merge_watchlist, merge_stock
        from src.data.history import _build_embedding
        symbols = [e["symbol"] for e in deduped]
        for sym in symbols:
            merge_stock(symbol=sym)
        sem_summary, emb = _build_embedding(
            "watchlist", name=name, symbols=symbols)
        merge_watchlist(name, symbols,
                        semantic_summary=sem_summary, embedding=emb)
    except Exception:
        pass


def _days_since_added(entry):
    added = entry.get("added_date")
    if not added:
        return None
    try:
        added_dt = datetime.strptime(added, "%Y-%m-%d").date()
        return (date.today() - added_dt).days
    except ValueError:
        return None


def _hold_status(entry):
    """Return (days_held, min_days, can_remove, remaining_days)."""
    category = entry.get("category", DEFAULT_CATEGORY)
    min_days = MIN_HOLD_DAYS.get(category, MIN_HOLD_DAYS[DEFAULT_CATEGORY])
    days = _days_since_added(entry)
    if days is None:
        return None, min_days, True, 0
    can_remove = days >= min_days
    remaining = max(0, min_days - days)
    return days, min_days, can_remove, remaining


def cmd_list():
    _ensure_dir()
    files = [f.replace(".json", "") for f in os.listdir(WATCHLIST_DIR) if f.endswith(".json")]
    if not files:
        print("ウォッチリストはありません。")
        return
    print("## ウォッチリスト一覧\n")
    for name in sorted(files):
        entries = _load(name)
        print(f"- **{name}** ({len(entries)} 銘柄)")


def cmd_show(name):
    entries = _load(name)
    if not entries:
        print(f"ウォッチリスト '{name}' は空か存在しません。")
        return
    print(f"## {name} ({len(entries)} 銘柄)\n")
    print(f"{'銘柄':<12} {'カテゴリ':<8} {'追加日':<12} {'観察状況'}")
    print("-" * 55)
    for e in entries:
        sym = e["symbol"]
        cat = e.get("category", DEFAULT_CATEGORY)
        added = e.get("added_date", "不明")
        days, min_days, can_remove, remaining = _hold_status(e)

        if days is None:
            status = "（追加日不明）"
        elif can_remove:
            status = f"観察完了 ({days}日経過)"
        else:
            status = f"[観察中: あと{remaining}日]"

        print(f"{sym:<12} {cat:<8} {added:<12} {status}")


def cmd_add(name, new_symbols, category=None):
    if category is None:
        category = DEFAULT_CATEGORY
    if category not in MIN_HOLD_DAYS:
        print(f"警告: 不明なカテゴリ '{category}'。{DEFAULT_CATEGORY} を使用します。")
        category = DEFAULT_CATEGORY

    entries = _load(name)
    existing_symbols = {e["symbol"] for e in entries}
    today = date.today().isoformat()

    added = []
    already = []
    for sym in new_symbols:
        if sym in existing_symbols:
            already.append(sym)
        else:
            entries.append({"symbol": sym, "category": category, "added_date": today})
            added.append(sym)

    if added:
        _save(name, entries)
        min_days = MIN_HOLD_DAYS[category]
        print(f"'{name}' に {len(added)} 銘柄を追加しました [{category}]: {', '.join(added)}")
        print(f"最短観察期間: {min_days}日（{today} 追加）")
        for s in added:
            print_suggestions(symbol=s, context_summary=f"ウォッチリスト追加: {s}")
    if already:
        print(f"既に登録済み: {', '.join(already)}")


def cmd_export(name):
    entries = _load(name)
    if not entries:
        print(f"ウォッチリスト '{name}' は空か存在しません。")
        return
    csv_path = os.path.join(WATCHLIST_DIR, f"{name}.csv")
    fieldnames = ["symbol", "category", "added_date", "min_hold_days", "days_held", "observation_status"]
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for e in entries:
            days, min_days, can_remove, remaining = _hold_status(e)
            if days is None:
                status = "追加日不明"
            elif can_remove:
                status = f"観察完了({days}日経過)"
            else:
                status = f"観察中(あと{remaining}日)"
            writer.writerow({
                "symbol": e["symbol"],
                "category": e.get("category", DEFAULT_CATEGORY),
                "added_date": e.get("added_date", ""),
                "min_hold_days": min_days,
                "days_held": days if days is not None else "",
                "observation_status": status,
            })
    print(f"CSV を保存しました: {csv_path}")
    print(f"({len(entries)} 銘柄)")


def cmd_remove(name, remove_symbols, force=False):
    entries = _load(name)
    removed = []
    blocked = []
    not_found = []

    for sym in remove_symbols:
        entry = next((e for e in entries if e["symbol"] == sym), None)
        if entry is None:
            not_found.append(sym)
            continue
        days, min_days, can_remove, remaining = _hold_status(entry)
        if not force and not can_remove:
            cat = entry.get("category", DEFAULT_CATEGORY)
            blocked.append((sym, cat, remaining, days))
        else:
            removed.append(sym)

    if blocked:
        print("⚠️  最短観察期間未達のため削除をブロックしました:\n")
        for sym, cat, remaining, days in blocked:
            held = f"{days}日経過" if days is not None else "追加日不明"
            print(f"  {sym} [{cat}] — あと{remaining}日必要 ({held})")
        print("\n強制削除する場合は --force を付けてください。")

    if removed:
        entries = [e for e in entries if e["symbol"] not in removed]
        _save(name, entries)
        print(f"'{name}' から {len(removed)} 銘柄を削除しました: {', '.join(removed)}")
        for s in removed:
            print_suggestions(symbol=s, context_summary=f"ウォッチリスト削除: {s}")

    if not_found:
        print(f"該当なし: {', '.join(not_found)}")


def main():
    args = sys.argv[1:]

    if not args or args[0] == "list":
        cmd_list()
    elif args[0] == "show" and len(args) >= 2:
        cmd_show(args[1])
    elif args[0] == "add" and len(args) >= 3:
        # parse --category flag
        category = DEFAULT_CATEGORY
        symbols = []
        i = 2
        while i < len(args):
            if args[i] == "--category" and i + 1 < len(args):
                category = args[i + 1]
                i += 2
            else:
                symbols.append(args[i])
                i += 1
        cmd_add(args[1], symbols, category)
    elif args[0] == "export" and len(args) >= 2:
        cmd_export(args[1])
    elif args[0] == "remove" and len(args) >= 3:
        force = "--force" in args
        symbols = [a for a in args[2:] if a != "--force"]
        cmd_remove(args[1], symbols, force=force)
    else:
        print("Usage:")
        print("  manage_watchlist.py list")
        print("  manage_watchlist.py show <name>")
        print("  manage_watchlist.py add <name> <symbol1> [symbol2] ... [--category short|medium|testa|long]")
        print("  manage_watchlist.py remove <name> <symbol1> [symbol2] ... [--force]")
        print("  manage_watchlist.py export <name>")
        print()
        print("カテゴリ別最短観察期間:")
        for cat, days in MIN_HOLD_DAYS.items():
            print(f"  {cat:<8} {days}日")


if __name__ == "__main__":
    main()
