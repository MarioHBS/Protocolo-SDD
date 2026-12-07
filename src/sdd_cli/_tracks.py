"""Declarative safety checks and atomic bookkeeping for shared-tree tracks.

Parallel tracks share one working tree, so nothing physical keeps two sessions
apart. This module makes the separation *checkable*: every track declares a
footprint (paths, exclusive runtime resources, shared numeric sequences) in
``tracks/<slug>/claims.json``, ``check`` refuses overlapping footprints,
``verify`` compares the real Git changes with the claims, ``reserve_sequence``
and ``incorporate`` hand out shared numbers under a lock so two sessions can
never take the same one.
"""

from __future__ import annotations

import difflib
import fnmatch
import json
import os
import re
import shutil
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from . import _active, _headings, _lock, _user_files

LOCK_NAME = ".lock"
LEDGER_NAME = ".reservations.json"
_WILDCARDS = "*?["


# ------------------------------------------------------------------ claims

def claims_path(root: Path, slug: str) -> Path:
    return root / ".sdd" / "tracks" / slug / "claims.json"


def load(root: Path, slug: str) -> dict:
    path = claims_path(root, slug)
    if not path.is_file():
        return {"version": 1, "track": slug, "claims": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid claims for track {slug}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("claims"), list):
        raise ValueError(f"invalid claims for track {slug}: claims must be a list")
    return data


def _write_json(path: Path, data: dict) -> None:
    """Write atomically so a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def save(root: Path, slug: str, data: dict) -> None:
    _write_json(claims_path(root, slug), data)


def active_tracks(root: Path) -> list[str]:
    """Tracks whose footprint still counts: on disk and, when the constitution
    lists active tracks, present in that table (concluded tracks are dropped)."""
    directory = root / ".sdd" / "tracks"
    if not directory.is_dir():
        return []
    on_disk = sorted(p.name for p in directory.iterdir() if p.is_dir() and not p.name.startswith("."))
    listed = _user_files.active_track_slugs(root / ".sdd")
    return [name for name in on_disk if listed is None or name in listed]


# ---------------------------------------------------------- glob overlap

def _normal(path: str) -> str:
    return path.replace("\\", "/").strip("/")


# Process files (K-20): the kit's own bookkeeping and the agent instructions and shims. Editing them is
# a change of process, never track work, so no track needs to claim them.
_PROCESS_FILES = frozenset({"claude.md", "agents.md", "gemini.md", ".github/copilot-instructions.md"})
_PROCESS_DIRS = (".sdd/", ".claude/", ".cursor/", ".kilo/", ".github/prompts/")


def is_process_path(path: str) -> bool:
    """True for ``.sdd/`` bookkeeping and for agent instruction files (``CLAUDE.md``, ``.claude/**`` ...)."""
    name = _normal(path).casefold()
    return name == ".sdd" or name in _PROCESS_FILES or name.startswith(_PROCESS_DIRS)


def _has_glob(text: str) -> bool:
    return any(char in text for char in _WILDCARDS)


def _glob_regex(glob: str) -> re.Pattern[str]:
    """``**`` crosses directories, ``*`` and ``?`` do not."""
    out, i = [], 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def _matches(path: str, glob: str) -> bool:
    return bool(_glob_regex(glob).match(path))


def _segment_compatible(left: str, right: str) -> bool:
    """Could two single path segments (either may be a wildcard) name the same entry?"""
    if not _has_glob(left) and not _has_glob(right):
        return left == right
    if not _has_glob(left):
        return fnmatch.fnmatchcase(left, right)
    if not _has_glob(right):
        return fnmatch.fnmatchcase(right, left)
    return True  # two wildcard segments: assume they can meet


def _can_start(prefix: list[str], glob: list[str]) -> bool:
    """Can ``glob`` match some path that begins with the segments in ``prefix``?"""
    if not prefix:
        return True
    if not glob:
        return False
    if glob[0] == "**":
        return len(glob) == 1 or _can_start(prefix, glob[1:]) or _can_start(prefix[1:], glob)
    return fnmatch.fnmatchcase(prefix[0], glob[0]) and _can_start(prefix[1:], glob[1:])


def _looks_like_file(path: str) -> bool:
    return "." in path.rsplit("/", 1)[-1]


def _overlap(left: str, right: str) -> bool:
    """Conservative: may report an overlap that is not real, never hides one.

    Two literal paths overlap when they are equal or one is a directory above
    the other. A literal and a glob overlap when the literal matches the glob or
    (for a directory) the glob can match something beneath it. Two globs overlap
    unless their segments already disagree before any ``**``.
    """
    left, right = _normal(left), _normal(right)
    if left == right:
        return True
    left_glob, right_glob = _has_glob(left), _has_glob(right)
    if not left_glob and not right_glob:
        return left.startswith(right + "/") or right.startswith(left + "/")
    if not left_glob or not right_glob:
        literal, glob = (left, right) if not left_glob else (right, left)
        if _matches(literal, glob):
            return True
        return not _looks_like_file(literal) and _can_start(literal.split("/"), glob.split("/"))
    lsegs, rsegs = left.split("/"), right.split("/")
    for lseg, rseg in zip(lsegs, rsegs, strict=False):
        if lseg == "**" or rseg == "**":
            return _segment_compatible(lsegs[-1], rsegs[-1])
        if not _segment_compatible(lseg, rseg):
            return False
    return True


def check(root: Path) -> list[dict]:
    claims: list[tuple[str, dict]] = []
    for slug in active_tracks(root):
        for claim in load(root, slug)["claims"]:
            claims.append((slug, claim))
    conflicts: list[dict] = []
    for index, (left_slug, left) in enumerate(claims):
        for right_slug, right in claims[index + 1:]:
            if left_slug == right_slug:
                continue
            for path_a in left.get("paths", []):
                for path_b in right.get("paths", []):
                    if _overlap(path_a, path_b):
                        conflicts.append({"kind": "path", "tracks": [left_slug, right_slug],
                                          "paths": [path_a, path_b]})
            for value in sorted(set(left.get("sequences", [])) & set(right.get("sequences", []))):
                conflicts.append({"kind": "sequence", "tracks": [left_slug, right_slug], "value": value})
            for value in sorted(set(left.get("runtime", [])) & set(right.get("runtime", []))):
                conflicts.append({"kind": "runtime", "tracks": [left_slug, right_slug], "value": value})
            if (left.get("stability_sensitive") or right.get("stability_sensitive")) \
                    and (left.get("paths") or right.get("paths")):
                conflicts.append({"kind": "stability", "tracks": [left_slug, right_slug]})
    return conflicts


def claimed_paths(root: Path, slug: str) -> list[str]:
    paths: list[str] = []
    for claim in load(root, slug)["claims"]:
        paths.extend(_normal(path) for path in claim.get("paths", []))
    return paths


# ------------------------------------------------------------------- git

def _git(root: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True,
                              check=True).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError(f"cannot run git {' '.join(args)}: {exc}") from exc


def current_branch(root: Path) -> str | None:
    """Current branch name, or ``None`` outside a repo / on a detached HEAD."""
    try:
        name = _git(root, "branch", "--show-current").strip()
    except ValueError:
        return None
    return name or None


def changed_files(root: Path, since: str | None = None) -> list[str]:
    """Files changed in the working tree (or since a revision), untracked included."""
    if since:
        names = _git(root, "diff", "--name-only", since).splitlines()
        names += _git(root, "ls-files", "--others", "--exclude-standard").splitlines()
        return sorted({_normal(name) for name in names if name})
    entries = _git(root, "status", "--porcelain", "-z", "-uall").split("\0")
    names: list[str] = []
    skip = False
    for entry in entries:
        if skip:  # second half of a rename/copy: the original path
            skip = False
            continue
        if len(entry) < 4:
            continue
        if entry[0] in "RC" or entry[1] in "RC":
            skip = True
        names.append(_normal(entry[3:]))
    return sorted(set(names))


def owners_of(claims: dict[str, list[str]], name: str) -> list[str]:
    """Tracks whose path claims cover ``name`` (a claim is a literal path, a folder or a glob)."""
    return sorted(t for t, patterns in claims.items()
                  if any(_matches(name, p) or name.startswith(p + "/") for p in patterns))


def session_track(root: Path, explicit: str | None = None) -> str | None:
    """The track the running session works for, or ``None`` when that cannot be told.

    Tracks share the working tree and, by default, the branch, so nothing in the tree says which
    one a session belongs to. In order: an explicit slug, ``SDD_TRACK``, then the current Git
    branch when exactly one active track recorded that branch in its claims (``track claim
    --branch``). A slug that is not an active track is ignored rather than trusted.
    """
    active = active_tracks(root)
    for candidate in (explicit, os.environ.get("SDD_TRACK")):
        if candidate and candidate in active:
            return candidate
    branch = current_branch(root)
    if not branch:
        return None
    matches = []
    for slug in active:
        try:
            recorded = load(root, slug).get("branch")
        except ValueError:
            continue
        if recorded == branch:
            matches.append(slug)
    return matches[0] if len(matches) == 1 else None


def guard(root: Path, path: str, track: str | None = None) -> dict:
    """What the tracks say about touching one file, before it is edited.

    * claimed by two or more active tracks: ``track_shared_touch`` (a collision, the
      case ``track check`` reports as a path conflict, found per file);
    * the session's track is known and does not claim the file: ``track_outside_footprint``,
      naming the track that does when there is one.
    SDD bookkeeping under ``.sdd/`` and agent instruction files are always allowed, as in ``verify``.
    """
    name = _normal(path)
    result: dict = {"path": name, "track": None, "owners": [], "findings": []}
    if not name or is_process_path(name):
        return result
    claims = {slug: claimed_paths(root, slug) for slug in active_tracks(root)}
    result["owners"] = owners_of(claims, name)
    result["track"] = session_track(root, track)
    if len(result["owners"]) > 1:
        result["findings"].append({"kind": "track_shared_touch", "path": name,
                                   "tracks": result["owners"]})
    if result["track"] and result["track"] not in result["owners"]:
        others = [owner for owner in result["owners"] if owner != result["track"]]
        result["findings"].append({"kind": "track_outside_footprint", "path": name,
                                   "track": result["track"], "owned_by": others})
    return result


def verify(root: Path, slug: str, since: str | None = None) -> list[dict]:
    """Compare real changes with every active track's claims.

    * a changed file that no track claims is ``track_unclaimed_touch``;
    * a changed file claimed by two tracks is ``track_shared_touch`` (error).
    A file claimed only by *another* track is that track's work and is ignored.
    SDD bookkeeping under ``.sdd/`` and agent instruction files are always allowed.
    """
    claims = {name: claimed_paths(root, name) for name in active_tracks(root)}
    findings: list[dict] = []
    for name in changed_files(root, since):
        if is_process_path(name):
            continue
        owners = owners_of(claims, name)
        if not owners:
            findings.append({"kind": "track_unclaimed_touch", "path": name, "track": slug,
                             "detail": f"declare a path claim for {name} if this track owns it"})
        elif len(owners) > 1:
            findings.append({"kind": "track_shared_touch", "path": name, "tracks": owners})
    return findings


# ------------------------------------------------------------- sequences

_DEFAULT_SEQUENCES = {"migration": "supabase/migrations/NNNN_*.sql"}
_DECLARED_RE = re.compile(r"`([A-Za-z][\w-]*)`\s*=\s*`([^`\n]*N{2,}[^`\n]*)`")


def sequences(root: Path) -> dict[str, str]:
    """Shared numeric sequences: declared in the constitution as
    ``` `name` = `dir/NNNN_*.ext` ``` or, failing that, the default migration
    layout when ``supabase/migrations`` exists."""
    declared: dict[str, str] = {}
    constitution = root / ".sdd" / "constitution.md"
    if constitution.is_file():
        text = re.sub(r"(?s)<!--.*?-->", "", constitution.read_text(encoding="utf-8", errors="replace"))
        declared = {name: pattern for name, pattern in _DECLARED_RE.findall(text)}
    if not declared and (root / "supabase" / "migrations").is_dir():
        declared = dict(_DEFAULT_SEQUENCES)
    return declared


def _sequence_files(root: Path, pattern: str) -> list[tuple[int, int, Path]]:
    """(number, width, file) for every file that matches the sequence pattern."""
    directory_part, _, file_part = pattern.rpartition("/")
    marker = re.search(r"N{2,}", file_part)
    if not marker:
        return []
    regex = re.compile(
        re.escape(file_part[:marker.start()]) + r"(\d+)"
        + re.escape(file_part[marker.end():]).replace(r"\*", ".*") + r"\Z")
    directory = root / directory_part if directory_part else root
    found = []
    for path in sorted(directory.glob("*")) if directory.is_dir() else []:
        match = regex.match(path.name)
        if match and path.is_file():
            found.append((int(match.group(1)), len(match.group(1)), path))
    return found


def duplicate_numbers(root: Path) -> list[dict]:
    """Numbers used by more than one file in a declared sequence."""
    findings = []
    for name, pattern in sequences(root).items():
        files = _sequence_files(root, pattern)
        counts = Counter(number for number, _, _ in files)
        for number, count in sorted(counts.items()):
            if count > 1:
                findings.append({"sequence": name, "number": number,
                                 "files": [str(p.relative_to(root)).replace("\\", "/")
                                           for n, _, p in files if n == number]})
    return findings


def _read_ledger(root: Path) -> dict:
    path = root / ".sdd" / LEDGER_NAME
    if not path.is_file():
        return {"version": 1, "sequences": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid reservation ledger: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("invalid reservation ledger: expected an object")
    return data


def reserve_sequence(root: Path, name: str, track: str | None = None) -> dict:
    """Reserve the next number of a shared sequence in a user-owned ledger."""
    declared = sequences(root)
    if name not in declared:
        known = ", ".join(sorted(declared)) or "none declared"
        raise ValueError(f"unknown sequence: {name} (known: {known})")
    files = _sequence_files(root, declared[name])
    width = max([w for _, w, _ in files], default=4)
    with _lock.file_lock(root / ".sdd" / LOCK_NAME):
        ledger = _read_ledger(root)
        entries = ledger.setdefault("sequences", {}).setdefault(name, [])
        reserved = [int(item["number"]) for item in entries if str(item.get("number", "")).isdigit()]
        number = max([n for n, _, _ in files] + reserved, default=0) + 1
        record = {"number": f"{number:0{width}d}", "track": track or None}
        entries.append(record)
        _write_json(root / ".sdd" / LEDGER_NAME, ledger)
    return record


# ---------------------------------------------------------- incorporation

_ROW_NUMBER_RE = re.compile(r"(?m)^\|\s*(\d{3,})(?:-[A-Za-z])?\s*\|")
_LOCAL_PREFIX_RE = re.compile(r"^\d+(?:-[A-Za-z])?-")


def _stage_index_span(text: str) -> tuple[int, int] | None:
    """Character span of the canonical stage table's last row (insertion point)."""
    heading = _headings.find_heading(text, "stage_index", 2)
    if not heading:
        heading = re.search(r"(?m)^##\s+5\.[^\n]*$", text)
    if not heading:
        return None
    rest = text[heading.end():]
    provisional = _headings.find_heading(rest, "provisional_queue", 3)
    next_section = re.search(r"(?m)^##\s", rest)
    boundaries = [match.start() for match in (provisional, next_section) if match]
    end_at = min(boundaries) if boundaries else len(rest)
    region_end = heading.end() + end_at
    last = None
    for row in re.finditer(r"(?m)^\|.*\|[ \t]*$", text[heading.end():region_end]):
        last = row
    if not last:
        return None
    return heading.end() + last.start(), heading.end() + last.end()


def next_stage_number(root: Path) -> int:
    """Next free canonical ``NNN``: highest on disk, in §5 or in the ledger, plus one."""
    sdd = root / ".sdd"
    used = [int(m.group(1)) for p in (sdd / "stages").glob("*")
            if p.is_dir() and (m := re.match(r"(\d+)", p.name))] if (sdd / "stages").is_dir() else []
    constitution = sdd / "constitution.md"
    if constitution.is_file():
        used += [int(n) for n in _ROW_NUMBER_RE.findall(constitution.read_text(encoding="utf-8", errors="replace"))]
    for item in _read_ledger(root).get("sequences", {}).get("stage", []):
        if str(item.get("number", "")).isdigit():
            used.append(int(item["number"]))
    return max(used, default=0) + 1


def _index_row(header: str, existing: str, number: int, slug: str, folder: str) -> str:
    cells = [c.strip() for c in header.strip().strip("|").split("|")]
    kinds = [_headings.column_kind(cell) for cell in cells]
    if kinds.count("stage") != 1 or kinds.count("slug") != 1:
        raise ValueError("section 5 stage table needs one recognized stage/etapa "
                         "column and one slug column; no files were moved")
    done = Counter(m.group(0) for m in re.finditer(r"(?i)\b(?:done|conclu[ií]d[ao])\b", existing))
    status = done.most_common(1)[0][0] if done else "done"
    values = []
    for kind in kinds:
        if kind == "stage":
            values.append(f"{number:03d}")
        elif kind == "slug":
            values.append(slug)
        elif kind == "status":
            values.append(status)
        elif kind == "spec":
            values.append(f"[spec](stages/{folder}/spec.md)")
        elif kind == "report":
            values.append(f"[report](stages/{folder}/report.md)")
        else:
            values.append("")
    return "| " + " | ".join(values) + " |"


def incorporate(root: Path, slug: str, stage_dir: Path, *, dry_run: bool = False) -> dict:
    """Move a closed track stage into the canonical queue atomically.

    Under one lock: pick the next free ``NNN``, rename the folder, append the
    row to §5, release the stage's claims and record the number.
    """
    sdd = root / ".sdd"
    constitution = sdd / "constitution.md"
    local = stage_dir.name
    if not (stage_dir / "report.md").is_file():
        raise ValueError(f"stage {local} has no report.md; close it before incorporating")
    if not constitution.is_file():
        raise ValueError("no .sdd/constitution.md found")
    stage_slug = _LOCAL_PREFIX_RE.sub("", local)
    with _lock.file_lock(sdd / LOCK_NAME):
        number = next_stage_number(root)
        folder = f"{number:03d}-{stage_slug}"
        target = sdd / "stages" / folder
        if target.exists():
            raise ValueError(f"target already exists: stages/{folder}")
        raw = constitution.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        span = _stage_index_span(text)
        if span is None:
            raise ValueError("no stage table found in constitution section 5")
        table_start = text.rfind("\n\n", 0, span[0]) + 2
        header = text[table_start:text.index("\n", table_start)]
        row = _index_row(header, text[table_start:span[1]], number, stage_slug, folder)
        result = {"track": slug, "from": f".sdd/tracks/{slug}/stages/{local}",
                  "to": f".sdd/stages/{folder}", "number": f"{number:03d}", "row": row,
                  "dry_run": dry_run}
        if dry_run:
            return result
        (sdd / "stages").mkdir(exist_ok=True)
        shutil.move(str(stage_dir), str(target))
        updated = text[:span[1]] + "\n" + row + text[span[1]:]
        if crlf:
            updated = updated.replace("\n", "\r\n")
        tmp = constitution.with_name(constitution.name + ".tmp")
        tmp.write_bytes(updated.encode("utf-8"))
        os.replace(tmp, constitution)
        data = load(root, slug)
        data["claims"] = [c for c in data["claims"] if c.get("stage") not in {local, stage_dir.name}]
        if claims_path(root, slug).is_file():
            save(root, slug, data)
        ledger = _read_ledger(root)
        ledger.setdefault("sequences", {}).setdefault("stage", []).append(
            {"number": f"{number:03d}", "track": slug})
        _write_json(sdd / LEDGER_NAME, ledger)
    return result


# -------------------------------------------------------------------- close

_ALREADY_CLOSED_RE = re.compile(r"(?i)^(?:closed|fechad[ao]|encerrad[ao])\b")


def _set_bullet(text: str, label: str, value: str, previous_label: str) -> str:
    """Set the ``- **<label>:**`` bullet to ``value`` without losing what it said (TK-01).

    The old first-line text moves to a ``<previous_label>:`` line right under the bullet, and the
    indented continuation lines of a multi-line bullet stay exactly where they are, so closing a
    track never cuts a sentence in half. A bullet that already says ``value`` is left alone."""
    lines = text.split("\n")
    pattern = re.compile(rf"(?i)^(-\s*\*\*{re.escape(label)}:\*\*\s*)(.*)$")
    for index, line in enumerate(lines):
        found = pattern.match(line)
        if found:
            break
    else:
        return text
    old = found.group(2).strip()
    if old == value:
        return text
    replacement = [found.group(1) + value]
    if old:
        replacement.append(f"  {previous_label}: {old}")
    lines[index:index + 1] = replacement
    return "\n".join(lines)


def _close_state_md(text: str) -> str:
    """Mark state.md CLOSED and stamp today's date. A file that does not use
    the template's ``**State:**`` field (free-form scratch, per its own header
    comment) is left untouched rather than guessed at. A state that already
    says CLOSED / FECHADA / encerrada in prose stays as the owner wrote it."""
    state = re.search(r"(?im)^-\s*\*\*State:\*\*\s*(.*)$", text)
    if not state:
        return text
    if not _ALREADY_CLOSED_RE.match(state.group(1).strip()):
        text = _set_bullet(text, "State", "CLOSED", "Previous state")
    today = datetime.now(UTC).date().isoformat()
    return _set_bullet(text, "Last updated", today, "Previous update")


_LIVE_INDEXES = ("constitution.md", "roadmap.md", "backlog.md", "README.md")


def stale_references(sdd: Path, slugs: list[str], live_only: bool = False) -> list[dict]:
    """Links in the live ``.sdd/`` markdown that still point at ``tracks/<slug>/`` for a track that
    now sits under ``tracks/_closed/`` (TK-03). Read-only; history inside the closed tracks and the
    kit's backups is not looked at. ``live_only`` limits it to the index files read to find work
    (constitution, roadmap, backlog, README); the rest of ``.sdd/`` is history."""
    if not slugs:
        return []
    pattern = re.compile(r"tracks/(?:" + "|".join(re.escape(s) for s in slugs) + r")(?=[/)\]`\s'\"#]|$)")
    found = []
    candidates = [sdd / n for n in _LIVE_INDEXES] if live_only else sorted(sdd.rglob("*.md"))
    for path in candidates:
        if not path.is_file() or _active.in_view(path):
            continue
        parts = path.relative_to(sdd).parts
        if parts[0] in {".pre-fix-backup", ".pre-migrate-backup", "archive"} or parts[:2] == ("tracks", "_closed"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if pattern.search(line):
                found.append({"path": ".sdd/" + "/".join(parts), "line": number})
    return found


def branch_merged_into(root: Path, branch: str, into: str) -> bool:
    """True when ``branch`` exists and is already contained in ``into`` (D-05). False without Git,
    for a branch that no longer exists, or for any Git error: the caller then keeps the warning."""
    try:
        done = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", branch, into],
                              capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def closed_track_slugs(sdd: Path) -> list[str]:
    closed = sdd / "tracks" / "_closed"
    return sorted(p.name for p in closed.iterdir() if p.is_dir()) if closed.is_dir() else []


def _drop_active_track_row(text: str, slug: str) -> tuple[str, bool]:
    """Remove ``slug``'s row from the Active tracks table; ``(text, False)``
    unchanged if the heading or the row is not there."""
    heading = _headings.find_heading(text, "active_tracks", 3)
    if not heading:
        return text, False
    block_start = heading.end()
    rest = text[block_start:]
    end = re.search(r"(?m)^#{1,3}\s", rest)
    block = rest[:end.start()] if end else rest
    row_re = re.compile(rf"(?m)^\|\s*`{re.escape(slug)}`\s*\|[^\n]*\n")
    new_block, count = row_re.subn("", block)
    if not count:
        return text, False
    block_end = block_start + len(block)
    return text[:block_start] + new_block + text[block_end:], True


def close(root: Path, slug: str, *, archive: bool = False, dry_run: bool = False) -> dict:
    """Close a track whose work is fully incorporated: no local stage folders
    left, no open claims. Marks ``state.md`` CLOSED, drops its row from
    Active tracks, and -- with ``archive`` -- moves the folder under
    ``tracks/_closed/`` (see `doctor`'s ``track_closed_in_place``).

    Refuses instead of guessing when local stages or claims remain; those are
    for the owner to resolve first (incorporate, or release the claim) --
    same discipline as `incorporate`'s own precondition on `report.md`.
    """
    sdd = root / ".sdd"
    track_dir = sdd / "tracks" / slug
    if not track_dir.is_dir():
        raise ValueError(f"no such track: {slug}")
    stages_dir = track_dir / "stages"
    remaining = sorted(p.name for p in stages_dir.iterdir() if p.is_dir()) if stages_dir.is_dir() else []
    if remaining:
        raise ValueError(f"track {slug} still has local stage(s) not incorporated: "
                          f"{', '.join(remaining)}")
    data = load(root, slug)
    if data.get("claims"):
        raise ValueError(f"track {slug} still has claim(s) recorded in claims.json; "
                          "release them before closing")
    constitution = sdd / "constitution.md"
    state_file = track_dir / "state.md"
    result = {"track": slug, "state_md": None, "state_md_diff": [], "active_tracks_row_removed": False,
              "archived_to": None, "stale_references": [], "dry_run": dry_run}
    with _lock.file_lock(sdd / LOCK_NAME):
        if state_file.is_file():
            before = state_file.read_text(encoding="utf-8", errors="replace")
            after = _close_state_md(before)
            result["state_md"] = "updated" if after != before else "unchanged"
            result["state_md_diff"] = list(difflib.unified_diff(
                before.splitlines(), after.splitlines(), "state.md (before)", "state.md (after)", lineterm=""))
            if not dry_run and after != before:
                state_file.write_text(after, encoding="utf-8", newline="\n")
        if constitution.is_file():
            raw = constitution.read_bytes().decode("utf-8")
            crlf = "\r\n" in raw
            text = raw.replace("\r\n", "\n")
            updated, removed = _drop_active_track_row(text, slug)
            result["active_tracks_row_removed"] = removed
            if removed and not dry_run:
                if crlf:
                    updated = updated.replace("\n", "\r\n")
                tmp = constitution.with_name(constitution.name + ".tmp")
                tmp.write_bytes(updated.encode("utf-8"))
                os.replace(tmp, constitution)
        if archive:
            target = f".sdd/tracks/_closed/{slug}"
            result["archived_to"] = target
            if not dry_run:
                archived = sdd / "tracks" / "_closed" / slug
                archived.parent.mkdir(exist_ok=True)
                if archived.exists():
                    raise ValueError(f"archive target already exists: {target}")
                shutil.move(str(track_dir), str(archived))
        if archive:
            # Links left behind: after a real move the folder is gone from the old path; in a dry run
            # the old path still exists, so the same list says what the move would leave behind.
            result["stale_references"] = stale_references(sdd, [slug])
    return result
