import json

from scripts import generate_lesson_rules


def _write_mixed_notes(notes_dir):
    notes = [
        {
            "source": "report-bridge-daytrade",
            "trigger": "改善ルール: 損切りは5%以内をルール化する",
        },
        {
            "source": "simulator",
            "trigger": "改善ルール: 利確は10%以内をルール化する",
        },
        {
            "source": "manual",
            "trigger": "改善ルール: 1銘柄は20%以内に制限する",
        },
    ]
    (notes_dir / "2026-08-28_ALL_lesson.json").write_text(
        json.dumps(notes, ensure_ascii=False), encoding="utf-8"
    )


def _generate(monkeypatch, tmp_path, *, include_report_bridge=False):
    notes_dir = tmp_path / "notes"
    notes_dir.mkdir()
    output = tmp_path / "lesson_rules.json"
    _write_mixed_notes(notes_dir)
    monkeypatch.setattr(generate_lesson_rules, "NOTES_DIR", notes_dir)
    monkeypatch.setattr(generate_lesson_rules, "OUTPUT", output)

    generate_lesson_rules.main(include_report_bridge=include_report_bridge)
    return json.loads(output.read_text(encoding="utf-8"))


def test_report_bridge_notes_are_excluded_by_default(monkeypatch, tmp_path):
    result = _generate(monkeypatch, tmp_path)
    prompt = result["prompt_context"]

    assert "損切りは5%以内" not in prompt
    assert "利確は10%以内" in prompt
    assert "1銘柄は20%以内" in prompt


def test_legacy_mode_can_include_report_bridge_notes(monkeypatch, tmp_path):
    result = _generate(monkeypatch, tmp_path, include_report_bridge=True)

    assert "損切りは5%以内" in result["prompt_context"]


def _generate_notes(monkeypatch, tmp_path, files, *, include_report_bridge=False):
    notes_dir = tmp_path / "notes"
    notes_dir.mkdir()
    output = tmp_path / "lesson_rules.json"
    for name, notes in files.items():
        (notes_dir / name).write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(generate_lesson_rules, "NOTES_DIR", notes_dir)
    monkeypatch.setattr(generate_lesson_rules, "OUTPUT", output)
    generate_lesson_rules.main(include_report_bridge=include_report_bridge)
    return json.loads(output.read_text(encoding="utf-8"))


def test_provenance_keeps_untruncated_trigger_action_source_and_date(monkeypatch, tmp_path):
    long_trigger = "改善ルール: 損切りは5%以内をルール化する。" + "含み損を放置せず機械的に実行する" * 6
    assert len(long_trigger) > 60
    result = _generate_notes(monkeypatch, tmp_path, {
        "2026-10-05_ALL_lesson.json": [{
            "source": "simulator-bridge-daytrade",
            "trigger": long_trigger,
            "expected_action": "即座に成行で損切りする",
            "date": "2026-10-04",
        }],
        "2026-10-06_ALL_lesson.json": [{
            "source": "manual",
            "trigger": "改善ルール: 1銘柄は20%以内に制限する",
        }],
    })

    assert result["provenance_version"] == 1
    exit_theme = result["themes"]["exit"]
    rule = exit_theme["proposals"][0]
    assert rule.endswith("...") and len(rule) == 63
    assert exit_theme["provenance"][rule] == [{
        "source": "simulator-bridge-daytrade",
        "date": "2026-10-04",
        "trigger": long_trigger,
        "expected_action": "即座に成行で損切りする",
        "note_file": "2026-10-05_ALL_lesson.json",
    }]
    # date / expected_action が無い note はファイル名の日付と空文字で埋める
    risk_theme = result["themes"]["risk"]
    entry = risk_theme["provenance"]["1銘柄は20%以内に制限する"][0]
    assert entry["date"] == "2026-10-06"
    assert entry["expected_action"] == ""
    assert entry["source"] == "manual"
    for theme in result["themes"].values():
        assert list(theme["provenance"]) == theme["proposals"]


def test_dedup_merges_provenance_entries_of_same_rule(monkeypatch, tmp_path):
    trigger = "改善ルール: 損切りは5%以内をルール化する"
    result = _generate_notes(monkeypatch, tmp_path, {
        "2026-10-05_ALL_lesson.json": [
            {"source": "simulator-bridge", "trigger": trigger, "expected_action": "A"}],
        "2026-10-06_ALL_lesson.json": [
            {"source": "manual", "trigger": trigger, "expected_action": "B"}],
    })

    exit_theme = result["themes"]["exit"]
    assert exit_theme["proposals"] == ["損切りは5%以内をルール化する"]
    entries = exit_theme["provenance"]["損切りは5%以内をルール化する"]
    # 新しいファイルが先に処理される
    assert [(e["source"], e["expected_action"], e["note_file"]) for e in entries] == [
        ("manual", "B", "2026-10-06_ALL_lesson.json"),
        ("simulator-bridge", "A", "2026-10-05_ALL_lesson.json"),
    ]


def test_report_bridge_excluded_from_provenance_by_default(monkeypatch, tmp_path):
    result = _generate(monkeypatch, tmp_path)

    all_sources = {
        e["source"]
        for theme in result["themes"].values()
        for entries in theme["provenance"].values()
        for e in entries
    }
    assert all_sources == {"simulator", "manual"}
    assert "損切りは5%以内をルール化する" not in {
        r for theme in result["themes"].values() for r in theme["provenance"]}


def test_excluded_report_bridge_provenance_kept_when_rule_shared(monkeypatch, tmp_path):
    """既定で除外した report-bridge ノートも、外部ノートと同じ提案に畳まれる分は由来に残す。
    残さないと、シミュレーター側がホールド中の report-bridge 行を照合できず同じ提案が注入される。"""
    trigger = "改善ルール: 損切りは5%以内をルール化する"
    result = _generate_notes(monkeypatch, tmp_path, {
        "2026-10-06_ALL_lesson.json": [
            {"source": "report-bridge-daytrade", "trigger": trigger, "expected_action": "held"}],
        "2026-10-05_ALL_lesson.json": [
            {"source": "manual", "trigger": "外部AI意見: 損切りは5%以内をルール化する", "expected_action": "B"}],
    })

    exit_theme = result["themes"]["exit"]
    assert exit_theme["proposals"] == ["損切りは5%以内をルール化する"]
    assert [(e["source"], e["expected_action"]) for e in exit_theme["provenance"]["損切りは5%以内をルール化する"]] == [
        ("report-bridge-daytrade", "held"),
        ("manual", "B"),
    ]
