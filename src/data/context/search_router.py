"""Stage A search-mode resolution and side-effect-free intent planning."""

import re
from typing import Optional

from src.core.ticker_utils import extract_symbol

from .search_contracts import QueryPlan

SUPPORTED_MODES = frozenset({"legacy", "shadow", "agentic"})
DEFAULT_MODE = "legacy"

_HISTORY_TERMS = re.compile(r"(前回|以前|過去|履歴|推移|記録|調べた|レポート)")
_SEMANTIC_TERMS = re.compile(
    r"(なぜ|どう|理由|関連|似た|意味|見通し|ニュース|深掘り|テーマ|分析)"
)
_DATE_TERMS = re.compile(r"(今日|昨日|直近|最近|今週|今月|[0-9]{4}[-/]?[0-9]{1,2})")
_RECORD_TYPE_TERMS = re.compile(r"(レポート|リサーチ|メモ|取引|売買|スクリーニング)")


def resolve_search_mode(raw_mode: Optional[str]) -> tuple[str, str, str]:
    """Resolve the configured mode for Stage A.

    The returned tuple is ``(requested_mode, resolved_mode, reason)``.  Stage A
    intentionally routes every supported non-legacy mode to legacy.
    """
    requested = (raw_mode or "").strip().lower()
    if requested == "legacy":
        return requested, "legacy", "explicit_legacy"
    if requested in {"shadow", "agentic"}:
        return requested, "legacy", "stage_not_enabled"
    if requested:
        return requested, "legacy", "invalid_mode"
    return "legacy", "legacy", "default_legacy"


def build_query_plan(user_input: str) -> QueryPlan:
    """Classify intent without graph, embedding, or other external I/O."""
    text = user_input or ""
    symbol = extract_symbol(text)
    date_signals = tuple(_DATE_TERMS.findall(text))
    record_type_signals = tuple(_RECORD_TYPE_TERMS.findall(text))

    if re.search(r"(相場|市況|マーケット|market)", text, re.IGNORECASE):
        return QueryPlan(
            route="market",
            intent="market_context",
            candidate_labels=("MarketContext",),
            symbol=symbol,
            date_signals=date_signals,
            record_type_signals=record_type_signals,
        )

    if re.search(r"(PF|ポートフォリオ|portfolio)", text, re.IGNORECASE):
        return QueryPlan(
            route="portfolio",
            intent="portfolio_context",
            candidate_labels=("Trade", "HealthCheck"),
            symbol=symbol,
            date_signals=date_signals,
            record_type_signals=record_type_signals,
        )

    if symbol:
        semantic = bool(_SEMANTIC_TERMS.search(text))
        history = bool(_HISTORY_TERMS.search(text))
        intent = "mixed_semantic" if semantic else (
            "pure_symbol_history" if history else "symbol_context"
        )
        labels = ("Report", "Research") if semantic else ("Report",)
        return QueryPlan(
            route="symbol",
            intent=intent,
            candidate_labels=labels,
            symbol=symbol,
            date_signals=date_signals,
            record_type_signals=record_type_signals,
        )

    return QueryPlan(
        route="generic",
        intent="generic_semantic",
        candidate_labels=("Note", "Research"),
        date_signals=date_signals,
        record_type_signals=record_type_signals,
    )
