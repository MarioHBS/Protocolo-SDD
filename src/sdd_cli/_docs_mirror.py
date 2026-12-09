"""The documentation's decisions document is a mirror of the ADR index (L-03).

The records live in ``.sdd/decisions/``; a plan item with ``"mirror": "adr"`` is a generated view of them, never
a second source. The file carries a marker with the hash of what was generated, so the CLI can tell three
situations apart without guessing:

* **fresh / stale** -- the body is exactly what was generated; it is regenerated when the records changed;
* **edited** -- the body no longer matches its own hash: someone wrote in it, so it is never overwritten;
* **handwritten** -- no marker at all: a document the owner wrote, never touched.
"""

from __future__ import annotations

import hashlib
import os
import re
from datetime import date
from pathlib import Path

from . import _adr, _index_checks

MIRROR_KIND = "adr"
_MARKER_RE = re.compile(r"(?m)^<!-- sdd:generated adr-mirror sha256=([0-9a-f]{16}) [^\n]*-->[ \t]*\r?\n")
FRESH, STALE, EDITED, HANDWRITTEN, MISSING = "fresh", "stale", "edited", "handwritten", "missing"


def is_mirror(item: dict) -> bool:
    return item.get("mirror") == MIRROR_KIND


def _digest(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]


def _link(root: Path, target: Path, record_path: Path) -> str:
    try:
        return Path(os.path.relpath(record_path, target.parent)).as_posix()
    except ValueError:  # another drive: no relative path exists
        return record_path.relative_to(root).as_posix()


def render_body(root: Path, target: Path) -> str:
    """The generated part: a table of the records, linked from where the document lives."""
    records = _adr.list_adrs(root)
    if not records:
        return "No records yet. `sddkit adr new \"<title>\"` creates the first one.\n"
    cell = _index_checks.cell_text
    lines = ["| ID | Title | Status | Decision | Stage | Date |",
             "|----|-------|--------|----------|-------|------|"]
    for r in records:
        meta = r.meta
        lines.append(f"| [{r.id}]({_link(root, target, r.path)}) | {cell(r.title)} | {cell(r.status)} | "
                     f"{cell(str(meta.get('decision', '')))} | {cell(str(meta.get('stage', '')))} | "
                     f"{cell(str(meta.get('date', '')))} |")
    return "\n".join(lines) + "\n"


def render_document(root: Path, plan: dict, item: dict, target: Path) -> str:
    """The whole file: title and header as the plan asks, the marker, and the generated body."""
    title = item["title"] or Path(item["path"]).stem.replace("-", " ").replace("_", " ").title()
    lines = [f"# {title}", ""]
    if plan["header"]["version"]:
        lines.append("- **Version:** 0.1")
    if plan["header"]["last_updated"]:
        lines.append(f"- **Last updated:** {date.today().isoformat()}")
    if item["purpose"]:
        lines.append(f"- **Purpose:** {item['purpose']}")
    body = render_body(root, target)
    lines += ["", f"<!-- sdd:generated adr-mirror sha256={_digest(body)} - a view of .sdd/decisions/; "
                  "do not edit: `sddkit document --refresh` regenerates it -->", ""]
    return "\n".join(lines) + "\n" + body


def status(root: Path, target: Path) -> str:
    """Where a mirror file stands: ``missing``, ``handwritten``, ``edited``, ``stale`` or ``fresh``."""
    if not target.is_file():
        return MISSING
    text = target.read_bytes().decode("utf-8-sig", errors="replace").replace("\r\n", "\n")
    marker = _MARKER_RE.search(text)
    if not marker:
        return HANDWRITTEN
    body = text[marker.end():].lstrip("\n")
    if _digest(body) != marker.group(1):
        return EDITED
    return FRESH if body == render_body(root, target) else STALE


def sync(root: Path, plan: dict, resolve, *, dry_run: bool = False) -> list[dict]:
    """Create or regenerate every mirror of the plan; refuse the ones a person wrote in.

    ``resolve`` is the plan's own path resolver (``_docs_plan.resolve``), passed in to avoid a cycle.
    """
    report = []
    for item in plan["documents"]:
        if not is_mirror(item):
            continue
        target = resolve(root, plan, item)
        state = status(root, target)
        entry = {"path": str(target), "was": state}
        if state in (EDITED, HANDWRITTEN):
            entry["action"] = "refused"
        elif state == FRESH:
            entry["action"] = "unchanged"
        else:
            entry["action"] = "created" if state == MISSING else "updated"
            if not dry_run:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(render_document(root, plan, item, target), encoding="utf-8", newline="\n")
        report.append(entry)
    return report
