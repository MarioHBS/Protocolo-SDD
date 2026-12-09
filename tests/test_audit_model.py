"""Q-05: the audit agent ships `model: opus`; the owner may choose `inherit`; the kit never overwrites the choice."""

from __future__ import annotations

import json
import types
from pathlib import Path

import pytest
from test_audit import _init_args, _seed_claude, _update

from sdd_cli import _agent_model, manifest
from sdd_cli.cli import _doctor_payload, build_parser, cmd_init
from sdd_cli.content import CONTENT_DIR

KIT_AGENT = CONTENT_DIR / "agents" / "claude-sdd-audit.md"
AGENT_REL = ".claude/agents/sdd-audit.md"


def _codes(root: Path) -> set[str]:
    return {f["code"] for f in _doctor_payload(root)["findings"]}


def _agent(root: Path) -> Path:
    return root / AGENT_REL


def _lf(path: Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def _record(root: Path, text: str) -> None:
    """Put `text` on disk as the installed agent and record its hash, as an earlier kit version would have."""
    _agent(root).parent.mkdir(parents=True, exist_ok=True)
    _agent(root).write_text(text, encoding="utf-8", newline="\n")
    data = json.loads((root / ".sdd" / ".sdd-manifest.json").read_text(encoding="utf-8"))
    data["managed_files"][AGENT_REL] = manifest.hash_file(_agent(root))
    (root / ".sdd" / ".sdd-manifest.json").write_text(json.dumps(data), encoding="utf-8")


# ----------------------------------------------------------- the text helpers

def test_the_kit_agent_declares_opus_in_its_front_matter():
    assert _agent_model.get_model(_lf(KIT_AGENT)) == "opus"
    assert _agent_model.DEFAULT == "opus"


def test_only_the_front_matter_line_counts_not_a_model_in_the_prose():
    text = "---\nname: x\n---\nmodel: sonnet is only prose here\n"
    assert _agent_model.get_model(text) is None
    assert _agent_model.set_model(text, None) == text


@pytest.mark.parametrize("eol", ["\n", "\r\n"])
def test_set_and_strip_keep_the_line_endings(eol):
    text = eol.join(["---", "name: x", "model: opus", "---", "body", ""])
    assert _agent_model.set_model(text, "inherit") == eol.join(["---", "name: x", "model: inherit", "---", "body", ""])
    assert _agent_model.strip_model(text.encode()) == eol.join(["---", "name: x", "---", "body", ""]).encode()


def test_carry_keeps_the_projects_choice_and_never_adds_a_missing_one():
    kit = "---\nname: x\nmodel: opus\n---\nnew body\n"
    assert _agent_model.carry("---\nname: x\nmodel: inherit\n---\nold\n", kit) == kit.replace("opus", "inherit")
    assert _agent_model.carry("---\nname: x\n---\nold\n", kit) == "---\nname: x\n---\nnew body\n"
    assert _agent_model.carry(None, kit) == kit


def test_the_manifest_hash_ignores_the_model_line_only(tmp_path):
    base = tmp_path / "a.md"
    base.write_text("---\nname: x\nmodel: opus\n---\nbody\n", encoding="utf-8")
    other = tmp_path / "b.md"
    other.write_text("---\nname: x\nmodel: inherit\n---\nbody\n", encoding="utf-8")
    none = tmp_path / "c.md"
    none.write_text("---\nname: x\n---\nbody\n", encoding="utf-8")
    edited = tmp_path / "d.md"
    edited.write_text("---\nname: x\nmodel: opus\n---\nbody changed\n", encoding="utf-8")
    assert manifest.hash_file(base) == manifest.hash_file(other) == manifest.hash_file(none)
    assert manifest.hash_file(edited) != manifest.hash_file(base)
    assert manifest.matches_recorded(other, manifest.hash_file(none))  # a recorded hash of the older, model-less file


# ----------------------------------------------------------------------- init

def test_init_installs_opus_by_default_without_a_question(tmp_path):
    cmd_init(_init_args(tmp_path))
    assert _agent_model.get_model(_lf(_agent(tmp_path))) == "opus"
    assert "managed_file_edited" not in _codes(tmp_path) and "audit_agent_model" not in _codes(tmp_path)


def test_init_flag_chooses_inherit_and_the_install_is_not_an_edit(tmp_path):
    args = _init_args(tmp_path)
    args.audit_model = "inherit"
    cmd_init(args)
    assert _agent_model.get_model(_lf(_agent(tmp_path))) == "inherit"
    assert "managed_file_edited" not in _codes(tmp_path)


def test_the_flag_is_parsed_and_validated():
    parser = build_parser()
    assert parser.parse_args(["init", "--audit-model", "inherit"]).audit_model == "inherit"
    assert parser.parse_args(["init"]).audit_model is None
    with pytest.raises(SystemExit):
        parser.parse_args(["init", "--audit-model", "sonnet"])


@pytest.mark.parametrize("answer,expected", [("", "opus"), ("1", "opus"), ("2", "inherit"), ("inherit", "inherit")])
def test_interactive_init_asks_and_records_the_choice(tmp_path, monkeypatch, capsys, answer, expected):
    monkeypatch.setattr("sys.stdin", types.SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda prompt="": answer)
    args = _init_args(tmp_path)
    args.yes, args.docs = False, None
    args.estimation = args.tracks = args.edd = True  # skip the other questions
    cmd_init(args)
    out = capsys.readouterr().out
    assert "Model of the audit agent" in out and "opus" in out and "inherit" in out
    assert _agent_model.get_model(_lf(_agent(tmp_path))) == expected


def test_interactive_init_does_not_ask_when_the_project_already_has_the_agent(tmp_path, monkeypatch, capsys):
    own = _agent(tmp_path)
    own.parent.mkdir(parents=True)
    own.write_text("my own agent\n", encoding="utf-8")
    monkeypatch.setattr("sys.stdin", types.SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda prompt="": "")
    args = _init_args(tmp_path)
    args.yes, args.docs = False, None
    args.estimation = args.tracks = args.edd = True
    cmd_init(args)
    assert "Model of the audit agent" not in capsys.readouterr().out
    assert own.read_text(encoding="utf-8") == "my own agent\n"


# --------------------------------------------------------------------- doctor

def test_choosing_the_model_by_hand_is_not_an_edit(tmp_path):
    cmd_init(_init_args(tmp_path))
    agent = _agent(tmp_path)
    agent.write_text(_agent_model.set_model(_lf(agent), "inherit"), encoding="utf-8", newline="\n")
    assert "managed_file_edited" not in _codes(tmp_path)
    agent.write_text(_agent_model.set_model(_lf(agent), None), encoding="utf-8", newline="\n")
    assert "managed_file_edited" not in _codes(tmp_path)


def test_an_edit_of_anything_else_is_still_an_edit_even_with_a_model_line(tmp_path):
    cmd_init(_init_args(tmp_path))
    agent = _agent(tmp_path)
    agent.write_text(_lf(agent) + "\nmy rule\n", encoding="utf-8", newline="\n")
    assert "managed_file_edited" in _codes(tmp_path)


def test_a_missing_model_line_is_a_note_and_never_changes_the_status(tmp_path):
    cmd_init(_init_args(tmp_path))
    agent = _agent(tmp_path)
    agent.write_text(_agent_model.set_model(_lf(agent), None), encoding="utf-8", newline="\n")
    payload = _doctor_payload(tmp_path)
    note = next(f for f in payload["findings"] if f["code"] == "audit_agent_model")
    assert note["severity"] == "note" and note["path"] == AGENT_REL
    assert payload["status"] == 0
    agent.write_text(_agent_model.set_model(_lf(agent), "opus"), encoding="utf-8", newline="\n")
    assert "audit_agent_model" not in _codes(tmp_path)


def test_an_agent_the_owner_wrote_is_not_judged(tmp_path):
    own = _agent(tmp_path)
    own.parent.mkdir(parents=True)
    own.write_text("---\nname: sdd-audit\n---\nmine\n", encoding="utf-8")
    cmd_init(_init_args(tmp_path))
    assert "audit_agent_model" not in _codes(tmp_path)


# --------------------------------------------------------------------- update

def test_update_adds_a_new_agent_with_the_kit_default_and_says_so(capsys, tmp_path):
    root = _seed_claude(tmp_path, "v4.5.0")
    out = _update(capsys, root)
    assert _agent_model.get_model(_lf(_agent(root))) == "opus"
    assert "model: opus" in out and "inherit" in out


def test_update_never_adds_a_model_line_to_an_agent_that_has_none(capsys, tmp_path):
    root = _seed_claude(tmp_path, "v4.5.0")
    legacy = _agent_model.set_model(_lf(KIT_AGENT), None) + "\nold kit marker\n"
    _record(root, legacy)
    out = _update(capsys, root)
    text = _lf(_agent(root))
    assert "old kit marker" not in text  # the kit's new text arrived
    assert _agent_model.get_model(text) is None  # and no model line came with it
    assert "updated" in out and "audit_agent_model" in _codes(root)


def test_update_keeps_the_model_the_project_chose(capsys, tmp_path):
    root = _seed_claude(tmp_path, "v4.5.0")
    chosen = _agent_model.set_model(_lf(KIT_AGENT), "inherit") + "\nold kit marker\n"
    _record(root, chosen)
    _update(capsys, root)
    text = _lf(_agent(root))
    assert "old kit marker" not in text and _agent_model.get_model(text) == "inherit"
    assert "managed_file_edited" not in _codes(root)


def test_update_leaves_a_current_agent_with_a_chosen_model_alone(capsys, tmp_path):
    root = _seed_claude(tmp_path, "v4.5.0")
    _update(capsys, root)
    agent = _agent(root)
    agent.write_text(_agent_model.set_model(_lf(agent), "inherit"), encoding="utf-8", newline="\n")
    before = agent.read_bytes()
    data = json.loads((root / ".sdd" / ".sdd-manifest.json").read_text(encoding="utf-8"))
    data["kit_version"] = "v4.5.0"
    (root / ".sdd" / ".sdd-manifest.json").write_text(json.dumps(data), encoding="utf-8")
    out = _update(capsys, root)
    assert agent.read_bytes() == before and "preserved(hand-edited)=0" in out


def test_update_dry_run_writes_nothing_for_the_agent(capsys, tmp_path):
    root = _seed_claude(tmp_path, "v4.5.0")
    legacy = _agent_model.set_model(_lf(KIT_AGENT), None) + "\nold kit marker\n"
    _record(root, legacy)
    out = _update(capsys, root, dry_run=True)
    assert "would update" in out and "old kit marker" in _lf(_agent(root))


def test_an_agent_hand_edited_elsewhere_is_still_preserved_on_update(capsys, tmp_path):
    root = _seed_claude(tmp_path, "v4.5.0")
    _record(root, _agent_model.set_model(_lf(KIT_AGENT), "inherit") + "\nold kit marker\n")
    agent = _agent(root)
    agent.write_text(_lf(agent) + "\nmy rule\n", encoding="utf-8", newline="\n")
    out = _update(capsys, root)
    assert "my rule" in _lf(agent) and "preserved(hand-edited)=1" in out


def test_the_audit_skill_says_the_model_is_the_owners_and_how_to_change_it():
    skill = (CONTENT_DIR / "sdd" / "skills" / "sdd-audit" / "SKILL.md").read_text(encoding="utf-8")
    flat = " ".join(skill.split())
    assert "## The model that audits" in skill
    assert "`model: opus`" in flat and "`model: inherit`" in flat and "never as an edit" in flat
