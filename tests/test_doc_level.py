"""L-01: the documentation level (off, minimal, medium, comprehensive) in Settings and manifest."""

from __future__ import annotations

import json
import types
from pathlib import Path

import pytest

from sdd_cli import _doc_level, manifest
from sdd_cli.cli import _doctor_payload, _set_documentation_level, cmd_document, cmd_fix

CONSTITUTION = (
    "## Settings\n\n- **Language:** pt-BR\n- **Documentation:** {value}\n\n"
    "## Current state\n\n- **State:** IMPLEMENTING\n\n"
    "## 7. Project decision conventions\n\n- **Commits:** ask first.\n\n"
    "## 8. Other\n"
)


def _project(tmp_path: Path, value: str, manifest_data: dict | None = None, plan_depth: str | None = None) -> Path:
    sdd = tmp_path / ".sdd"
    sdd.mkdir()
    (sdd / "constitution.md").write_text(CONSTITUTION.format(value=value), encoding="utf-8")
    data = manifest_data if manifest_data is not None else {"features": {"documentation": value != "off"}}
    (sdd / ".sdd-manifest.json").write_text(json.dumps(data), encoding="utf-8")
    if plan_depth:
        (sdd / "documentation.json").write_text(json.dumps({"depth": plan_depth}), encoding="utf-8")
    return tmp_path


def _codes(root: Path) -> set[str]:
    return {f["code"] for f in _doctor_payload(root)["findings"]}


def test_levels_and_alias():
    assert _doc_level.normalize("Medium") == "medium"
    assert _doc_level.normalize("complete") == "comprehensive"
    assert _doc_level.normalize("on") is None
    assert _doc_level.token_enabled("minimal") and _doc_level.token_enabled("on")
    assert not _doc_level.token_enabled("off") and not _doc_level.token_enabled("no")


def test_legacy_on_reads_the_plan_depth(tmp_path):
    root = _project(tmp_path, "on", plan_depth="medium")
    assert _doc_level.effective(root, "on") == ("medium", True)


def test_legacy_on_without_plan_is_minimal_and_unconfirmed(tmp_path):
    root = _project(tmp_path, "on")
    assert _doc_level.effective(root, "on") == ("minimal", False)
    assert "documentation_level_unconfirmed" in _codes(root)


def test_legacy_on_with_plan_is_confirmed(tmp_path):
    root = _project(tmp_path, "on", plan_depth="comprehensive")
    assert "documentation_level_unconfirmed" not in _codes(root)


def test_level_in_settings_is_not_a_false_mismatch(tmp_path):
    for level in ("minimal", "medium", "comprehensive", "complete"):
        root = _project(tmp_path / level, level) if (tmp_path / level).mkdir() is None else None
        assert "feature_mismatch" not in _codes(root), level


def test_off_with_manifest_on_still_mismatches(tmp_path):
    root = _project(tmp_path, "off", {"features": {"documentation": True}})
    assert "feature_mismatch" in _codes(root)


def test_level_disagreeing_with_manifest_is_reported(tmp_path):
    root = _project(tmp_path, "medium", {"features": {"documentation": True}, "documentation_level": "minimal"})
    assert "documentation_level_mismatch" in _codes(root)


def test_set_documentation_level_writes_both_places(tmp_path):
    root = _project(tmp_path, "off")
    _set_documentation_level(root, "medium")
    text = (root / ".sdd" / "constitution.md").read_text(encoding="utf-8")
    assert "- **Documentation:** medium\n" in text
    data = manifest.load(root)
    assert data["features"]["documentation"] is True and data["documentation_level"] == "medium"
    _set_documentation_level(root, "off")
    assert manifest.load(root)["features"]["documentation"] is False
    assert "- **Documentation:** off\n" in (root / ".sdd" / "constitution.md").read_text(encoding="utf-8")


def test_rewrite_keeps_crlf_and_trailing_comment():
    text = "- **Documentation:** on (set at install)\r\n- **Other:** x\r\n"
    out = _doc_level.rewrite_settings(text, "medium")
    assert out == "- **Documentation:** medium (set at install)\r\n- **Other:** x\r\n"


def test_sdd_document_records_the_chosen_depth(tmp_path):
    root = _project(tmp_path, "off")
    answers = tmp_path / "answers.json"
    answers.write_text(json.dumps({"depth": "medium", "documents": [{"path": "README.md", "title": "README"}]}),
                       encoding="utf-8")
    cmd_document(types.SimpleNamespace(path=str(root), answers=str(answers), resume=False, create_stubs=False,
                                       dry_run=False, json=False))
    assert "- **Documentation:** medium\n" in (root / ".sdd" / "constitution.md").read_text(encoding="utf-8")
    assert manifest.load(root)["documentation_level"] == "medium"


def test_fix_features_syncs_level_to_manifest(tmp_path):
    root = _project(tmp_path, "comprehensive", {"features": {"documentation": False}})
    with pytest.raises(SystemExit) as repaired:  # exit 1 = something was repaired
        cmd_fix(types.SimpleNamespace(path=str(root), features=True, dry_run=False, json=True, mojibake=False,
                                      links=False, eol=False, manifest=False, gitignore=False, weight=False,
                                      slim=False, yes=True))
    assert repaired.value.code == 1
    data = manifest.load(root)
    assert data["features"]["documentation"] is True and data["documentation_level"] == "comprehensive"
