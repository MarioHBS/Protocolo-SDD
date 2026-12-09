"""V-02 and V-01 (4.11.0): the EDD parser reads real-project formats, and EARS is just text."""

from __future__ import annotations

import types

import pytest

from sdd_cli import _acceptance
from sdd_cli.cli import cmd_migrate

PT_SPEC = ("**Status:** locked\n\n## 5. Critérios de aceitação\n\n"
           "- [ ] A busca devolve resultados\n- [ ] A exportação gera CSV\n\n## 6. Riscos\n")


def _stage(tmp_path, spec, evals=None, name="001-busca"):
    stage = tmp_path / ".sdd" / "stages" / name
    stage.mkdir(parents=True)
    (stage / "spec.md").write_text(spec, encoding="utf-8")
    if evals is not None:
        (stage / "evals.md").write_text(evals, encoding="utf-8")
    return stage


def _migrate(tmp_path, **more):
    values = {"path": str(tmp_path), "edd_source_of_truth": True, "dry_run": False, "yes": True}
    values.update(more)
    cmd_migrate(types.SimpleNamespace(**values))


@pytest.mark.parametrize("heading", [
    "## 5. Acceptance criteria",
    "## 5. Critérios de aceitação",
    "## 5. Criterios de aceitacao",
    "## 5. Critérios de Aceite",
    "## 5. Critérios de aceitação (verificáveis)",
])
def test_section_is_found_in_either_language(heading):
    section = _acceptance.acceptance_section(f"{heading}\n\n- [ ] X\n\n## 6. Y\n")
    assert section is not None
    assert _acceptance.spec_criteria(section) == ["X"]


def test_section_does_not_match_another_heading():
    assert _acceptance.acceptance_section("## 5. Riscos\n\n- [ ] X\n") is None
    assert _acceptance.acceptance_section("## 4. Acceptance criteria\n\n- [ ] X\n") is None


@pytest.mark.parametrize("line", [
    "- [ ] E-001 — texto — evidence: x",
    "- [ ] E-001 – texto — evidence: x",
    "- [ ] E-001 - texto — evidence: x",
    "- [ ] E-001: texto — evidence: x",
    "- [ ] E-001 texto — evidence: x",
    "- [x] E-001 texto — type: test — phase: close — evidence: x",
    "* [!] E-001 texto",
])
def test_eval_line_separator_is_optional(line):
    assert _acceptance.eval_criteria(line + "\n") == ["texto"]


def test_eval_line_without_an_id_is_not_a_criterion():
    assert _acceptance.eval_criteria("- [ ] texto solto\n") == []


def test_migration_of_the_knn_format_has_no_ambiguity(tmp_path, capsys):
    """Portuguese heading in the spec and `E-NNN texto` (no dash) in the existing evals.md."""
    stage = _stage(tmp_path, PT_SPEC, "# Evals\n\n- [x] E-001 A busca devolve resultados\n"
                   "- [x] E-002 A exportação gera CSV\n")
    _migrate(tmp_path, dry_run=True)
    out = capsys.readouterr().out
    assert "ambiguous" not in out and "001-busca" in out
    _migrate(tmp_path)
    spec = (stage / "spec.md").read_text(encoding="utf-8")
    assert "## 5. Critérios de aceitação\n\nSee `evals.md`." in spec  # the project's heading stays
    assert "Acceptance criteria" not in spec
    _migrate(tmp_path)  # idempotent
    assert "Already migrated" in capsys.readouterr().out


def test_migration_creates_evals_from_a_portuguese_spec(tmp_path):
    stage = _stage(tmp_path, PT_SPEC)
    _migrate(tmp_path)
    evals = (stage / "evals.md").read_text(encoding="utf-8")
    assert "E-001 — A busca devolve resultados" in evals and "E-002" in evals


def test_a_real_disagreement_is_still_ambiguous(tmp_path):
    _stage(tmp_path, PT_SPEC, "- [ ] E-001 outra coisa\n")
    with pytest.raises(SystemExit):
        _migrate(tmp_path)


def test_ears_and_free_prose_coexist_in_one_evals_file(tmp_path, capsys):
    """V-01: the grammar is text inside the line; both forms migrate and parse the same way."""
    spec = ("## 5. Acceptance criteria\n\n- [ ] WHEN a query is empty THE SYSTEM SHALL return no rows\n"
            "- [ ] The build passes without errors\n\n## 6. Risks\n")
    evals = ("- [ ] E-001 — WHEN a query is empty THE SYSTEM SHALL return no rows — type: test — "
             "phase: build — evidence: test_empty_query\n"
             "- [ ] E-002 — The build passes without errors — type: inspection — phase: close — "
             "evidence: CI\n")
    stage = _stage(tmp_path, spec, evals)
    assert _acceptance.eval_criteria(evals) == [
        "WHEN a query is empty THE SYSTEM SHALL return no rows", "The build passes without errors"]
    _migrate(tmp_path)
    assert "ambiguous" not in capsys.readouterr().out
    assert "See `evals.md`." in (stage / "spec.md").read_text(encoding="utf-8")
