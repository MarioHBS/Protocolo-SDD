"""Documentation level (L-01): ``off``, ``minimal``, ``medium`` or ``comprehensive``.

The constitution Settings line and the manifest used to hold an on/off switch while the depth lived only in
``.sdd/documentation.json``. One vocabulary now serves both: this module is the single reader of it, so the
CLI, ``doctor`` and ``fix`` never disagree about what ``medium`` means.

``features.documentation`` stays a boolean in the manifest (any level but ``off`` is ``true``) so older readers
keep working; the level has its own manifest field, ``documentation_level``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

LEVELS = ("off", "minimal", "medium", "comprehensive")
ALIASES = {"complete": "comprehensive"}
_LEGACY_ON = {"on", "true", "yes"}
_LEGACY_OFF = {"false", "no"}
SETTINGS_LABEL = "Documentation"
_LINE_RE = re.compile(rf"(?im)^(\s*[-*]\s+\*\*{SETTINGS_LABEL}:\*\*[ \t]*)([^\r\n]*)")


def normalize(value: str | None) -> str | None:
    """A level for a user-typed word, or ``None`` when the word is not a level (the legacy ``on`` included)."""
    word = (value or "").strip().lower()
    word = ALIASES.get(word, word)
    return word if word in LEVELS else None


def token_enabled(token: str | None) -> bool:
    """Whether a Settings word turns documentation on: a level other than ``off``, or the legacy ``on``."""
    word = (token or "").strip().lower()
    level = normalize(word)
    if level is not None:
        return level != "off"
    return word in _LEGACY_ON


def token_known(token: str | None) -> bool:
    word = (token or "").strip().lower()
    return normalize(word) is not None or word in _LEGACY_ON | _LEGACY_OFF


def settings_token(constitution_text: str) -> str | None:
    """The first word of the ``Documentation`` Settings line, lowercased; ``None`` when there is no line."""
    found = _LINE_RE.search(constitution_text)
    if not found:
        return None
    words = found.group(2).split()
    return words[0].lower() if words else None


def plan_depth(root: Path) -> str | None:
    """The depth recorded by ``sdd document``, or ``None`` when there is no valid plan."""
    path = root / ".sdd" / "documentation.json"
    try:
        depth = json.loads(path.read_text(encoding="utf-8")).get("depth")
    except (OSError, ValueError, AttributeError):
        return None
    return normalize(depth) if isinstance(depth, str) else None


def effective(root: Path, token: str | None) -> tuple[str, bool]:
    """``(level, confirmed)`` for a Settings word.

    A level word is read as it is. The legacy ``on`` reads the depth from ``documentation.json`` when there is
    one (confirmed) and is ``minimal`` otherwise (not confirmed: the owner has not chosen). ``off`` is ``off``.
    """
    level = normalize(token)
    if level is not None:
        return level, True
    if (token or "").strip().lower() in _LEGACY_ON:
        depth = plan_depth(root)
        if depth and depth != "off":
            return depth, True
        return "minimal", False
    return "off", True


def rewrite_settings(text: str, level: str) -> str:
    """The constitution text with the ``Documentation`` Settings line set to ``level``.

    Only the first word of the value is replaced, so a trailing comment the owner wrote stays.
    """
    def swap(match: re.Match) -> str:
        words = match.group(2).split(None, 1)
        tail = f" {words[1]}" if len(words) > 1 else ""
        return f"{match.group(1)}{level}{tail}"

    return _LINE_RE.sub(swap, text, count=1)
