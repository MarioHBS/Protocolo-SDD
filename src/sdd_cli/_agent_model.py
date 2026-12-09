"""The `model:` line of a provider agent's front matter (Q-05).

The audit agent decides whether a spec may be locked, so which model runs it is the project owner's choice:
the kit ships ``model: opus``, ``sddkit init`` asks whether to keep it or write ``inherit``, and nothing the
kit does afterwards (``update``, ``fix``, ``doctor``) may add, remove or overwrite that line.

Everything here works on the front matter only (the block between the first two ``---`` lines), so a
``model:`` line in the agent's prose is never touched.
"""

from __future__ import annotations

import re

MODELS = ("opus", "inherit")
DEFAULT = "opus"
_LINE = re.compile(r"(?m)^model:[ \t]*([^\r\n]*?)[ \t]*(\r?\n|\Z)")


def _split(text: str) -> tuple[str, str, str] | None:
    """``(head, front_matter, rest)`` where front matter is the lines between the first two ``---``; ``None`` if none."""
    if not (text.startswith("---\n") or text.startswith("---\r\n")):
        return None
    close = re.search(r"(?m)^---[ \t]*\r?$", text[3:])
    if not close:
        return None
    start = 3 + close.start()
    first_break = text.index("\n") + 1
    return text[:first_break], text[first_break:start], text[start:]


def get_model(text: str) -> str | None:
    """The value of the front matter's ``model:`` line, or ``None`` when there is none."""
    parts = _split(text)
    if not parts:
        return None
    found = _LINE.search(parts[1])
    return found.group(1) if found else None


def set_model(text: str, value: str | None) -> str:
    """The text with the front matter's ``model:`` line set to ``value``, or removed when ``value`` is ``None``.

    A line that is absent is added as the last front matter line; a text with no front matter is returned as is.
    """
    parts = _split(text)
    if not parts:
        return text
    head, front, rest = parts
    newline = "\r\n" if "\r\n" in head else "\n"
    if _LINE.search(front):
        front = _LINE.sub(lambda m: (f"model: {value}{m.group(2)}" if value is not None else ""), front, count=1)
    elif value is not None:
        if front and not front.endswith("\n"):
            front += newline
        front += f"model: {value}{newline}"
    return head + front + rest


def strip_model(data: bytes) -> bytes:
    """``data`` without the front matter's ``model:`` line (what the manifest hashes, so the choice is not an edit)."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    return set_model(text, None).encode("utf-8") if get_model(text) is not None else data


def carry(installed: str | None, kit: str) -> str:
    """The kit's text for an update, with the project's choice of model kept.

    ``installed`` is what is on disk now (``None`` for an agent the project does not have yet): a project that
    has a ``model:`` keeps its value, a project without one stays without (the kit never adds the line to an
    agent that exists), and a new agent gets the kit's default.
    """
    if installed is None:
        return kit
    return set_model(kit, get_model(installed))
