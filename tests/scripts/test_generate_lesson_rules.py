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
