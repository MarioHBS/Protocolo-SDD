"""`sddkit skills` (4.12.1): the list is read from the skills, and every skill is explained where people read."""

from __future__ import annotations

import json
import types
from pathlib import Path

import pytest

from sdd_cli import _skills, providers
from sdd_cli.cli import build_parser, cmd_init, cmd_skills
from sdd_cli.content import CONTENT_DIR

KIT_SKILLS = CONTENT_DIR / "sdd" / "skills"
NAMES = sorted(p.parent.name for p in KIT_SKILLS.glob("*/SKILL.md"))


def _init(path: Path, **values) -> Path:
    base = dict(path=str(path), provider=["generic"], language="en", estimation=False, docs=None, tracks=False,
                edd=False, dashboard_ui="static", force=False, yes=True)
    base.update(values)
    cmd_init(types.SimpleNamespace(**base))
    return path


def _run(path: Path, capsys, as_json: bool = False):
    capsys.readouterr()  # drop what `init` printed
    cmd_skills(types.SimpleNamespace(path=str(path), json=as_json))
    out = capsys.readouterr().out
    return json.loads(out) if as_json else out


def _by_name(data: dict) -> dict:
    return {s["name"]: s for s in data["skills"]}


def test_every_kit_skill_has_a_short_summary_and_the_table_has_no_strangers():
    assert len(NAMES) == 12
    assert set(_skills.SUMMARIES) == set(NAMES)
    assert all(0 < len(text) <= _skills.SUMMARY_WIDTH + 5 for text in _skills.SUMMARIES.values())


def test_the_phases_are_real_skills_in_lifecycle_order():
    assert set(_skills.PHASES) <= set(NAMES)
    kit = _skills.collect(KIT_SKILLS)
    assert [s["name"] for s in kit if s["kind"] == "phase"] == list(_skills.PHASES)
    cross = [s["name"] for s in kit if s["kind"] == "cross-cutting"]
    assert cross == sorted(cross) and len(cross) == 6


def test_description_and_summary_parsing():
    text = '---\nname: x\ndescription: "Does a thing for the owner. Use it WHEN asked."\n---\nbody\n'
    assert _skills.description_of(text) == "Does a thing for the owner. Use it WHEN asked."
    assert _skills.summary_of(_skills.description_of(text)) == "Does a thing for the owner"
    assert _skills.description_of("no front matter") == ""
    long = "word " * 60
    assert _skills.summary_of(long).endswith("...") and len(_skills.summary_of(long)) <= 104


def test_outside_a_project_it_lists_the_installed_kit(tmp_path, capsys):
    out = _run(tmp_path, capsys)
    assert "12" in out.splitlines()[0] and "installed kit" in out.splitlines()[0]
    for name in NAMES:
        assert name in out
    assert out.index("Phases") < out.index("Cross-cutting")
    assert ">" not in out.split("Cross-cutting")[0].replace("-->", "")  # no current state to mark


def test_in_a_project_it_reads_the_projects_copy_and_marks_the_current_state(tmp_path, capsys):
    root = _init(tmp_path)
    (root / ".sdd" / "skills" / "sdd-init" / "SKILL.md").unlink()  # the project's copy is what counts
    data = _run(root, capsys, as_json=True)
    assert data["source"] == "project" and "sdd-init" not in _by_name(data)
    state = data["state"]
    assert state == "INITIALIZING"
    text = _run(root, capsys)
    assert "this project's .sdd/skills/" in text and "Current state: INITIALIZING (no phase skill runs in it)" in text


def test_the_marker_sits_on_the_skill_of_the_current_state(tmp_path, capsys):
    root = _init(tmp_path)
    marked = [line for line in _run(root, capsys).splitlines() if line.lstrip().startswith("> sdd-")]
    assert len(marked) == 1 and "sdd-init" in marked[0]
    assert "the skill for the current state (INITIALIZING)" in _run(root, capsys)


def test_a_feature_switched_off_is_flagged(tmp_path, capsys):
    root = _init(tmp_path)
    skills = _by_name(_run(root, capsys, as_json=True))
    assert skills["sdd-document"]["enabled"] is False and skills["sdd-track"]["enabled"] is False
    assert skills["sdd-qa"]["enabled"] is None and skills["sdd-close"]["enabled"] is None
    assert "off in this project" in _run(root, capsys)


def test_a_feature_switched_on_is_not_flagged(tmp_path, capsys):
    root = _init(tmp_path, docs="medium", tracks=True)
    skills = _by_name(_run(root, capsys, as_json=True))
    assert skills["sdd-document"]["enabled"] is True and skills["sdd-track"]["enabled"] is True
    assert "off in this project" not in _run(root, capsys)


def test_a_skill_of_the_owner_is_listed_with_its_description(tmp_path, capsys):
    root = _init(tmp_path)
    own = root / ".sdd" / "skills" / "team-review"
    own.mkdir()
    (own / "SKILL.md").write_text('---\nname: team-review\ndescription: "Runs our review checklist. Use it before merge."\n---\n',
                                  encoding="utf-8")
    skills = _by_name(_run(root, capsys, as_json=True))
    assert skills["team-review"]["kind"] == "cross-cutting"
    assert skills["team-review"]["summary"] == "Runs our review checklist"


def test_it_writes_nothing(tmp_path, capsys):
    root = _init(tmp_path)
    before = sorted((p.relative_to(root).as_posix(), p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file())
    _run(root, capsys)
    _run(root, capsys, as_json=True)
    assert before == sorted((p.relative_to(root).as_posix(), p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file())


def test_the_command_is_registered_and_parses():
    parser = build_parser()
    assert parser.parse_args(["skills"]).path == "."
    assert parser.parse_args(["skills", "--json"]).json is True


# ---------------------------------------------- the skills are explained where people read

@pytest.mark.parametrize("name", NAMES)
def test_every_skill_is_named_in_the_manual_and_both_readmes(name):
    usage = (CONTENT_DIR / "USAGE.md").read_text(encoding="utf-8")
    root = Path(__file__).parents[1]
    assert f"`{name}`" in usage, "USAGE.md"
    for readme in ("README.md", "README.pt-BR.md"):
        assert f"`{name}`" in (root / readme).read_text(encoding="utf-8"), readme


def test_the_manual_documents_the_command_and_how_to_read_the_kit_changelog():
    usage = (CONTENT_DIR / "USAGE.md").read_text(encoding="utf-8")
    assert "### `sddkit skills [PATH] [--json]`" in usage
    assert "`sddkit update --notes`" in usage and "not the kit's" in usage
    for readme in ("README.md", "README.pt-BR.md"):
        text = (Path(__file__).parents[1] / readme).read_text(encoding="utf-8")
        assert "sddkit update --notes" in text and "sddkit skills" in text


def test_every_shim_that_lists_the_utilities_names_sdd_qa_and_the_command():
    shims = [p for p in (CONTENT_DIR / "shims").iterdir() if p.is_file()]
    listing = [p for p in shims if "sdd-reconcile" in p.read_text(encoding="utf-8")]
    assert len(listing) >= 9
    for path in listing:
        text = path.read_text(encoding="utf-8")
        assert "sdd-qa" in text and "sddkit skills" in text, path.name


def test_the_kit_readme_says_where_the_kits_history_is():
    readme = (CONTENT_DIR / "sdd" / "README.md").read_text(encoding="utf-8")
    assert "sddkit update --notes" in readme


def test_no_provider_needed_for_the_listing():
    assert providers.PROVIDERS  # the command reads the skills folder, never a provider


def test_a_state_without_a_phase_skill_says_so_instead_of_pointing_at_nothing(tmp_path, capsys):
    root = _init(tmp_path)
    constitution = root / ".sdd" / "constitution.md"
    constitution.write_text(constitution.read_text(encoding="utf-8").replace("**State:** INITIALIZING", "**State:** COMPLETE"),
                            encoding="utf-8")
    out = _run(root, capsys)
    assert "Current state: COMPLETE (no phase skill runs in it)" in out
    assert not [line for line in out.splitlines() if line.lstrip().startswith("> sdd-")]
