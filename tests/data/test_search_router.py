"""Stage A routing and legacy-contract tests."""

from unittest.mock import patch

import pytest

from src.data.context.auto_context import get_context, get_last_search_trace
from src.data.context.search_router import build_query_plan, resolve_search_mode


@pytest.mark.parametrize(
    ("raw", "requested", "resolved", "reason"),
    [
        ("legacy", "legacy", "legacy", "explicit_legacy"),
        ("shadow", "shadow", "legacy", "stage_not_enabled"),
        ("agentic", "agentic", "legacy", "stage_not_enabled"),
        ("invalid", "invalid", "legacy", "invalid_mode"),
        ("", "legacy", "legacy", "default_legacy"),
    ],
)
def test_stage_a_mode_resolution(raw, requested, resolved, reason):
    assert resolve_search_mode(raw) == (requested, resolved, reason)


def test_query_plan_is_side_effect_free_and_contains_no_hits():
    plan = build_query_plan("7203.Tの前回レポートを調べて")

    assert plan.route == "symbol"
    assert plan.intent == "pure_symbol_history"
    assert 1 <= len(plan.candidate_labels) <= 3
    assert plan.as_dict().keys() == {
        "route",
        "intent",
        "candidate_labels",
        "symbol",
        "date_signals",
        "record_type_signals",
    }
    assert "hits" not in plan.as_dict()
    assert "scores" not in plan.as_dict()
    assert "sufficiency" not in plan.as_dict()


@pytest.mark.parametrize("mode", [None, "legacy", "shadow", "agentic", "invalid"])
def test_all_stage_a_modes_call_legacy_once_and_do_no_agentic_io(monkeypatch, mode):
    if mode is None:
        monkeypatch.delenv("CONTEXT_SEARCH_MODE", raising=False)
    else:
        monkeypatch.setenv("CONTEXT_SEARCH_MODE", mode)

    expected = {"symbol": "AAPL", "context_markdown": "legacy"}
    with patch(
        "src.data.context.auto_context._get_context_legacy",
        return_value=expected,
    ) as legacy:
        assert get_context("AAPLを調べて") == expected

    legacy.assert_called_once_with("AAPLを調べて")
    trace = get_last_search_trace()
    assert trace is not None
    assert trace["resolved_mode"] == "legacy"
    assert trace["counters"] == {
        "legacy_calls": 1,
        "keyword_io": 0,
        "agentic_io": 0,
    }
    if mode == "legacy":
        assert trace["reason"] == "explicit_legacy"
    elif mode in {"shadow", "agentic"}:
        assert trace["reason"] == "stage_not_enabled"


def test_stage_a_preserves_legacy_none_outcome(monkeypatch):
    monkeypatch.setenv("CONTEXT_SEARCH_MODE", "agentic")
    with patch(
        "src.data.context.auto_context._get_context_legacy",
        return_value=None,
    ) as legacy:
        assert get_context("文脈なし") is None

    legacy.assert_called_once_with("文脈なし")
    assert get_last_search_trace()["outcome"] == "empty"


def test_stage_a_preserves_legacy_exception(monkeypatch):
    monkeypatch.setenv("CONTEXT_SEARCH_MODE", "shadow")
    error = RuntimeError("legacy failure")
    with patch(
        "src.data.context.auto_context._get_context_legacy",
        side_effect=error,
    ) as legacy:
        with pytest.raises(RuntimeError, match="legacy failure"):
            get_context("失敗ケース")

    legacy.assert_called_once_with("失敗ケース")
    trace = get_last_search_trace()
    assert trace["outcome"] == "raise"
    assert trace["exception_type"] == "RuntimeError"
    assert trace["reason"] == "stage_not_enabled"


def test_router_exception_falls_back_to_legacy_once(monkeypatch):
    monkeypatch.setenv("CONTEXT_SEARCH_MODE", "agentic")
    expected = {"context_markdown": "legacy"}
    with (
        patch(
            "src.data.context.auto_context.build_query_plan",
            side_effect=ValueError("router failure"),
        ),
        patch(
            "src.data.context.auto_context._get_context_legacy",
            return_value=expected,
        ) as legacy,
    ):
        assert get_context("router failure") == expected

    legacy.assert_called_once_with("router failure")
    trace = get_last_search_trace()
    assert trace["reason"] == "router_error"
    assert trace["query_plan"]["intent"] == "legacy_fallback"
