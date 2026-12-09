"""Q-01 to Q-03: the `sdd-qa` recipe. It is text, so the tests pin what the text must say."""

from __future__ import annotations

import re
import types
from pathlib import Path

import pytest

from sdd_cli import providers
from sdd_cli.cli import cmd_init
from sdd_cli.content import CONTENT_DIR

_SDD = CONTENT_DIR / "sdd"
SKILL = (_SDD / "skills" / "sdd-qa" / "SKILL.md").read_text(encoding="utf-8")


def _section(title: str) -> str:
    found = re.search(rf"(?ms)^## {re.escape(title)}\n(.*?)(?=^## |\Z)", SKILL)
    assert found, f"missing section: {title}"
    return found.group(1)


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def test_skill_is_a_cross_cutting_utility_with_front_matter():
    assert SKILL.startswith("---\nname: sdd-qa\n")
    head = SKILL.split("---")[1]
    assert "description:" in head and "never edits code" in head


@pytest.mark.parametrize("point", ["Role", "Inputs", "Tool permission", "Output", "Reuse or build", "Inline fallback"])
def test_the_contract_has_its_six_points_in_order(point):
    contract = _section("The contract")
    assert re.search(rf"(?m)^\d\. \*\*{re.escape(point)}\.\*\*", contract), point
    numbers = re.findall(r"(?m)^(\d)\. \*\*", contract)
    assert numbers == ["1", "2", "3", "4", "5", "6"]


def test_role_never_implements_and_permission_never_writes_source():
    contract = _flat(_section("The contract"))
    assert "Never implement" in contract and "No write access to source" in contract


def test_output_has_the_three_values_and_never_rounds_up():
    contract = _flat(_section("The contract"))
    for value in ("confirmed", "refuted", "not verifiable"):
        assert f"`{value}`" in contract
    assert "never rounded up" in contract


def test_inline_fallback_does_not_invent_a_format():
    contract = _flat(_section("The contract"))
    assert "inline" in contract and "Never invent a format" in contract


def test_mechanism_questions_come_in_order_and_do_not_call_a_shell_read_only():  # Q-03
    text = _section("Which mechanism")
    assert text.index("deterministic") < text.index("judgement") < text.index("guarantee")
    for kind in ("script", "hook", "skill", "agent"):
        assert kind in text
    assert "can write; do not describe it as read-only" in _flat(text)


def test_delegation_puts_scope_and_ceiling_in_the_request_without_promising_a_limit():  # Q-03
    text = _flat(_section("Delegating costs tokens"))
    assert "scope" in text and "ceiling" in text and "not a limit the provider" in text
    assert "directly" in text  # small volume: search, do not delegate


def test_specialisation_is_by_tool_and_checks_the_native_equivalent_first():  # Q-02
    text = _flat(_section("Specialising: by tool, not by taxonomy"))
    assert "Unit and integration tests need none" in text
    for kind in ("Browser", "Performance", "Security", "Accessibility"):
        assert kind in text
    assert "already offers an equivalent" in text
    assert "does not mention accessibility does not get" in text  # the trigger is the project's own record


def test_light_stage_may_skip_the_persona():
    assert "light" in _section("Weight") and "inline" in _section("Weight")


def test_sdd_close_points_to_the_skill_and_a_refuted_criterion_reopens_the_stage():
    close = (_SDD / "skills" / "sdd-close" / "SKILL.md").read_text(encoding="utf-8")
    assert "`sdd-qa`" in close and "`refuted`" in close and "IMPLEMENTING" in close


def test_the_kit_readme_lists_the_skill_as_cross_cutting():
    readme = (_SDD / "README.md").read_text(encoding="utf-8")
    assert "- `sdd-qa`" in readme and "Six skills are **cross-cutting" in readme


def test_the_kit_ships_no_agent_file_for_it():
    assert not list((CONTENT_DIR / "agents").glob("*qa*"))
    assert all("qa" not in p.agent_source for p in providers.PROVIDERS)


def test_init_installs_the_skill_and_a_provider_without_agents_installs_no_persona(tmp_path):
    cmd_init(types.SimpleNamespace(path=str(tmp_path), provider=["generic"], language="en", estimation=False,
                                   docs=None, tracks=False, edd=False, dashboard_ui="static", force=False, yes=True))
    assert (tmp_path / ".sdd" / "skills" / "sdd-qa" / "SKILL.md").is_file()
    assert [p.name for p in Path(tmp_path).rglob("*qa*") if p.is_file()] == []  # no persona file written for the owner
