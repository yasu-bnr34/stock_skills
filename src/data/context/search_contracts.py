"""Contracts used by the staged context-search rollout.

Stage A deliberately keeps these contracts descriptive only.  They do not
perform I/O, build Cypher, rank hits, or decide whether vector retrieval is
needed.
"""

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass(frozen=True)
class QueryPlan:
    """Pre-search intent classification with no retrieval state."""

    route: str
    intent: str
    candidate_labels: tuple[str, ...] = ()
    symbol: Optional[str] = None
    date_signals: tuple[str, ...] = ()
    record_type_signals: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        """Return a trace-safe representation without hits or scores."""
        return {
            "route": self.route,
            "intent": self.intent,
            "candidate_labels": list(self.candidate_labels),
            "symbol": self.symbol,
            "date_signals": list(self.date_signals),
            "record_type_signals": list(self.record_type_signals),
        }


@dataclass
class SearchTrace:
    """Per-invocation routing and legacy measurement data."""

    requested_mode: str
    resolved_mode: str
    reason: str
    query_plan: QueryPlan
    total_ms: float = 0.0
    counters: dict[str, int] = field(
        default_factory=lambda: {
            "legacy_calls": 0,
            "keyword_io": 0,
            "agentic_io": 0,
        }
    )
    outcome: str = "pending"
    exception_type: Optional[str] = None

    def as_dict(self) -> dict[str, Any]:
        """Return a copy suitable for diagnostics and tests."""
        return {
            "requested_mode": self.requested_mode,
            "resolved_mode": self.resolved_mode,
            "reason": self.reason,
            "query_plan": self.query_plan.as_dict(),
            "total_ms": self.total_ms,
            "counters": dict(self.counters),
            "outcome": self.outcome,
            "exception_type": self.exception_type,
        }
