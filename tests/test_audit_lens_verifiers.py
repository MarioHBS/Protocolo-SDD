"""Q-04: the audit.md `Lens` cell may carry number and name; `## Verifiers` in audit-lenses.md."""

from __future__ import annotations

import re
from pathlib import Path

from sdd_cli import _index_checks as ix
from sdd_cli.content import CONTENT_DIR

_SDD = CONTENT_DIR / "sdd"
_AUDIT = (CONTENT_DIR / "agents" / "claude-sdd-audit.md").read_text(encoding="utf-8")
_SKILL = (_SDD / "skills" / "sdd-audit" / "SKILL.md").read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _audit(tmp_path: Path, rows: list[str]) -> Path:
    body = ("# Audit — Stage 001: x\n\n## Round 1 — 2026-12-09\n\n- **Mode:** full\n"
            "- **Verdict:** NOT READY TO LOCK\n\n| Id | Severity | Lens | Where | State | Pointer |\n"
            "|----|----------|------|-------|-------|---------|\n" + "\n".join(rows) + "\n")
    path = tmp_path / "audit.md"
    path.write_text(body, encoding="utf-8")
    return path


def test_both_lens_cell_formats_are_read_the_same(tmp_path):
    bare = _audit(tmp_path, ["| F-01 | BLOCKER | 3 | spec.md §4 | open | x |", "| F-02 | MAJOR | 11 | spec.md §2 | fixed | y |"])
    (tmp_path / "n").mkdir()
    named = _audit(tmp_path / "n",
                   ["| F-01 | BLOCKER | 3 Ambiguity and unmade decisions | spec.md §4 | open | x |",
                    "| F-02 | MAJOR | 11 Anti-regression and neighbours | spec.md §2 | fixed | y |"])
    assert ix._audit_record(bare)["states"] == ix._audit_record(named)["states"] == {
        "F-01": ("BLOCKER", "open"), "F-02": ("MAJOR", "fixed")}


def test_a_project_lens_name_and_an_escaped_pipe_still_parse(tmp_path):
    record = ix._audit_record(_audit(tmp_path, ["| F-01 | MINOR | Payments (extra lens) | spec.md §3 | dismissed | owner said so |",
                                                "| F-02 | MAJOR | 6 Authorization \\| audit trail | spec.md §5 | open | z |"]))
    assert record["states"] == {"F-01": ("MINOR", "dismissed"), "F-02": ("MAJOR", "open")}


def test_the_template_example_row_uses_number_and_name_and_parses():
    template = (_SDD / "templates" / "audit.template.md").read_text(encoding="utf-8")
    assert re.search(r"(?m)^\| F-01 \| BLOCKER \| 3 Ambiguity and unmade decisions \|", template)
    assert "a bare number is still valid" in _flat(template.replace("\n> ", "\n"))
    states = {}
    for finding_id, severity, state in ix._FINDING_RE.findall(template):
        states[finding_id] = (severity, state)
    assert states == {"F-01": ("BLOCKER", "open")}


def test_the_skill_asks_for_number_and_name_and_keeps_the_bare_number_valid():
    text = _flat(_SKILL)
    assert "number and the name" in text and "a bare number from an older `audit.md` stays valid" in text
    assert "lens (number and name)" in text


def test_the_skill_documents_verifiers_as_optional_and_unread_by_the_doctor():
    section = _flat(_SKILL.split("## Project lenses and triggers")[1].split("## After the audit")[0])
    assert "## Verifiers" in section
    assert "(optional)" in section and "the doctor does not read the section" in section
    assert "still does not verify it" in section


def test_the_agent_reads_verifiers_and_names_the_lens():
    text = _flat(_AUDIT)
    assert "## Verifiers" in text and "do not verify it yourself" in text and "by number and name" in text


def test_verifiers_in_audit_lenses_do_not_change_what_the_doctor_reads_as_triggers(tmp_path):
    sdd = tmp_path / ".sdd"
    sdd.mkdir()
    (sdd / "audit-lenses.md").write_text(
        "## Extra lenses\n- Payments: retries.\n\n## Triggers\n- `src/auth/**`\n\n"
        "## Verifiers\n- Production deploy and DNS: the owner, by hand.\n- `not/a/trigger/**`: someone\n",
        encoding="utf-8")
    assert ix.audit_triggers(sdd) == ["src/auth/**"]
