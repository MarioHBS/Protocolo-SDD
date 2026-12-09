"""L-02: `sdd init --docs LEVEL`, the interactive level question and `documentation_level` in discovery."""

from __future__ import annotations

import json
import types
from pathlib import Path

import pytest

from sdd_cli import manifest
from sdd_cli.cli import _doctor_payload, build_parser, cmd_init


def _args(path: Path, **values) -> types.SimpleNamespace:
    base = {"path": str(path), "provider": ["generic"], "language": "en", "estimation": False, "docs": None,
            "tracks": False, "edd": False, "dashboard_ui": "static", "force": False, "yes": True}
    base.update(values)
    return types.SimpleNamespace(**base)


def _settings(root: Path) -> str:
    text = (root / ".sdd" / "constitution.md").read_text(encoding="utf-8")
    return next(line for line in text.splitlines() if line.startswith("- **Documentation:**"))


def _discovery(tmp_path: Path, features: dict, **extra) -> Path:
    data = {
        "schema_version": "sdd-discovery/v1",
        "project": {"name": "Atlas", "language": "en"},
        "vision": {"what_it_is": "An atlas", "who_it_is_for": "Researchers", "definition_of_done": "Search works"},
        "features": features, "decisions": [], "open_questions": [], "backlog": [],
        "stages": [{"slug": "search", "title": "Search", "origin": "escopo-original", "tasks": ["x"]}],
    }
    data.update(extra)
    out = tmp_path / "discovery.json"
    out.write_text(json.dumps(data), encoding="utf-8")
    return out


@pytest.mark.parametrize("flag,expected", [("comprehensive", "comprehensive"), ("medium", "medium"),
                                           ("complete", "comprehensive"), (True, "minimal"), ("off", "off")])
def test_docs_flag_records_the_level(tmp_path, flag, expected):
    cmd_init(_args(tmp_path, docs=flag))
    assert _settings(tmp_path) == f"- **Documentation:** {expected}"
    data = manifest.load(tmp_path)
    assert data["documentation_level"] == expected
    assert data["features"]["documentation"] is (expected != "off")


def test_no_flag_is_off(tmp_path):
    cmd_init(_args(tmp_path))
    assert _settings(tmp_path) == "- **Documentation:** off"
    assert manifest.load(tmp_path)["features"]["documentation"] is False


def test_docs_flag_parses_with_and_without_a_value():
    parser = build_parser()
    assert parser.parse_args(["init", "--docs"]).docs == "minimal"
    assert parser.parse_args(["init", "--docs", "medium"]).docs == "medium"
    assert parser.parse_args(["init", "--docs", "complete"]).docs == "comprehensive"
    assert parser.parse_args(["init"]).docs is None
    with pytest.raises(SystemExit):
        parser.parse_args(["init", "--docs", "huge"])


def test_a_fresh_init_with_a_level_has_no_doctor_mismatch(tmp_path):
    cmd_init(_args(tmp_path, docs="medium"))
    codes = {f["code"] for f in _doctor_payload(tmp_path)["findings"]}
    assert "feature_mismatch" not in codes and "documentation_level_mismatch" not in codes


def test_interactive_question_offers_four_levels_and_records_the_choice(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", types.SimpleNamespace(isatty=lambda: True))
    answers = iter(["n", "3", "n"])  # estimation, documentation level (medium), tracks
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    monkeypatch.setattr("sdd_cli._docs_plan.Console.confirm", lambda self, *a, **k: False)
    cmd_init(_args(tmp_path, yes=False))
    out = capsys.readouterr().out
    assert all(level in out for level in ("off", "minimal", "medium", "comprehensive")) and "recommended" in out
    assert _settings(tmp_path) == "- **Documentation:** medium"


def test_discovery_level_is_imported(tmp_path):
    source = _discovery(tmp_path, {"documentation": True}, documentation_level="medium")
    cmd_init(_args(tmp_path, discovery=str(source)))
    assert _settings(tmp_path) == "- **Documentation:** medium"
    assert manifest.load(tmp_path)["documentation_level"] == "medium"


def test_discovery_level_without_the_boolean_is_imported(tmp_path):
    source = _discovery(tmp_path, {}, documentation_level="comprehensive")
    cmd_init(_args(tmp_path, discovery=str(source)))
    assert _settings(tmp_path) == "- **Documentation:** comprehensive"
    assert manifest.load(tmp_path)["features"]["documentation"] is True


def test_old_discovery_with_only_the_boolean_imports_as_a_level_to_confirm(tmp_path):
    source = _discovery(tmp_path, {"documentation": True})
    cmd_init(_args(tmp_path, discovery=str(source)))
    assert _settings(tmp_path) == "- **Documentation:** on"
    codes = {f["code"] for f in _doctor_payload(tmp_path)["findings"]}
    assert "documentation_level_unconfirmed" in codes


@pytest.mark.parametrize("features,level", [({"documentation": False}, "medium"), ({"documentation": True}, "off")])
def test_contradiction_between_level_and_boolean_names_both_fields(tmp_path, capsys, features, level):
    source = _discovery(tmp_path, features, documentation_level=level)
    with pytest.raises(SystemExit):
        cmd_init(_args(tmp_path, discovery=str(source)))
    err = capsys.readouterr().err
    assert "documentation_level" in err and "features.documentation" in err


def test_invalid_level_is_rejected(tmp_path, capsys):
    source = _discovery(tmp_path, {}, documentation_level="huge")
    with pytest.raises(SystemExit):
        cmd_init(_args(tmp_path, discovery=str(source)))
    assert "documentation_level" in capsys.readouterr().err
