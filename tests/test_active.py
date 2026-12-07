"""`sddkit active`: an opt-in view of the open stages. Only links are ever removed."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from sdd_cli import _active, _hooks, _mojibake, manifest
from sdd_cli.cli import _active_stage_report_state, _doctor_payload, main


def _project(root: Path, *, with_manifest: bool = True) -> Path:
    (root / ".sdd" / "stages").mkdir(parents=True)
    (root / ".sdd" / "constitution.md").write_text(
        "# C\n\n## Current state\n\n- **State:** SPECIFYING\n- **Active stage:** (none)\n", encoding="utf-8")
    if with_manifest:
        manifest.save(root, manifest.build("v4.10.3", "en", [], {}, {}))
    return root


def _stage(root: Path, name: str, *, closed: bool = False, track: str | None = None,
           todo: str = "- [x] a\n- [ ] b\n  - [ ] nested\n") -> Path:
    base = root / ".sdd" / "tracks" / track / "stages" if track else root / ".sdd" / "stages"
    folder = base / name
    folder.mkdir(parents=True)
    (folder / "spec.md").write_text("spec\n", encoding="utf-8")
    (folder / "todo.md").write_text(todo, encoding="utf-8")
    if closed:
        (folder / "report.md").write_text("report\n", encoding="utf-8")
    return folder


def _links(root: Path) -> list[str]:
    folder = root / ".sdd" / "stages" / "_active"
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


def _pointer(root: Path) -> str:
    return (root / ".sdd" / "ACTIVE").read_text(encoding="utf-8")


# ------------------------------------------------------------------ switch

def test_on_records_the_choice_links_and_ignores(tmp_path, capsys):
    root = _project(tmp_path)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    _stage(root, "001-a")
    main(["active", "on", str(root)])
    main(["active", "on", str(root)])
    assert _active.state(root) is True
    assert _links(root) == ["001-a"]
    ignored = (root / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ignored.count("/.sdd/stages/_active/") == 1 and ignored.count("/.sdd/ACTIVE") == 1
    assert "_active" in capsys.readouterr().out


def test_off_removes_the_view_and_keeps_the_stage(tmp_path):
    root = _project(tmp_path)
    stage = _stage(root, "001-a")
    main(["active", "on", str(root)])
    main(["active", "off", str(root)])
    assert _active.state(root) is False
    assert not (root / ".sdd/stages/_active").exists()
    assert not (root / ".sdd/ACTIVE").exists()
    assert sorted(p.name for p in stage.iterdir()) == ["spec.md", "todo.md"]


def test_sync_while_off_writes_nothing(tmp_path, capsys):
    root = _project(tmp_path)
    _stage(root, "001-a")
    main(["active", "sync", str(root)])
    assert not (root / ".sdd/stages/_active").exists()
    assert "active on" in capsys.readouterr().out


def test_on_without_a_manifest_says_how_to_get_one(tmp_path, capsys):
    root = _project(tmp_path, with_manifest=False)
    with pytest.raises(SystemExit):
        main(["active", "on", str(root)])
    assert "sddkit update" in capsys.readouterr().err


# ------------------------------------------------------------------- links

def test_no_open_stage(tmp_path):
    root = _project(tmp_path)
    _stage(root, "001-a", closed=True)
    _active.sync(root)
    assert _links(root) == []
    assert "Stage: none" in _pointer(root) and "Last closed: 001-a" in _pointer(root)


def test_every_open_stage_gets_a_link_including_tracks(tmp_path):
    root = _project(tmp_path)
    _stage(root, "001-a")
    _stage(root, "002-b")
    _stage(root, "003-c", track="visual")
    _stage(root, "004-d", track="_closed")
    _active.sync(root)
    assert _links(root) == ["001-a", "002-b", "visual--003-c"]
    assert (root / ".sdd/stages/_active/visual--003-c/spec.md").read_text(encoding="utf-8") == "spec\n"
    assert "Tasks: 1/2" in _pointer(root)


def test_closing_removes_only_the_link(tmp_path):
    root = _project(tmp_path)
    stage = _stage(root, "001-a")
    _active.sync(root)
    (stage / "report.md").write_text("r\n", encoding="utf-8")
    _active.sync(root)
    assert _links(root) == []
    assert sorted(p.name for p in stage.iterdir()) == ["report.md", "spec.md", "todo.md"]


def test_real_content_is_preserved(tmp_path):
    root = _project(tmp_path)
    _stage(root, "001-a")
    links = root / ".sdd" / "stages" / "_active"
    (links / "001-a").mkdir(parents=True)
    (links / "notes.md").write_text("mine\n", encoding="utf-8")
    (root / ".sdd" / "ACTIVE").write_text("mine too\n", encoding="utf-8")
    result = _active.sync(root)
    _active.remove(root)
    assert (links / "notes.md").read_text(encoding="utf-8") == "mine\n"
    assert _pointer(root) == "mine too\n"
    assert len(result["problems"]) == 2


def test_dangling_link_is_replaced(tmp_path):
    root = _project(tmp_path)
    stage = _stage(root, "001-a")
    _active.sync(root)
    stage.rename(stage.parent / "001-renamed")
    _active.sync(root)
    assert _links(root) == ["001-renamed"]


# ---------------------------------------------------------------- triggers

def _post_edit(root: Path, rel: str) -> str:
    payload = {"cwd": str(root), "tool_input": {"file_path": str(root / rel)}}
    return _hooks.run("post-edit", json.dumps(payload), lambda _: {"findings": []})


def test_post_edit_refreshes_silently_only_when_on(tmp_path, monkeypatch):
    root = _project(tmp_path)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    _stage(root, "001-a")
    assert _post_edit(root, ".sdd/stages/001-a/spec.md") == ""
    assert not (root / ".sdd/stages/_active").exists()
    _active.set_state(root, True)
    assert _post_edit(root, "src/app.py") == ""
    assert _links(root) == []
    assert _post_edit(root, ".sdd/stages/001-a/spec.md") == ""
    assert _links(root) == ["001-a"]


@pytest.mark.parametrize("command", [["context"], ["session", "sync"]])
def test_context_and_session_sync_refresh(tmp_path, command):
    root = _project(tmp_path)
    _active.set_state(root, True)
    _stage(root, "001-a")
    main([*command, str(root)])
    assert _links(root) == ["001-a"]


# ---------------------------------------------------------- recommendation

def _codes(root: Path) -> list[str]:
    return [f["code"] for f in _doctor_payload(root)["findings"]]


def test_recommended_above_one_hundred_stages_until_decided(tmp_path):
    root = _project(tmp_path)
    for number in range(1, 101):
        (root / ".sdd" / "stages" / f"{number:03d}-s").mkdir()
    assert "active_view_recommended" not in _codes(root)
    (root / ".sdd" / "stages" / "101-s").mkdir()
    assert "active_view_recommended" in _codes(root)
    _active.set_state(root, False)
    assert "active_view_recommended" not in _codes(root)
    _active.set_state(root, True)
    assert "active_view_recommended" not in _codes(root)


# ------------------------------------------------------------- no doubling

def test_scans_read_an_open_stage_once(tmp_path, capsys):
    root = _project(tmp_path)
    stage = _stage(root, "001-a")
    (stage / "spec.md").write_text("DEC-7 funÃ§Ã£o\n", encoding="utf-8")
    _active.sync(root)
    assert len(_mojibake.scan_tree(root / ".sdd")) == 1
    capsys.readouterr()
    main(["impact", "DEC-7", str(root), "--json"])
    assert [h["path"] for h in json.loads(capsys.readouterr().out)["impacts"]] == [".sdd/stages/001-a/spec.md"]
    with pytest.raises(SystemExit):  # a dry run with something to repair exits 1
        main(["fix", str(root), "--dry-run"])
    assert "_active" not in capsys.readouterr().out


def test_empty_links_folder_is_not_an_open_stage(tmp_path):
    root = _project(tmp_path)
    _stage(root, "001-a", closed=True)
    _active.sync(root)
    assert _active_stage_report_state(root) == "closed"
