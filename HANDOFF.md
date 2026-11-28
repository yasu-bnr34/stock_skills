# HANDOFF
<!-- agent-handoff:v1 -->

- 更新日時: 2026-11-28 +09:00（古い「未コミット」記述の消込のみ）
- 更新者: Claude
- 2026-10-22 追記（追記1・2とも `513bf8f`〈2026-10-22 09:12〉でコミット済み・2026-11-28 push 済み。本番の `lesson_rules.json` 再生成は未検証）: `scripts/generate_lesson_rules.py` が `lesson_rules.json` の各テーマに `provenance`（提案→由来ノートの source/date/trigger/expected_action/note_file、切り詰めなし）と `provenance_version: 1` を出力。investment_simulator 側は由来の無い提案を注入しない（fail-closed）。検証: `tests/scripts/test_generate_lesson_rules.py` 5 passed（追加3件は HEAD で FAIL）、全体 3343 passed / 3 skipped（executor 実行・Claude未再実行）。バックアップ `*.bak-20261022_065137`。残: 本番の lesson_rules.json は再生成されるまで由来なし＝注入0件。別writer `investment_bridge/bridges/report_to_learnings.py::_update_lesson_rules`（safety mode では動かない）は由来を出さない。10-22 追記2（未コミット）: Codex再レビュー指摘で、既定で除外した report-bridge ノートも、除外しないノートと同じ提案に畳まれる分は provenance に残すよう変更（除外は提案新設の資格だけ。シミュレーター側がホールド行を照合できるように）。tests 6 passed（追加1件は修正前 FAIL）。実ノートは全て report-bridge 由来で出力不変（generator 本体は未実行）。バックアップ `*.bak-20261022_083029`。
- 状態: active
- ブランチ/作業ツリー: main / 既存dirtyは 2026-09-24 に7コミット（0ca5a99..26644c7、2026-11-28 push 済み）へ分割済み。`.mcp.json` 削除は 2026-10-24 にユーザー確認のうえ `604c18b` でコミット済み。`.env.example`（`JQUANTS_REFRESH_TOKEN=` の空欄追加）は 2026-11-28 に `8136c07` でコミット済み。2026-11-28 時点の未コミットは未追跡6件のみ（`.pytest_scratch/` と 10-22 の `.bak` 5件・コミット対象外）。2026-11-28 にユーザーが `fork/main` へ push（`dc918b5..1fa7467`）。pytest: 3件失敗（test_screening_context×2・test_generate_docs staleness、HEADでも同じく失敗）

## 目的

Agentic keyword search計画のStage Aを実装する。現行のlegacyコンテキスト取得結果・例外契約を維持し、検索モード確認と計測情報だけを追加する。

## 完了

- 実装開始前の基準コミットを記録: `185e07adb33c5136c887e334a5f123061101f501`
- `.env.example` と `.claude/rules/development.md` は既存変更として今回の作業範囲から除外。
- Stage Aのlegacyラッパー、検索モード解決、QueryPlan、SearchTraceを実装。
- 新規 `tests/data/test_search_router.py` を追加し、既存auto_contextテストとの互換性を確認。
- 2026-08-18記録: Stage A実装・対象テスト・compileall・API docs stale checkの結果を確定。
- 2026-09-08 push: `fork/main` へ2コミット push（`2a0c6a7` fix(lesson-rules) cp932クラッシュ回避、`d1690c8` feat(context) Stage A）。`fork` は当時 `git@github.com:yasu-bnr34/stock_skills.git`（2026-11-28 時点は `https://github.com/yasu-bnr34/stock_skills.git`）。上流 `origin`（okikusan-public）には push していない。push 後の追加行 secret スキャン = ヒット0。

## 現在作業中

- Stage A実装は完了・push 済み。Stage Bのread-only計測は未着手。
- 担当範囲: `src/data/context/auto_context.py`、新規検索契約/ルーター、関連テスト、HANDOFF。

## 未完了・ブロッカー

- Stage B（読み取り専用Neo4j計測）とStage C（keyword I/O）は未着手。
- （2026-11-28 消込）`.env.example` は `8136c07`、`.claude/rules/development.md` は 2026-09-24 の分割コミットで、どちらもコミット済み。
- 全体回帰は既存dirty変更由来の3失敗を確認済み。Stage A対象とドキュメントcheckは通過。

## 次の一手

1. 既存dirty変更の3失敗を所有者側で整理し、必要なら全体回帰を再実行する。
2. Stage Aゲート確認後、別作業単位としてStage Bのread-only計測へ進む。

## 検証結果

- `python -m pytest tests/data/test_search_router.py tests/data/test_auto_context.py -q` → 153 passed, 1 warning。
- `python -m pytest tests/data/test_search_router.py tests/data/test_auto_context.py -q`（router補強後）→ 154 passed, 1 warning。
- `python scripts/generate_docs.py check --quiet` → passed。
- `python -m compileall -q src/data/context` → passed。
- `python -m pytest tests/ -q` → 3334 passed, 3 skipped, 3 failed。失敗は `test_graph_store_portfolio.py::test_empty_holdings` と `test_screening_context.py` 2件で、今回のStage A変更対象外の既存dirty変更に関連。
- 作業開始時のGit基準: `git rev-parse HEAD` は上記コミット。

## 変更ファイル

- 今回追加: `HANDOFF.md`, `src/data/context/search_contracts.py`, `src/data/context/search_router.py`, `tests/data/test_search_router.py`
- 今回変更: `src/data/context/auto_context.py`, `docs/api-reference.md`
- 既存dirty変更は変更しない。

## 重要な判断・注意点

- Stage Aではkeyword Cypher、Neo4j schema変更、TEI変更、環境ファイル変更を行わない。
- legacyのreturn/raise/empty/swallow挙動を正本とし、新しい包括的な例外握り潰しは追加しない。
- `get_context(user_input)` の公開シグネチャは変更しない。

## 参照

- `C:/Users/CAD server/Documents/cursor/.omx/plans/agentic-keyword-search-stock-skills.md`
- `C:/Users/CAD server/Documents/cursor/.omx/plans/prd-agentic-keyword-search-stock-skills.md`
- `C:/Users/CAD server/Documents/cursor/.omx/plans/test-spec-agentic-keyword-search-stock-skills.md`
- `C:/Users/CAD server/Documents/cursor/.omx/plans/agentic-keyword-search-stage-b-protocol.json`

## 作業開始時点の既存dirtyパス

`.claude/rules/development.md`, `.claude/skills/graph-query/scripts/run_query.py`, `.claude/skills/investment-note/scripts/manage_note.py`, `.claude/skills/market-research/scripts/run_research.py`, `.claude/skills/screen-stocks/scripts/run_screen.py`, `.claude/skills/stock-portfolio/scripts/run_portfolio.py`, `.claude/skills/stock-report/scripts/generate_report.py`, `.claude/skills/stress-test/scripts/run_stress_test.py`, `.claude/skills/watchlist/scripts/manage_watchlist.py`, `.env.example`, `.mcp.json`（削除）, `CLAUDE.md`, `docs/api-reference.md`, `docs/skill-catalog.md`, `scripts/backfill_communities.py`, `scripts/backfill_embeddings.py`, `scripts/backfill_lesson_communities.py`, `scripts/check_graph_sync.py`, `scripts/cleanup_expired_nodes.py`, `scripts/extract_constraints.py`, `scripts/fetch_grok_trending.py`, `scripts/fetch_yahoo_realtime.py`, `scripts/generate_docs.py`, `scripts/generate_lesson_rules.py`, `scripts/get_context.py`, `scripts/init_graph.py`, `scripts/market_dashboard.py`, `scripts/suggest.py`, `src/core/ticker_utils.py`, `src/data/graph_store/__init__.py`, `src/data/graph_store/_common.py`, `src/data/graph_store/portfolio.py`, `src/data/yahoo_client/history.py`, `.claude/rules/watchlist.md`, `scripts/fetch_grok_trending.py.bak_20260708`, `scripts/fetch_yahoo_realtime.py.bak_20260708`, `scripts/generate_lesson_rules.py.bak_20260714_cp932`, `src/data/jquants_client/`。
