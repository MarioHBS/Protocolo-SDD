"""Shared reading of a stage's acceptance criteria (spec §5 and `evals.md` lines).

One place for the two shapes the EDD tools read, so the migration, `scaffold` and `doctor`
agree: the §5 heading in English or Portuguese, and an eval line with or without a separator
after the id. The optional EARS form (`WHEN ... THE SYSTEM SHALL ...`) lives inside the text
of a line and needs no parsing of its own.
"""

from __future__ import annotations

import re

# `## 5. Acceptance criteria` or its Portuguese forms, with an optional parenthesized note.
_ACCEPTANCE_TITLE = (r"(?:Acceptance criteria|Crit[eé]rios de aceita[cç][aã]o|"
                     r"Crit[eé]rios de aceite)")
_SECTION = re.compile(
    rf"(?ims)^##\s+5\.\s*{_ACCEPTANCE_TITLE}(?:[ \t]+\([^\n)]*\))?[ \t]*$(.*?)(?=^##\s+6\.|\Z)")

# `- [x] E-001 <sep> text — type|phase|evidence: ...`: the separator is an em dash, an en dash,
# a hyphen, a colon, or just spaces; real projects write all four.
_EVAL_LINE = re.compile(
    r"(?m)^[-*]\s+\[[ x!\-]\]\s+E-?\d+(?:\s*[—–:-]\s+|\s+)(.+?)"
    r"(?:\s+[—–-]\s+(?:type|phase|evidence):.*)?$")

_POINTER = re.compile(r"(?im)^\s*(?:See|Ver)\s+`?evals\.md`?\.?\s*$")


def acceptance_section(text: str) -> re.Match[str] | None:
    """The §5 block of a spec, whatever language its heading is in."""
    return _SECTION.search(text)


def spec_criteria(section: re.Match[str] | None) -> list[str]:
    """Open `- [ ]` criteria listed in a §5 block."""
    if section is None:
        return []
    return re.findall(r"(?m)^[-*]\s+\[\s*\]\s+(.+?)\s*$", section.group(1))


def eval_criteria(evals_text: str) -> list[str]:
    """Criterion text of every `E-NNN` line in an `evals.md`, without its trailing fields."""
    return _EVAL_LINE.findall(evals_text)


def points_to_evals(section: re.Match[str]) -> bool:
    """True once §5 was reduced to the pointer `See evals.md.`"""
    return bool(_POINTER.search(section.group(1)))
