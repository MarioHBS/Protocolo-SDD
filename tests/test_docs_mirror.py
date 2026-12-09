"""L-03: the decisions document is a generated mirror of `.sdd/decisions/`, regenerated but never over a hand edit."""

from __future__ import annotations

import json
import types
from pathlib import Path

import pytest

from sdd_cli import _adr, _docs_mirror, _docs_plan
from sdd_cli.cli import _doctor_payload, cmd_document

CONSTITUTION = (
    "## Settings\n\n- **Language:** en\n- **Documentation:** {level}\n\n"
    "## Current state\n\n- **State:** IMPLEMENTING\n\n"
    "## 3. Decisions\n\n| ID | Decision | Choice | Record |\n|----|----------|--------|--------|\n"
    "| D-001 | Storage | SQLite | ADR-001 |\n| D-002 | Language | Python | |\n\n"
    "## 7. Project decision conventions\n\n- **Commits:** ask first.\n\n## 8. Other\n"
)


def _project(tmp_path: Path, level: str = "medium") -> Path:
    sdd = tmp_path / ".sdd"
    sdd.mkdir()
    (sdd / "constitution.md").write_text(CONSTITUTION.format(level=level), encoding="utf-8")
    (sdd / ".sdd-manifest.json").write_text(json.dumps({"features": {"documentation": True}}), encoding="utf-8")
    return tmp_path


def _plan(root: Path, depth: str = "medium") -> dict:
    plan = _docs_plan.validate({"depth": depth, "documents": _docs_plan.preset(depth)})
    _docs_plan.save(root, plan)
    return plan


def _mirror_item(plan: dict) -> dict:
    return next(d for d in plan["documents"] if _docs_mirror.is_mirror(d))


def _target(root: Path, plan: dict) -> Path:
    return _docs_plan.resolve(root, plan, _mirror_item(plan))


def _refresh(root: Path, **extra) -> None:
    cmd_document(types.SimpleNamespace(path=str(root), answers=None, resume=False, create_stubs=False,
                                       dry_run=extra.get("dry_run", False), json=False, refresh=True))


def _adr_file(root: Path, title: str) -> None:
    _adr.new_adr(root, title, decision="D-001")


def test_presets_carry_one_mirror_and_comprehensive_numbers_it():
    medium = _docs_plan.preset("medium")
    assert [d["path"] for d in medium if _docs_mirror.is_mirror(d)] == ["decisions.md"]
    comprehensive = _docs_plan.preset("comprehensive")
    assert [d["path"] for d in comprehensive if _docs_mirror.is_mirror(d)] == ["DOC-009-decisions.md"]
    assert not any(_docs_mirror.is_mirror(d) for d in _docs_plan.preset("minimal"))


def test_the_mirror_flag_survives_validation():
    plan = _docs_plan.validate({"depth": "medium", "documents": _docs_plan.preset("medium")})
    assert _mirror_item(plan)["mirror"] == "adr"


def test_stubs_write_the_mirror_with_the_records_and_a_marker(tmp_path):
    root = _project(tmp_path)
    _adr_file(root, "Use SQLite")
    plan = _plan(root)
    _docs_plan.write_stubs(root, plan)
    text = _target(root, plan).read_text(encoding="utf-8")
    assert "sdd:generated adr-mirror sha256=" in text and "ADR-001" in text and "Use SQLite" in text
    assert "../.sdd/decisions/ADR-001" in text  # linked from where the document lives
    assert _docs_mirror.status(root, _target(root, plan)) == "fresh"


def test_refresh_creates_a_missing_mirror_and_follows_new_records(tmp_path, capsys):
    root = _project(tmp_path)
    plan = _plan(root)
    _refresh(root)
    assert _docs_mirror.status(root, _target(root, plan)) == "fresh"
    _adr_file(root, "Use SQLite")
    assert _docs_mirror.status(root, _target(root, plan)) == "stale"
    _refresh(root)
    assert "Use SQLite" in _target(root, plan).read_text(encoding="utf-8")
    assert _docs_mirror.status(root, _target(root, plan)) == "fresh"


def test_refresh_dry_run_writes_nothing(tmp_path):
    root = _project(tmp_path)
    plan = _plan(root)
    _refresh(root, dry_run=True)
    assert not _target(root, plan).exists()


def test_refresh_refuses_a_mirror_written_in_by_hand(tmp_path, capsys):
    root = _project(tmp_path)
    plan = _plan(root)
    _refresh(root)
    target = _target(root, plan)
    edited = target.read_text(encoding="utf-8") + "\nMy own notes about the storage choice.\n"
    target.write_text(edited, encoding="utf-8")
    _adr_file(root, "Use SQLite")
    with pytest.raises(SystemExit) as exit_info:
        _refresh(root)
    assert exit_info.value.code == 1
    assert target.read_text(encoding="utf-8") == edited  # untouched
    assert "refused" in capsys.readouterr().out
    assert _docs_mirror.status(root, target) == "edited"


def test_refresh_never_touches_a_document_without_the_marker(tmp_path):
    root = _project(tmp_path)
    plan = _plan(root)
    target = _target(root, plan)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("# Decisions\n\nWritten by the team.\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        _refresh(root)
    assert target.read_text(encoding="utf-8") == "# Decisions\n\nWritten by the team.\n"


def test_crlf_does_not_make_a_fresh_mirror_look_edited(tmp_path):
    root = _project(tmp_path)
    plan = _plan(root)
    _refresh(root)
    target = _target(root, plan)
    target.write_bytes(target.read_bytes().replace(b"\n", b"\r\n"))
    assert _docs_mirror.status(root, target) == "fresh"


def test_doctor_reports_a_stale_and_an_edited_mirror(tmp_path):
    root = _project(tmp_path)
    plan = _plan(root)
    _refresh(root)
    _adr_file(root, "Use SQLite")
    codes = {f["code"] for f in _doctor_payload(root)["findings"]}
    assert "docs_mirror_stale" in codes
    target = _target(root, plan)
    target.write_text(target.read_text(encoding="utf-8") + "\nnotes\n", encoding="utf-8")
    codes = {f["code"] for f in _doctor_payload(root)["findings"]}
    assert "docs_mirror_edited" in codes and "docs_mirror_stale" not in codes


def test_a_plan_without_a_mirror_says_so(tmp_path, capsys):
    root = _project(tmp_path, "minimal")
    _plan(root, "minimal")
    _refresh(root)
    assert "no decisions mirror" in capsys.readouterr().out


def test_an_old_plan_with_a_handwritten_decisions_document_is_left_alone(tmp_path):
    root = _project(tmp_path)
    old = {"depth": "medium", "documents": [{"path": "decisions.md", "purpose": "ADRs written by hand"}]}
    _docs_plan.save(root, _docs_plan.validate(old))
    (root / "docs").mkdir()
    (root / "docs" / "decisions.md").write_text("# Decisions\n\nhand written\n", encoding="utf-8")
    _refresh(root)  # no mirror in the plan: nothing to do, nothing refused
    assert (root / "docs" / "decisions.md").read_text(encoding="utf-8").endswith("hand written\n")


def test_comprehensive_level_notes_decisions_without_a_record(tmp_path):
    root = _project(tmp_path, "comprehensive")
    notes = {f["code"]: f for f in _doctor_payload(root)["findings"]}
    assert notes["decision_without_adr"]["count"] == 1 and "D-002" in notes["decision_without_adr"]["first"]
    medium = _project(tmp_path / "m", "medium") if (tmp_path / "m").mkdir() is None else None
    assert "decision_without_adr" not in {f["code"] for f in _doctor_payload(medium)["findings"]}
