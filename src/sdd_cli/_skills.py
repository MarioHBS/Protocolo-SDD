"""What the kit's skills are (`sddkit skills`).

The list of skills is read from the skills folder, so a skill the kit adds appears by itself. Three facts are kept
here because no skill file says them: which skills are the phases of the state machine (and the state each one
runs in), which feature switches a skill off, and a short summary of each kit skill. A skill's own `description`
is written for the agent that decides whether to load it (long, full of trigger phrases), so it is a poor summary;
it is only the fallback for a skill this table does not know, and a test fails when a kit skill has no entry.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import _doc_level

# The phases, in lifecycle order: skill -> the constitution state in which it runs.
PHASES = {
    "sdd-init": "INITIALIZING",
    "sdd-decide": "DECIDING",
    "sdd-roadmap": "ROADMAP",
    "sdd-specify": "SPECIFYING",
    "sdd-implement": "IMPLEMENTING",
    "sdd-close": "CLOSING",
}
SUMMARIES = {
    "sdd-init": "Starts a project: ingests your description or TODO file and bootstraps .sdd/",
    "sdd-decide": "The gate: asks the right questions and locks the structural decisions before any code",
    "sdd-roadmap": "Splits the project into stages and fills the canonical stage index",
    "sdd-specify": "Writes the self-contained spec and detailed todo of one stage; audits it before locking",
    "sdd-implement": "Builds the stage from the spec, keeping todo.md honest while the work happens",
    "sdd-close": "Verifies the stage against ground truth, writes the report, points to the next stage",
    "sdd-audit": "Cold audit of a spec before it is locked (full stages), recorded in audit.md",
    "sdd-discover": "Pre-project interview that writes discovery.md and the discovery.json that init imports",
    "sdd-document": "Plans and produces the project's documentation set (only while Documentation is on)",
    "sdd-qa": "Recipe for an independent verifier that checks a stage's evidence and never edits code",
    "sdd-reconcile": "Realigns the indexes (Current state, section 5, roadmap.md) with what is on disk",
    "sdd-track": "Opens, governs and merges parallel tracks worked by separate sessions (only while tracks are on)",
}
# A skill that only applies while a Settings feature is on: skill -> the Settings label.
FEATURE_GATED = {"sdd-document": "Documentation", "sdd-track": "Parallel tracks"}
SUMMARY_WIDTH = 100
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z`])")
_FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---", re.S)


def description_of(text: str) -> str:
    """The `description:` of a SKILL.md front matter (a quoted or plain single-line value); empty when absent."""
    block = _FRONT_MATTER.match(text.replace("\r\n", "\n"))
    if not block:
        return ""
    found = re.search(r"(?m)^description:[ \t]*(.*)$", block.group(1))
    if not found:
        return ""
    value = found.group(1).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    return value


def summary_of(description: str, width: int = SUMMARY_WIDTH) -> str:
    """The first sentence of a description, cut at a word when it is longer than ``width``."""
    first = _SENTENCE_END.split(description.strip(), maxsplit=1)[0].rstrip(".")
    if len(first) <= width:
        return first
    return first[:width].rsplit(" ", 1)[0].rstrip(",;:") + "..."


def feature_state(name: str, constitution: str | None) -> bool | None:
    """Whether the feature a skill depends on is on in this project; ``None`` when it has none or is unknown."""
    label = FEATURE_GATED.get(name)
    if label is None or constitution is None:
        return None
    found = re.search(rf"(?im)^\s*[-*]\s+\*\*{re.escape(label)}:\*\*[ \t]*([^\r\n]*)", constitution)
    if not found or not found.group(1).split():
        return None
    word = found.group(1).split()[0].lower()
    if label == "Documentation":
        return _doc_level.token_enabled(word)
    return word in {"on", "true", "yes"}


def collect(skills_dir: Path, constitution: str | None = None) -> list[dict]:
    """Every skill under ``skills_dir``: phases first, in lifecycle order, then the cross-cutting ones by name."""
    found = []
    for path in sorted(skills_dir.glob("*/SKILL.md")):
        name = path.parent.name
        text = path.read_text(encoding="utf-8", errors="replace")
        found.append({
            "name": name,
            "kind": "phase" if name in PHASES else "cross-cutting",
            "state": PHASES.get(name),
            "summary": SUMMARIES.get(name) or summary_of(description_of(text)),
            "path": path.as_posix(),
            "enabled": feature_state(name, constitution),
        })
    order = list(PHASES)
    return sorted(found, key=lambda s: (0, order.index(s["name"])) if s["name"] in PHASES else (1, s["name"]))
