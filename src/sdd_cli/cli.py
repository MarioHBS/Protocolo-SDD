"""sdd -- Spec-Driven Development scaffolding CLI.

Design rule: this CLI is deliberately DUMB. It only does deterministic file
operations (copy templates, place a provider shim, record a manifest). All
reasoning -- understanding the project, asking questions, writing specs --
lives in the skills under .sdd/skills/ and runs inside your AI agent.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from . import (
    _acceptance,
    _active,
    _adr,
    _adr_checks,
    _adr_init,
    _agent_model,
    _dashboard,
    _decisions,
    _deps,
    _doc_level,
    _docs_mirror,
    _docs_plan,
    _findings,
    _hooks,
    _index_checks,
    _lock,
    _markdown,
    _mojibake,
    _proposals,
    _proposals_send,
    _session,
    _skills,
    _slim,
    _tracks,
    _user_files,
    manifest,
    providers,
)
from .content import CLI_NAME, CONTENT_DIR, KIT_VERSION, LEGACY_CLI_NAME

# ---------------------------------------------------------------- utilities

def _c(text: str, code: str) -> str:
    return text if not sys.stdout.isatty() else f"\033[{code}m{text}\033[0m"


def bold(t): return _c(t, "1")
def green(t): return _c(t, "32")
def yellow(t): return _c(t, "33")
def red(t): return _c(t, "31")
def dim(t): return _c(t, "2")


def die(msg: str) -> None:
    print(f"{red('error:')} {msg}", file=sys.stderr)
    raise SystemExit(1)


_TEXT_SUFFIXES = {".md", ".json", ".txt", ".yml", ".yaml", ".toml", ".sh", ".html"}


def _install_file(src: Path, dst: Path) -> None:
    """Copy a file of the bundled kit into a project, with LF line endings (F-01).

    The package is built from a checkout, and a Windows checkout with ``core.autocrlf`` turns every
    text file of ``content/`` into CRLF. Copying those bytes as they are put CRLF into projects
    whose ``.gitattributes`` says ``eol=lf``. Text is therefore written as LF whatever the source
    holds; anything that is not UTF-8 text is copied byte for byte. Backups of the owner's own
    files do not come through here: they stay exact copies.
    """
    data = src.read_bytes()
    if src.suffix.lower() in _TEXT_SUFFIXES and b"\r" in data:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            shutil.copy2(src, dst)
            return
        dst.write_bytes(data.replace(b"\r\n", b"\n"))
        shutil.copymode(src, dst)
        return
    shutil.copy2(src, dst)


def _cli_executable_path() -> str:
    """Resolve the path of the running `sddkit` command itself (R3-01).

    An agent that cannot find the command on PATH, or that reaches a
    different install than expected (pipx vs. an editable checkout), gets a
    concrete path to compare instead of guessing. Falls back to `which`
    when argv[0] is a bare name the shell already resolved for us.
    """
    argv0 = Path(sys.argv[0]) if sys.argv else None
    if argv0 and argv0.name and argv0.exists():
        return str(argv0.resolve())
    found = shutil.which(CLI_NAME)
    return found or f"(not found on PATH as {CLI_NAME!r}; invoked as {sys.argv[0]!r})"


def _git_already_ignores(root: Path, rel_path: str, *, no_index: bool = False) -> bool | None:
    """Whether Git already ignores ``rel_path`` (R3-03).

    `True`/`False` is a real answer; `None` means "could not tell" -- no git
    on PATH, not a repository, or any other failure -- and callers must then
    fall back to the pre-existing behavior (as if nothing is known about
    .gitignore), never treat "could not tell" as "not ignored".

    A path Git already tracks is never reported as ignored, whatever .gitignore says;
    ``no_index`` asks about the rules alone (K-05).
    """
    if shutil.which("git") is None:
        return None
    cmd = ["git", "check-ignore", "-q"] + (["--no-index"] if no_index else []) + ["--", rel_path]
    try:
        result = subprocess.run(cmd, cwd=root, capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode in (0, 1):
        return result.returncode == 0
    return None  # e.g. 128: not a git repository


LANGUAGES = {
    "1": ("pt-BR", "Português (Brasil)"),
    "2": ("en", "English"),
    "3": ("es", "Español"),
}

MANAGED_DIRS = ("skills", "templates")
MANAGED_ROOT_FILES = ("README.md",)
MANUAL_ENTRY = "manual"  # manifest value for a file the kit does not manage

DISCOVERY_SCHEMA = "sdd-discovery/v1"


def _load_discovery(path_value: str) -> dict:
    """Load and validate the portable pre-project discovery contract.

    This intentionally uses a small stdlib validator instead of a JSON-schema
    dependency: the contract is consumed by the CLI's first write operation.
    """
    path = Path(path_value).resolve()
    if not path.is_file():
        die(f"discovery file does not exist: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        die(f"invalid discovery JSON: {exc.msg}")
    if not isinstance(data, dict) or data.get("schema_version") != DISCOVERY_SCHEMA:
        die(f"discovery must be an object with schema_version {DISCOVERY_SCHEMA!r}")
    project = data.get("project")
    if not isinstance(project, dict) or not isinstance(project.get("name"), str) or not project["name"].strip():
        die("discovery.project.name must be a non-empty string")
    if not isinstance(project.get("language"), str) or not project["language"].strip():
        die("discovery.project.language must be a non-empty string")
    vision = data.get("vision")
    if not isinstance(vision, dict) or not all(isinstance(vision.get(k), str) and vision[k].strip()
                                                for k in ("what_it_is", "who_it_is_for", "definition_of_done")):
        die("discovery.vision must contain non-empty what_it_is, who_it_is_for and definition_of_done")
    features = data.get("features", {})
    if not isinstance(features, dict) or any(not isinstance(v, bool) for v in features.values()):
        die("discovery.features must be an object of boolean flags")
    level = data.get("documentation_level")
    if level is not None:
        # L-02: the level is a field of its own, outside `features`, so older readers keep a boolean there.
        if not isinstance(level, str) or _doc_level.normalize(level) is None:
            die("discovery.documentation_level must be off, minimal, medium or comprehensive")
        if "documentation" in features and features["documentation"] != (_doc_level.normalize(level) != "off"):
            die(f"discovery.documentation_level ({level}) contradicts discovery.features.documentation "
                f"({str(features['documentation']).lower()})")
    stages = data.get("stages")
    if not isinstance(stages, list) or not stages:
        die("discovery.stages must be a non-empty list (the first stage becomes active)")
    seen: set[str] = set()
    for item in stages:
        if not isinstance(item, dict) or not isinstance(item.get("slug"), str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", item["slug"]):
            die("every discovery stage needs a lowercase kebab-case slug")
        if item["slug"] in seen:
            die(f"duplicate discovery stage slug: {item['slug']}")
        seen.add(item["slug"])
        if not isinstance(item.get("title"), str) or not item["title"].strip():
            die(f"stage {item['slug']} needs a title")
        if item.get("origin", "escopo-original") not in {"escopo-original", "lacuna-de-levantamento", "mudanca-do-cliente", "bug-ou-regressao", "divida-tecnica"}:
            die(f"stage {item['slug']} has an invalid origin")
        if "footprints" in item and not isinstance(item["footprints"], list):
            die(f"stage {item['slug']}.footprints must be a list")
    for key in ("decisions", "open_questions", "backlog"):
        if key in data and not isinstance(data[key], list):
            die(f"discovery.{key} must be a list")
    for number, item in enumerate(data.get("decisions", []), 1):
        where = f"discovery.decisions[{number}]"
        if not isinstance(item, dict):
            die(f"{where} must be an object")
        # Optional, M-03: a decision that passes the sdd-decide criterion also gets a record (ADR).
        if "adr" in item and not isinstance(item["adr"], bool):
            die(f"{where}.adr must be true or false")
        if "context" in item and not isinstance(item["context"], str):
            die(f"{where}.context must be a string")
        if "alternatives" in item and (not isinstance(item["alternatives"], list)
                                       or any(not isinstance(a, str) for a in item["alternatives"])):
            die(f"{where}.alternatives must be a list of strings")
    return data


def _discovery_summary(data: dict) -> str:
    records = sum(1 for item in data.get("decisions", []) if item.get("adr") is True)
    return (f"Discovery: {data['project']['name']}\n"
            f"  decisions: {len(data.get('decisions', []))}"
            + (f" ({records} with a record in .sdd/decisions/, status proposta)" if records else "") + "\n"
            f"  open questions: {len(data.get('open_questions', []))}\n"
            f"  stages: 001-{data['stages'][0]['slug']} active + {max(0, len(data['stages']) - 1)} provisional\n"
            "  creates: Settings, vision, decisions (as proposals), questions, backlog.md, canonical index, provisional queue and stage folder\n"
            "  state after import: DECIDING; sdd-decide audits the proposed decisions before specification starts")


def _discovery_skill_paths(root: Path) -> list[tuple[str, Path]]:
    """Where the sdd-discover skill can be read from: this project's copy and the installed kit's."""
    paths = []
    project_copy = root / ".sdd" / "skills" / "sdd-discover" / "SKILL.md"
    if project_copy.is_file():
        paths.append(("this project", project_copy))
    paths.append(("installed kit", CONTENT_DIR / "sdd" / "skills" / "sdd-discover" / "SKILL.md"))
    return paths


def cmd_discover(args) -> None:
    """Explain the discovery flow; with --check validate a discovery.json (read-only)."""
    root = Path(args.path).resolve()
    if not args.check:
        if args.against:
            die("--against needs --check FILE")
        print(bold("Discovery: from an idea to a reviewed project brief"))
        print("""
sdd-discover is a SKILL, not a command: an AI agent interviews you and writes two files.
  1. Give the skill to any AI chat (Claude, ChatGPT, Gemini, Cursor, Copilot, ...): attach or paste
     its SKILL.md and say "run this discovery for <my idea>". It works outside any project.
     It also explains the choices you will make when installing SDD in the project (estimates/schedule,
     parallel tracks, documentation, Eval Driven Development, language, AI tools) and records your answers.
  2. Review discovery.md (the human brief) and correct it in the chat.
  3. Keep discovery.json (contract sdd-discovery/v1) and check it here:
       sddkit discover --check discovery.json
  4. New project:       sddkit init PATH --discovery discovery.json
     Existing project:  sddkit discover --check discovery.json --against PATH   (read-only comparison
                        of the stages it plans with the ones the project already has)
""".rstrip())
        print("\nSkill file (copy it wherever your AI provider reads instructions):")
        for label, path in _discovery_skill_paths(root):
            print(f"  {label + ':':<15}{path}")
        return
    data = _load_discovery(args.check)
    print(_discovery_summary(data))
    problems = [s["slug"] for s in data["stages"] if not (s.get("context") or s.get("tasks"))]
    if problems:
        print(yellow(f"  warning: stages with neither context nor tasks: {', '.join(problems)}"))
    if not args.against:
        print(green("ok") + "    discovery is valid; nothing was written.")
        return
    project = Path(args.against).resolve()
    if not (project / ".sdd").is_dir():
        die(f"no .sdd/ found in {project}")
    known = _index_checks.stage_slugs(project / ".sdd")
    planned = {s["slug"]: s["title"] for s in data["stages"]}
    missing = {slug: title for slug, title in planned.items() if slug not in known}
    extra = {slug: where for slug, where in known.items() if slug not in planned}
    print(f"\nComparison with {project}:")
    print(f"  planned by the discovery and already in the project: {len(planned) - len(missing)}")
    print(f"  planned by the discovery but MISSING in the project ({len(missing)}):")
    for slug, title in missing.items():
        print(f"    - {slug}: {title}")
    print(f"  in the project but NOT in the discovery ({len(extra)}):")
    for slug, where in extra.items():
        print(f"    - {slug} [{where}]")
    print(dim("  Slugs are compared by name: a renamed or split stage shows up on both lists. "
              "Nothing was written."))


def _discovery_list(items: list[dict], fields: tuple[str, ...], prefix: str) -> str:
    rows = []
    for index, item in enumerate(items, 1):
        values = [_index_checks.cell_text(str(item.get(field, ""))) for field in fields]
        rows.append(f"| {prefix}-{index:03d} | " + " | ".join(values) + " |")
    empty = " |" * (len(fields) - 1)
    return "\n".join(rows) or f"| {prefix}-001 | [none recorded] |{empty}"


_DISCOVERY_NEXT_ACTION = ("- **Next action:** load the `sdd-decide` skill and run only its cold self-audit "
                          "(step 4) on the decisions imported from discovery")


def _proposed_marker(agreed: object) -> str:
    """The `Locked on` cell of a decision the interview agreed on but no audit has locked yet."""
    return f"proposed (agreed {agreed})" if agreed else "proposed"


def _apply_discovery(root: Path, data: dict) -> None:
    """Fill only the user-owned bootstrap files created by this invocation."""
    sdd = root / ".sdd"
    project, vision, stages = data["project"], data["vision"], data["stages"]
    first = stages[0]
    constitution = sdd / "constitution.md"
    text = constitution.read_text(encoding="utf-8")
    text = text.replace("[PROJECT NAME]", project["name"])
    text = text.replace("- **State:** INITIALIZING", "- **State:** DECIDING")
    text = text.replace("- **Active stage:** (none)", f"- **Active stage:** 001-{first['slug']}")
    text = text.replace("- **Next action:** load the `sdd-init` skill", _DISCOVERY_NEXT_ACTION)
    text = text.replace("- **Last updated:** [date]", f"- **Last updated:** {datetime.now(UTC).date().isoformat()}", 1)
    text = text.replace("- **What it is:** [one to three sentences]", f"- **What it is:** {vision['what_it_is']}")
    text = text.replace("- **Who it is for:** [users / audience]", f"- **Who it is for:** {vision['who_it_is_for']}")
    text = text.replace("- **Definition of done:** [what must be true for the project to be complete]", f"- **Definition of done:** {vision['definition_of_done']}")
    decisions = []
    for number, item in enumerate(data.get("decisions", []), 1):
        record = ""
        if item.get("adr") is True:  # M-03: the record starts as a proposal, like its row
            decision_id = f"D-{number:03d}"
            title = ": ".join(part for part in (item.get("decision"), item.get("choice")) if part)
            made = _adr.new_adr(
                root, title or decision_id,
                decision=decision_id, status=_adr.PROPOSED, context=item.get("context", ""),
                alternatives=item.get("alternatives") or [], source="discovery.json",
                date=(item["locked_on"] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(item.get("locked_on", ""))) else None),
                decision_text=_adr.decision_section(str(item.get("choice", "")), str(item.get("rationale", ""))))
            record = f"[{made['id']}]({_adr.DECISIONS_DIR}/{Path(made['path']).name})"
        decisions.append({**item, "locked_on": _proposed_marker(item.get("locked_on")), "record": record})
    decision_rows = _discovery_list(decisions, ("decision", "choice", "rationale", "locked_on", "record"), "D")
    # Replacements are functions: a backslash in a discovery value is text, not a group reference.
    text = re.sub(r"\| D-001 \|[^\n]*\|", lambda _: decision_rows, text)
    questions = data.get("open_questions", [])
    question_rows = _discovery_list(questions, ("question", "blocks_gate", "status"), "Q")
    text = re.sub(r"\| Q-001 \|[^\n]*\|", lambda _: question_rows, text)
    canonical = f"| 001 | {first['slug']} | pending | — |"
    text = re.sub(r"\| 001\s+\|[^\n]*\|", lambda _: canonical, text)
    provisional = []
    for stage in stages[1:]:
        note = _index_checks.cell_text(f"{stage['title']}; Origin: {stage.get('origin', 'escopo-original')}")
        provisional.append(f"| {stage['slug']} | pending | — | {note} |")
    queue = "\n".join(provisional) or "| — | — | — | No further provisional stages |"
    text = re.sub(r"\| \[slug\] \| pending \|[^\n]*\|", lambda _: queue, text, count=1)
    constitution.write_text(text, encoding="utf-8", newline="\n")

    backlog = ["# Backlog", "", "> Imported from discovery. Details remain here until `sdd-specify` consumes a stage.", ""]
    for stage in stages:
        tasks = stage.get("backlog", stage.get("tasks", []))
        backlog += [f"## {stage['slug']}", "", f"**Origin.** {stage.get('origin', 'escopo-original')}",
                    f"**Context.** {stage.get('context', stage['title'])}",
                    f"**Footprints.** {', '.join(stage.get('footprints', [])) or 'not yet known'}", "", "**Tasks.**", ""]
        backlog += [f"- [ ] {task}" for task in tasks] or ["- [ ] Refine during specification"]
        backlog.append("")
    (sdd / "backlog.md").write_text("\n".join(backlog), encoding="utf-8", newline="\n")
    stage_dir = sdd / "stages" / f"001-{first['slug']}"
    stage_dir.mkdir(exist_ok=False)
    (stage_dir / ".gitkeep").touch()

# Canonical v2 state machine (see .sdd/README.md). The shims must list every
# one of these. IMPLEMENTING is an official v2 state -- the executor builds the
# active stage here; sdd-close is loaded when it ends.
V2_STATES = ("INITIALIZING", "DECIDING", "ROADMAP",
             "SPECIFYING", "IMPLEMENTING", "CLOSING")

V2_SECTIONS = (
    "Settings", "Current state",
    "1. Project vision", "2. Inviolable principles",
    "3. Locked structural decisions", "4. Open questions",
    "5. Stage index (CANONICAL)", "6. Structural change history",
    "7. Project decision conventions",
)

# v1 used Portuguese skill names; v2 uses English. Used by the migration-TODO.
V1_SKILL_MAP = {
    "sdd-iniciar": "sdd-init",
    "sdd-decidir": "sdd-decide",
    "sdd-especificar": "sdd-specify",
    "sdd-fechar": "sdd-close",
    "sdd-roadmap": "sdd-roadmap",  # unchanged
}

# Only IMPLEMENTANDO is auto-mapped; any other non-v2 state is surfaced to the
# owner (never guessed). The user explicitly chose this single mapping.
STATE_MAP = {"IMPLEMENTANDO": "IMPLEMENTING"}

# Portuguese equivalents of v2 headings, accepted as "present" so the migration
# does not add a duplicate section that already exists under a v1 name.
V1_HEADING_EQUIV = {
    "Estado atual": "Current state",
    "1. Visão do projeto": "1. Project vision",
    "2. Princípios invioláveis": "2. Inviolable principles",
    "3. Decisões estruturais travadas": "3. Locked structural decisions",
    "4. Perguntas em aberto": "4. Open questions",
    "5. Índice de etapas": "5. Stage index (CANONICAL)",
    "6. Histórico de mudanças estruturais": "6. Structural change history",
    "7. Convenções de decisão do projeto": "7. Project decision conventions",
}


def _copy_tree(src: Path, dst: Path, recorded: dict, root: Path) -> None:
    """Copy a directory, recording hashes of everything written."""
    for item in sorted(src.rglob("*")):
        if item.is_dir():
            continue
        rel = item.relative_to(src)
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        _install_file(item, target)
        recorded[str(target.relative_to(root)).replace("\\", "/")] = \
            manifest.hash_file(target)


def _install_shim(root: Path, prov: providers.Provider,
                  recorded: dict, force: bool) -> str:
    src = CONTENT_DIR / "shims" / prov.shim_source
    dst = root / prov.shim_path
    if dst.exists() and not force:
        return f"  {yellow('skip')}  {prov.shim_path} {dim('(already exists)')}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    _install_file(src, dst)
    recorded[prov.shim_path] = manifest.hash_file(dst)
    return f"  {green('ok')}    {prov.shim_path} {dim('-> ' + prov.invoke)}"


def _install_agent(root: Path, prov: providers.Provider, recorded: dict, model: str | None = None) -> str:
    """Install the provider's read-only subagent, if it has one. Never overwrites a file that exists:
    an agent of the owner's own, even one with the same name, stays untouched and unmanaged.

    ``model`` (Q-05) is the owner's choice for the agent's `model:` line; without one the kit's default stays."""
    if not prov.agent_path:
        return ""
    src = CONTENT_DIR / "agents" / prov.agent_source
    dst = root / prov.agent_path
    if dst.exists():
        return f"  {yellow('skip')}  {prov.agent_path} {dim('(already exists, kept as it is)')}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    _install_file(src, dst)
    if model:
        dst.write_text(_agent_model.set_model(dst.read_text(encoding="utf-8"), model), encoding="utf-8", newline="\n")
    recorded[prov.agent_path] = manifest.hash_file(dst)
    shown = _agent_model.get_model(dst.read_text(encoding="utf-8"))
    return (f"  {green('ok')}    {prov.agent_path} "
            f"{dim('(read-only audit subagent' + (f', model: {shown}' if shown else '') + ')')}")


_AUDIT_MODEL_CHOICES = {
    "1": ("opus", "recommended: the audit decides whether a spec may be locked, and a measured study found a "
                  "smaller model missing real blockers"),
    "2": ("inherit", "use whatever model the session runs on (you control the cost, the audit may be weaker)"),
}


def _audit_model_arg(value: str) -> str:
    if value not in _agent_model.MODELS:
        raise argparse.ArgumentTypeError(f"invalid audit model {value!r} (choose opus or inherit)")
    return value


def _choose_audit_model(args, root: Path, chosen: list, interactive: bool) -> str | None:
    """Q-05: the model of the audit agent. `--audit-model` wins; an interactive run asks (only when an agent
    would be installed, and not when the project already has one); anything else takes the kit's default."""
    new_agents = [p for p in chosen if p.agent_path and not (root / p.agent_path).exists()]
    if not new_agents:
        return None
    flagged = getattr(args, "audit_model", None)
    if flagged:
        return flagged
    if not interactive:
        return _agent_model.DEFAULT
    print(bold("\nModel of the audit agent") + dim("  (change later in its front matter; update keeps your choice)"))
    for key, (name, why) in _AUDIT_MODEL_CHOICES.items():
        print(f"  {key}) {name:<8} {dim(why)}")
    raw = input("Choose [1]: ").strip().lower()
    by_name = {name: name for name, _ in _AUDIT_MODEL_CHOICES.values()}
    return _AUDIT_MODEL_CHOICES.get(raw, (by_name.get(raw, _agent_model.DEFAULT), ""))[0]


def _detect_providers(root: Path) -> list[str]:
    """Scan the project root for existing shim paths; return detected keys.

    Used only when a manifest is absent or lists no providers. ``generic`` is
    skipped as a detector because its shim_path (AGENTS.md) is not
    provider-specific -- a real provider is reported by its own shim file.
    """
    detected: list[str] = []
    for p in providers.PROVIDERS:
        if p.key == "generic":
            continue
        if (root / p.shim_path).exists():
            detected.append(p.key)
    return detected


def _detect_language(root: Path) -> tuple[str, str]:
    """Heuristic seed of the project language from the v1 constitution.

    Returns (code, confidence) where confidence is ``"detected"`` or
    ``"default"``. The migration-TODO ALWAYS asks the owner to confirm before
    the value is written -- this only proposes.
    """
    c = root / ".sdd" / "constitution.md"
    if not c.exists():
        return ("pt-BR", "default")
    try:
        text = c.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ("pt-BR", "default")

    if re.search(r"[一-鿿]", text):
        return ("zh", "detected")
    lowered = text.lower()
    # Markers that belong to one language only ("etapas" is both PT and ES, so it
    # is not used). Case-insensitive: "Proyecto" and "proyecto" are the same word.
    markers = {
        "pt-BR": ("estado atual", "decisões", "decisoes", "visão", "visao", "princípios", "principios",
                  "projeto", "questões", "questoes", "travad", "não", "você"),
        "es": ("estado actual", "decisiones", "visión", "vision del", "proyecto", "principios inviolables",
               "cuestiones", "¿", "ñ"),
        "en": ("current state", "project vision", "locked structural decisions", "open questions",
               "inviolable principles"),
    }
    scores = {lang: sum(lowered.count(word) for word in words) for lang, words in markers.items()}
    best = max(scores, key=lambda lang: scores[lang])
    if scores[best] and list(scores.values()).count(scores[best]) == 1:
        return (best, "detected")
    return ("pt-BR", "default")  # SDD v1 default


def _kit_hash(rel_source: Path) -> str:
    """Hash of a bundled content file (to detect kit-identical copies)."""
    return manifest.hash_file(rel_source)


def _backup_managed(root: Path, sdd: Path,
                    old: dict | None, recorded: dict,
                    include_roadmap: bool = False) -> tuple[Path | None, list[str]]:
    """Back up existing managed files before overwriting. Returns (backup_dir,
    backed-up relative paths). When ``old`` is None (v1, no manifest) every
    existing managed file is backed up -- there is no baseline to diff against.
    When ``old`` exists, only hand-edited files (current hash != recorded) are
    backed up. kit-identical files (no user content to lose) are skipped.

    The backup lives in a timestamped subdir so repeated migrates never clobber
    a prior backup.
    """
    managed_paths: list[Path] = []
    for name in MANAGED_ROOT_FILES:
        f = sdd / name
        if f.exists():
            managed_paths.append(f)
    for d in MANAGED_DIRS:
        dd = sdd / d
        if dd.exists():
            managed_paths.extend(x for x in dd.rglob("*") if x.is_file())
    # Shims referenced by an existing manifest, if any.
    if old:
        for rel in old.get("managed_files", {}):
            f = root / rel
            if f.exists() and f not in managed_paths:
                managed_paths.append(f)

    to_backup: list[Path] = []
    old_files = old.get("managed_files", {}) if old else {}
    src_sdd = CONTENT_DIR / "sdd"
    for f in managed_paths:
        rel = str(f.relative_to(root)).replace("\\", "/")
        cur_hash = manifest.hash_file(f)
        # Skip if byte-identical to the kit's own source (no user content lost).
        kit_rel = {
            ".sdd/README.md": src_sdd / "README.md",
        }.get(rel)
        if kit_rel and kit_rel.exists() and cur_hash == manifest.hash_file(kit_rel):
            continue
        # Only back up hand-edited files (current differs from recorded).
        if old and rel in old_files and manifest.matches_recorded(f, old_files[rel]):
            continue  # unmodified since last install -- nothing to lose
        to_backup.append(f)

    # Migration's later agent task may rewrite this user-owned file. Always
    # retain its original bytes, regardless of the manifest or kit hash.
    roadmap = sdd / "roadmap.md"
    if include_roadmap and roadmap.is_file() and roadmap not in to_backup:
        to_backup.append(roadmap)

    if not to_backup:
        return (None, [])

    ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    bdir = sdd / ".pre-migrate-backup" / ts
    bdir.mkdir(parents=True, exist_ok=True)
    backed: list[str] = []
    for f in to_backup:
        rel = str(f.relative_to(root)).replace("\\", "/")
        # Flatten any leading .sdd/ so backups sit at a readable depth.
        flat = rel
        dst = bdir / flat
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dst)
        backed.append(rel)
    return (bdir, backed)


def _roadmap_non_table_lines(path: Path) -> tuple[int, int]:
    """Count physical lines and non-table lines at risk in a roadmap.

    This is deliberately conservative: headings and boilerplate count too,
    while custom cells in tables require separate review of the full diff.
    """
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return len(lines), sum(bool(line.strip()) and not line.lstrip().startswith("|")
                           for line in lines)


def _normalize_file(path: Path) -> bool:
    """Rewrite a file as UTF-8 (no BOM) with LF line endings. Idempotent.
    Returns True if the bytes changed."""
    data = path.read_bytes()
    # Strip BOM if present.
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    text = data.decode("utf-8", errors="replace")
    new_text = text.replace("\r\n", "\n").replace("\r", "\n")
    new_bytes = new_text.encode("utf-8")
    if new_bytes == path.read_bytes():
        return False
    path.write_bytes(new_bytes)
    return True


# -------------------------------------------------------------------- init

_DOC_LEVEL_COST = {
    "off": "only the SDD artifacts; nothing extra to keep true",
    "minimal": "SDD artifacts plus a good README; cheap to keep",
    "medium": "adds architecture, data model, API, glossary and a mirror of the decisions; refreshed on each stage close",
    "comprehensive": "numbered, versioned corpus (DOC-NNN) with a drift section at close; the most upkeep",
}


def _init_doc_flag(raw) -> str | None:
    """The level a `--docs` value stands for: no flag is `None`, a bare `--docs` (or `True`) is `minimal`."""
    if raw in (None, False, ""):
        return None
    if raw is True:
        return "minimal"
    return _doc_level.normalize(str(raw))


def _docs_level_arg(value: str) -> str:
    level = _doc_level.normalize(value)
    if level is None:
        raise argparse.ArgumentTypeError(
            f"invalid documentation level {value!r} (choose off, minimal, medium or comprehensive)")
    return level


def _ask_doc_level(root: Path) -> str:
    """Offer the four documentation levels with what each costs; the default is what the project's own signals suggest."""
    recommended, reason = _docs_plan.recommend_depth(_docs_plan.project_signals(root))
    print(bold("\nDocumentation level"))
    for number, level in enumerate(_doc_level.LEVELS, 1):
        star = "  (recommended)" if level == recommended else ""
        print(f"  {number}) {level:<13} {dim(_DOC_LEVEL_COST[level])}{star}")
    print(dim(f"  recommendation: {recommended} -- {reason}"))
    default = _doc_level.LEVELS.index(recommended) + 1
    raw = input(f"Choose [{default}]: ").strip().lower()
    if raw.isdigit() and 1 <= int(raw) <= len(_doc_level.LEVELS):
        return _doc_level.LEVELS[int(raw) - 1]
    return _doc_level.normalize(raw) or recommended


def cmd_init(args) -> None:
    root = Path(args.path).resolve()
    if not root.exists():
        die(f"path does not exist: {root}")

    discovery = _load_discovery(args.discovery) if getattr(args, "discovery", None) else None
    if discovery:
        # Confirmation happens before the kit creates even its first directory.
        print(_discovery_summary(discovery))
        if not args.yes:
            if not sys.stdin.isatty():
                die("--discovery without a TTY requires --yes after a valid discovery file")
            if input("Create this project from the discovery? [y/N]: ").strip().lower() not in {"y", "yes"}:
                print("aborted.")
                return

    existing = manifest.load(root)
    if existing and not args.force:
        print(f"{yellow('note:')} .sdd/ already initialized "
              f"(kit {existing.get('kit_version')}).")
        print("      Use 'sddkit migrate --to v4' to upgrade, or --force to "
              "reinstall managed files.")
        raise SystemExit(0)

    interactive = sys.stdin.isatty() and not args.yes

    # --- language -----------------------------------------------------
    language = args.language or (discovery or {}).get("project", {}).get("language")
    if not language:
        if interactive:
            print(bold("\nLanguage for interactions and generated artifacts"))
            print(dim("  (skill instructions stay in English regardless)"))
            for k, (code, label) in LANGUAGES.items():
                print(f"  {k}) {label} [{code}]")
            choice = input("Choose [1]: ").strip() or "1"
            language = LANGUAGES.get(choice, LANGUAGES["1"])[0]
        else:
            language = "pt-BR"

    # --- providers ----------------------------------------------------
    chosen: list[providers.Provider] = []
    if args.provider:
        for key in args.provider:
            p = providers.get(key)
            if not p:
                die(f"unknown provider '{key}'. Run 'sddkit providers' to list.")
            chosen.append(p)
    elif interactive:
        print(bold("\nWhich AI agent(s) will use this project?"))
        print(dim("  Multiple allowed (e.g. 1,3) -- they all share one .sdd/"))
        for i, p in enumerate(providers.PROVIDERS, 1):
            print(f"  {i:>2}) {p.name} {dim('[' + p.kind + ']')}")
        raw = input("Choose [1]: ").strip() or "1"
        for tok in raw.replace(" ", "").split(","):
            if tok.isdigit() and 1 <= int(tok) <= len(providers.PROVIDERS):
                chosen.append(providers.PROVIDERS[int(tok) - 1])
        if not chosen:
            die("no valid provider selected")
    else:
        chosen = [providers.BY_KEY["generic"]]

    # --- feature flags -------------------------------------------------
    # L-02: the documentation answer is a level. `--docs` alone means minimal; a discovery that only has the
    # boolean `true` imports as the legacy `on` (level to confirm), like a constitution written before L-01.
    doc_token = _init_doc_flag(getattr(args, "docs", None))
    features = {
        "estimation": bool(args.estimation),
        "documentation": bool(doc_token and doc_token != "off"),
        "tracks": bool(args.tracks),
        "edd": bool(getattr(args, "edd", False)),
    }
    if discovery:
        for key in features:
            if key in discovery.get("features", {}):
                features[key] = discovery["features"][key]
        discovered = _doc_level.normalize(discovery.get("documentation_level"))
        if discovered:
            doc_token, features["documentation"] = discovered, discovered != "off"
        elif features["documentation"]:
            doc_token = "on"
    if interactive and not discovery and not args.estimation and not args.docs and not args.tracks:
        print(bold("\nOptional features") + dim("  (toggle later in the constitution)"))
        features["estimation"] = input(
            "  Track schedule estimates? [y/N]: ").strip().lower().startswith("y")
        doc_token = _ask_doc_level(root)
        features["documentation"] = doc_token != "off"
        features["tracks"] = input(
            "  Enable parallel tracks (sdd-track)? [y/N]: "
        ).strip().lower().startswith("y")

    if not features["documentation"]:
        doc_token = "off"
    elif doc_token in (None, "off"):
        doc_token = "on"

    # --- install -------------------------------------------------------
    print(bold(f"\nInstalling SDD kit {KIT_VERSION} into {root}"))
    recorded: dict[str, str] = {}
    sdd_src = CONTENT_DIR / "sdd"
    sdd_dst = root / ".sdd"
    sdd_dst.mkdir(exist_ok=True)

    for name in MANAGED_ROOT_FILES:
        _install_file(sdd_src / name, sdd_dst / name)
        recorded[f".sdd/{name}"] = manifest.hash_file(sdd_dst / name)
        print(f"  {green('ok')}    .sdd/{name}")

    for d in MANAGED_DIRS:
        _copy_tree(sdd_src / d, sdd_dst / d, recorded, root)
        print(f"  {green('ok')}    .sdd/{d}/")

    # user-owned files with seed: only created if absent, never overwritten. The
    # constitution/roadmap get placeholder substitution; CHANGELOG.md is a pure
    # template copy (English skeleton, no placeholders) — it is user-owned so a
    # migrate never discards the project's accumulated structural history.
    for name in ("constitution.md", "roadmap.md"):
        target = sdd_dst / name
        if target.exists():
            print(f"  {yellow('keep')}  .sdd/{name} {dim('(yours, untouched)')}")
        else:
            text = (sdd_src / name).read_text(encoding="utf-8")
            text = text.replace("{{LANGUAGE}}", language)
            text = text.replace("{{ESTIMATION}}",
                                "on" if features["estimation"] else "off")
            text = text.replace("{{DOCUMENTATION}}", doc_token)
            text = text.replace("{{TRACKS}}",
                                "on" if features["tracks"] else "off")
            text = text.replace("{{EDD}}", "on" if features["edd"] else "off")
            target.write_text(text, encoding="utf-8", newline="\n")
            print(f"  {green('ok')}    .sdd/{name}")

    cg = sdd_dst / "CHANGELOG.md"
    if cg.exists():
        print(f"  {yellow('keep')}  .sdd/CHANGELOG.md {dim('(yours, untouched)')}")
    else:
        _install_file(sdd_src / "templates" / "CHANGELOG.template.md", cg)
        print(f"  {green('ok')}    .sdd/CHANGELOG.md")

    evaluation_dir = sdd_dst / "kit-evaluation"
    evaluation = evaluation_dir / "README.md"
    if evaluation.exists():
        print(f"  {yellow('keep')}  .sdd/kit-evaluation/README.md {dim('(yours, untouched)')}")
    else:
        evaluation_dir.mkdir(exist_ok=True)
        _install_file(sdd_src / "templates" / "kit-evaluation.template.md", evaluation)
        print(f"  {green('ok')}    .sdd/kit-evaluation/README.md")
        print(dim("  suggestion: add /.sdd/kit-evaluation/ to .gitignore (local evaluation evidence)"))

    (sdd_dst / "stages").mkdir(exist_ok=True)
    (sdd_dst / "stages" / ".gitkeep").touch()

    (sdd_dst / "tracks").mkdir(exist_ok=True)
    (sdd_dst / "tracks" / ".gitkeep").touch()

    ga = root / ".gitattributes"
    if not ga.exists():
        _install_file(CONTENT_DIR / "gitattributes.txt", ga)
        print(f"  {green('ok')}    .gitattributes {dim('(enforces LF)')}")

    audit_model = _choose_audit_model(args, root, chosen, interactive)
    print(bold("\nProvider shims"))
    for p in chosen:
        print(_install_shim(root, p, recorded, args.force))
        if p.agent_path:
            print(_install_agent(root, p, recorded, audit_model))

    initial_manifest = manifest.build(KIT_VERSION, language, [p.key for p in chosen], features, recorded)
    initial_manifest["dashboard_renderer"] = _normalize_dashboard_renderer(
        getattr(args, "dashboard_ui", None)) or "static"
    if _doc_level.normalize(doc_token):
        initial_manifest["documentation_level"] = _doc_level.normalize(doc_token)
    manifest.save(root, initial_manifest)

    if discovery:
        _apply_discovery(root, discovery)
        print(f"  {green('ok')}    discovery bootstrap (backlog, index, 001-{discovery['stages'][0]['slug']}/)")

    print(bold("\nDone.") + f"  language={language}  "
          f"estimation={'on' if features['estimation'] else 'off'}  "
          f"docs={doc_token}  "
          f"tracks={'on' if features['tracks'] else 'off'}")
    if features["documentation"]:
        if not getattr(args, "yes", False) and sys.stdin.isatty() \
                and _docs_plan.Console().confirm("\nPlan the project documentation now ('sddkit document')?", False):
            cmd_document(argparse.Namespace(path=str(root), answers=None, resume=False, create_stubs=False,
                                            dry_run=False, json=False))
        else:
            print(dim("\nDocumentation is on: run 'sddkit document' when you are ready to plan it."))
    phase = "DECIDING audit of the imported decisions" if discovery else "INITIALIZING phase"
    print(dim("\nNext: open your agent and trigger "
              f"{chosen[0].invoke} -- it will read .sdd/ and start the {phase}."))


# --------------------------------------------------------------- providers

def cmd_providers(args) -> None:
    if args.plain:
        print("\n".join(providers.keys()))
        return
    print(bold(f"Supported providers ({len(providers.PROVIDERS)})\n"))
    w = max(len(p.key) for p in providers.PROVIDERS)
    for p in providers.PROVIDERS:
        print(f"  {bold(p.key.ljust(w))}  {p.name}")
        print(f"  {' ' * w}  {dim(p.kind + ' | ' + p.shim_path + ' | ' + p.invoke)}")
    print(dim("\nUse: sddkit init --provider <key> [--provider <key> ...]"))
    print(dim("Machine-readable list: sddkit providers --plain"))


# -------------------------------------------------------------------- docs

# Sentinel for "--md was given with no FILE": resolved in cmd_docs, not at parse
# time, because the right default depends on whether .sdd/ exists in the cwd.
_MD_DEFAULT = object()


def cmd_docs(args) -> None:
    text = (CONTENT_DIR / "USAGE.md").read_text(encoding="utf-8")
    text = text.replace("{{VERSION}}", KIT_VERSION)
    text = text.replace("{{PROVIDERS}}", ", ".join(providers.keys()))
    if args.md:
        if args.md is _MD_DEFAULT:
            out = Path(".sdd/SDD-USAGE.md") if Path(".sdd").is_dir() else Path("SDD-USAGE.md")
        else:
            out = Path(args.md)
        out.write_text(text, encoding="utf-8", newline="\n")
        print(f"{green('ok')}  wrote {out.resolve()}")
    else:
        print(text)


# ``docs`` was the original name of this command.  Keep it as a compatibility
# alias until v5, but make the unambiguous name available to people and agents.
def cmd_manual(args) -> None:
    cmd_docs(args)


def cmd_skills(args) -> None:
    """List the kit's skills with a one-line summary of each, read from the skills themselves (read-only)."""
    root = Path(args.path).resolve()
    project_dir = root / ".sdd" / "skills"
    in_project = project_dir.is_dir()
    skills_dir = project_dir if in_project else CONTENT_DIR / "sdd" / "skills"
    constitution = root / ".sdd" / "constitution.md"
    text = constitution.read_text(encoding="utf-8", errors="replace") if in_project and constitution.is_file() else None
    state = _scope_state(root)[0] if in_project else None
    skills = _skills.collect(skills_dir, text)
    source = ("this project's .sdd/skills/" if in_project else f"the installed kit {KIT_VERSION} (no .sdd/ here)")
    if args.json:
        _emit_json({"command": "skills", "source": "project" if in_project else "kit", "state": state,
                    "skills": skills})
        return
    print(bold("SDD skills") + dim(f"  ({len(skills)}, from {source})"))
    sections = (("Phases: one per state of the machine, loaded by the shim", "phase"),
                ("Cross-cutting: valid in any state", "cross-cutting"))
    for title, kind in sections:
        print(bold(f"\n{title}"))
        for item in (x for x in skills if x["kind"] == kind):
            here = state is not None and item["state"] == state
            tag = f"{item['state']:<13}" if kind == "phase" else ""
            note = ""
            if item["enabled"] is False:
                note = yellow("  [off in this project: turn the feature on in the constitution Settings]")
            marker = green(">") if here else " "
            print(f" {marker} {item['name']:<14} {dim(tag)} {item['summary']}{note}")
    if state:
        marked = any(x["state"] == state for x in skills)
        print(dim(f"\n  > = the skill for the current state ({state})." if marked
                  else f"\n  Current state: {state} (no phase skill runs in it)."))
    print(dim("\nEach skill is a file: .sdd/skills/<name>/SKILL.md. Your agent loads it by itself from the state; "
              "read one to see its steps.\n`sddkit manual` explains the workflow; `sddkit update --notes` says what changed in the kit."))


def _constitution_sections(path: Path) -> list[tuple[str, int]]:
    """Return H2 headings and their UTF-8 byte sizes (read-only)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    matches = list(re.finditer(r"(?m)^##\s+(.+?)\s*$", text))
    result = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        result.append((match.group(1), len(text[match.start():end].encode("utf-8"))))
    return result


def _context_payload(root: Path, budget: bool = False) -> dict:
    sdd = root / ".sdd"
    constitution = sdd / "constitution.md"
    if not constitution.is_file():
        die(f"no .sdd/constitution.md found in {root}")
    text = constitution.read_text(encoding="utf-8", errors="replace")
    # Settings and Current state are deliberately the only constitution content
    # loaded during session startup.  Skills load other sections on demand.
    cutoff = re.search(r"(?m)^##\s+1\.\s", text)
    startup = text[:cutoff.start()] if cutoff else text
    state, stage = _scope_state(root)
    data = {"version": 1, "command": "context", "project": str(root),
            "cli_path": _cli_executable_path(),
            "settings_and_current_state": startup, "state": state,
            "active_stage": stage}
    if stage:
        active = _find_stage(root, stage)
        data["active_paths"] = ({name: str((active / name).relative_to(root)).replace("\\", "/")
                                 for name in ("spec.md", "todo.md") if (active / name).exists()}
                                if active else {})
    if budget:
        def row(kind: str, path: Path, size: int, part: str = "") -> dict:
            rel = str(path.relative_to(root)).replace("\\", "/")
            return {"class": kind, "path": rel, "part": part, "bytes": size,
                    "estimated_tokens": (size + 3) // 4}

        head_bytes = len(startup.encode("utf-8"))
        total_bytes = len(text.encode("utf-8"))
        rows = []
        if (sdd / "README.md").is_file():
            rows.append(row("hot", sdd / "README.md", (sdd / "README.md").stat().st_size))
        rows.append(row("hot", constitution, head_bytes, "Settings + Current state"))
        # Provider shims are read by the host agent before anything else.
        for key in (manifest.load(root) or {}).get("providers") or []:
            entry = next((x for x in providers.PROVIDERS if x.key == key), None)
            if entry and (root / entry.shim_path).is_file():
                rows.append(row("hot", root / entry.shim_path, (root / entry.shim_path).stat().st_size))
        rows.append(row("cold", constitution, total_bytes - head_bytes, "sections 1-7, on demand"))
        for name in ("roadmap.md", "estimates.md", "CHANGELOG.md"):
            if (sdd / name).is_file():
                rows.append(row("cold", sdd / name, (sdd / name).stat().st_size))
        data["budget"] = rows
        hot_bytes = sum(x["bytes"] for x in rows if x["class"] == "hot")
        data["startup_estimated_tokens"] = (hot_bytes + 3) // 4
        # What startup cost when the whole constitution was read (pre-4.1.0 shims).
        data["full_read_estimated_tokens"] = (hot_bytes + total_bytes - head_bytes + 3) // 4
    return data


def _find_project_root(start: Path) -> Path:
    """The nearest folder at or above ``start`` that has a ``.sdd/`` (D-03), like Git finds ``.git``.
    ``start`` itself when none does, so a folder with no project above it still says "not an SDD
    project". Used by the read-only commands only; commands that write keep the folder they were given."""
    for candidate in (start, *start.parents):
        if (candidate / ".sdd").is_dir():
            return candidate
    return start


def _ignore_active_view(root: Path) -> None:
    """Add the two generated paths to .gitignore when Git would see them."""
    ignore = root / ".gitignore"
    lines = ignore.read_text(encoding="utf-8").splitlines() if ignore.is_file() else []
    probes = (f".sdd/stages/{_active.LINKS_DIR}/probe", f".sdd/{_active.POINTER}")
    missing = [entry for entry, probe in zip(_active.IGNORE_ENTRIES, probes, strict=True)
               if entry not in lines and _git_already_ignores(root, probe, no_index=True) is False]
    if missing:
        _append_gitignore(root, "# sddkit active: generated view of the open stages", missing)


def cmd_active(args) -> None:
    root = Path(args.path).resolve()
    if not (root / ".sdd").is_dir():
        die(f"no .sdd/ found in {root}")
    command = args.active_command
    try:
        if command == "off":
            _active.set_state(root, False)
            _active.remove(root)
            print("off")
            return
        if command == "on":
            _active.set_state(root, True)
        elif not _active.state(root):
            print(f"off: `{CLI_NAME} active on` turns it on")
            return
        result = _active.sync(root)
        if command == "on":
            _ignore_active_view(root)
    except (OSError, ValueError) as exc:
        die(str(exc))
    for problem in result["problems"]:
        print(f"warning: {problem}", file=sys.stderr)
    print(f"open stages: {', '.join(result['open']) or '(none)'} -> .sdd/stages/{_active.LINKS_DIR}/")
    if command == "on":
        print(f"tip: exclude .sdd/stages/{_active.LINKS_DIR}/ from linters that follow links")


def cmd_context(args) -> None:
    given = Path(args.path).resolve()
    project = _find_project_root(given)
    _active.refresh(project)
    data = _context_payload(project, args.budget)
    if args.json:
        _emit_json(data)
        return
    print(dim(f"{CLI_NAME} executable: {data['cli_path']}"))
    if Path(data["project"]) != given:
        print(dim(f"project root: {data['project']} (found above {given})"))
    print(data["settings_and_current_state"].rstrip())
    print(f"\nActive stage: {data['active_stage'] or '(none)'}")
    for name, path in data.get("active_paths", {}).items():
        print(f"  {name}: {path}")
    if args.budget:
        print("\nContext budget (bytes/4 is an estimate):")
        for row in data["budget"]:
            part = f" ({row['part']})" if row.get("part") else ""
            print(f"  {row['class']:4} {row['path']}{part}: {row['bytes']} B ~= {row['estimated_tokens']} tokens")
        print(f"  startup total: ~= {data['startup_estimated_tokens']} tokens "
              f"(reading the whole constitution would be ~= {data['full_read_estimated_tokens']})")


# ----------------------------------------------------------------- migrate

def cmd_doctor(args) -> None:
    """Audit the project's `.sdd/` — mojibake + user-file hygiene. Reports only;
    never rewrites a file."""
    given = Path(args.path).resolve()
    root = _find_project_root(given)
    sdd = root / ".sdd"
    if getattr(args, "slim", False):
        constitution = sdd / "constitution.md"
        if not constitution.is_file():
            die(f"no .sdd/constitution.md found in {root}")
        slim_text = constitution.read_text(encoding="utf-8", errors="replace")
        report = _slim.plan(slim_text, _slim.declared_limits(slim_text).get("constitution"))
        if getattr(args, "json", False):
            _emit_json({"version": 1, "command": "doctor", "mode": "slim", "project": str(root), **report})
        else:
            print(_slim.render(report, str(root)))
        return
    if getattr(args, "json", False):
        payload = _doctor_payload(root)
        _emit_json(payload)
        if payload["status"]:
            raise SystemExit(payload["status"])
        return

    print(bold(f"doctor — {root}"))
    if root != given:
        print(dim(f"  project root found above {given}"))
    print(dim(f"  {CLI_NAME} executable: {_cli_executable_path()}"))

    # --- SDD presence + version -------------------------------------------
    # The doctor's first job is to tell whether this is an SDD project at all,
    # and which kit version is installed. The rest of the audit (mojibake +
    # hygiene) only makes sense once an .sdd/ exists.
    if not sdd.exists():
        print(f"  {yellow('note')}  no .sdd/ here — not an SDD project.")
        print(dim("        Run 'sddkit init' to scaffold one."))
        raise SystemExit(0)

    m = manifest.load(root)
    if m is None:
        # Legacy v1 install: no .sdd/.sdd-manifest.json. Same literal used by
        # `migrate` (cmd_migrate) so the two commands agree on what to call it.
        project_ver = "v1 (no manifest)"
        print(f"  sdd    {project_ver}")
        print(dim("        Legacy install (no .sdd/.sdd-manifest.json). "
                  "Run 'sddkit migrate --to v4' to record a manifest and upgrade."))
    else:
        project_ver = m.get("kit_version") or "unknown"
        print(f"  sdd    {project_ver}")
    print()

    # --- mojibake ---
    reports = _mojibake.scan_tree(sdd)
    v2_files, v1_only = _mojibake.classify_reports(reports)
    non_utf8 = [r for r in reports if not r.is_utf8]

    status = 0
    if v2_files:
        status = 1
        print(red(f"\n{red('ERROR')} double-encoding mojibake (v2) in "
                  f"{len(v2_files)} file(s) — deterministic, fixable with "
                  "--fix-mojibake"))
        for r in v2_files:
            rel = r.path.relative_to(root)
            sample = r.v2[0].snippet if r.v2 else ""
            print(f"  {red('v2')}   {rel} {dim('(' + str(len(r.v2)) + ' hits)')} "
                  f"{dim('e.g. ' + repr(sample))}")
        print(dim("    Repair: re-run migrate with --fix-mojibake (only v2 is "
                  "touched; v1 `?` is left for manual review)."))

    if v1_only:
        print(yellow(f"\n{yellow('WARN')} accent-loss (`?` for accents, v1) in "
                     f"{len(v1_only)} file(s) — NOT auto-fixed: a `?` next to a "
                     "letter may be a real question mark. Review by hand."))
        show_all = bool(getattr(args, "all", False))
        # A handful of hits is shown where it is; only a long list needs --all (K-10).
        show_lines = show_all or sum(len(r.v1) for r in v1_only) <= _V1_LINES_SHOWN
        for r in v1_only if show_all else v1_only[:20]:
            rel = r.path.relative_to(root)
            print(f"  {yellow('v1')}   {rel} {dim('(' + str(len(r.v1)) + ' hits)')}")
            if show_lines:
                for hit in r.v1:
                    print(dim(f"         {hit.line}:{hit.column}  {hit.snippet!r}"))
        if len(v1_only) > 20 and not show_all:
            print(dim(f"    ...and {len(v1_only) - 20} more files"))
        if not show_lines:
            print(dim("    (doctor --all lists each line and snippet)"))

    if non_utf8:
        status = max(status, 1)
        print(red(f"\n{red('ERROR')} {len(non_utf8)} file(s) are not valid UTF-8"))
        for r in non_utf8:
            print(f"  {red('enc')}  {r.path.relative_to(root)}")

    if not reports:
        print(green("  ok    no mojibake detected"))

    # --- session (read-only) ---
    session_data = _session.load(root)
    session_issues = _session.validate(root, session_data)
    if session_data and not session_data.get("invalid"):
        print(f"  session {session_data.get('state', 'unknown').lower()} "
              f"stage={session_data.get('active_stage') or '(none)'}")
    for issue in session_issues:
        print(yellow(f"  WARN session: {issue}"))

    # --- user-file hygiene (audit-only) ---
    hyg = _user_files.scan_hygiene(sdd)
    print(bold("\nhygiene — stages & indexes"))
    if hyg.closed_with_open_todo:
        print(yellow(f"  {yellow('WARN')} closed stage with open todo.md "
                     f"checkboxes ({len(hyg.closed_with_open_todo)}):"))
        note = dim('(report.md exists; complete the work or '
                   'record the divergence in report §7)')
        for d in hyg.closed_with_open_todo:
            print(f"    - {d.stage}: {d.open_checkboxes}/{d.total_checkboxes} "
                  f"unchecked {note}")
    else:
        print(green("  ok    no closed stage with open checkboxes"))

    if hyg.spec_without_todo:
        print(yellow(f"  {yellow('WARN')} stage with spec but no todo.md "
                     f"({len(hyg.spec_without_todo)}):"))
        for name in hyg.spec_without_todo:
            print(f"    - {name}")
    else:
        print(green("  ok    every spec'd stage has a todo.md"))

    if hyg.track_divergences:
        # A closed track that was not archived yet is a note, here as in `--json` (K-11).
        only_notes = all(t.kind == "closed_in_place" for t in hyg.track_divergences)
        label = "note " if only_notes else "WARN"
        print(yellow(f"  {yellow(label)} track hygiene "
                     f"({len(hyg.track_divergences)}):"))
        for t in hyg.track_divergences:
            print(f"    - {t.track} [{t.kind}]: {t.detail}")

    if not hyg.changelog_exists:
        print(yellow("  note  no CHANGELOG.md — the constitution §6 is an index "
                     "pointing here; create it with 'sddkit init' (new) or migrate "
                     "(legacy)."))
    else:
        print(green("  ok    CHANGELOG.md present"))

    # --- everything else the JSON report carries (size, structure, settings, EDD,
    # backlog, documentation, tracks, worktrees...). Without this the human report
    # said "clean." while `doctor --json` listed problems.
    payload = _doctor_payload(root)
    others = [f for f in payload["findings"] if f["code"] not in _DOCTOR_PRINTED_ABOVE]
    if others:
        print(bold("\nfindings"))
        for item in _findings.group(others):
            label = {"error": red("ERROR"), "warn": yellow("WARN "), "note": dim("note ")}[item["severity"]]
            more = f" (x{item['count']})" if item["count"] > 1 else ""
            print(f"  {label} {item['code']}{more}: {item['message']}")
            if item["hint"]:
                print(dim(f"        fix: {item['hint']}"))
            if getattr(args, "all", False) and item["count"] > 1:
                for member in item["members"]:
                    print(dim(f"          - {_findings.location(member)}"))
            elif item["count"] > 1:
                print(dim("          (doctor --all lists each one)"))
    status = max(status, payload["status"])
    if status:
        raise SystemExit(status)
    # Every kind of warning shown, whether in its own section or under "findings" (K-11).
    pending = {f["code"] for f in payload["findings"] if f["severity"] == "warn"}
    if pending:
        print(yellow(f"\n{len(pending)} kind(s) of finding to review — see above."))
    else:
        print(bold("\nclean."))


# Up to this many accent-loss hits, the report prints line and snippet without --all.
_V1_LINES_SHOWN = 10


# Codes the human report already prints in its own sections above.
_DOCTOR_PRINTED_ABOVE = {"mojibake_v1", "mojibake_v2", "invalid_utf8", "spec_without_todo", "closed_open_todo",
                         "track_not_started", "track_not_incorporated", "session_inconsistent"}


_STAGE_NUMBER_RE = re.compile(r"\b(\d{3}(?:-[A-Za-z])?)\b")


def _find_stage(root: Path, raw: str, track: str | None = None) -> Path | None:
    """Resolve a stage folder from an ``Active stage`` value without dying.

    The field is free text in real projects ("Etapa 091 (`slug`) especificada e
    travada..."), so try, in order: the value as a folder name, each backticked
    slug (folder name or ``NNN-<slug>`` suffix), then a lone ``NNN`` number.
    """
    base = root / ".sdd" / "tracks" / track / "stages" if track else root / ".sdd" / "stages"
    if not base.is_dir():
        return None
    folders = [p for p in base.iterdir() if p.is_dir()]
    slugs = [x.strip() for x in re.findall(r"`([^`]+)`", raw)]
    for token in slugs + [raw.strip()]:
        if not token:
            continue
        exact = [p for p in folders if p.name == token]
        if exact:
            return exact[0]
        suffixed = [p for p in folders if p.name.endswith("-" + token)]
        if len(suffixed) == 1:
            return suffixed[0]
    for number in _STAGE_NUMBER_RE.findall(raw):
        prefixed = [p for p in folders if p.name.startswith(number + "-")]
        if len(prefixed) == 1:
            return prefixed[0]
    return None


# An `Active stage` value that opens by saying there is none: "(none)", "**nenhuma** — ...", a lone dash.
_NO_STAGE_RE = re.compile(r"(?i)^[\s*_(\[`]*(?:(?:none|nenhuma?|n/a)(?![A-Za-z0-9-])|[—–-]+[\s*_)\]`]*$)")


def _scope_state(root: Path, track: str | None = None) -> tuple[str | None, str | None]:
    """Read the small current-state pointer without owning or rewriting it."""
    path = root / ".sdd" / "tracks" / track / "state.md" if track else root / ".sdd" / "constitution.md"
    if not path.is_file():
        return None, None
    text = path.read_text(encoding="utf-8", errors="replace")
    state = re.search(r"(?im)^[-*]?\s*\*\*(?:State|Estado):\*\*\s*([A-Z_]+)", text)
    stage = re.search(r"(?im)^[-*]?\s*\*\*(?:Active stage|Active stage in this track):\*\*\s*(.+)$", text)
    if not stage:
        return (state.group(1) if state else None, None)
    raw = stage.group(1).strip()
    if _NO_STAGE_RE.match(raw):  # whatever the narrative cites after it (K-13)
        return (state.group(1) if state else None, None)
    found = _find_stage(root, raw, track)
    if found:
        return (state.group(1) if state else None, found.name)
    ticked = re.search(r"`([^`]+)`", raw)
    return (state.group(1) if state else None, (ticked.group(1) if ticked else raw).strip())


def _closing_stages(root: Path) -> frozenset[str]:
    """Stages the project (or one of its tracks) already moved to ``CLOSING``."""
    scopes: list[str | None] = [None]
    tracks = root / ".sdd" / "tracks"
    if tracks.is_dir():
        scopes += [p.name for p in sorted(tracks.iterdir()) if (p / "state.md").is_file()]
    found = set()
    for scope in scopes:
        state, stage = _scope_state(root, scope)
        if state == "CLOSING" and stage:
            found.add(stage)
            found.add(re.sub(r"^\d+[A-Za-z]?-", "", stage))
    return frozenset(found)


def _eval_ids_in(path: Path) -> set[str]:
    """Every ``E-NNN`` id mentioned in a file; empty when the file does not exist."""
    if not path.is_file():
        return set()
    return set(re.findall(r"\bE-\d{3}\b", path.read_text(encoding="utf-8", errors="replace")))


def _stage_eval_ids(stage: Path) -> set[str]:
    return _eval_ids_in(stage / "evals.md")


def _doctor_payload(root: Path) -> dict:
    sdd = root / ".sdd"
    if not sdd.is_dir():
        return {"version": 1, "command": "doctor", "project": str(root),
                "cli_path": _cli_executable_path(),
                "status": 0, "sdd": None, "findings": [{"severity": "note", "code": "no_sdd"}]}
    reports = _mojibake.scan_tree(sdd)
    hyg = _user_files.scan_hygiene(sdd)
    findings: list[dict] = []
    for report in reports:
        rel = str(report.path.relative_to(root)).replace("\\", "/")
        for hit in report.v2:
            findings.append({"severity": "error", "code": "mojibake_v2", "path": rel,
                             "offset": hit.offset, "actionable": True})
        for hit in report.v1:
            findings.append({"severity": "warn", "code": "mojibake_v1", "path": rel,
                             "offset": hit.offset, "actionable": False})
        if not report.is_utf8:
            findings.append({"severity": "error", "code": "invalid_utf8", "path": rel,
                             "actionable": False})
    for stage in hyg.spec_without_todo:
        findings.append({"severity": "warn", "code": "spec_without_todo", "stage": stage})
    for item in hyg.closed_with_open_todo:
        findings.append({"severity": "warn", "code": "closed_open_todo", "stage": item.stage,
                         "open": item.open_checkboxes})
    for item in hyg.track_divergences:
        # closed_in_place is informational (nothing is wrong, the folder just
        # was not archived yet) -- everything else stays a real WARN.
        severity = "note" if item.kind == "closed_in_place" else "warn"
        findings.append({"severity": severity, "code": f"track_{item.kind}",
                         "track": item.track, "track_state": item.track_state, "detail": item.detail})
    stale_links = _tracks.stale_references(sdd, _tracks.closed_track_slugs(sdd), live_only=True)
    if stale_links:  # TK-03: links left behind by `track close --archive`
        findings.append({"severity": "note", "code": "track_link_stale", "count": len(stale_links),
                         "path": stale_links[0]["path"], "line": stale_links[0]["line"]})
    manifest_data = manifest.load(root)
    constitution = sdd / "constitution.md"
    if constitution.is_file():
        ctext = constitution.read_text(encoding="utf-8", errors="replace")
        size = constitution.stat().st_size
        limits = _slim.declared_limits(ctext)
        largest = sorted(_constitution_sections(constitution), key=lambda x: x[1], reverse=True)[:3]
        top = ", ".join(f"{h} {b} B" for h, b in largest)
        # B-01: what costs every session is the start of the file (Settings + Current state), the same
        # cut `sddkit context` makes; that part has a hard limit. The rest is read on demand, so a big
        # constitution is a cold-file note against the project's own ceiling (B-02), not a warning.
        hot_bytes = len(_slim.hot_part(ctext).encode("utf-8"))
        if hot_bytes > _slim.HOT_LIMIT_BYTES:
            findings.append({"severity": "warn", "code": "constitution_oversized", "bytes": hot_bytes,
                             "limit": _slim.HOT_LIMIT_BYTES, "total": size, "top": top,
                             "sections": [{"heading": h, "bytes": b} for h, b in largest]})
        whole_limit = limits.get("constitution", _slim.LIMIT_BYTES)
        if size > whole_limit:
            findings.append({"severity": "note", "code": "cold_file_oversized", "path": ".sdd/constitution.md",
                             "bytes": size, "limit": whole_limit, "hot": hot_bytes, "top": top,
                             "slim_bytes": _slim.recoverable_bytes(ctext),
                             "sections": [{"heading": h, "bytes": b} for h, b in largest]})
        _, weight_tables = _index_checks.add_weight_column(ctext)
        # D-01: the optional column is only worth a note for a project that runs the audit gate (some
        # stage has an audit.md); without it every audited stage gets the full lens set. A project that
        # never audits, and a new one, have nothing to gain and hear nothing.
        if weight_tables and any((sdd / "stages").glob("*/audit.md")):
            findings.append({"severity": "note", "code": "weight_column_missing", "tables": weight_tables,
                             "actionable": True})
        headings = re.findall(r"(?m)^##\s+(.+?)\s*$", ctext)
        duplicates = sorted({h for h in headings if headings.count(h) > 1})
        for heading in duplicates:
            findings.append({"severity": "warn", "code": "duplicate_h2", "heading": heading})
        section = ""
        # Same test `fix --links` applies: a link with a target, outside code (K-09).
        link_lines = {ctext.count("\n", 0, m.start()) + 1
                      for m in _FILE_LINK_RE.finditer(_markdown.mask_code(ctext))}
        for line_no, line in enumerate(ctext.split("\n"), 1):
            if line.startswith("## "):
                section = line[3:].strip()
            if "|" in line and len(line.encode("utf-8")) > 600:
                findings.append({"severity": "warn", "code": "long_table_cell", "line": line_no,
                                 "bytes": len(line.encode("utf-8")), "section": section,
                                 "destination": _slim.destination_for(section) or ""})
            if line_no in link_lines:
                findings.append({"severity": "warn", "code": "abs_file_links", "line": line_no,
                                 "actionable": True})
        settings = {m.group(1).strip().lower(): m.group(2).strip().lower()
                    for m in re.finditer(r"(?m)^[-*]\s+\*\*([^*]+):\*\*\s*([^\n]+)", ctext)}
        feature_names = {"estimation tracking": "estimation", "documentation": "documentation",
                         "parallel tracks": "tracks", "eval driven development": "edd"}
        for label, key in feature_names.items():
            if label in settings and key in (manifest_data or {}).get("features", {}):
                token = settings[label].split()[0]
                # L-01: `Documentation` may hold a level; any level but `off` means on.
                expected = _doc_level.token_enabled(token) if key == "documentation" else token in {"on", "true", "yes"}
                actual = bool(manifest_data["features"][key])
                if expected != actual:
                    findings.append({"severity": "warn", "code": "feature_mismatch", "feature": key,
                                     "constitution": expected, "manifest": actual, "actionable": True})
        doc_token = _doc_level.settings_token(ctext)
        if doc_token and _doc_level.token_enabled(doc_token):
            level, confirmed = _doc_level.effective(root, doc_token)
            if not confirmed:
                findings.append({"severity": "note", "code": "documentation_level_unconfirmed",
                                 "level": level, "actionable": True})
            recorded_level = (manifest_data or {}).get("documentation_level")
            if recorded_level and _doc_level.normalize(recorded_level) not in (None, level):
                findings.append({"severity": "warn", "code": "documentation_level_mismatch",
                                 "constitution": level, "manifest": recorded_level, "actionable": True})
        # R3-07: a constitution older than the "Parallel tracks" Settings
        # field (never overwritten by `sddkit update`/`migrate`) can have real
        # track activity -- an Active tracks row, or a track folder with its
        # own state.md -- with no explicit on/off line to say whether that
        # activity means real concurrency or just a sequential grouping.
        # feature_mismatch above only compares values when the line exists;
        # this instead catches the line being absent in the first place.
        if "parallel tracks" not in settings:
            has_track_activity = bool(_user_files.active_track_slugs(sdd)) \
                or any((sdd / "tracks").glob("*/state.md"))
            if has_track_activity:
                findings.append({"severity": "warn", "code": "tracks_setting_missing",
                                 "actionable": True})
    drifted = _manifest_eol_drift(root, manifest_data)
    if drifted:
        findings.append({"severity": "note", "code": "manifest_eol_drift", "count": len(drifted),
                         "path": drifted[0], "actionable": True})
    crlf_files = _managed_crlf_files(root, manifest_data)
    if crlf_files:
        findings.append({"severity": "note", "code": "eol_crlf", "count": len(crlf_files),
                         "path": crlf_files[0], "actionable": True})
    edited = _managed_files_edited(root, manifest_data)
    if edited:
        findings.append({"severity": "warn", "code": "managed_file_edited", "count": len(edited),
                         "path": edited[0], "actionable": True})
    for agent_path in _audit_agents_without_model(root, manifest_data):
        findings.append({"severity": "note", "code": "audit_agent_model", "path": agent_path, "actionable": True})
    for anchor in _missing_readme_anchors(root):
        findings.append({"severity": "warn", "code": "readme_anchor_missing", "anchor": anchor,
                         "actionable": True})
    if (sdd / ".migration-todo.md").is_file():
        findings.append({"severity": "note", "code": "migration_todo_pending",
                         "path": ".sdd/.migration-todo.md", "actionable": True})
    for p in providers.PROVIDERS:
        if p.key != "generic" and (root / p.shim_path).exists() and p.key not in (manifest_data or {}).get("providers", []):
            findings.append({"severity": "warn", "code": "provider_shim_unmanaged", "provider": p.key,
                             "path": p.shim_path, "actionable": True})
    if manifest_data:
        try:
            project_kit = manifest.parse_version(manifest_data.get("kit_version", "0.0.0"))
            if project_kit > manifest.parse_version(KIT_VERSION):
                findings.append({"severity": "warn", "code": "cli_older_than_project"})
            elif project_kit < manifest.parse_version(KIT_VERSION):
                # K-06: the common case -- a project nobody updated -- used to say nothing.
                # Always a note: updating is the owner's call, never a doctor failure.
                findings.append({"severity": "note", "code": "kit_behind",
                                 "kit": manifest_data.get("kit_version"), "cli": KIT_VERSION})
        except ValueError:
            pass
    if _global_skill_stale():
        findings.append({"severity": "note", "code": "global_skill_stale",
                         "path": str(_global_skill_path())})
    cold_limit = _slim.declared_limits(constitution.read_text(encoding="utf-8", errors="replace")
                                       ).get("cold", _slim.COLD_FILE_LIMIT_BYTES) if constitution.is_file() \
        else _slim.COLD_FILE_LIMIT_BYTES
    for name in ("roadmap.md", "estimates.md", "CHANGELOG.md"):
        path = sdd / name
        if path.is_file() and path.stat().st_size > cold_limit:
            findings.append({"severity": "note", "code": "cold_file_oversized", "path": f".sdd/{name}",
                             "bytes": path.stat().st_size, "limit": cold_limit})
    if (manifest_data or {}).get("features", {}).get("edd"):
        weights = _index_checks.stage_weights(sdd)
        done = _index_checks.done_stages(sdd)
        for stage in sorted((sdd / "stages").glob("*")) if (sdd / "stages").is_dir() else []:
            if not stage.is_dir() or not (stage / "spec.md").is_file():
                continue
            if not (stage / "evals.md").is_file() and (stage / "report.md").is_file() \
                    and stage.name in done:
                # K-07: a stage closed before the project turned EDD on. Two signals, the
                # report and a done row in section 5, so neither alone hides the warnings;
                # and a note, not silence: the stage really has no evals.
                findings.append({"severity": "note", "code": "edd_closed_without_evals",
                                 "stage": stage.name})
                continue
            if not (stage / "evals.md").is_file():
                findings.append({"severity": "warn", "code": "edd_missing_evals", "stage": stage.name})
            else:
                spec_text = (stage / "spec.md").read_text(encoding="utf-8", errors="replace")
                section, _criteria = _acceptance_section(spec_text)
                if section and not _acceptance.points_to_evals(section):
                    findings.append({"severity": "warn", "code": "edd_spec_not_pointer", "stage": stage.name})
                todo = stage / "todo.md"
                if todo.is_file() and "evals.md" not in todo.read_text(encoding="utf-8", errors="replace"):
                    findings.append({"severity": "warn", "code": "edd_todo_not_evals", "stage": stage.name})
            eval_ids = _stage_eval_ids(stage)
            if (stage / "report.md").is_file() and not (stage / "checklist.md").is_file():
                # A light stage may keep its evidence in the report alone, as long as the report
                # covers every criterion; the evidence itself is never waived.
                report_covers_all = bool(eval_ids) and eval_ids <= _eval_ids_in(stage / "report.md")
                if not (weights.get(stage.name) == _index_checks.WEIGHT_LIGHT and report_covers_all):
                    findings.append({"severity": "warn", "code": "edd_missing_checklist", "stage": stage.name})
            if (stage / "report.md").is_file() and (stage / "evals.md").is_file():
                # Any E1 / E-01 / E-001 style id counts: a project may number criteria its own way.
                if not re.search(r"\bE-?\d+\b", (stage / "evals.md").read_text(encoding="utf-8", errors="replace")):
                    findings.append({"severity": "warn", "code": "edd_no_criteria", "stage": stage.name})
                evidence = ""
                for name in ("checklist.md", "report.md"):
                    path = stage / name
                    if path.is_file():
                        evidence += path.read_text(encoding="utf-8", errors="replace")
                missing = sorted(eval_ids - set(re.findall(r"\bE-\d{3}\b", evidence)))
                for eval_id in missing:
                    findings.append({"severity": "warn", "code": "edd_eval_uncovered",
                                     "stage": stage.name, "eval": eval_id})
        if (sdd / "milestones").is_dir() and not (sdd / "avaliacao-desempenho.md").is_file():
            findings.append({"severity": "note", "code": "edd_missing_performance_doc"})
    findings.extend(_index_checks.backlog_findings(sdd))
    findings.extend(_index_checks.milestone_findings(sdd))
    findings.extend(_index_checks.weight_findings(sdd))
    findings.extend(_index_checks.audit_findings(sdd, _index_checks.stage_weights(sdd),
                                                 _closing_stages(root)))
    findings.extend(_docs_plan.findings(root))
    findings.extend(_adr_checks.findings(root))
    saved_session = _session.load(root)
    for issue in _session.validate(root, saved_session):
        findings.append({"severity": "warn", "code": "session_inconsistent", "detail": issue})
    constitution_state, _ = _scope_state(root)
    if saved_session and not saved_session.get("invalid") and constitution_state != "IMPLEMENTING":
        findings.append({"severity": "warn", "code": "session_state_mismatch",
                         "detail": f"session exists while constitution is {constitution_state or 'unknown'}"})
    for issue in _deps.findings(root):
        findings.append({"severity": "warn", "code": "dependency_inconsistent", "detail": issue})
    try:
        for conflict in _tracks.check(root):
            findings.append({"severity": "error", "code": "track_overlap", "detail": conflict})
    except ValueError as exc:
        findings.append({"severity": "warn", "code": "track_claims_invalid", "detail": str(exc)})
    for duplicate in _tracks.duplicate_numbers(root):
        findings.append({"severity": "error", "code": "sequence_duplicate", **duplicate})
    branch = _tracks.current_branch(root)
    if branch:
        scopes = [(None, saved_session)] + [(slug, _session.load(root, slug))
                                            for slug in _tracks.active_tracks(root)]
        for slug, saved in scopes:
            if not saved or saved.get("invalid"):
                continue
            expected = saved.get("branch")
            if slug and not expected:
                try:
                    expected = _tracks.load(root, slug).get("branch")
                except ValueError:
                    expected = None
            if expected and expected != branch:
                if _tracks.branch_merged_into(root, expected, branch):
                    # D-05: the stage branch is already inside the current one; nothing is lost, the
                    # saved session is just out of date.
                    findings.append({"severity": "note", "code": "session_branch_merged",
                                     "track": slug, "expected": expected, "current": branch})
                else:
                    findings.append({"severity": "warn", "code": "session_branch_mismatch",
                                     "track": slug, "expected": expected, "current": branch})
    dot_git = root / ".git"
    if dot_git.is_file():
        findings.append({"severity": "warn", "code": "inside_linked_worktree",
                         "detail": "linked worktree has a separate, potentially stale .sdd/ copy"})
    for worktree_dir in (root / ".kilo" / "worktrees", root / ".claude" / "worktrees", root / ".cursor" / "worktrees"):
        if not worktree_dir.is_dir():
            continue
        copies = [path for path in worktree_dir.iterdir() if path.is_dir() and (path / ".sdd").is_dir()]
        if copies:
            rel = str(worktree_dir.relative_to(root)).replace("\\", "/")
            # R3-03: the doctor used to repeat the same WARN after the owner
            # already ran `sddkit fix --gitignore` — the real damage was Vitest/
            # ESLint/tsc still scanning the copy by path, which .gitignore
            # cannot stop. Downgrade to a note once Git already ignores it,
            # and name what is actually still missing.
            ignored = _git_already_ignores(root, rel)
            if ignored:
                advice, excluded = _worktree_exclusion(root, rel)
                if excluded:  # D-04: the owner already excluded it where the tool reads its config
                    continue
                findings.append({"severity": "note", "code": "nested_worktree_copies_ignored",
                                 "path": rel, "count": len(copies), "advice": advice})
            else:
                findings.append({"severity": "warn", "code": "nested_worktree_copies",
                                 "path": rel, "count": len(copies)})
    backups = _unignored_backups(root)
    if backups:
        findings.append({"severity": "note", "code": "backup_not_ignored",
                         "count": len(backups), "path": backups[0]})
    tracked = _tracked_backups(root)
    if tracked:
        findings.append({"severity": "note", "code": "backup_tracked",
                         "count": len(tracked), "path": tracked[0]})
    stage_total = _active.recommended(root)
    if stage_total:
        findings.append({"severity": "note", "code": "active_view_recommended", "count": stage_total})
    return {"version": 1, "command": "doctor", "project": str(root),
            "cli_path": _cli_executable_path(),
            "sdd": (manifest_data or {}).get("kit_version", "v1 (no manifest)"),
            "status": 1 if any(x["severity"] == "error" for x in findings) else 0,
            "findings": findings}


_JS_CONFIGS = ("vitest.config.*", "vite.config.*", "eslint.config.*", "tsconfig*.json")
_NOT_GIT = "-- .gitignore alone does not stop a tool that does not consult Git"


def _worktree_exclusion(root: Path, rel: str) -> tuple[str, bool]:
    """(advice, already excluded) for agent worktree copies Git ignores but a tool still scans (D-04).

    The advice follows the stack the project has: Dart/Flutter (``pubspec.yaml``) is excluded in
    ``analysis_options.yaml``, JavaScript/TypeScript in the vitest, eslint and tsconfig files, and
    anything else gets a generic line. ``excluded`` is true when the config the tool reads already
    names the folder, so the note does not repeat itself after the owner did the work."""
    def mentions(path: Path) -> bool:
        try:
            return rel in path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return False

    if (root / "pubspec.yaml").is_file():
        options = root / "analysis_options.yaml"
        return (f"add {rel}/** to analyzer.exclude in analysis_options.yaml {_NOT_GIT}",
                options.is_file() and mentions(options))
    configs = [p for pattern in _JS_CONFIGS for p in sorted(root.glob(pattern)) if p.is_file()]
    if configs or (root / "package.json").is_file():
        return (f"add {rel} to vitest.config test.exclude, eslint.config globalIgnores, and tsconfig "
                f"exclude {_NOT_GIT}", bool(configs) and all(mentions(p) for p in configs))
    return (f"exclude {rel} from every test, lint or type-check tool that reads the filesystem "
            f"directly {_NOT_GIT}", False)


def _emit_json(data: dict) -> None:
    print(json.dumps(data, ensure_ascii=False, sort_keys=True))


_FILE_LINK_RE = re.compile(r"(?i)file:///[^\s)`>\"]+")
_AGENT_WORKTREE_DIRS = (".kilo/worktrees", ".claude/worktrees", ".cursor/worktrees")


def _relativize_file_links(text: str, root: Path) -> str:
    """Rewrite absolute ``file:///`` links into links relative to ``.sdd/``.

    The constitution lives in ``.sdd/``, so a target ``<root>/.sdd/stages/x`` becomes
    ``stages/x`` and one outside ``.sdd/`` becomes ``../...``. A link from a moved
    or foreign checkout is still recognised when it contains ``/.sdd/``. Anything
    else is left alone, and so is anything written as code (K-09).
    """
    from urllib.parse import unquote

    root_posix = root.resolve().as_posix().lower().rstrip("/") + "/"

    def convert(match: re.Match[str]) -> str:
        target = unquote(match.group(0)[len("file:///"):])
        lowered = target.lower()
        if lowered.startswith(root_posix.lstrip("/")):
            rel = target[len(root_posix.lstrip("/")):]
        elif "/.sdd/" in lowered:
            rel = ".sdd/" + target[lowered.index("/.sdd/") + len("/.sdd/"):]
        else:
            return match.group(0)
        return rel[len(".sdd/"):] if rel.startswith(".sdd/") else "../" + rel

    parts, done = [], 0
    for match in _FILE_LINK_RE.finditer(_markdown.mask_code(text)):
        parts += [text[done:match.start()], convert(_FILE_LINK_RE.match(text, match.start(), match.end()))]
        done = match.end()
    return "".join(parts) + text[done:]


def _missing_worktree_ignores(root: Path) -> list[str]:
    """``.gitignore`` entries for agent worktree folders that exist but are not ignored."""
    ignore = root / ".gitignore"
    lines = {x.strip().strip("/") for x in ignore.read_text(encoding="utf-8", errors="replace").splitlines()} \
        if ignore.is_file() else set()
    return [f"/{name}/" for name in _AGENT_WORKTREE_DIRS
            if (root / name).is_dir() and name not in lines]


_BACKUP_DIRS = (".sdd/.pre-fix-backup", ".sdd/.pre-migrate-backup")


def _git_tracks(root: Path, rel_path: str) -> bool | None:
    """Whether Git already tracks any file under ``rel_path``; `None` means "could not tell"."""
    if shutil.which("git") is None:
        return None
    try:
        result = subprocess.run(["git", "ls-files", "--", rel_path], cwd=root,
                                 capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return bool(result.stdout.strip())


def _present_backups(root: Path) -> list[str]:
    """Backup folders the kit wrote under ``.sdd/`` in a Git repository (K-01).

    Only a definite answer counts downstream: with no repository, no git on PATH or any failure
    the checks below return nothing, so a project outside Git is never nagged.
    """
    if not (root / ".git").exists():
        return []
    return [name for name in _BACKUP_DIRS if (root / name).is_dir()]


def _unignored_backups(root: Path) -> list[str]:
    """Backup folders Git still sees but does not track (K-01): `.gitignore` can fix these."""
    return [name for name in _present_backups(root)
            if _git_tracks(root, name) is False and _git_already_ignores(root, name) is False]


def _tracked_backups(root: Path) -> list[str]:
    """Backup folders Git already tracks (K-05): `.gitignore` does not help until `git rm --cached`."""
    return [name for name in _present_backups(root) if _git_tracks(root, name) is True]


def _backups_missing_ignore(root: Path) -> list[str]:
    """Backup folders no `.gitignore` rule covers yet, tracked or not (what `fix --gitignore` writes)."""
    return [name for name in _present_backups(root)
            if _git_already_ignores(root, name, no_index=True) is False]


def _append_gitignore(root: Path, comment: str, entries: list[str]) -> None:
    ignore = root / ".gitignore"
    existing = ignore.read_text(encoding="utf-8") if ignore.is_file() else ""
    sep = "" if not existing or existing.endswith("\n") else "\n"
    ignore.write_text(existing + sep + comment + "\n" + "\n".join(entries) + "\n",
                      encoding="utf-8", newline="\n")


def _repair_effect(item: dict) -> str:
    """The cost of a repair that rewrites the owner's file, for the text report (K-17)."""
    if item["kind"] == "weight_column":
        return f" ({item['tables']} table(s), {item['lines']} line(s) change, {item['bytes_added']:+d} B)"
    if item["kind"] == "slim_template_comments":
        return f" ({item['comments']} comment(s), -{item['bytes']} B)"
    return ""


def _audit_agents_without_model(root: Path, data: dict | None) -> list[str]:
    """Q-05: the kit's agents the project has, managed, with no `model:` line, so the audit that decides a spec
    lock runs on whatever model the session uses. Read-only: a project that wrote `opus` or `inherit` hears nothing."""
    found = []
    managed = (data or {}).get("managed_files", {})
    for key in (data or {}).get("providers", []):
        prov = providers.get(key)
        if not prov or not prov.agent_path or prov.agent_path not in managed:
            continue
        path = root / prov.agent_path
        if path.is_file() and _agent_model.get_model(path.read_text(encoding="utf-8", errors="replace")) is None:
            found.append(prov.agent_path)
    return found


def _manifest_eol_drift(root: Path, data: dict | None) -> list[str]:
    """Managed files whose recorded hash matches only once line endings are ignored (Git/editor rewrote them)."""
    drifted = []
    for rel, recorded in sorted((data or {}).get("managed_files", {}).items()):
        path = root / rel
        # An exact match (the bytes the kit hashed, or the LF form it records now) is no drift; what
        # is left is a recorded form the disk no longer has but that says the same thing.
        if (path.is_file() and recorded not in (manifest.hash_file(path), manifest.hash_raw(path))
                and manifest.matches_recorded(path, recorded)):
            drifted.append(rel)
    return drifted


_BACKUP_PARTS = {".pre-fix-backup", ".pre-migrate-backup"}


def _managed_crlf_files(root: Path, data: dict | None) -> list[str]:
    """Managed text files of the kit that are on disk with CRLF line endings (F-02).

    ``fix --eol`` repairs exactly these (and the owner's own ``.sdd/`` files), so the doctor can
    say so instead of reporting clean while the fix would rewrite files.
    """
    found = []
    for rel in sorted((data or {}).get("managed_files", {})):
        path = root / rel
        if path.suffix.lower() not in _TEXT_SUFFIXES or not path.is_file():
            continue
        try:
            if b"\r\n" in path.read_bytes():
                found.append(rel)
        except OSError:
            continue
    return found


def _lf(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def _managed_files_edited(root: Path, data: dict | None) -> list[str]:
    """Managed files that differ from what the manifest recorded and from the bundled kit.

    ``sddkit update`` preserves a hand-edited managed file and says so once; afterwards the
    manifest still holds the old hash, so this is how the divergence stays visible.
    """
    edited = []
    for rel, recorded in sorted((data or {}).get("managed_files", {}).items()):
        path = root / rel
        if not path.is_file() or manifest.matches_recorded(path, recorded):
            continue
        bundled = CONTENT_DIR / "sdd" / rel[len(".sdd/"):] if rel.startswith(".sdd/") else None
        if bundled is not None and bundled.is_file() and _lf(bundled) == _lf(path):
            continue
        edited.append(rel)
    return edited


# Headings of the kit README that managed skills/templates cite by name. A project whose
# README lacks one (an old or hand-edited copy) has skills pointing at a section that is not there.
_README_ANCHORS = ("Who rules when artifacts disagree",)


def _missing_readme_anchors(root: Path) -> list[str]:
    readme = root / ".sdd" / "README.md"
    if not readme.is_file():
        return []
    text = readme.read_text(encoding="utf-8", errors="replace")
    cited = ""
    for folder in ("skills", "templates"):
        for md in (root / ".sdd" / folder).rglob("*.md"):
            cited += md.read_text(encoding="utf-8", errors="replace")
    return [a for a in _README_ANCHORS if a in cited and a not in text]


def cmd_fix(args) -> None:
    """Repair only deterministic SDD file problems."""
    root = Path(args.path).resolve()
    sdd = root / ".sdd"
    if not sdd.is_dir():
        die(f"no .sdd/ found in {root}. Run 'sddkit init' first.")
    dry_run = bool(getattr(args, "dry_run", False))
    use_mojibake = bool(getattr(args, "mojibake", False) or getattr(args, "all", False))
    use_eol = bool(getattr(args, "eol", False) or getattr(args, "all", False))
    use_links = bool(getattr(args, "links", False) or getattr(args, "all", False))
    use_features = bool(getattr(args, "features", False) or getattr(args, "all", False))
    use_gitignore = bool(getattr(args, "gitignore", False))  # opt-in: never part of --all
    use_manifest = bool(getattr(args, "manifest", False) or getattr(args, "all", False))
    use_weight = bool(getattr(args, "weight", False))  # opt-in: rewrites the owner's stage index
    use_slim = bool(getattr(args, "slim", False))  # opt-in: removes unchanged template comments
    if not (use_mojibake or use_eol or use_links or use_features or use_gitignore or use_manifest
            or use_weight or use_slim):
        use_mojibake = use_eol = use_links = use_features = use_manifest = True
    repairs: list[dict] = []
    unresolved: list[dict] = []
    reports = _mojibake.scan_tree(sdd, suffixes=(".md", ".json"))
    for report in reports:
        rel = str(report.path.relative_to(root)).replace("\\", "/")
        if report.v2 and use_mojibake:
            repairs.append({"kind": "mojibake_v2", "path": rel, "count": len(report.v2)})
            if not dry_run:
                _mojibake.repair_v2_file(report.path)
        if not report.is_utf8:
            unresolved.append({"kind": "invalid_utf8", "path": rel})
    if use_eol:
        # `.sdd/` plus the kit's managed files outside it (shims, provider agents), minus the kit's
        # own backups, which are exact copies of what the files were (F-02).
        eol_paths = [p for p in sorted(sdd.rglob("*"))
                     if not _BACKUP_PARTS.intersection(p.parts) and not _active.in_view(p)]
        managed = (manifest.load(root) or {}).get("managed_files", {})
        eol_paths += [root / rel for rel in sorted(managed)
                      if not rel.startswith(".sdd/") and (root / rel).suffix.lower() in _TEXT_SUFFIXES]
        for path in eol_paths:
            if not path.is_file() or path.suffix not in {".md", ".json"}:
                continue
            try:
                raw = path.read_bytes()
                raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            normalized = raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw
            normalized = normalized.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            if normalized != raw:
                repairs.append({"kind": "encoding_eol", "path": str(path.relative_to(root)).replace("\\", "/")})
                if not dry_run:
                    path.write_bytes(normalized)
    constitution = sdd / "constitution.md"
    if use_links and constitution.is_file():
        text = constitution.read_text(encoding="utf-8", errors="replace")
        changed = _relativize_file_links(text, root)
        if changed != text:
            repairs.append({"kind": "absolute_file_links", "path": ".sdd/constitution.md"})
            if not dry_run:
                constitution.write_text(changed, encoding="utf-8", newline="\n")
    if use_features and constitution.is_file():
        data = manifest.load(root)
        if data:
            text = constitution.read_text(encoding="utf-8", errors="replace")
            labels = {"estimation": "Estimation tracking", "documentation": "Documentation",
                      "tracks": "Parallel tracks", "edd": "Eval Driven Development"}
            updated = False
            for key, label in labels.items():
                found = re.search(rf"(?im)^([-*]\s+\*\*{re.escape(label)}:\*\*\s*)(on|off|true|false|yes|no)", text)
                if key == "documentation":
                    # L-01: the Settings word may be a level; the manifest keeps the boolean and records the level
                    token = _doc_level.settings_token(text)
                    if token and _doc_level.token_known(token):
                        value = _doc_level.token_enabled(token)
                        if data.setdefault("features", {}).get(key) != value:
                            data["features"][key] = value
                            updated = True
                        level = _doc_level.normalize(token)
                        if level and data.get("documentation_level") != level:
                            data["documentation_level"] = level
                            updated = True
                    continue
                if found:
                    value = found.group(2).lower() in {"on", "true", "yes"}
                    if data.setdefault("features", {}).get(key) != value:
                        data["features"][key] = value
                        updated = True
            if updated:
                repairs.append({"kind": "feature_manifest_sync", "path": ".sdd/.sdd-manifest.json"})
                if not dry_run:
                    manifest.save(root, data)
    if use_manifest:
        data = manifest.load(root)
        drifted = _manifest_eol_drift(root, data)
        if drifted:
            repairs.append({"kind": "manifest_eol_rehash", "path": ".sdd/.sdd-manifest.json", "files": len(drifted)})
            if not dry_run:
                for rel in drifted:
                    data["managed_files"][rel] = manifest.hash_file(root / rel)
                manifest.save(root, data)
    if use_weight:
        if not constitution.is_file():
            unresolved.append({"kind": "weight_without_constitution", "path": ".sdd/constitution.md"})
        else:
            # Raw bytes in, raw bytes out: the owner's line endings and encoding stay as they are.
            original = constitution.read_bytes()
            try:
                new_text, tables = _index_checks.add_weight_column(original.decode("utf-8"))
            except UnicodeDecodeError:
                unresolved.append({"kind": "invalid_utf8", "path": ".sdd/constitution.md"})
                tables = 0
            if tables:
                # K-17: what the column costs, so a dry run shows the effect (the diff would be one cell per row)
                before = original.decode("utf-8").splitlines()
                after = new_text.splitlines()
                lines = sum(a != b for a, b in zip(before, after, strict=False)) + abs(len(after) - len(before))
                item = {"kind": "weight_column", "path": ".sdd/constitution.md", "tables": tables,
                        "lines": lines, "bytes_added": len(new_text.encode("utf-8")) - len(original)}
                repairs.append(item)
                if not dry_run:
                    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
                    backup = sdd / ".pre-fix-backup" / stamp
                    backup.mkdir(parents=True, exist_ok=True)
                    (backup / "constitution.md").write_bytes(original)
                    constitution.write_bytes(new_text.encode("utf-8"))
                    item["backup"] = f".sdd/.pre-fix-backup/{stamp}"
    if use_slim:
        if not constitution.is_file():
            unresolved.append({"kind": "slim_without_constitution", "path": ".sdd/constitution.md"})
        else:
            # Raw bytes in, raw bytes out, like --weight: line endings stay as the owner has them.
            original = constitution.read_bytes()
            try:
                slim_text, removed = _slim.slim_text(original.decode("utf-8"))
            except UnicodeDecodeError:
                unresolved.append({"kind": "invalid_utf8", "path": ".sdd/constitution.md"})
                removed = []
            if removed:
                item = {"kind": "slim_template_comments", "path": ".sdd/constitution.md",
                        "comments": len(removed), "bytes": sum(r.bytes for r in removed)}
                repairs.append(item)
                if not dry_run:
                    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
                    backup = sdd / ".pre-fix-backup" / stamp
                    backup.mkdir(parents=True, exist_ok=True)
                    (backup / "constitution.md").write_bytes(original)
                    constitution.write_bytes(slim_text.encode("utf-8"))
                    item["backup"] = f".sdd/.pre-fix-backup/{stamp}"
    if use_gitignore:
        if not (root / ".git").exists():
            unresolved.append({"kind": "gitignore_without_git", "path": ".gitignore"})
        else:
            missing = _missing_worktree_ignores(root)
            if missing:
                repairs.append({"kind": "gitignore_worktrees", "path": ".gitignore", "entries": missing})
                if not dry_run:
                    _append_gitignore(root, "# Agent worktrees are full copies of the repo (and of .sdd/)", missing)
            backups = [f"/{name}/" for name in _backups_missing_ignore(root)]
            if backups:
                repairs.append({"kind": "gitignore_backups", "path": ".gitignore", "entries": backups})
                if not dry_run:
                    _append_gitignore(root, "# Backups generated by sddkit update/migrate/fix", backups)
            # The kit never edits the owner's Git index: a tracked backup needs `git rm -r --cached`.
            for name in _tracked_backups(root):
                unresolved.append({"kind": "backup_tracked", "path": name})
    status = 2 if unresolved else (1 if repairs else 0)
    result = {"version": 1, "command": "fix", "project": str(root), "dry_run": dry_run,
              "status": status, "repairs": repairs, "unresolved": unresolved}
    if getattr(args, "json", False):
        _emit_json(result)
    else:
        for item in repairs:
            print(f"{'would fix' if dry_run else 'fixed'} {item['kind']}: {item['path']}{_repair_effect(item)}")
        for item in unresolved:
            print(f"{yellow('unfixable')} {item['kind']}: {item['path']}")
        if not repairs and not unresolved:
            print(green("clean — nothing deterministic to repair"))
        if any(item.get("backup") for item in repairs) and ".sdd/.pre-fix-backup" in _backups_missing_ignore(root):
            # K-18: the folder is new and Git sees it; the kit does not edit .gitignore on its own
            print(yellow("  a backup was written to .sdd/.pre-fix-backup/ and Git sees it: "
                         f"`{CLI_NAME} fix --gitignore` adds it to .gitignore"))
    if status:
        raise SystemExit(status)


def cmd_session(args) -> None:
    root = Path(args.path).resolve()
    track = getattr(args, "track", None)
    if not (root / ".sdd").is_dir():
        die(f"no .sdd/ found in {root}")
    state, stage = _scope_state(root, track)
    action = args.session_command
    current = _session.load(root, track)
    if action == "sync":
        _active.refresh(root)
        if state == "IMPLEMENTING":
            current = current if current and not current.get("invalid") else _session.new(state, stage)
            current["state"] = "IMPLEMENTING"
            current["active_stage"] = stage
            current["branch"] = _tracks.current_branch(root)
            current["updated_at"] = _session.now()
            path = _session.save(root, current, track)
            print(f"synced {path.relative_to(root)}")
        elif current:
            _session.clear(root, track)
            print("cleared session outside IMPLEMENTING")
        else:
            print("no session needed")
        return
    if action == "pause":
        if state != "IMPLEMENTING":
            die("session pause requires scope state IMPLEMENTING")
        data = current if current and not current.get("invalid") else _session.new(state, stage)
        task = getattr(args, "task", None)
        context = getattr(args, "context", "") or ""
        if task:
            data["active_task"] = {"id": task, "description": context or task,
                                   "started_at": data.get("updated_at") or _session.now(), "context": context}
            data.setdefault("stack", []).append({"stage": stage, "task": task, "context": context})
        data.update({"state": "PAUSED", "active_stage": stage, "interrupted_at": _session.now(),
                     "interruption_reason": args.reason, "updated_at": _session.now(),
                     "branch": _tracks.current_branch(root)})
        if context:
            data["resume_hints"] = [context] + data.get("resume_hints", [])
        path = _session.save(root, data, track)
        print(f"paused {path.relative_to(root)}")
        return
    if action == "resume":
        if not current:
            die("no saved session")
        if current.get("invalid"):
            die("session JSON is invalid")
        current["state"] = "IMPLEMENTING"
        current["updated_at"] = _session.now()
        _session.save(root, current, track)
        print(f"resume stage: {current.get('active_stage') or '(none)'}")
        for hint in current.get("resume_hints", []):
            print(f"  - {hint}")
        return
    if action == "close":
        print("session cleared" if _session.clear(root, track) else "no session to clear")
        return
    issues = _session.validate(root, current, track)
    result = {"scope": track or "root", "constitution_state": state, "session": current,
              "issues": issues}
    if getattr(args, "json", False):
        _emit_json(result)
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_track(args) -> None:
    root = Path(args.path).resolve()
    if not (root / ".sdd").is_dir():
        die(f"no .sdd/ found in {root}")
    if args.track_command == "claim":
        if not (root / ".sdd" / "tracks" / args.slug).is_dir():
            die(f"track not found: {args.slug}")
        try:
            data = _tracks.load(root, args.slug)
        except ValueError as exc:
            die(str(exc))
        claim = {"stage": args.stage, "paths": args.path_claim or [],
                 "sequences": args.seq or [], "runtime": args.runtime or [],
                 "stability_sensitive": bool(args.stability_sensitive)}
        changed = False
        if claim not in data["claims"]:
            data["claims"].append(claim)
            changed = True
        if getattr(args, "branch", None) and data.get("branch") != args.branch:
            data["branch"] = args.branch
            changed = True
        if changed:
            _tracks.save(root, args.slug, data)
        _emit_json(claim) if args.json else print(f"claimed {args.slug}: {args.stage}")
        return
    if args.track_command == "incorporate":
        try:
            stage_dir = _find_stage(root, args.stage, args.slug)
            if stage_dir is None:
                die(f"cannot resolve stage {args.stage!r} in track {args.slug}")
            result = _tracks.incorporate(root, args.slug, stage_dir, dry_run=args.dry_run)
        except (ValueError, TimeoutError) as exc:
            die(str(exc))
        if args.json:
            _emit_json(result)
        else:
            verb = "would move" if args.dry_run else "moved"
            print(f"{verb} {result['from']} -> {result['to']}")
            print(f"index row: {result['row']}")
            if not args.dry_run:
                print(dim("Next: drop this stage from the track's row in 'Active tracks' if it was the "
                          "last one, and run sdd-reconcile to regenerate roadmap.md."))
        return
    if args.track_command == "verify":
        try:
            findings = _tracks.verify(root, args.slug, args.since)
        except ValueError as exc:
            die(str(exc))
        result = {"command": "track verify", "project": str(root), "track": args.slug,
                  "findings": findings, "status": 1 if findings else 0}
        if args.json:
            _emit_json(result)
        elif findings:
            for finding in findings:
                who = ", ".join(finding["tracks"]) if "tracks" in finding else finding.get("track", "")
                print(f"{finding['kind']}: {finding['path']} ({who})")
                if finding.get("detail"):
                    print(dim(f"  {finding['detail']}"))
        else:
            print(f"track {args.slug} verified")
        if findings:
            raise SystemExit(1)
        return
    if args.track_command == "close":
        try:
            result = _tracks.close(root, args.slug, archive=args.archive, dry_run=args.dry_run)
        except ValueError as exc:
            die(str(exc))
        if args.json:
            _emit_json(result)
        else:
            verb = "would close" if args.dry_run else "closed"
            print(f"{verb} track {args.slug}")
            if result["state_md"]:
                print(f"  state.md: {result['state_md']}")
                if args.dry_run:
                    for line in result["state_md_diff"]:
                        print(dim(f"    {line}"))
            print(f"  Active tracks row: {'removed' if result['active_tracks_row_removed'] else 'not found (nothing to remove)'}")
            if result["archived_to"]:
                moved = "would move" if args.dry_run else "moved"
                print(f"  {moved} to {result['archived_to']}")
                refs = result["stale_references"]
                if refs:
                    where = "would still point" if args.dry_run else "still point"
                    print(yellow(f"  {len(refs)} link(s) in .sdd/ {where} at tracks/{args.slug}/ "
                                 f"(now under tracks/_closed/); update them by hand:"))
                    for ref in refs[:10]:
                        print(f"    {ref['path']}:{ref['line']}")
                    if len(refs) > 10:
                        print(dim(f"    ...and {len(refs) - 10} more (use --json for the full list)"))
        return
    if args.track_command == "guard":
        try:
            rel = _hooks.relative_path(root, args.file)
            if rel is None:
                die(f"{args.file} is outside the project {root}")
            result = {"command": "track guard", "project": str(root),
                      **_tracks.guard(root, rel, args.track)}
        except ValueError as exc:
            die(str(exc))
        result["status"] = 1 if result["findings"] else 0
        if args.json:
            _emit_json(result)
        elif result["findings"]:
            for finding in result["findings"]:
                if finding["kind"] == "track_shared_touch":
                    print(f"{finding['kind']}: {finding['path']} ({', '.join(finding['tracks'])})")
                else:
                    owner = f"; owned by {', '.join(finding['owned_by'])}" if finding["owned_by"] else ""
                    print(f"{finding['kind']}: {finding['path']} (track {finding['track']}{owner})")
            print(dim("Declare the path with 'track claim' if the track owns it, or sequence the later stage."))
        else:
            who = f" for track {result['track']}" if result["track"] else ""
            print(f"{result['path']}: no track conflict{who}")
        if result["findings"]:
            raise SystemExit(1)
        return
    try:
        conflicts = _tracks.check(root)
    except ValueError as exc:
        die(str(exc))
    result = {"command": "track check", "project": str(root), "conflicts": conflicts,
              "status": 1 if conflicts else 0}
    if args.json:
        _emit_json(result)
    elif conflicts:
        for conflict in conflicts:
            detail = conflict.get("paths") or conflict.get("value") or ""
            print(f"conflict {conflict['kind']}: {' vs '.join(conflict['tracks'])} {detail}".rstrip())
        print(dim("Sequence the later stage after the earlier one: fill its 'Depends on' cell in section 5."))
    else:
        print("track claims clean")
    if conflicts:
        raise SystemExit(1)


def cmd_hooks(args) -> None:
    if args.hooks_command == "run":
        # Called by the provider on every edit: read stdin, answer in JSON, never fail the edit.
        raw = sys.stdin.buffer.read().decode("utf-8", errors="replace") if not sys.stdin.isatty() else ""
        answer = _hooks.run(args.event, raw, _doctor_payload)
        if answer:
            sys.stdout.write(answer + "\n")
        return
    root = Path(args.path).resolve()
    if not (root / ".sdd").is_dir():
        die(f"no .sdd/ found in {root}")
    if args.hooks_command == "status":
        found = _hooks.status(root, CLI_NAME)
        unsupported = [p for p in (manifest.load(root) or {}).get("providers", []) if p != "claude"]
        found["unsupported_providers"] = unsupported
        if args.json:
            _emit_json({"command": "hooks status", "project": str(root), **found})
            return
        for name, files in found["hooks"].items():
            print(f"  {name:<10} {green('on')} {dim('(' + ', '.join(files) + ')')}" if files
                  else f"  {name:<10} {yellow('off')}")
        if unsupported:
            print(dim("  no tool hook in: " + ", ".join(unsupported)
                      + f" -- use '{CLI_NAME} track check' and '{CLI_NAME} doctor' by hand there"))
        if not found["installed"]:
            print(dim(f"Next: {CLI_NAME} hooks install"))
        return
    try:
        dry_run = bool(getattr(args, "dry_run", False))
        if args.hooks_command == "install":
            result = _hooks.install(root, CLI_NAME, args.local, dry_run)
        else:
            result = _hooks.uninstall(root, CLI_NAME, args.local, dry_run)
    except ValueError as exc:
        die(str(exc))
    changed = result.get("added") or result.get("removed")
    if args.json:
        _emit_json({"command": f"hooks {args.hooks_command}", "project": str(root),
                    "file": str(result["file"]), **{k: v for k, v in result.items() if k != "file"}})
        return
    verb = ("would install" if dry_run else "installed") if args.hooks_command == "install" \
        else ("would remove" if dry_run else "removed")
    if changed:
        print(f"{verb} {len(changed)} hook(s) in {result['file']}")
        if dry_run and result.get("preview"):
            print(json.dumps({"hooks": result["preview"]}, ensure_ascii=False, indent=2))
        if result.get("versioned"):
            print(yellow(f"  {result['file'].name} is versioned in Git: the hooks will run for everyone who "
                         "clones this repository, including people without bash or the CLI."))
            print(dim(f"  Prefer: {CLI_NAME} hooks install --local   (.claude/settings.local.json, not committed)"))
    else:
        print(f"nothing to do: {result['file']} already "
              + ("has the hooks" if args.hooks_command == "install" else "has none of the kit's hooks"))


def cmd_seq(args) -> None:
    root = Path(args.path).resolve()
    if not (root / ".sdd").is_dir():
        die(f"no .sdd/ found in {root}")
    try:
        record = _tracks.reserve_sequence(root, args.name, args.track)
    except ValueError as exc:
        die(str(exc))
    _emit_json(record) if args.json else print(record["number"])


def _link_decision(root: Path, decision: str, result: dict, dry_run: bool) -> str:
    """Put the new record's link in the Record cell of its D-NNN row (§3); returns what happened.

    A cell that holds the link of a record this one supersedes is replaced (the row now has a new
    record); a cell holding anything else is left as the owner wrote it."""
    link = f"[{result['id']}]({_adr.DECISIONS_DIR}/{Path(result['path']).name})"
    outcome: dict[str, str] = {}
    replaced = set(result.get("superseded", []))

    def edit(text: str) -> str:
        current = next((r["record"] for r in _decisions.rows(text) or [] if r["id"] == decision), "")
        takes_over = bool(current) and any(f"ADR-{n}" in replaced or _adr.adr_id(int(n)) in replaced
                                           for n in re.findall(r"ADR-(\d+)", current))
        updated, outcome["value"] = _decisions.set_record(text, decision, link, overwrite=takes_over)
        return updated

    _decisions.edit_constitution(root, edit, dry_run=dry_run)
    return outcome.get("value", "no_constitution")


_LINK_NOTES = {
    "no_column": "the section 3 table has no Record column; `sddkit adr init` adds it",
    "no_row": "no row {decision} in section 3 of the constitution",
    "kept": "the Record cell of {decision} already holds another value; left as it was",
    "no_constitution": "no constitution to update",
}


def _cmd_adr_init(args, root: Path) -> None:
    """Interview (or read --answers) and build records for decisions the project made before the folder."""
    analysis = _adr_init.analyze(root)
    if not analysis["has_table"]:
        die("constitution.md has no section 3 table of decisions: there is nothing to build records from")
    try:
        (root / ".sdd" / "constitution.md").read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        die("constitution.md is not valid UTF-8; fix it first (sddkit doctor, sddkit fix --mojibake) so the "
            "Record column and section 7 can be written safely")
    if args.answers:
        try:
            answers = _adr_init.load_answers(Path(args.answers), analysis, root)
        except ValueError as exc:
            die(str(exc))
    elif not sys.stdin.isatty():
        die("sddkit adr init asks questions and needs a terminal; without one, pass --answers FILE.json "
            f"(contract {_adr_init.SCHEMA}, described in the manual: sddkit manual)")
    else:
        state = _adr_init.load_state(root) if args.resume else None
        if args.resume and not state:
            print(dim("nothing to resume; starting a new interview"))
        try:
            # a dry run writes nothing, not even the answers so far
            raw = _adr_init.run_interview(
                root, analysis, _docs_plan.Console(), state=state,
                on_step=None if args.dry_run else (lambda s: _adr_init.save_state(root, s)))
            answers = _adr_init.validate(raw, analysis, root)
        except _docs_plan.InterviewAborted:
            how = (f"without a terminal, pass --answers FILE.json (contract {_adr_init.SCHEMA}, described in the "
                   "manual: sddkit manual)")
            if args.dry_run:
                # nothing to answer with (no terminal, or the input ended): report what the survey found, exit 0
                found = _adr_init.survey(analysis)
                if args.json:
                    _emit_json({"command": "adr init", "dry_run": True, "interview": "unavailable", **found})
                else:
                    missing = ", ".join(found["without_record"]) or "none"
                    print(f"Section 3 has {found['decisions']} decision(s); {len(found['without_record'])} "
                          f"without a record ({missing}).")
                    print(dim(f"  The interview could not run, so nothing was asked and nothing written; {how}."))
                return
            if _adr_init.has_answers(_adr_init.load_state(root)):
                die("interview interrupted; answers so far are kept: run 'sddkit adr init --resume'")
            die(f"interview interrupted before any answer; nothing was kept. {how[0].upper()}{how[1:]}")
        except ValueError as exc:
            die(str(exc))
    try:
        plan = _adr_init.build_plan(root, analysis, answers)
    except ValueError as exc:  # for example a damaged reservation ledger
        die(str(exc))
    result = {"command": "adr init", "dry_run": bool(args.dry_run), **_adr_init.summary(plan)}
    if args.dry_run:
        _emit_json(result) if args.json else print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    if _adr_init.is_empty(plan):
        _adr_init.clear_state(root)
        if args.json:
            _emit_json({**result, "created": [], "skipped_existing": [], "constitution_changed": False})
        else:
            print(f"{green('ok')}  nothing to do: every decision already has its record or needs none")
            for note in plan["notes"]:
                print(dim(f"  note: {note}"))
        return
    try:
        outcome = _adr_init.apply(root, plan)
    except _lock.LockTimeout as exc:
        die(f"could not take the lock: {exc}")
    except ValueError as exc:
        die(str(exc))
    _adr_init.clear_state(root)
    if args.json:
        _emit_json({**result, **outcome})
        return
    for path in outcome["created"]:
        print(f"{green('ok')}  created {path}")
    for path in outcome["skipped_existing"]:
        print(dim(f"  kept existing {path}"))
    if outcome["constitution_changed"]:
        print(f"{green('ok')}  updated constitution.md (copy in .sdd/.pre-fix-backup/)")
    if outcome["index_written"]:
        print(f"{green('ok')}  wrote {_adr.DECISIONS_DIR}/{_adr.INDEX_NAME}")
    for note in plan["notes"]:
        print(dim(f"  note: {note}"))


def cmd_adr(args) -> None:
    """Architecture decision records: `new` creates one, `index` regenerates the generated README,
    `init` rebuilds them for decisions that predate the folder."""
    root = Path(args.path).resolve()
    if not (root / ".sdd").is_dir():
        die(f"no .sdd/ found in {root}")
    if args.adr_command == "init":
        _cmd_adr_init(args, root)
        return
    if args.adr_command == "index":
        stale = _adr.index_is_stale(root)
        if args.check:
            _emit_json({"command": "adr index", "stale": stale}) if args.json else print(
                "index is out of date" if stale else "index is current")
            if stale:
                raise SystemExit(1)
            return
        changed = _adr.write_index(root) if _adr.decisions_dir(root).is_dir() or stale else False
        if args.json:
            _emit_json({"command": "adr index", "changed": changed})
        else:
            print(f"{green('ok')}  " + (f"wrote {_adr.DECISIONS_DIR}/{_adr.INDEX_NAME}" if changed
                                        else "index already current; nothing written"))
        return
    try:
        result = _adr.new_adr(
            root, args.title, decision=args.decision or "", stage=args.stage or "", status=args.status,
            supersedes=args.supersedes or [], context=args.context or "",
            alternatives=args.alternative or [], dry_run=args.dry_run)
    except ValueError as exc:
        die(str(exc))
    except _lock.LockTimeout as exc:
        die(f"could not reserve a number: {exc}")
    linked = _link_decision(root, args.decision, result, args.dry_run) if args.decision else ""
    result["record_cell"] = linked or None
    if args.json:
        _emit_json({k: v for k, v in result.items() if k != "content" or args.dry_run})
        return
    verb = "would create" if args.dry_run else "created"
    print(f"{green('ok') if not args.dry_run else dim('dry-run')}  {verb} {result['path']} ({result['status']})")
    for old in result["superseded"]:
        print(f"  {old}: status -> {_adr.SUPERSEDED}, superseded_by -> {result['id']}")
    if linked == "set":
        print(f"  section 3 {args.decision}: Record -> {result['id']}")
    elif linked in _LINK_NOTES:
        print(dim("  note: " + _LINK_NOTES[linked].format(decision=args.decision)))
    if args.dry_run:
        print(dim(result["content"].rstrip("\n")))


def _proposal_summary(entry: dict) -> dict:
    return {"key": entry["key"], "project": entry["project"], "id": entry["id"],
            "title": entry["title"], "date": entry["date"], "status": entry["status"],
            "state": _proposals.status_keyword(entry["status"])}


def _proposals_list_or_show(args) -> None:
    inbox = _proposals.inbox_dir()
    entries = _proposals.load(inbox)
    if args.proposals_command == "show":
        matches = _proposals.find(entries, args.id)
        if not matches:
            die(f"no proposal {args.id} in {inbox}; `sddkit proposals list --all` shows what is there")
        if len(matches) > 1:
            die(f"{args.id} exists in several projects, use one of: "
                + ", ".join(e["key"] for e in matches))
        entry = matches[0]
        if args.json:
            _emit_json({**_proposal_summary(entry), "phase": entry["phase"], "body": entry["body"]})
            return
        print(dim(f"{entry['key']}  ({entry['project']})"))
        print(entry["body"], end="")
        return
    shown = entries if args.all else [e for e in entries if not _proposals.is_absorbed(e)]
    if args.json:
        _emit_json({"inbox": str(inbox), "total": len(entries),
                    "proposals": [_proposal_summary(e) for e in shown]})
        return
    if not entries:
        print(f"inbox is empty ({inbox}); run `sddkit proposals collect` first")
        return
    width = max((len(e["key"]) for e in shown), default=0)
    for entry in shown:
        print(f"{entry['key']:<{width}}  {entry['date'] or '-':<10}  "
              f"{_proposals.status_keyword(entry['status']) or '-':<18} {entry['title']}")
    hidden = len(entries) - len(shown)
    print(dim(f"{len(shown)} shown" + (f", {hidden} absorbed by the kit hidden (--all shows them)" if hidden else "")))


def _proposals_to_file(args, text: str, reason: str | None = None) -> None:
    path = Path(args.output or "sdd-proposals.md")
    if reason:
        print(yellow(f"warning: {reason}; writing the package to a file instead"))
    try:
        _proposals_send.write_package(path, text)
    except (OSError, FileExistsError) as exc:
        die(str(exc))
    print(f"wrote {path.resolve()}")
    print("Nothing was sent. Deliver this file to the kit maintainer any way you like.")


def _confirm(prompt: str) -> bool:
    """Yes only on an explicit y/yes; no answer (closed stdin) counts as no."""
    try:
        return input(prompt).strip().lower() in {"y", "yes"}
    except EOFError:
        return False


def _proposals_send_cmd(args) -> None:
    source = Path(args.source).resolve() if args.source else _proposals.inbox_dir()
    entries = _proposals.load(source)
    if args.ids:
        chosen: list[dict] = []
        for token in args.ids:
            matches = _proposals.find(entries, token)
            if not matches:
                die(f"no proposal {token} in {source}; `sddkit proposals list --all` shows what is there")
            if len(matches) > 1:
                die(f"{token} exists in several projects, use one of: " + ", ".join(e["key"] for e in matches))
            if matches[0] not in chosen:
                chosen.append(matches[0])
    else:
        chosen = entries if args.all else [e for e in entries if not _proposals.is_absorbed(e)]
    if not chosen:
        die(f"nothing to send from {source}; run `sddkit proposals collect`, or pass ids or --all")
    snapshot = None
    if args.snapshot:
        try:
            snapshot = Path(args.snapshot).read_text(encoding="utf-8")
        except OSError as exc:
            die(f"cannot read --snapshot: {exc}")
    codes = _proposals.aliases(chosen, source)
    title, text = _proposals_send.build_package(chosen, codes, KIT_VERSION, snapshot)
    hits = _proposals_send.scan_private(text, sorted({e["project"] for e in chosen}))
    interactive = sys.stdin.isatty()
    outbound = args.via != "file"
    if outbound:
        print(dim(f"--- {title} ---"))
        print(text)
        print(dim("--- end of package ---"))
    if hits:
        print(yellow(f"{len(hits)} possible private item(s) found (a heuristic, not a guarantee):"))
        if not interactive:
            for hit in hits:
                print(yellow(f"  line {hit['line']} [{hit['kind']}] {hit['match']}"))
            die("each hit needs a yes at a terminal; edit the proposals and collect again, or run it interactively")
        for hit in hits:
            print(yellow(f"line {hit['line']} [{hit['kind']}] {hit['match']}"), dim(hit["context"]))
            if not _confirm("  Keep it in the package? [y/N]: "):
                print("aborted; nothing was sent.")
                return
    if outbound and not args.yes:
        if not interactive:
            die(f"--via {args.via} without a TTY requires --yes")
        if not _confirm(f"Send this to {_proposals_send.KIT_REPO} via {args.via}? [y/N]: "):
            print("aborted; nothing was sent.")
            return
    if args.via == "file":
        return _proposals_to_file(args, text)
    if args.via == "url":
        url = _proposals_send.issue_url(title, text)
        if url is None:
            return _proposals_to_file(args, text, "the package is too long for a pre-filled issue link")
        import webbrowser
        if not webbrowser.open(url):
            print(f"Could not open a browser. Open this link to review and submit the issue:\n{url}")
        else:
            print("Opened a pre-filled issue in your browser; nothing is submitted until you press the button there.")
        return
    created, reason = _proposals_send.create_issue(title, text)
    if created is None:
        return _proposals_to_file(args, text, reason)
    print(f"created {created}")


def cmd_proposals(args) -> None:
    if args.proposals_command in ("list", "show"):
        return _proposals_list_or_show(args)
    if args.proposals_command == "send":
        return _proposals_send_cmd(args)
    projects = [Path(p).resolve() for p in args.projects]
    for project in projects:
        if not (project / ".sdd").is_dir():
            die(f"no .sdd/ found in {project}")
    if args.scan:
        scan_root = Path(args.scan).resolve()
        if not scan_root.is_dir():
            die(f"not a directory: {scan_root}")
        projects += [p for p in _proposals.scan(scan_root) if p not in projects]
    if not projects:
        die("give at least one project path or --scan ROOT")
    try:
        result = _proposals.collect(projects, _proposals.inbox_dir())
    except (OSError, ValueError) as exc:
        die(str(exc))
    if args.json:
        _emit_json(result)
        return
    for report in result["projects"]:
        if report["source"] is None:
            print(dim(f"note: {report['project']}: {report['note']}"))
            continue
        print(f"{report['project']}: {report['entries']} entries "
              f"({report['created']} created, {report['updated']} updated, {report['unchanged']} unchanged)")
        for warning in report["warnings"]:
            print(dim(f"  {warning}"))
    print(f"inbox: {result['inbox']}")
    print(f"{result['created']} created, {result['updated']} updated, {result['unchanged']} unchanged")


def _stage_path(root: Path, token: str, track: str | None) -> Path:
    found = _find_stage(root, token, track)
    if found:
        return found
    die(f"cannot resolve stage {token!r}")


def cmd_scaffold(args) -> None:
    root = Path(args.path).resolve()
    stage = _stage_path(root, args.stage, getattr(args, "track", None))
    spec = stage / "spec.md"
    if not spec.is_file() or not re.search(r"(?im)^[-*]?\s*\*\*Status:\*\*\s*locked\b", spec.read_text(encoding="utf-8", errors="replace")):
        die("scaffold requires a locked spec.md")
    text = spec.read_text(encoding="utf-8")
    criteria = _acceptance.spec_criteria(_acceptance.acceptance_section(text))
    targets = [stage / "todo.md"]
    features = (manifest.load(root) or {}).get("features", {})
    if features.get("edd"):
        if not criteria and not (stage / "evals.md").is_file():
            die("EDD scaffold requires evals.md when spec section 5 points to it; use sdd-specify or migrate first")
        targets += [stage / "evals.md", stage / "checklist.md"]
    created: list[str] = []
    for target in targets:
        if target.exists():
            continue
        if target.name == "todo.md":
            body = "# TODO — " + stage.name + "\n\n## Acceptance verification\n\n" + "\n".join(f"- [ ] {x}" for x in criteria) + "\n"
        else:
            template = CONTENT_DIR / "sdd" / "templates" / ("evals.template.md" if target.name == "evals.md" else "checklist.template.md")
            body = template.read_text(encoding="utf-8") if template.exists() else f"# {target.stem.title()} — {stage.name}\n"
        created.append(str(target.relative_to(root)).replace("\\", "/"))
        if not args.dry_run:
            target.write_text(body, encoding="utf-8", newline="\n")
    print(json.dumps({"created": created, "dry_run": args.dry_run}) if args.json else "\n".join(created or ["nothing to scaffold"]))


def cmd_deps(args) -> None:
    root = Path(args.path).resolve()
    data = _deps.load(root)
    if args.deps_command == "add":
        target = str(Path(args.dependency).resolve())
        edge = {"path": target, "kind": args.kind, "stage": args.stage, "description": args.description or ""}
        if edge not in data["dependencies"]:
            data["dependencies"].append(edge)
            _deps.save(root, data)
        print(target)
        return
    if args.deps_command == "remove":
        target = str(Path(args.dependency).resolve())
        data["dependencies"] = [x for x in data["dependencies"] if x.get("path") != target]
        _deps.save(root, data)
        print(target)
        return
    if args.deps_command == "graph" and args.format == "mermaid":
        print("graph LR")
        for edge in data["dependencies"]:
            print(f'  project["{root.name}"] --> dep["{Path(edge["path"]).name}"]')
        return
    _emit_json(data) if getattr(args, "json", False) or args.format == "json" else print(json.dumps(data, ensure_ascii=False, indent=2))


def cmd_impact(args) -> None:
    root = Path(args.path).resolve()
    needle = re.compile(rf"(?<![A-Z0-9-]){re.escape(args.decision)}(?![A-Z0-9-])")
    hits: list[dict] = []
    for path in sorted((root / ".sdd").rglob("*.md")):
        if _active.in_view(path):
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if needle.search(line):
                hits.append({"path": str(path.relative_to(root)).replace("\\", "/"), "line": number, "text": line.strip()})
    result = {"decision": args.decision, "impacts": hits}
    _emit_json(result) if args.json else print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_health(args) -> None:
    payload = _doctor_payload(Path(args.path).resolve())
    errors = sum(x["severity"] == "error" for x in payload["findings"])
    warnings = sum(x["severity"] == "warn" for x in payload["findings"])
    score = max(0, 100 - errors * 25 - warnings * 5)
    result = {"version": 1, "command": "health", "score": score,
              "errors": errors, "warnings": warnings, "findings": payload["findings"]}
    _emit_json(result) if args.json else print(f"health: {score}/100 ({errors} errors, {warnings} warnings)")


def cmd_evaluate(args) -> None:
    """Produce local, portable evidence for a later kit evaluation."""
    root = Path(args.path).resolve()
    if not (root / ".sdd").is_dir():
        die(f"no .sdd/ found in {root}")
    doctor = _doctor_payload(root)
    context = _context_payload(root, budget=True)
    stages = root / ".sdd" / "stages"
    tracks = root / ".sdd" / "tracks"
    result = {"schema_version": 1, "command": "evaluate", "generated_at": datetime.now(UTC).isoformat(),
              "kit_version": KIT_VERSION, "project_kit_version": doctor["sdd"],
              "context": {"startup_estimated_tokens": context.get("startup_estimated_tokens", 0), "files": context.get("budget", [])},
              "artifacts": {"stages": len([p for p in stages.iterdir() if p.is_dir() and not p.name.startswith("_")])
                        if stages.is_dir() else 0,
                            # `_closed/` is the archive bucket, not a track (TK-04)
                            "tracks": len([p for p in tracks.iterdir()
                                           if p.is_dir() and not p.name.startswith(("_", "."))]) if tracks.is_dir() else 0},
              "doctor_findings": doctor["findings"]}
    if args.write:
        output = root / ".sdd" / "kit-evaluation" / "snapshot.json"
        output.parent.mkdir(exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if not args.json:
            print(f"wrote {output.relative_to(root)}")
    if args.json or not args.write:
        _emit_json(result)


def _set_feature(root: Path, key: str, label: str, on: bool) -> None:
    """Turn a feature on/off in BOTH places that record it: the constitution's
    Settings (what the owner edits) and the manifest (what the CLI reads)."""
    data = manifest.load(root)
    if data:
        data.setdefault("features", {})[key] = on
        manifest.save(root, data)
    constitution = root / ".sdd" / "constitution.md"
    if constitution.is_file():
        raw = constitution.read_bytes().decode("utf-8", errors="replace")
        wanted, other = ("on", "off") if on else ("off", "on")
        updated = re.sub(rf"(?im)^(\s*[-*]\s+\*\*{re.escape(label)}:\*\*\s*){other}\b", rf"\g<1>{wanted}", raw)
        if updated != raw:
            constitution.write_bytes(updated.encode("utf-8"))


def _set_documentation_level(root: Path, level: str) -> None:
    """L-01: record the documentation level in BOTH places, like `_set_feature`: the constitution Settings
    line gets the level word and the manifest keeps `features.documentation` boolean plus `documentation_level`."""
    data = manifest.load(root)
    if data:
        data.setdefault("features", {})["documentation"] = level != "off"
        data["documentation_level"] = level
        manifest.save(root, data)
    constitution = root / ".sdd" / "constitution.md"
    if constitution.is_file():
        raw = constitution.read_bytes().decode("utf-8", errors="replace")
        updated = _doc_level.rewrite_settings(raw, level)
        if updated != raw:
            constitution.write_bytes(updated.encode("utf-8"))


def _note_documentation_set(root: Path, plan: dict) -> None:
    """Record a one-line pointer in constitution section 7 (idempotent)."""
    constitution = root / ".sdd" / "constitution.md"
    if not constitution.is_file():
        return
    raw = constitution.read_bytes().decode("utf-8", errors="replace")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    line = (f"- **Documentation set:** {len(plan['documents'])} document(s), plan in "
            f".sdd/documentation.json (depth: {plan['depth']}, base: {plan['base_path']}/).")
    if "**Documentation set:**" in text:
        text = re.sub(r"(?m)^- \*\*Documentation set:\*\*.*$", lambda _: line, text)
    else:
        heading = re.search(r"(?m)^##\s+7\.[^\n]*$", text)
        if not heading:
            return
        rest = text[heading.end():]
        nxt = re.search(r"(?m)^##\s", rest)
        at = heading.end() + (nxt.start() if nxt else len(rest))
        text = text[:at].rstrip("\n") + "\n" + line + "\n" + ("\n" if nxt else "") + text[at:]
    constitution.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def _refresh_mirrors(root: Path, args) -> None:
    """L-03: regenerate the decisions document(s) the plan marks as a mirror of `.sdd/decisions/`.

    No interview. A mirror someone wrote in, or a document of the owner's that has no marker, is refused and
    left exactly as it is (exit 1)."""
    plan = _docs_plan.load(root)
    if not plan:
        die("no valid .sdd/documentation.json: run 'sddkit document' first")
    report = _docs_mirror.sync(root, plan, _docs_plan.resolve, dry_run=bool(args.dry_run))
    refused = [r for r in report if r["action"] == "refused"]
    if args.json:
        _emit_json({"command": "document", "refresh": True, "dry_run": bool(args.dry_run), "mirrors": report})
    else:
        if not report:
            print(dim("the plan has no decisions mirror (levels medium and comprehensive plan one)"))
        for r in report:
            shown = r["path"]
            try:
                shown = Path(r["path"]).resolve().relative_to(root).as_posix()
            except ValueError:
                pass
            if r["action"] == "refused":
                why = ("written in by hand after it was generated" if r["was"] == _docs_mirror.EDITED
                       else "a document of yours, not generated by the kit")
                print(f"{yellow('refused')}  {shown}: {why}; left as it is "
                      f"(move your text elsewhere and delete the file to generate it again)")
            else:
                verb = {"created": "created", "updated": "updated", "unchanged": "current"}[r["action"]]
                print(f"{green('ok')}  {shown} {dim(verb + (' (dry run)' if args.dry_run and verb != 'current' else ''))}")
    if refused:
        raise SystemExit(1)


def cmd_document(args) -> None:
    """Interview the user (or read --answers) and persist the documentation plan."""
    root = Path(args.path).resolve()
    if not (root / ".sdd").is_dir():
        die(f"no .sdd/ found in {root}")
    if getattr(args, "refresh", False):
        _refresh_mirrors(root, args)
        return
    interactive = False
    if args.answers:
        try:
            plan = _docs_plan.load_answers(Path(args.answers))
        except ValueError as exc:
            die(str(exc))
    elif not sys.stdin.isatty():
        die("sddkit document asks questions and needs a terminal; without one, pass --answers FILE.json "
            "(same shape as .sdd/documentation.json)")
    else:
        interactive = True
        state = _docs_plan.load_state(root) if getattr(args, "resume", False) else None
        if getattr(args, "resume", False) and not state:
            print(dim("nothing to resume; starting a new interview"))
        try:
            plan = _docs_plan.run_interview(
                root, _docs_plan.Console(), state=state,
                save_state=lambda s: _docs_plan._atomic_write(_docs_plan.state_path(root), s))
        except _docs_plan.InterviewAborted:
            die("interview interrupted; answers so far are kept: run 'sddkit document --resume'")
        except ValueError as exc:
            die(str(exc))
    targets = [_docs_plan.resolve(root, plan, item) for item in plan["documents"]]
    outside = [str(t) for t in targets if _docs_plan.is_outside(root, t)]
    result = {"command": "document", "plan": plan, "targets": [str(t) for t in targets],
              "outside_project": outside, "dry_run": bool(args.dry_run)}
    if args.dry_run:
        _emit_json(result) if args.json else print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    _docs_plan.save(root, plan)
    _docs_plan.clear_state(root)
    _set_documentation_level(root, plan["depth"])
    _note_documentation_set(root, plan)
    create = bool(args.create_stubs)
    if interactive and not create:
        create = _docs_plan.Console().confirm("Create the missing documents as stubs now?", True)
    if create:
        created, skipped = _docs_plan.write_stubs(root, plan)
        result["created"], result["skipped_existing"] = created, skipped
    if args.json:
        _emit_json(result)
    else:
        print(f"{green('ok')}  wrote .sdd/documentation.json ({len(targets)} document(s))")
        def shown(text: str) -> str:
            path = Path(text)
            return text if _docs_plan.is_outside(root, path) else str(path.resolve().relative_to(root)).replace("\\", "/")

        for path in result.get("created", []):
            print(f"  created {shown(path)}")
        for path in result.get("skipped_existing", []):
            print(dim(f"  kept existing {shown(path)}"))


# Renderers are named by what they do, not by the library behind them: "static"
# prints one read-only panel and exits (built with the `rich` library), "interactive"
# takes over the terminal as a live TUI (built with `textual`), "plain" needs no
# optional dependency at all. "rich"/"textual" are accepted as deprecated aliases
# for "static"/"interactive" so a manifest or script written against an older kit
# version keeps working -- they are never shown as the primary names in --help.
DASHBOARD_RENDERERS = ("static", "interactive", "plain", "web")
_DASHBOARD_RENDERER_ALIASES = {"rich": "static", "textual": "interactive"}


def _normalize_dashboard_renderer(value: str | None) -> str | None:
    if value is None:
        return None
    return _DASHBOARD_RENDERER_ALIASES.get(value, value)


def _dashboard_data(root: Path) -> dict[str, str]:
    """Read-only shared data model for every dashboard renderer."""
    sdd = root / ".sdd"
    has_constitution = (sdd / "constitution.md").is_file()
    return _dashboard.build_views(
        root, _doctor_payload(root),
        _context_payload(root, budget=True) if has_constitution else {},
        _constitution_sections(sdd / "constitution.md") if has_constitution else [],
        _session.load(root),
        bool((manifest.load(root) or {}).get("features", {}).get("edd")))


def sdd_dashboard_default(root: Path) -> Path:
    return root / ".sdd" / "dashboard.html"


def cmd_dashboard(args) -> None:
    root = Path(args.path).resolve()
    if not (root / ".sdd").is_dir():
        die(f"no .sdd/ found in {root}. Run 'sddkit init' first.")
    stored = _normalize_dashboard_renderer((manifest.load(root) or {}).get("dashboard_renderer"))
    renderer = _normalize_dashboard_renderer(args.ui) or stored or "static"
    if renderer not in DASHBOARD_RENDERERS:
        die("--ui must be static, interactive, plain or web")
    if args.set_default:
        data = manifest.load(root)
        if not data:
            die("dashboard configuration requires an initialized project")
        data["dashboard_renderer"] = renderer
        manifest.save(root, data)
    if renderer == "interactive" and not (sys.stdin.isatty() and sys.stdout.isatty()):
        # The interactive dashboard takes over the terminal and waits for keys: without one it would hang.
        die("the interactive dashboard needs a real terminal; use --ui static or --ui plain here")
    views = _dashboard_data(root)
    if renderer == "web":
        out = Path(args.out) if getattr(args, "out", None) else sdd_dashboard_default(root)
        out.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        out.write_text(_dashboard.render_html(views, stamp), encoding="utf-8", newline="\n")
        print(f"{green('ok')}    wrote {out.resolve()} {dim('(static HTML snapshot; open it in the IDE or a browser)')}")
        return
    if renderer == "plain":
        print(_dashboard.render_plain(views))
        return
    try:
        if renderer == "static":
            _dashboard.render_rich(views)
        else:
            _dashboard.make_app(views).run()
    except ImportError:
        die(_dashboard.INSTALL_HINT.format(ui=renderer, python=sys.executable))


def _section_body(section: str) -> str:
    """Extract the body of a v2 section from the bundled template, including
    its ``## <section>`` heading. Used by D5 to emit placeholder text verbatim."""
    text = (CONTENT_DIR / "sdd" / "constitution.md").read_text(encoding="utf-8")
    # Match the heading (allowing the "N. " numeric prefix) and capture until
    # the next "\n---\n" separator or end of file.
    pat = re.compile(
        r"(## " + re.escape(section) + r"[^\n]*\n)"     # heading line
        r"(.*?)(?=\n---\n|\Z)",                           # body until sep/EOF
        re.DOTALL,
    )
    m = pat.search(text)
    return m.group(0).rstrip() if m else f"## {section}\n\n[to be filled]"


# Ordinal of a numbered v2 section ("1. Project vision" -> "1"). Used by
# _present_sections to detect a section by its number regardless of the heading
# language/wording -- a v1 constitution may use a PT synonym the CLI does not
# list (e.g. "4. Questoes em aberto" vs. the mapped "4. Perguntas em aberto").
# Detecting by ordinal prevents the migration-TODO from re-adding a section
# that already exists under an unmapped name (which would duplicate the heading
# -- an MD024 violation -- and, for section 4, would overwrite the real Q-NNN
# rows with a blank placeholder).
_NUMBERED_SECTION_RE = re.compile(r"^##\s+(\d+)\.\s+\S", re.MULTILINE)


def _section_ordinal(sec: str) -> str | None:
    """Return the ordinal prefix of a numbered v2 section ("1" for
    "1. Project vision"), or None for non-numbered sections ("Settings",
    "Current state")."""
    m = re.match(r"^(\d+)\.", sec)
    return m.group(1) if m else None


def _heading_for_ordinal(text: str, ordinal: str) -> str | None:
    """If ``text`` has any ``## <ordinal>. ...`` heading, return the found
    heading text (the full "N. Whatever" after the ``## ``), else None. This
    lets the migration-TODO rename the ACTUAL heading even when it is an
    unmapped PT synonym (catches A1: unmapped "4. Questoes em aberto")."""
    for m in re.finditer(r"^##\s+(\d+)\.\s+(.+?)\s*$", text, re.MULTILINE):
        if m.group(1) == ordinal:
            return f"{ordinal}. {m.group(2)}"
    return None


def _present_sections(text: str) -> dict[str, str]:
    """Map each PRESENT v2 section title to the heading text actually found in
    ``text``. A section counts as present if EITHER:

    - the exact v2 English heading appears; OR
    - the heading's Portuguese equivalent (V1_HEADING_EQUIV) appears; OR
    - for numbered sections, ANY heading with the same ordinal appears
      (``## 4. <anything>``), even an unmapped PT synonym.

    The ordinal rule is what prevents the A1 regression: a v1 "4. Questoes em
    aberto" (synonym NOT in V1_HEADING_EQUIV) is still recognised as present,
    so Task 5 never re-adds section 4 -- and the found heading text flows into
    Task 2 so the agent renames the REAL heading rather than a mapped one that
    is not there.
    """
    present: dict[str, str] = {}
    heading_re = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
    headings = [m.group(1) for m in heading_re.finditer(text)]
    for sec in V2_SECTIONS:
        # Exact English heading.
        if sec in headings:
            present[sec] = sec
            continue
        # Known PT equivalent (by reversed lookup of V1_HEADING_EQUIV).
        pt_hit = next((pt for pt, en in V1_HEADING_EQUIV.items()
                       if en == sec and pt in headings), None)
        if pt_hit:
            present[sec] = pt_hit
            continue
        # Numbered section: any heading with the same ordinal, mapped or not.
        ord_ = _section_ordinal(sec)
        if ord_:
            found = _heading_for_ordinal(text, ord_)
            if found:
                present[sec] = found
    return present


def _current_state_value(text: str) -> str:
    """Find the current state value after ``**State:**`` or ``**Estado:**``."""
    m = re.search(r"^\s*-\s*\*\*(?:Estado|State):\*\*\s*(\S+)\s*$",
                  text, re.MULTILINE)
    return m.group(1) if m else ""


def _current_state_linecount(text: str) -> int:
    """Count non-empty lines in the Current state / Estado atual section.

    Stops at a ``### Active tracks`` sub-heading (parallel-tracks feature) as
    well as the next ``##`` heading: the tracks table is legitimate content
    of that section, not diary creep, so it must not inflate the ~5-line
    pointer-cap heuristic used by the migration TODO generator.
    """
    m = re.search(
        r"^##\s+(Current state|Estado atual)\s*\n(.*?)(?=^###\s|^##\s|\Z)",
        text, re.MULTILINE | re.DOTALL,
    )
    if not m:
        return 0
    return sum(1 for ln in m.group(2).splitlines() if ln.strip())


def _has_settings(text: str) -> bool:
    return bool(re.search(r"^##\s+Settings\s*$", text, re.MULTILINE))


def _active_stage_report_state(root: Path) -> str:
    """Inspect disk and return whether the active stage is open or closed.

    Returns ``"open"`` if ANY stage on disk has a folder but no ``report.md``
    (there is live, in-progress work whose narrative is NOT history yet), and
    ``"closed"`` otherwise (every stage folder on disk has a report.md -- all
    narrative is historical). Used by Task 4 to decide where the active stage's
    narrative belongs during migration:

    - open  -> narrative stays in ``stages/NNN/spec.md`` (it is the state of the
      art, NOT history); Current state becomes a one-line pointer;
    - closed -> narrative moves to `CHANGELOG.md` (dated entries) with §6 kept
      as a dated-band index pointing at it.

    Disk arbitrates; the constitution's "Status" claims are not trusted here.
    """
    stages_dir = root / ".sdd" / "stages"
    if not stages_dir.exists():
        return "closed"
    stage_dirs = [d for d in stages_dir.iterdir() if d.is_dir() and not d.name.startswith("_")]
    if not stage_dirs:
        return "closed"
    has_open = any(not (d / "report.md").exists() for d in stage_dirs)
    return "open" if has_open else "closed"


def _task_ranges(numbers: list[int]) -> str:
    """[1, 2, 3, 5] -> '1-3 and 5' (task numbers, as they appear in the TODO)."""
    runs: list[str] = []
    start = prev = numbers[0]
    for n in numbers[1:]:
        if n == prev + 1:
            prev = n
            continue
        runs.append(str(start) if start == prev else f"{start}-{prev}")
        start = prev = n
    runs.append(str(start) if start == prev else f"{start}-{prev}")
    return runs[0] if len(runs) == 1 else ", ".join(runs[:-1]) + " and " + runs[-1]


def _write_migration_todo(root: Path, sdd: Path, old: dict | None,
                          lang: tuple[str, str], prov_keys: list[str],
                          backup_dir: Path | None, target: str,
                          old_version: str = "unknown") -> Path:
    """Generate .sdd/.migration-todo.md -- a structured prompt an AI agent reads
    to conduct the constitution edits, asking the owner to confirm ONE change at
    a time. The CLI stays dumb: it never rewrites constitution.md itself."""
    constitution = sdd / "constitution.md"
    ctext = constitution.read_text(encoding="utf-8", errors="replace") \
        if constitution.exists() else ""

    lang_code, lang_conf = lang
    present = _present_sections(ctext)
    state_value = _current_state_value(ctext)
    cs_lines = _current_state_linecount(ctext)
    active_report = _active_stage_report_state(root)  # "open" | "closed"

    sections: list[str] = []

    sections.append(f"""# Migration TODO — {old_version} -> {KIT_VERSION}

> This file was generated by `sddkit migrate --to v{target}` as a POINT-IN-TIME snapshot
> of the constitution's state at migration time. The CLI is deliberately dumb:
> it replaced the MANAGED files (`.sdd/README.md`, `.sdd/skills/`,
> `.sdd/templates/`, the provider shims) and left YOUR files
> (`.sdd/constitution.md`, `.sdd/roadmap.md`, `.sdd/stages/`) untouched.
>
> You are now the agent that completes the migration. Each task below was
> derived by inspecting the constitution ONCE -- tasks that were not needed
> at that moment are omitted, and tasks that were needed may have been
> satisfied by an earlier edit in the same run. So treat each task as
> IDEMPOTENT: re-verify its precondition against the LIVE constitution text
> (and disk, where a task mentions it) before proposing it. If a task's
> precondition no longer holds, skip it silently -- do NOT propose an edit
> that has nothing to do.
>
> Rules:
> 1. Do ONE change at a time. Show the owner the exact diff you propose.
> 2. Wait for an explicit yes/no from the owner before applying each change.
> 3. If the owner says no, skip that change and note it in `CHANGELOG.md` (and
>    refresh the §6 dated-band index) as "declined during migration".
> 4. Never batch multiple constitution edits into one yes.
> 5. Before proposing a task, re-read the relevant part of the live
>    `constitution.md` (and disk) and confirm the precondition still holds.
>    This TODO is a snapshot -- it does NOT track edits already applied.
> 6. The canonical v2 state enum is:
>    INITIALIZING, DECIDING, ROADMAP, SPECIFYING, IMPLEMENTING, CLOSING.
> 7. When every task below is done, read `.sdd/README.md` and invoke the
>    `sdd-reconcile` skill to re-derive section 5 from disk. Review any
>    proposed `roadmap.md` changes as described in Task 7. Then delete this file.
>
> Project root: `{root}`
> Detected language: {lang_code} ({lang_conf})
> Detected providers: {", ".join(prov_keys) if prov_keys else "(none)"}
""")

    # D1 -- Settings block
    if not _has_settings(ctext):
        sections.append(f"""---

## Task 1 -- Add the `## Settings` section

The constitution has no `## Settings` section (v1 omitted it). Propose inserting
this block immediately after the H1 title (the first `# ...` line) and before
the first existing `##` heading, asking the owner to confirm FIRST. Re-check
the live constitution first -- if `## Settings` is already present, skip.

```markdown
## Settings

<!-- Set by `sddkit init`. Edit by hand to toggle features later. -->

- **Language:** {lang_code}
  <!-- All interactions and generated artifacts use this language.
       The skill instructions stay in English by design. -->
- **Estimation tracking:** off
  <!-- When turning this ON later: past stages may have coarse metrics.
       Durations are reconstructed from report dates, so early stages can be
       approximate. Say so explicitly rather than presenting them as exact. -->
- **Documentation:** off
  <!-- When on, the sdd-document skill plans the documentation set together
       with the user, based on the actual project. -->
- **Parallel tracks:** off
  <!-- Off by default -- turn on only if you actually want two agent
       sessions working stages of this project at the same time. -->
```

The language is seeded as `{lang_code}` ({lang_conf}). CONFIRM the language
with the owner before pasting -- do not assume. Show the exact insert point
(the line you will paste above and the line below) so the owner can vet the
placement before you apply it.
""")

    # D2 -- rename Portuguese headings and skill references (one at a time).
    # `present` (built by _present_sections) maps each canonical v2 title to
    # the ACTUAL heading text found in the constitution -- including unmapped PT
    # synonyms caught by ordinal (e.g. "4. Questoes em aberto", which is NOT in
    # V1_HEADING_EQUIV). So every numbered section present under any name yields
    # a rename row, which is the A5 fix ("align ALL numbered headings to EN"),
    # and A1 is cleaned up along the way: section 4 always gets an explicit
    # rename whatever its PT synonym, instead of being re-added.
    seen_canonical: set[str] = set()
    rename_rows: list[tuple[str, str]] = []

    # Heading renames for every present section whose found heading is not the
    # canonical v2 English one (covers the 5 numbered sections AND unmapped
    # synonyms detected by ordinal, plus "Current state"/"Estado atual").
    for sec in V2_SECTIONS:
        found = present.get(sec)
        if found is None or found == sec:
            continue
        rename_rows.append((f"`## {found}`", f"`## {sec}`"))
        seen_canonical.add(sec)

    # Inline Current-state fields (Portuguese -> English).
    for frm, to in [("Estado:", "State:"), ("Etapa ativa:", "Active stage:"),
                    ("Próxima ação:", "Next action:"),
                    ("Última atualização:", "Last updated:")]:
        if f"**{frm}" in ctext:
            rename_rows.append((f"`- **{frm}**`", f"`- **{to}**`"))
    # v1 Portuguese skill names -> v2 English.
    for v1sk in ("sdd-iniciar", "sdd-decidir",
                 "sdd-especificar", "sdd-fechar"):
        if re.search(r"\b" + v1sk + r"\b", ctext):
            rename_rows.append((f"`{v1sk}`", f"`{V1_SKILL_MAP[v1sk]}`"))

    if rename_rows:
        rows = "\n".join(f"| {a} | {b} |" for a, b in rename_rows)
        sections.append(f"""---

## Task 2 -- Rename Portuguese headings and skill references

The constitution uses v1 Portuguese headings/skill names. Rename each below,
**one at a time**, showing the owner the before/after line and waiting for
yes/no. Only rename occurrences that exactly match the left column; do not
bulk-rename by partial match. Every numbered heading (sections 1-7) present
under ANY Portuguese name is listed here -- canonical v2 headings are English
only, so aligning them all is part of moving to a clean v2 constitution.

| Current | Rename to |
|---------|-----------|
{rows}

`## Settings` (Task 1) should already exist by the time you start this task;
if a `## Estado atual` section still exists, rename it to `## Current state`.
""")

    # D3 -- map current state value. Only emitted when there is actual work:
    # a state outside the v2 canonical enum (a v1 PT name to map, or an
    # unknown value to ask about). A state ALREADY in V2_STATES needs no
    # task -- the D1/D2/D5 tasks are data-gated (empty for a canonical
    # constitution), so a clean v2 project gets a TODO with only D4 (if
    # oversized), D6 and D7. The old "confirm a canonical state" branch was
    # removed: the TODO header already makes the agent re-verify every
    # precondition against the live constitution, so a confirm-only task was
    # noise for both v1->v2 (rare EN state) and v2->v3 (every case).
    if state_value and state_value not in V2_STATES:
        if state_value in STATE_MAP:
            note = (f"The constitution's current state is `{state_value}`, which "
                    f"is the v1 Portuguese name. Rename it to its v2 canonical "
                    f"name `{STATE_MAP[state_value]}`. Show the owner the one-line "
                    "diff and confirm.")
        else:
            note = (f"The constitution's current state is `{state_value}` -- UNKNOWN "
                    "to v2. Do not guess. Show the owner the canonical v2 enum "
                    "and ASK which state the project is actually in, then set the "
                    "value to the owner's choice.\n\n"
                    "Canonical v2 enum: INITIALIZING, DECIDING, ROADMAP, SPECIFYING, "
                    "IMPLEMENTING, CLOSING.")
        sections.append(f"""---

## Task 3 -- Map the current state value

{note}

Read the live `Current state` field of `constitution.md` before acting -- if a
prior task already set a v2 canonical state, use that value and skip.
""")

    # D4 -- trim Current state if oversized. The narrative's destination depends
    # on whether the active stage is OPEN (no report.md yet -- it is the state of
    # the art, NOT history) or CLOSED (report.md exists -- it IS history). This
    # is the A3 fix: moving an active stage's narrative to section 6 would
    # describe it as past while it is still open, which misleads the next agent.
    if cs_lines > 8:
        if active_report == "open":
            narrative_note = (
                "At least one stage on disk has NO `report.md` -- that stage is "
                "OPEN (still being built) and its narrative is the STATE OF THE "
                "ART, not history. Do NOT move that stage's narrative to "
                "`CHANGELOG.md` -- it stays in `stages/NNN-<slug>/spec.md`. Only "
                "relocate narrative that belongs to a CLOSED stage (one that has "
                "a `report.md`) to `CHANGELOG.md`, dated as history. Before "
                "relocating any line, identify which stage's narrative it is: if "
                "that stage has a `stages/NNN-<slug>/report.md` on disk, history "
                "(`CHANGELOG.md`); otherwise, leave it in the spec.")
            history_dest = ("(for CLOSED stages only) `CHANGELOG.md` (dated), "
                            "then refresh §6's dated-band index to point there")
        else:
            narrative_note = (
                "Every stage on disk already has a `report.md` -- all stages are "
                "CLOSED, so the narrative in Current state IS history. Move it "
                "all to `CHANGELOG.md`, dated; then refresh §6's dated-band index "
                "rather than storing the narrative in the constitution itself.")
            history_dest = "`CHANGELOG.md` (dated), with §6's index refreshed"
        sections.append(f"""---

## Task 4 -- Trim `Current state` to ~5 lines

The Current state section has ~{cs_lines} non-empty lines (v2 hard cap ~5).
{narrative_note}

Move narrative OUT of this section and into {history_dest}. Keep only a
pointer shape:

- **State:** [value from Task 3]
- **Active stage:** [slug or (none)]
- **Next action:** [one line]
- **Last updated:** [date]

plus the existing one-line blockquote pointer to README, if present.

Show the owner the proposed trimmed section AND the proposed section-6
additions, but apply them as two separate confirmations (trim, then history).
Do not delete narrative -- relocate it. A note that the owner rules stale can
be removed, but show the owner before you drop it. Verify the open/closed state
of each stage on disk before deciding where its narrative goes -- this file's
guidance was derived at migration time and the disk may have changed since.
""")

    # D5 -- add missing v2 sections
    missing = [s for s in V2_SECTIONS if s not in present]
    if missing:
        blocks = []
        for i, sec in enumerate(missing, start=1):
            blocks.append(f"""### Task 5.{i} -- Add `## {sec}`

Not found under any name -- neither the v2 English heading, a known v1
Portuguese equivalent, nor any heading with the same ordinal number. Propose
inserting it at its canonical position (before the next existing section, or
at the end of the constitution if it is the last). Use this verbatim
placeholder text from the v2 template:

```markdown
{_section_body(sec)}
```

Show the owner the position, then paste. One confirmation per section.
""")
        sections.append("""

---

## Task 5 -- Add missing v2 sections

The constitution is missing these v2 sections. Add each, one confirmation per
section. (Sections that already exist under any name -- English, a known v1
Portuguese synonym, or ANY heading sharing their ordinal number -- are NOT
re-added; Task 2 renames the Portuguese ones to English.) Re-check the
constitution's current text before proposing each addition -- the table above
was derived at migration time and the file may have changed since.

""" + "\n".join(blocks))

    # D6 -- normalize EOL/encoding for user-owned files
    sections.append("""---

## Task 6 -- Normalize encoding/EOL of the user-owned files

The CLI already normalized the files it owns (README, skills, templates,
shims) to UTF-8 (no BOM) + LF. Your files were left untouched. Run a
normalization pass over:

- `.sdd/constitution.md`
- `.sdd/roadmap.md`
- `.sdd/stages/` (every file)

For each, ensure UTF-8 without BOM and LF line endings. Before applying, show
the owner the list of files that would change and a brief summary (CRLF->LF
count; whether the file had a BOM). This is ONE confirmation for the whole set
unless the owner asks for a per-file review. A file that is already UTF-8 LF is
a no-op; report only what changes.
""")

    # D7 -- run sdd-reconcile
    roadmap = sdd / "roadmap.md"
    roadmap_lines = _roadmap_non_table_lines(roadmap) if roadmap.is_file() else None
    roadmap_warning = (
        f"The current roadmap has {roadmap_lines[0]} lines, including "
        f"{roadmap_lines[1]} nonempty lines outside Markdown tables. "
        "Headings and boilerplate are included in that count; custom table "
        "columns or cells may also contain unique text."
        if roadmap_lines else "No existing roadmap.md was found."
    )
    backup_note = (
        f"The original bytes are saved at "
        f"`{(backup_dir / '.sdd' / 'roadmap.md').relative_to(root).as_posix()}`."
        if backup_dir and roadmap_lines else ""
    )
    sections.append(f"""---

## Task 7 -- Reconcile indexes

After Tasks 1-6 are applied and confirmed, read `.sdd/README.md`, then invoke
the `sdd-reconcile` skill. It re-derives section 5 of the constitution from the
stages on disk. {roadmap_warning} {backup_note}

Before changing `roadmap.md`, compare the entire current file with the proposed
version from section 5. Preserve narrative, block groupings and custom columns
that exist only in the roadmap. Show the owner the exact diff and identify any
content the proposal would remove. Apply a change that removes such content
only after the owner explicitly confirms that loss. If the owner declines,
leave `roadmap.md` intact and record the divergence; do not mark Task 7 done.
Show the owner the updated section 5 and final `roadmap.md` before declaring
the migration done.

Once the owner confirms section 5 and `roadmap.md` are correct, DELETE this
file (`.sdd/.migration-todo.md`). It is a one-shot migration artifact.
""")

    emitted = {int(n) for section in sections for n in re.findall(r"(?m)^## Task (\d+) ", section)}
    omitted = [n for n in range(1, 8) if n not in emitted]
    if omitted:
        sections[0] = sections[0].rstrip("\n") + (
            f"\n>\n> Tasks omitted from this file: {_task_ranges(omitted)} "
            "(precondition already satisfied at migration time).\n")

    out = sdd / ".migration-todo.md"
    out.write_text("\n".join(sections) + "\n",
                   encoding="utf-8", newline="\n")
    return out


def _acceptance_section(text: str) -> tuple[re.Match[str] | None, list[str]]:
    section = _acceptance.acceptance_section(text)
    return section, _acceptance.spec_criteria(section)


def _edd_migration_plan(root: Path) -> tuple[list[dict], list[str]]:
    """Return deterministic changes and human decisions; never writes."""
    plans, ambiguities = [], []
    for stage in sorted((root / ".sdd" / "stages").glob("*")) if (root / ".sdd" / "stages").is_dir() else []:
        spec = stage / "spec.md"
        if not spec.is_file():
            continue
        text = spec.read_text(encoding="utf-8", errors="replace")
        section, criteria = _acceptance_section(text)
        evals = stage / "evals.md"
        if section is None:
            ambiguities.append(f"{stage.name}: spec.md has no §5 Acceptance criteria")
            continue
        if _acceptance.points_to_evals(section) and evals.is_file():
            continue  # completed migration is idempotent
        existing = evals.read_text(encoding="utf-8", errors="replace") if evals.is_file() else ""
        eval_criteria = _acceptance.eval_criteria(existing)
        if existing and criteria and eval_criteria and criteria != eval_criteria:
            ambiguities.append(f"{stage.name}: spec criteria and existing evals.md disagree")
            continue
        if existing and not eval_criteria:
            ambiguities.append(f"{stage.name}: existing evals.md has no parseable E-NNN criteria")
            continue
        source = eval_criteria or criteria
        if not source:
            ambiguities.append(f"{stage.name}: no criteria to preserve in evals.md")
            continue
        if not evals.is_file():
            lines = [f"# Evals — {stage.name}", "", "## Acceptance evaluations", ""]
            lines += [f"- [ ] E-{i:03d} — {criterion} — type: inspection — phase: close — evidence: [record]"
                      for i, criterion in enumerate(source, 1)]
            existing = "\n".join(lines) + "\n"
        plans.append({"stage": stage, "spec": spec, "evals": evals, "eval_text": existing,
                      "section": section, "ids": [f"E-{i:03d}" for i in range(1, len(source) + 1)]})
    return plans, ambiguities


def cmd_migrate_edd(args) -> None:
    root = Path(args.path).resolve()
    if not (root / ".sdd").is_dir():
        die(f"no .sdd/ found in {root}. Run 'sddkit init' first.")
    plans, ambiguities = _edd_migration_plan(root)
    print(bold(f"EDD source-of-truth migration — {root}"))
    for plan in plans:
        print(f"  {plan['stage'].name}: evals.md ({', '.join(plan['ids'])}); spec §5 → See evals.md.")
    for issue in ambiguities:
        print(yellow(f"  ambiguous: {issue}"))
    if ambiguities:
        print("No files changed. Resolve the listed ambiguity manually, then rerun.")
        raise SystemExit(1)
    if not plans:
        print(green("Already migrated. Nothing to do."))
        return
    if args.dry_run:
        print(yellow("DRY RUN — nothing written."))
        return
    if not args.yes:
        if not sys.stdin.isatty():
            die("EDD migration without a TTY requires --yes")
        if input("Apply this EDD migration? [y/N]: ").strip().lower() not in {"y", "yes"}:
            print("aborted.")
            return
    for plan in plans:
        plan["evals"].write_text(plan["eval_text"], encoding="utf-8", newline="\n")
        old = plan["section"].group(0)
        # Keep the spec's own heading, in whatever language it was written.
        replacement = old.split("\n", 1)[0].rstrip() + "\n\nSee `evals.md`.\n\n"
        plan["spec"].write_text(plan["spec"].read_text(encoding="utf-8").replace(old, replacement),
                                 encoding="utf-8", newline="\n")
        todo = plan["stage"] / "todo.md"
        if todo.is_file():
            todo_text = todo.read_text(encoding="utf-8", errors="replace")
            todo_text = todo_text.replace("All spec acceptance criteria met, with evidence",
                                          "All evaluations in `evals.md` resolved, with evidence")
            todo.write_text(todo_text, encoding="utf-8", newline="\n")
    print(green(f"Migrated {len(plans)} stage(s). evals.md is now authoritative."))


def _stale_shims(root: Path, prov_keys: list[str]) -> list:
    """Shims of providers the project no longer wants that are byte-identical to the kit's own.

    A file that differs (e.g. a real, hand-written AGENTS.md) is the owner's and is never listed.
    """
    stale = []
    for provider in providers.PROVIDERS:
        if provider.key in prov_keys:
            continue
        p = root / provider.shim_path
        src = CONTENT_DIR / "shims" / provider.shim_source
        if p.is_file() and src.is_file() and manifest.hash_file(p) == manifest.hash_file(src):
            stale.append(provider)
    return stale


def cmd_migrate(args) -> None:
    if getattr(args, "edd_source_of_truth", False):
        cmd_migrate_edd(args)
        return
    if not args.to:
        die("choose --to v4, or use --edd-source-of-truth")
    root = Path(args.path).resolve()
    sdd = root / ".sdd"
    if not sdd.exists():
        die(f"no .sdd/ found in {root}. Run 'sddkit init' first.")

    target = args.to.lower().lstrip("v")
    current_major = str(manifest.parse_version(KIT_VERSION)[0])
    if target != current_major:
        die(f"unsupported target version 'v{target}'. Choose --to v{current_major}.")

    old = manifest.load(root)
    old_version = old.get("kit_version") if old else "v1 (no manifest)"
    no_manifest = old is None
    print(bold(f"Migrating {root}"))
    print(f"  from: {old_version}\n  to:   {KIT_VERSION}\n")

    # 0. mojibake gate. Double-encoding (v2) is a deterministic ERROR: do not
    #    touch a single file until it is resolved. --fix-mojibake repairs v2 in
    #    place (only v2; v1 `?` stays for manual review). This runs BEFORE any
    #    backup/replacement so a dirty tree never gets migrated on top of.
    reports = _mojibake.scan_tree(sdd)
    v2_files, _v1_only = _mojibake.classify_reports(reports)
    if v2_files:
        if args.fix_mojibake:
            total = 0
            for r in v2_files:
                total += _mojibake.repair_v2_file(r.path, dry_run=args.dry_run)
            verb = "would repair" if args.dry_run else "repaired"
            print(green(f"  {verb} double-encoding mojibake (v2): {total} "
                        f"span(s) across {len(v2_files)} file(s)"))
            # re-scan: assert nothing v2 remains after the repair.
            still = [] if args.dry_run else _mojibake.scan_tree(sdd)
            still_v2, _ = _mojibake.classify_reports(still)
            if still_v2:
                die(f"re-scan after --fix-mojibake still found v2 in "
                    f"{len(still_v2)} file(s); aborting migrate. Open "
                    f"{still_v2[0].path.relative_to(root)} and re-run.")
            if not args.dry_run:
                print(green("  re-scan clean — all v2 repaired"))
        else:
            print(red(f"\n{red('error:')} double-encoding mojibake (v2) detected "
                      f"in {len(v2_files)} file(s). Migration aborts — migrating "
                      "on top of mojibake would copy the corruption forward."))
            print(dim("  Nothing was written. Resolve it first:"))
            print(dim("    sddkit doctor            # full report (v2 + v1 + hygiene)"))
            print(dim("    sddkit migrate --to v4 --fix-mojibake   # repair v2 inline"))
            print(dim("  v1 accent-loss (`?`) is NOT auto-fixed; review it by "
                      "hand after migrate."))
            raise SystemExit(1)

    # 1. detect hand-edited managed files (only possible with a manifest).
    edited: list[str] = []
    kept: list[str] = []
    if old:
        for rel, old_hash in old.get("managed_files", {}).items():
            f = root / rel
            if not f.exists() or manifest.matches_recorded(f, old_hash):
                continue
            # A `manual` entry is a file the kit does not manage: migrate never
            # replaces it, so it must not be announced as "replaced".
            (kept if old_hash == MANUAL_ENTRY else edited).append(rel)
    if edited:
        print(yellow("  Hand-edited managed files detected:"))
        for e in edited:
            print(f"    - {e}")
        print(dim("    They will be backed up before replacing.\n"))
    if kept:
        print(yellow("  Files recorded as `manual` (kept in place, not replaced):"))
        for k in kept:
            print(f"    - {k}")
        print(dim("    A safety copy is still saved under .sdd/.pre-migrate-backup/.\n"))
    if no_manifest:
        print(dim("  No v1 manifest -- all existing managed files will be backed "
                  "up before replacing (no baseline to diff against).\n"))

    roadmap = sdd / "roadmap.md"
    if roadmap.is_file():
        total, non_table = _roadmap_non_table_lines(roadmap)
        print(yellow(f"  Roadmap review: {total} lines; {non_table} nonempty "
                     "lines outside Markdown tables."))
        print(dim("    These lines and any custom table cells may be lost if "
                  "Task 7 regenerates the roadmap from section 5."))

    if getattr(args, "provider", None):
        prov_keys = []
        for key in args.provider:
            if not providers.get(key):
                die(f"unknown provider '{key}'")
            prov_keys.append(key)
    elif old:
        prov_keys = old.get("providers") or _detect_providers(root) or ["generic"]
    else:
        prov_keys = _detect_providers(root) or ["generic"]
    if no_manifest:
        lang = _detect_language(root)
        lang_code, lang_conf = lang
    else:
        lang_code = (old or {}).get("language", "pt-BR")
        lang = (lang_code, "from manifest")
        lang_conf = lang[1]

    if args.dry_run:
        print(yellow("  DRY RUN -- nothing written."))
        print("  Would replace: .sdd/README.md, .sdd/skills/**, .sdd/templates/**")
        for provider in _stale_shims(root, prov_keys):
            print(dim(f"  Would also remove a stray {provider.shim_path} (byte-identical to "
                      "the shim left by a prior buggy migrate)."))
        print("  Would preserve: .sdd/constitution.md, .sdd/roadmap.md, "
              ".sdd/CHANGELOG.md, .sdd/stages/**")
        print(f"  Would refresh shims for: {', '.join(prov_keys)}")
        print(f"  Detected language: {lang_code} ({lang_conf})")
        if no_manifest:
            bdir_sample = (sdd / ".pre-migrate-backup" / "<timestamp>")
            print(f"  Would back up existing managed files to {bdir_sample}/")
        if roadmap.is_file():
            print("  Would back up .sdd/roadmap.md to "
                  ".sdd/.pre-migrate-backup/<timestamp>/.sdd/roadmap.md")
        print("  Would generate .sdd/.migration-todo.md (constitution edits, "
              "to be conducted interactively by the agent with the owner).")
        return

    # 2. back up managed files BEFORE overwriting (esp. when no manifest).
    backup_dir, backed = _backup_managed(root, sdd, old, recorded={},
                                        include_roadmap=True)
    if backup_dir:
        print(f"  {green('backup')} {backup_dir.relative_to(root)}/ "
              f"{dim('(' + str(len(backed)) + ' files)')}")
        for b in backed:
            print(f"           - {b}")

    # 3. replace managed content only.
    recorded: dict[str, str] = {}
    src = CONTENT_DIR / "sdd"
    for rel in MANAGED_ROOT_FILES:
        dst = sdd / rel
        _install_file(src / rel, dst)
        recorded[f".sdd/{rel}"] = manifest.hash_file(dst)

    for d in MANAGED_DIRS:
        dst_dir = sdd / d
        shutil.rmtree(dst_dir, ignore_errors=True)
        _copy_tree(src / d, dst_dir, recorded, root)
        print(f"  {green('ok')}    replaced .sdd/{d}/")
    print(f"  {green('ok')}    replaced .sdd/README.md")
    print(f"  {green('keep')}  .sdd/constitution.md, roadmap.md, CHANGELOG.md, "
          f"stages/ {dim('(yours)')}")

    # 4. refresh shims only for the detected/recorded providers; clean up stray
    #    shims left by prior installs/migrates when the project no longer wants
    #    that provider.
    for provider in _stale_shims(root, prov_keys):
        (root / provider.shim_path).unlink()
        print(f"  {yellow('cleanup')} removed stale {provider.shim_path} "
              f"{dim('(byte-identical managed shim)')}")
    for key in prov_keys:
        p = providers.get(key)
        if p:
            print(_install_shim(root, p, recorded, force=True))
            if p.agent_path:
                print(_install_agent(root, p, recorded))

    # 5. normalize EOL/encoding of the files the CLI just wrote (idempotent;
    #    it owns them). User-owned files are normalized via the TODO.
    for rel in list(recorded):
        if _normalize_file(root / rel):
            # re-hash after normalization
            recorded[rel] = manifest.hash_file(root / rel)

    # 6. write the migration-todo (constitution edits conducted by the agent).
    todo = _write_migration_todo(root, sdd, old, lang, prov_keys, backup_dir,
                                 target, old_version)
    print(f"  {green('ok')}    wrote {todo.relative_to(root)} "
          f"{dim('(agent walks the owner through each constitution edit)')}")

    # 7. save the manifest (with a backups ledger for audit).
    features = {"estimation": False, "documentation": False, "tracks": False, "edd": False}
    features.update((old or {}).get("features", {}))
    mdata = manifest.build(KIT_VERSION, lang_code, prov_keys, features, recorded)
    mdata["dashboard_renderer"] = _normalize_dashboard_renderer((old or {}).get("dashboard_renderer")) or "static"
    if backup_dir:
        ledger = mdata.setdefault("backups", [])
        ledger.append({
            "dir": str(backup_dir.relative_to(root)).replace("\\", "/"),
            "files": backed,
        })
    manifest.save(root, mdata)

    print(bold("\nManaged files updated. Constitution edits are YOUR turn."))
    print(f"  Read {todo.relative_to(root)}, then run "
          f"{(providers.get(prov_keys[0]).invoke if prov_keys else '/sdd')}"
          f" (or your agent's SDD trigger). The agent will walk you through the "
          "remaining constitution edits one at a time, asking you to confirm each "
          "change, then invoke `sdd-reconcile`.")


_SHIM_MARKER = re.compile(r"<!--\s*sddkit-shim:\s*v?(\d+\.\d+\.\d+)\s*-->")
_GLOBAL_SKILL_SOURCE = "claude-global-skill.md"


def _global_skill_path() -> Path:
    """The Claude Code skill the user keeps outside any project (never touched by `update`)."""
    return Path.home() / ".claude" / "skills" / "sdd" / "SKILL.md"


def _shim_marker(text: str) -> tuple[int, ...] | None:
    found = _SHIM_MARKER.search(text)
    return manifest.parse_version(found.group(1)) if found else None


def _global_skill_stale() -> bool:
    """True when a global `sdd` skill exists and predates the bundled one.

    Read-only and silent: no file, an unreadable file or a missing bundled source all mean
    "nothing to report". A file without the ``sddkit-shim`` marker predates the marker.
    """
    path = _global_skill_path()
    try:
        installed = path.read_text(encoding="utf-8", errors="replace")
        bundled = (CONTENT_DIR / "shims" / _GLOBAL_SKILL_SOURCE).read_text(encoding="utf-8")
    except OSError:
        return False
    have, want = _shim_marker(installed), _shim_marker(bundled)
    return want is not None and (have is None or have < want)


def _install_global_skill(dry_run: bool) -> None:
    """`update --global-skill`: rewrite ~/.claude/skills/sdd/SKILL.md, keeping a backup."""
    path = _global_skill_path()
    src = CONTENT_DIR / "shims" / _GLOBAL_SKILL_SOURCE
    if path.is_file() and not _global_skill_stale():
        print(dim(f"  global skill {path} is already current."))
        return
    verb = "would write" if dry_run else "wrote"
    if path.is_file():
        backup = path.with_name(f"SKILL.md.bak-{datetime.now(UTC):%Y%m%d-%H%M%S}")
        print(f"  {yellow('backup')} {backup}" if not dry_run else
              f"  {yellow('would back up')} {path} -> {backup.name}")
        if not dry_run:
            shutil.copy2(path, backup)
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        _install_file(src, path)
    print(f"  {green(verb)} global skill {path}")


def _release_notes(lo: tuple[int, ...] | None,
                   hi: tuple[int, ...]) -> list[tuple[tuple[int, ...], list[str]]]:
    """Sections of the bundled ``RELEASE-NOTES.md`` with ``lo < version <= hi``.

    ``lo=None`` keeps only the section of ``hi`` itself (what ``update --notes`` shows
    when the project is already current). A missing or unreadable file yields nothing.
    """
    path = CONTENT_DIR / "RELEASE-NOTES.md"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    sections: list[tuple[tuple[int, ...], list[str]]] = []
    for line in text.splitlines():
        heading = re.match(r"^##\s+v?(\d+\.\d+\.\d+)\s*$", line)
        if heading:
            sections.append((manifest.parse_version(heading.group(1)), []))
        elif sections and line.startswith("- "):
            sections[-1][1].append(line[2:].strip())
    if lo is None:
        return [s for s in sections if s[0] == hi]
    return [s for s in sections if lo < s[0] <= hi]


def _print_release_notes(lo: tuple[int, ...] | None, hi: tuple[int, ...]) -> bool:
    """Print the notes for a version range; return False when there is nothing to say."""
    notes = _release_notes(lo, hi)
    if not notes:
        return False
    print(bold("\nWhat changed"))
    for version, lines in notes:
        print(f"  v{'.'.join(map(str, version))}")
        for line in lines:
            if line.startswith("Manual action:"):
                print(f"    {yellow('!')} {line}")
            else:
                print(f"    - {line}")
    return True


def cmd_update(args) -> None:
    """Selectively sync managed files for a minor/patch bump within the same
    major kit generation. Unlike `migrate`, this never wipes skills/templates
    wholesale -- it diffs each managed file's old-bundled vs new-bundled
    content and only touches what actually changed, skipping (and backing up)
    anything hand-edited. Requires an existing manifest as a diff baseline.
    """
    root = Path(args.path).resolve()
    sdd = root / ".sdd"
    if not sdd.exists():
        die(f"no .sdd/ found in {root}. Run 'sddkit init' first.")

    m = manifest.load(root)
    if m is None:
        die("no .sdd-manifest.json found -- 'sddkit update' needs an existing "
            "manifest as a baseline to diff against. Legacy v1 projects have "
            "none; run 'sddkit migrate --to v4' first.")

    try:
        installed = manifest.parse_version(m.get("kit_version", ""))
    except ValueError:
        die(f"manifest kit_version {m.get('kit_version')!r} is not a "
            f"parseable semver -- run 'sddkit migrate --to v4' instead.")

    bundled = manifest.parse_version(KIT_VERSION)

    if getattr(args, "notes", False):
        # Read-only: the notes since the installed kit, or this version's own when current.
        shown = _print_release_notes(installed if installed < bundled else None, bundled)
        if not shown:
            print(dim("No release notes for this range."))
        return

    if getattr(args, "global_skill", False):
        # Opt-in: the only thing `update` ever writes outside the project.
        _install_global_skill(args.dry_run)

    print(bold(f"Updating {root}"))
    print(f"  installed: v{'.'.join(map(str, installed))}\n"
          f"  bundled:   v{'.'.join(map(str, bundled))}\n")

    if installed[0] != bundled[0]:
        if getattr(args, "major", False):
            migrated = argparse.Namespace(path=args.path, to=f"v{bundled[0]}",
                                          dry_run=args.dry_run, fix_mojibake=False,
                                          provider=None)
            cmd_migrate(migrated)
            return
        die(f"installed kit is v{installed[0]}.x, bundled kit is "
            f"v{bundled[0]}.x -- 'sddkit update' only handles minor/patch "
            f"changes within the same major. Run 'sddkit migrate --to "
            f"v{bundled[0]}' instead.")

    if installed >= bundled:
        print(green("Already up to date. Nothing to do."))
        edited = _managed_files_edited(root, m)
        if edited:
            print(yellow(f"\n  {len(edited)} managed file(s) differ from the kit (hand-edited, "
                         "kept by an earlier update):"))
            for rel in edited:
                print(f"    {rel}")
            print(dim("  Compare each with the bundled kit and merge by hand, or restore it from "
                      ".sdd/.pre-migrate-backup/; `sddkit doctor` keeps reporting it."))
        return

    src_sdd = CONTENT_DIR / "sdd"
    managed_files = dict(m.get("managed_files", {}))

    def _in_scope(rel: str) -> bool:
        return rel == ".sdd/README.md" or rel.startswith(".sdd/skills/") \
            or rel.startswith(".sdd/templates/")

    # Hand-edited managed files are never overwritten (detected up front).
    edited: set[str] = {
        rel for rel, old_hash in managed_files.items()
        if _in_scope(rel) and (root / rel).exists()
        and not manifest.matches_recorded(root / rel, old_hash)
    }

    changed, added, removed_flagged, restored, preserved = [], [], [], [], []
    recorded: dict[str, str] = {}

    for rel, old_hash in sorted(managed_files.items()):
        if not _in_scope(rel):
            continue
        if rel in edited:
            preserved.append(rel)
            continue
        new_src = src_sdd / rel[len(".sdd/"):]
        if not new_src.exists():
            removed_flagged.append(rel)
            continue
        new_hash = manifest.hash_file(new_src)
        if manifest.matches_recorded(new_src, old_hash):
            continue  # unchanged across the version bump (line endings aside)
        cur = root / rel
        (restored if not cur.exists() else changed).append(rel)
        recorded[rel] = new_hash

    # Files added upstream that this project's manifest never recorded.
    for item in sorted(src_sdd.rglob("*")):
        if item.is_dir():
            continue
        rel_from_sdd = item.relative_to(src_sdd).as_posix()
        if rel_from_sdd != "README.md" and not rel_from_sdd.startswith(("skills/", "templates/")):
            continue
        rel = f".sdd/{rel_from_sdd}"
        if rel in managed_files:
            continue
        added.append(rel)
        recorded[rel] = manifest.hash_file(item)

    # Provider shims (.claude/commands/sdd.md ...) are managed too: refresh the ones still as recorded.
    shim_changed: list[tuple[str, Path]] = []
    for key in m.get("providers", []):
        prov = providers.get(key)
        if not prov or prov.shim_path not in managed_files:
            continue
        src, dst = CONTENT_DIR / "shims" / prov.shim_source, root / prov.shim_path
        if not src.is_file() or not dst.is_file():
            continue
        if not manifest.matches_recorded(dst, managed_files[prov.shim_path]):
            preserved.append(prov.shim_path)
        elif not manifest.matches_recorded(src, managed_files[prov.shim_path]):
            shim_changed.append((prov.shim_path, src))
            recorded[prov.shim_path] = manifest.hash_file(src)

    # A provider's read-only subagent follows the same rule, and is added when the project has none.
    # A file the manifest does not manage (the owner's own agent, even with the same name) is never touched.
    agent_paths: set[str] = set()
    agent_new: set[str] = set()
    for key in m.get("providers", []):
        prov = providers.get(key)
        if not prov or not prov.agent_path:
            continue
        src, dst = CONTENT_DIR / "agents" / prov.agent_source, root / prov.agent_path
        if not src.is_file():
            continue
        if prov.agent_path in managed_files:
            if not dst.is_file():
                continue
            if not manifest.matches_recorded(dst, managed_files[prov.agent_path]):
                preserved.append(prov.agent_path)
            elif not manifest.matches_recorded(src, managed_files[prov.agent_path]):
                shim_changed.append((prov.agent_path, src))
                agent_paths.add(prov.agent_path)
                recorded[prov.agent_path] = manifest.hash_file(src)
        elif not dst.exists():
            shim_changed.append((prov.agent_path, src))
            agent_paths.add(prov.agent_path)
            agent_new.add(prov.agent_path)
            recorded[prov.agent_path] = manifest.hash_file(src)

    if args.dry_run:
        print(yellow("  DRY RUN -- nothing written.\n"))
    for rel, _src in shim_changed:
        label = "(provider agent)" if rel in agent_paths else "(provider shim)"
        if rel in agent_new:
            verb = "would add" if args.dry_run else "added"
        else:
            verb = "would update" if args.dry_run else "updated"
        print(f"  {green(verb)}   {rel} {dim(label)}")
        if rel in agent_new:
            print(dim(f"     model: {_agent_model.DEFAULT} (the kit's default); write `model: inherit` in its front "
                      "matter to use the session's model"))
    for rel in changed:
        print(f"  {green('would update' if args.dry_run else 'updated')}   {rel}")
    for rel in restored:
        print(f"  {green('would restore' if args.dry_run else 'restored')}  {rel} "
              f"{dim('(missing on disk)')}")
    for rel in added:
        print(f"  {green('would add' if args.dry_run else 'added')}      {rel}")
    for rel in preserved:
        print(f"  {yellow('hand-edited')} {rel} "
              f"{dim('(would be preserved, not overwritten)' if args.dry_run else '(preserved, not overwritten)')}")
    for rel in removed_flagged:
        print(f"  {yellow('removed upstream')} {rel} "
              f"{dim('(kept on disk; delete manually if no longer needed)')}")

    if args.dry_run:
        print(dim(f"\nWould bump kit_version -> {KIT_VERSION}"))
        _print_release_notes(installed, bundled)
        return

    if not (changed or restored or added or preserved or removed_flagged or shim_changed):
        print(dim("  (no managed file changes to apply)"))

    backup_dir = None
    if preserved:
        backup_dir, backed = _backup_managed(root, sdd, m, recorded={})
        if backup_dir:
            print(f"\n  {yellow('backup')} {backup_dir.relative_to(root)}/ "
                  f"{dim('(' + str(len(backed)) + ' hand-edited file(s))')}")

    for rel in changed + restored + added:
        new_src = src_sdd / rel[len(".sdd/"):]
        cur = root / rel
        cur.parent.mkdir(parents=True, exist_ok=True)
        _install_file(new_src, cur)
    for rel, src in shim_changed:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        prior = target.read_text(encoding="utf-8") if rel in agent_paths and target.is_file() else None
        _install_file(src, target)
        if rel in agent_paths and prior is not None:
            # Q-05: the model is the project's choice. Kept when it has one; never added when it has none.
            target.write_text(_agent_model.carry(prior, target.read_text(encoding="utf-8")),
                              encoding="utf-8", newline="\n")

    managed_files.update(recorded)
    m["managed_files"] = managed_files
    m["kit_version"] = KIT_VERSION
    manifest.save(root, m)

    print(bold("\nDone.") +
          f"  updated={len(changed)} restored={len(restored)} "
          f"added={len(added)} shims={len(shim_changed)} preserved(hand-edited)={len(preserved)} "
          f"flagged-removed={len(removed_flagged)}")
    print(dim(f"  kit_version -> {KIT_VERSION}"))
    _print_release_notes(installed, bundled)


# ------------------------------------------------------------------ parser

_ROOT_EPILOG = """\
commands by purpose:
  set up       init, discover, providers, update, migrate
  diagnose     doctor, fix, health, context, evaluate
  work         session, scaffold, track, seq, deps, impact
  document     document, adr, manual
  observe      dashboard

Run 'sdd <command> --help' for details and examples, or 'sddkit manual' for the full manual.
('sddkit docs' is a deprecated alias of 'sddkit manual'; it is removed in v5.)
"""

# One place for what every command does and how to call it, so --help stays
# consistent. Keyed by the command path; value = (description, examples).
_HELP_DETAILS: dict[str, tuple[str, str]] = {
    "init": ("Install the SDD kit into a project: .sdd/, the skills, and one shim per agent you use.",
             "sddkit init                                        # interactive\n"
             "sddkit init --provider claude --language pt-BR -y  # no prompts (agents)\n"
             "sddkit init --provider claude --provider cursor    # two agents, one .sdd/"),
    "providers": ("List the AI agents a shim can be installed for.",
                  "sddkit providers\nsddkit providers --plain      # bare keys, for scripts"),
    "skills": ("List the kit's skills, grouped into the phases of the state machine and the cross-cutting "
               "ones, with a one-line summary of each read from the skill itself. Read-only.",
               "sddkit skills                 # this project's skills (or the installed kit's, outside a project)\n"
               "sddkit skills --json          # the same, for scripts and agents"),
    "manual": ("Print the full usage manual (the kit's USAGE.md).",
               "sddkit manual\nsddkit manual --md      # writes .sdd/SDD-USAGE.md"),
    "discover": ("Explain the discovery flow (the sdd-discover skill for any AI provider, where its file is) "
                 "and validate a discovery.json; --against compares its stages with an existing project.",
                 "sddkit discover                                  # how it works + skill path\n"
                 "sddkit discover --check discovery.json           # validate, show the summary\n"
                 "sddkit discover --check discovery.json --against .   # is the project's stage list complete?"),
    "active": ("Opt-in view: one link per open stage (spec.md, no report.md) inside .sdd/stages/_active/, so "
               "open work shows first in the file tree. Stages never move; only links are removed.",
               "sddkit active on\nsddkit active off"),
    "active on": ("Turn the view on, git-ignore it and build it.", "sddkit active on"),
    "active off": ("Turn it off, remove the links and silence the doctor suggestion.", "sddkit active off"),
    "active sync": ("Rebuild the view. The post-edit hook, `context` and `session sync` already do it.",
                    "sddkit active sync"),
    "context": ("Print only what a session needs to start: Settings and Current state, the active stage's "
                "files and, with --budget, what each file costs in tokens (bytes/4, an estimate).",
                "sddkit context\nsddkit context --budget       # hot (read at startup) vs cold files\nsddkit context --json"),
    "fix": ("Repair deterministic problems only: v2 mojibake, line endings, absolute file links, manifest "
            "features that disagree with the constitution, manifest hashes that differ only by line endings. "
            "Nothing ambiguous is touched.",
            "sddkit fix --dry-run                 # show what would change\nsddkit fix --links                   # only the links\n"
            "sddkit fix --gitignore               # ignore agent worktree folders and kit backups"),
    "session": ("Keep a resumable work context (.session.json) so interrupted implementation can continue.",
                "sddkit session sync\nsddkit session pause --reason planned --context 'waiting for API keys'\nsddkit session resume"),
    "session pause": ("Record why work stopped and where.",
                      "sddkit session pause --reason context_switch --task T-3 --context 'blocked on review'"),
    "session resume": ("Show the saved context so work can continue.", "sddkit session resume"),
    "session status": ("Show the current session, if any.", "sddkit session status --json"),
    "session close": ("Delete the session once the stage report exists.", "sddkit session close"),
    "session sync": ("Create/refresh the session while IMPLEMENTING; clear it otherwise.", "sddkit session sync"),
    "track": ("Parallel tracks share one working tree, so their footprints are declared and checked: two "
              "stages may live in different tracks only if they cannot affect each other.",
              "sddkit track claim billing --stage 001 --path 'src/billing/**' --seq migration\n"
              "sddkit track check\nsddkit track verify billing\nsddkit track incorporate billing 001-invoice-export\n"
              "sddkit track close billing --archive"),
    "track claim": ("Record a track's footprint: paths, shared sequences, exclusive runtime resources.",
                    "sddkit track claim api --stage 001 --path 'src/api/**' --runtime db-write"),
    "track check": ("Fail (exit 1) when two active tracks' footprints overlap.", "sddkit track check --json"),
    "track verify": ("Fail when real Git changes fall outside every claim, or inside two.",
                     "sddkit track verify api\nsddkit track verify api --since main"),
    "track incorporate": ("Move a closed track stage into the canonical queue: takes the next free number, "
                          "renames the folder, appends the section-5 row, releases the claims - under a lock.",
                          "sddkit track incorporate billing 001-invoice-export --dry-run"),
    "track close": ("Finish a track whose work is fully incorporated: refuses if local stages or claims "
                    "remain, marks state.md CLOSED, drops its Active tracks row, optionally archives the "
                    "folder under .sdd/tracks/_closed/.",
                    "sddkit track close billing --dry-run\nsddkit track close billing --archive"),
    "track guard": ("Say which active tracks claim one file before it is edited: exit 1 when two tracks claim it "
                    "(a collision) or when the session's track does not claim it. The session's track is "
                    "--track, then SDD_TRACK, then the branch a track recorded with 'track claim --branch'. "
                    "This is what the pre-edit hook runs; by hand it needs no hook.",
                    "sddkit track guard src/app.py\nsddkit track guard src/app.py --track billing --json"),
    "hooks": ("Let Claude Code run the track and doctor checks by itself: a pre-edit hook asks before a file "
              "two tracks claim is edited and warns outside the session track's footprint; a post-edit hook "
              "runs doctor when a stage report.md is written. Opt-in; no other provider has a tool hook, "
              "and the same checks stay available by hand.",
              "sddkit hooks install\nsddkit hooks status\nsddkit hooks uninstall"),
    "hooks install": ("Register the hooks in .claude/settings.json, next to yours; running it twice adds "
                      "nothing. --local writes .claude/settings.local.json (not committed) instead.",
                      "sddkit hooks install\nsddkit hooks install --local"),
    "hooks uninstall": ("Remove only the hooks the kit registered; your own hooks and settings stay.",
                        "sddkit hooks uninstall"),
    "hooks status": ("Show which hooks are registered, and which installed providers have no tool hook.",
                     "sddkit hooks status --json"),
    "hooks run": ("Answer one hook call: reads the provider's JSON on stdin, prints JSON, never fails the "
                  "edit it watches. The provider runs this; you do not.",
                  "echo '{}' | sddkit hooks run pre-edit"),
    "seq": ("Hand out numbers of a shared sequence (for example database migrations) exactly once.",
            "sddkit seq next migration --track billing"),
    "seq next": ("Reserve the next number in .sdd/.reservations.json. Sequences are declared in the "
                 "constitution as `name` = `dir/NNNN_*.ext`; 'migration' defaults to supabase/migrations.",
                 "sddkit seq next migration\nsddkit seq next migration --track billing --json"),
    "adr": ("Keep architecture decision records (ADRs) as files of .sdd/decisions/: one file per record "
            "(ADR-NNN-<slug>.md), a generated index, and a link from the decision's row in section 3. "
            "Numbers are never reused. 'new' creates a record, 'index' regenerates the index, 'init' "
            "rebuilds records for a project that already has decisions.",
            "sddkit adr new \"Use PostgreSQL\" --decision D-004 --stage 002-data-model\n"
            "sddkit adr new \"Move to a queue\" --supersedes ADR-003\nsddkit adr index\n"
            "sddkit adr init --dry-run      # a project that decided things before this folder existed"),
    "adr new": ("Create the next record with status 'proposta' and regenerate the index. --decision links "
                "it from its D-NNN row; --supersedes marks the older record 'substituída' (its body is "
                "never touched). Needs no documentation feature; creates .sdd/decisions/ if missing.",
                "sddkit adr new \"Use PostgreSQL\" --decision D-004 --context 'Need transactions' "
                "--alternative 'SQLite: no concurrent writers'\nsddkit adr new \"Use PostgreSQL\" --dry-run"),
    "adr init": ("For a project that decided things before .sdd/decisions/ existed: an interview that reads "
                 "what the project already says (the D-NNN rows of section 3, section 7, ADR files outside "
                 ".sdd/), proposes candidates and asks only what cannot be inferred. Every record it writes is "
                 "marked reconstructed with its source, and what the sources do not say stays marked unknown. "
                 "It only creates files, fills the Record column and rewrites section 7's Decision records field "
                 "(the text it replaces is kept after 'previously:'; the constitution is copied first, and "
                 "is not touched when nothing is built). --resume continues an interrupted run; without a "
                 "terminal pass --answers.",
                 "sddkit adr init --dry-run\nsddkit adr init\nsddkit adr init --answers adr-init.json --dry-run"),
    "adr index": ("Regenerate .sdd/decisions/README.md (id, title, status, decision, stage, date) from the "
                  "frontmatter of the records. Never edit that file by hand. --check changes nothing and "
                  "exits 1 when the index is out of date.",
                  "sddkit adr index\nsddkit adr index --check"),
    "proposals": ("Gather the improvement proposals each project keeps in .sdd/improvement-proposals.md "
                  "into one local inbox, so they can be reviewed together. Never writes to the projects.",
                  "sddkit proposals collect ../app-a ../app-b\nsddkit proposals collect --scan ~/projects"),
    "proposals collect": ("Copy every '## IP-NNN' entry of each project into the inbox, one file per entry "
                          "named <project>-IP-NNN.md (the project is its folder name). A changed entry is "
                          "updated, an unchanged one is left alone, and an entry that vanished from its source "
                          "is kept. The inbox is the user data folder, or $SDD_PROPOSALS_INBOX when set.",
                          "sddkit proposals collect ../app-a ../app-b\nsddkit proposals collect --scan ~/projects --json"),
    "proposals list": ("One line per collected proposal: <project>-IP-NNN, date, status keyword, title. "
                       "Proposals already absorbed by the kit are hidden unless --all is given.",
                       "sddkit proposals list\nsddkit proposals list --all --json"),
    "proposals show": ("Print one collected proposal in full. Use the qualified id, since IP-001 exists "
                       "in every project; a bare id works only when one project has it.",
                       "sddkit proposals show app-a-IP-001\nsddkit proposals show app-a-IP-001 --json"),
    "proposals send": ("Package collected proposals for the kit maintainer, with each project replaced by "
                       "an anonymous code (P1, P2...). Warns about e-mails, absolute paths, secret-looking "
                       "words and real project names, and asks about each hit. 'file' only writes a Markdown "
                       "file; 'url' and 'issue' show the exact text and ask before sending. 'issue' falls back "
                       "to a file when gh is missing or not logged in. Never changes the projects.",
                       "sddkit proposals send --via file --output proposals.md\n"
                       "sddkit proposals send app-a-IP-003 --via url"),
    "scaffold": ("For a stage with a locked spec.md, create the missing todo.md (from its acceptance criteria) "
                 "and, with Eval Driven Development on, evals.md and checklist.md. Never overwrites.",
                 "sddkit scaffold 004-auth-model\nsddkit scaffold 001-x --track login --dry-run"),
    "deps": ("Record dependencies on other local projects and inspect them.",
             "sddkit deps add ../shared-lib --kind requires --description 'shared types'\nsddkit deps graph --format mermaid"),
    "deps list": ("List recorded dependencies.", "sddkit deps list"),
    "deps graph": ("Print the dependency graph.", "sddkit deps graph --format mermaid"),
    "deps add": ("Record a dependency.", "sddkit deps add ../shared-lib"),
    "deps remove": ("Remove a recorded dependency.", "sddkit deps remove ../shared-lib"),
    "impact": ("List the artifacts that mention a locked decision, before changing it.",
               "sddkit impact D-013\nsddkit impact D-013 --json"),
    "health": ("Score the project's SDD hygiene from the doctor findings (100 minus 25 per error, 5 per "
               "warning).", "sddkit health\nsddkit health --json"),
    "evaluate": ("Capture local, sanitized evidence about how the kit behaved in this project.",
                 "sddkit evaluate\nsddkit evaluate --write      # save .sdd/kit-evaluation/snapshot.json"),
    "dashboard": ("Open the read-only dashboard: overview, constitution sizes, stages and tracks, EDD, "
                  "doctor findings (with the command that fixes each) and session. 'static' (one panel, "
                  "prints once) and 'interactive' (live TUI) need the optional extras; 'plain' needs nothing. "
                  "'rich'/'textual' still work as deprecated aliases for 'static'/'interactive'.",
                  "sddkit dashboard --ui plain          # no dependencies\nsddkit dashboard --ui static\n"
                  "sddkit dashboard --ui interactive --set-default   # live TUI, keep as the default"),
}


def _enrich_help(parser: argparse.ArgumentParser, path: tuple[str, ...] = ()) -> None:
    """Fill description/examples for every command that has an entry in _HELP_DETAILS."""
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, child in action.choices.items():
                key = " ".join((*path, name))
                if key in _HELP_DETAILS and not child.description:
                    description, examples = _HELP_DETAILS[key]
                    child.description = description
                    child.epilog = "examples:\n  " + examples.replace("\n", "\n  ")
                    child.formatter_class = argparse.RawDescriptionHelpFormatter
                _enrich_help(child, (*path, name))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog=CLI_NAME,
        description="Spec-Driven Development scaffolding for AI coding agents.",
        epilog=_ROOT_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--version", action="version", version=f"{CLI_NAME} {KIT_VERSION}")
    sub = p.add_subparsers(dest="command", required=True)

    i = sub.add_parser("init", help="install the SDD kit into a project")
    i.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    i.add_argument("--provider", action="append", metavar="KEY",
                   help="agent to install a shim for (repeatable)")
    i.add_argument("--language", metavar="CODE",
                   help="language for interactions/artifacts, e.g. pt-BR")
    i.add_argument("--estimation", action="store_true",
                   help="enable schedule estimate tracking")
    i.add_argument("--docs", nargs="?", const="minimal", default=None, type=_docs_level_arg, metavar="LEVEL",
                   help="enable documentation at a level: minimal, medium or comprehensive (off turns it off); "
                        "without a value, minimal")
    i.add_argument("--tracks", action="store_true",
                   help="enable parallel tracks (sdd-track)")
    i.add_argument("--edd", action="store_true", help="enable Eval Driven Development")
    i.add_argument("--audit-model", choices=_agent_model.MODELS, metavar="MODEL",
                   help="model of the audit agent (opus, the default, or inherit = the session's model); "
                        "an interactive run asks")
    i.add_argument("--discovery", metavar="FILE.json",
                   help="import a validated sdd-discovery/v1 contract; confirmation is required unless --yes")
    i.add_argument("--dashboard-ui", choices=("static", "interactive", "rich", "textual"), default="static",
                   help="default optional dashboard renderer (static: one panel; interactive: live TUI)")
    i.add_argument("--force", action="store_true",
                   help="overwrite managed files and shims")
    i.add_argument("-y", "--yes", action="store_true",
                   help="non-interactive, accept defaults")
    i.set_defaults(func=cmd_init)

    pr = sub.add_parser("providers", help="list supported AI agents")
    pr.add_argument("--plain", action="store_true",
                    help="bare keys, one per line (for agents/scripts)")
    pr.set_defaults(func=cmd_providers)

    d = sub.add_parser(
        "docs",
        help="deprecated alias of 'manual' (removed in v5)",
        description="Deprecated alias of 'sddkit manual', removed in v5: print the full "
                     "SDD usage manual (the kit's USAGE.md).",
        epilog="""\
examples:
  sddkit docs                       # print the manual to stdout
  sddkit docs --md                  # write .sdd/SDD-USAGE.md (or ./SDD-USAGE.md outside a project)
  sddkit docs --md notes/manual.md  # write it to a chosen path instead
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    d.add_argument("--md", nargs="?", const=_MD_DEFAULT, metavar="FILE",
                   help="write the manual to a markdown file instead of stdout "
                        "(default: .sdd/SDD-USAGE.md, or ./SDD-USAGE.md outside a project)")
    d.set_defaults(func=cmd_docs)

    manual = sub.add_parser("manual", help="print the usage manual")
    manual.add_argument("--md", nargs="?", const=_MD_DEFAULT, metavar="FILE",
                        help="write the manual to a markdown file instead of stdout "
                             "(default: .sdd/SDD-USAGE.md, or ./SDD-USAGE.md outside a project)")
    manual.set_defaults(func=cmd_manual)

    skl = sub.add_parser("skills", help="list the skills of the kit and what each one does")
    skl.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    skl.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    skl.set_defaults(func=cmd_skills)

    disc = sub.add_parser("discover", help="explain the discovery flow; validate a discovery.json")
    disc.add_argument("path", nargs="?", default=".", help="project root, used to find the project's skill copy (default: .)")
    disc.add_argument("--check", metavar="FILE", help="validate FILE (sdd-discovery/v1) and print its summary; writes nothing")
    disc.add_argument("--against", metavar="PROJECT", help="with --check: compare the planned stages with PROJECT's (read-only)")
    disc.set_defaults(func=cmd_discover)

    act = sub.add_parser("active", help="show the open stages first, under .sdd/stages/_active/ (opt-in)")
    act_sub = act.add_subparsers(dest="active_command", required=True)
    for name, blurb in (("on", "turn the view on and build it"),
                        ("off", "turn it off and remove the links"),
                        ("sync", "rebuild the links and .sdd/ACTIVE from disk")):
        item = act_sub.add_parser(name, help=blurb)
        item.add_argument("path", nargs="?", default=".", help="project root (default: .)")
        item.set_defaults(func=cmd_active)

    ctx = sub.add_parser("context", help="print the minimal session context")
    ctx.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    ctx.add_argument("--budget", action="store_true", help="include hot/cold file byte and token estimates")
    ctx.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    ctx.set_defaults(func=cmd_context)

    m = sub.add_parser(
        "migrate",
        help="upgrade an existing .sdd/ to a new kit",
        description="Upgrade an existing .sdd/ to a new kit version.",
        epilog="""\
flags:
  --to v4             migrate legacy v1, v2 or v3 projects to this release
  --dry-run           preview what would change; write nothing
  --fix-mojibake      repair double-encoding mojibake (v2) inline, then migrate
  path                project root (default: current directory)

examples:
  sddkit migrate --to v4 --dry-run      # preview first -- always do this
  sddkit migrate --to v4                # migrate to the current kit
  sddkit migrate --to v4 --fix-mojibake # repair v2 mojibake, then apply

mojibake gate:
  If double-encoding mojibake (v2: Ã§, Ã£, Ã© ...) is found anywhere under .sdd/,
  migrate ABORTS without writing anything -- migrating on top of corruption
  would copy it forward. Resolve it with --fix-mojibake (v2 only; the ambiguous
  v1 accent-loss `?` is never auto-fixed and stays for manual review) or with
  `sddkit doctor` for a full report. The re-scan after --fix-mojibake asserts
  nothing v2 remains before the migration proceeds.

migration todo:
  The CLI is deliberately dumb. It replaces only the MANAGED files
  (.sdd/README.md, .sdd/skills/, .sdd/templates/, the provider shims) and
  leaves .sdd/constitution.md, roadmap.md and stages/ untouched. After the
  run it writes .sdd/.migration-todo.md -- a structured prompt the agent reads
  to walk the OWNER through the remaining constitution edits ONE at a time,
  each confirmed with a yes/no, then to invoke sdd-reconcile. Never edit the
  constitution by hand when a .migration-todo.md is present -- let the agent
  drive it, confirming each change.
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    m.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    m.add_argument("--to", metavar="VERSION",
                   help="target kit version; current release is v4")
    m.add_argument("--edd-source-of-truth", action="store_true",
                   help="opt-in migration: make evals.md the authoritative E-NNN criteria list")
    m.add_argument("--provider", action="append", metavar="KEY",
                   help="replace installed provider shims (repeatable)")
    m.add_argument("--dry-run", action="store_true",
                   help="show what would change, write nothing")
    m.add_argument("--fix-mojibake", action="store_true",
                   help="repair double-encoding (v2) mojibake inline before migrating")
    m.add_argument("-y", "--yes", action="store_true",
                   help="accept the explicitly previewed EDD migration without a TTY")
    m.set_defaults(func=cmd_migrate)

    u = sub.add_parser(
        "update",
        help="sync patch/minor kit changes within the same major version",
        description="Selectively sync managed files (README, skills/, "
                    "templates/) when the bundled kit's version is a "
                    "minor/patch bump over what's installed, preserving "
                    "hand-edited files (backed up, not overwritten). "
                    "Refuses across a major-version boundary -- use "
                    "'sddkit migrate' for that.",
        epilog="""\
examples:
  sddkit update              # sync this project to the bundled kit's minor/patch
  sddkit update PATH         # sync another project
  sddkit update --dry-run    # preview what would change; write nothing
  sddkit update --notes      # read the release notes since the installed kit; write nothing
  sddkit update --global-skill  # also refresh the global Claude Code skill (backup kept)

After an update the release notes between the two versions are printed; a line
starting with '!' is something this project has to do by hand.

Unlike 'sddkit migrate', this never does a full skills/templates wipe: it diffs
old-bundled vs new-bundled content per managed file and only touches files
that actually changed, skipping any file you've hand-edited (those are
backed up under .sdd/.pre-migrate-backup/<timestamp>/ instead of being
overwritten). Requires an existing .sdd/.sdd-manifest.json -- a legacy v1
project with no manifest has no baseline to diff against; run
'sddkit migrate --to v2' first. Refuses to run across a major-version boundary;
run 'sddkit migrate --to vN' for that instead.
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    u.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    u.add_argument("--dry-run", action="store_true",
                   help="show what would change, write nothing")
    u.add_argument("--major", action="store_true",
                   help="allow a major update through the migration planner")
    u.add_argument("--notes", action="store_true",
                   help="print the release notes since the installed kit and exit; write nothing")
    u.add_argument("--global-skill", action="store_true", dest="global_skill",
                   help="also rewrite ~/.claude/skills/sdd/SKILL.md when it is stale (backup kept)")
    u.set_defaults(func=cmd_update)

    dr = sub.add_parser(
        "doctor",
        help="report SDD presence/version, then audit .sdd/ (read-only)",
        description="First report whether the directory is an SDD project and "
                    "which kit version is installed (from "
                    ".sdd/.sdd-manifest.json, or 'v1 (no manifest)' for legacy "
                    "installs). Then audit .sdd/ for mojibake (double-encoding "
                    "v2, accent-loss v1) and user-file hygiene. Read-only: never "
                    "rewrites a file.",
        epilog="""\
examples:
  sddkit doctor            # full report; exit 0 if no SDD, exit 1 if v2 mojibake
  sddkit doctor PATH       # audit another project

doctor first reports whether the directory is an SDD project and which kit
version is installed (from .sdd/.sdd-manifest.json, or 'v1 (no manifest)' for
legacy installs). With no .sdd/ it exits 0. It then audits mojibake and
user-file hygiene. v2 (deterministic) mojibake is reported as ERROR (`sdd
migrate --fix-mojibake` repairs it); v1 `?`-accent-loss and closed stages
with open todo.md checkboxes as WARNINGS. Nothing is edited.
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    dr.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    dr.add_argument("--all", action="store_true",
                    help="list every occurrence of a repeated finding (and each accent-loss hit with line "
                         "and snippet) instead of the first one and a count")
    dr.add_argument("--slim", action="store_true",
                    help="instead of the audit, print the plan to slim constitution.md: bytes per "
                         "section, long lines with the file each belongs in, what `fix --slim` removes")
    dr.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    dr.set_defaults(func=cmd_doctor)

    fx = sub.add_parser("fix", help="repair deterministic SDD hygiene issues")
    fx.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    fx.add_argument("--all", action="store_true", help="repair all deterministic issues (default)")
    fx.add_argument("--mojibake", action="store_true", help="repair deterministic v2 mojibake")
    fx.add_argument("--eol", action="store_true", help="normalize UTF-8 files to LF")
    fx.add_argument("--links", action="store_true", help="make in-project file:/// links relative")
    fx.add_argument("--features", action="store_true", help="sync manifest feature flags from constitution")
    fx.add_argument("--manifest", action="store_true",
                    help="re-record hashes of managed files that differ from the manifest only by line endings")
    fx.add_argument("--gitignore", action="store_true",
                    help="opt-in: ignore agent worktree folders (.kilo/worktrees, ...) and the kit's "
                         ".sdd/.pre-*-backup/ folders in .gitignore")
    fx.add_argument("--weight", action="store_true",
                    help="opt-in: add an empty Weight column to the stage index (backup kept)")
    fx.add_argument("--slim", action="store_true",
                    help="opt-in: remove from constitution.md the comments that are still exactly "
                         "the bundled template's (backup kept; see `doctor --slim` for the rest)")
    fx.add_argument("--dry-run", action="store_true", help="report repairs without writing")
    fx.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    fx.set_defaults(func=cmd_fix)

    ses = sub.add_parser("session", help="manage resumable SDD work context")
    ses_sub = ses.add_subparsers(dest="session_command", required=True)
    for name, blurb in (("resume", "show the saved context so work can continue"),
                        ("status", "show the current session, if any"),
                        ("close", "delete the session once the stage report exists"),
                        ("sync", "create or refresh the session while IMPLEMENTING")):
        item = ses_sub.add_parser(name, help=blurb)
        item.add_argument("path", nargs="?", default=".", help="project root (default: .)")
        item.add_argument("--track", help="parallel track slug")
        item.add_argument("--json", action="store_true", help="emit machine-readable JSON")
        item.set_defaults(func=cmd_session)
    pause = ses_sub.add_parser("pause", help="record why work stopped and where")
    pause.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    pause.add_argument("--track", help="parallel track slug")
    pause.add_argument("--reason", choices=("emergency", "planned", "context_switch"), default="planned", help="why work stopped")
    pause.add_argument("--task", help="active task identifier")
    pause.add_argument("--context", help="resume context")
    pause.set_defaults(func=cmd_session)

    track = sub.add_parser("track", help="declare and check parallel-track footprints")
    track_sub = track.add_subparsers(dest="track_command", required=True)
    claim = track_sub.add_parser("claim", help="record a track footprint")
    claim.add_argument("slug", help="track slug")
    claim.add_argument("--stage", required=True, help="local stage identifier")
    claim.add_argument("--path", dest="path_claim", action="append", help="relative path or glob (repeatable)")
    claim.add_argument("--seq", action="append", help="exclusive sequence name (repeatable)")
    claim.add_argument("--runtime", action="append", help="exclusive runtime resource (repeatable)")
    claim.add_argument("--stability-sensitive", action="store_true", help="cannot overlap any mutating claim")
    claim.add_argument("--branch", help="Git branch this track works on (when it does not use the shared one)")
    claim.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    claim.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    claim.set_defaults(func=cmd_track)
    incorporate = track_sub.add_parser(
        "incorporate", help="move a closed track stage into the canonical queue (atomic)")
    incorporate.add_argument("slug", help="track slug")
    incorporate.add_argument("stage", help="local stage folder or slug inside the track")
    incorporate.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    incorporate.add_argument("--dry-run", action="store_true", help="show the new number and row, write nothing")
    incorporate.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    incorporate.set_defaults(func=cmd_track)
    check = track_sub.add_parser("check", help="fail when active track footprints overlap")
    check.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    check.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    check.set_defaults(func=cmd_track)
    verify = track_sub.add_parser("verify", help="find Git changes outside a track's declared paths")
    verify.add_argument("slug", help="track slug")
    verify.add_argument("--since", help="Git revision to compare against (default: working tree)")
    verify.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    verify.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    verify.set_defaults(func=cmd_track)
    close = track_sub.add_parser(
        "close", help="finish a track: mark state.md CLOSED and drop its Active tracks row")
    close.add_argument("slug", help="track slug")
    close.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    close.add_argument("--archive", action="store_true",
                        help="also move the folder to .sdd/tracks/_closed/<slug>")
    close.add_argument("--dry-run", action="store_true", help="show what would change, write nothing")
    close.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    close.set_defaults(func=cmd_track)
    guard = track_sub.add_parser(
        "guard", help="say which tracks claim a file before it is edited (what the pre-edit hook runs)")
    guard.add_argument("file", help="file to check (project-relative or absolute)")
    guard.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    guard.add_argument("--track", help="the session's track (default: SDD_TRACK, then the branch)")
    guard.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    guard.set_defaults(func=cmd_track)

    hooks = sub.add_parser("hooks", help="let Claude Code run the track and doctor checks by itself")
    hooks_sub = hooks.add_subparsers(dest="hooks_command", required=True)
    for name, text in (("install", "register the hooks in .claude/settings.json (opt-in)"),
                       ("uninstall", "remove only the hooks the kit registered"),
                       ("status", "show which hooks are registered")):
        item = hooks_sub.add_parser(name, help=text)
        item.add_argument("path", nargs="?", default=".", help="project root (default: .)")
        if name != "status":
            item.add_argument("--local", action="store_true",
                              help="use .claude/settings.local.json (not committed) instead of settings.json")
            item.add_argument("--dry-run", action="store_true", help="show what would be written, write nothing")
        item.add_argument("--json", action="store_true", help="emit machine-readable JSON")
        item.set_defaults(func=cmd_hooks)
    hook_run = hooks_sub.add_parser("run", help="answer one hook call (the provider runs this; reads JSON on stdin)")
    hook_run.add_argument("event", choices=sorted(_hooks.EVENTS), help="hook event")
    hook_run.set_defaults(func=cmd_hooks)

    seq = sub.add_parser("seq", help="reserve a shared numeric sequence")
    seq_sub = seq.add_subparsers(dest="seq_command", required=True)
    seq_next = seq_sub.add_parser("next", help="reserve the next identifier")
    seq_next.add_argument("name", help="sequence name (currently: migration)")
    seq_next.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    seq_next.add_argument("--track", help="track holding this reservation")
    seq_next.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    seq_next.set_defaults(func=cmd_seq)

    adr = sub.add_parser("adr", help="architecture decision records in .sdd/decisions/")
    adr_sub = adr.add_subparsers(dest="adr_command", required=True)
    adr_new = adr_sub.add_parser("new", help="create the next record (status proposta)")
    adr_new.add_argument("title", help="what was decided, in a few words")
    adr_new.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    adr_new.add_argument("--decision", help="the D-NNN row of section 3 this record explains (fills its Record cell)")
    adr_new.add_argument("--stage", help="stage where the decision was made, e.g. 003-auth-model")
    adr_new.add_argument("--status", default=_adr.PROPOSED, help="status in the cycle (default: proposta)")
    adr_new.add_argument("--supersedes", action="append", metavar="ADR-NNN",
                         help="record this one replaces; it becomes 'substituída' (repeat for several)")
    adr_new.add_argument("--context", help="why the decision was needed (otherwise a placeholder is left)")
    adr_new.add_argument("--alternative", action="append",
                         help="an alternative that was considered (repeat for several)")
    adr_new.add_argument("--dry-run", action="store_true", help="show what would be created; write nothing")
    adr_new.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    adr_new.set_defaults(func=cmd_adr)
    adr_index = adr_sub.add_parser("index", help="regenerate .sdd/decisions/README.md from the frontmatter")
    adr_index.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    adr_index.add_argument("--check", action="store_true", help="only report whether the index is current (exit 1 if not)")
    adr_index.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    adr_index.set_defaults(func=cmd_adr)
    adr_init = adr_sub.add_parser("init", help="rebuild records for decisions made before .sdd/decisions/ existed")
    adr_init.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    adr_init.add_argument("--resume", action="store_true", help="continue an interrupted interview")
    adr_init.add_argument("--answers", metavar="FILE", help="read the answers from JSON (no terminal needed)")
    adr_init.add_argument("--dry-run", action="store_true", help="show what would be created and changed; write nothing")
    adr_init.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    adr_init.set_defaults(func=cmd_adr)

    proposals = sub.add_parser("proposals", help="gather improvement proposals from several projects")
    proposals_sub = proposals.add_subparsers(dest="proposals_command", required=True)
    collect = proposals_sub.add_parser(
        "collect", help="copy each project's improvement proposals into a local inbox (read-only on projects)")
    collect.add_argument("projects", nargs="*", help="project roots (each with a .sdd/)")
    collect.add_argument("--scan", metavar="ROOT", help="also collect from every folder under ROOT that has a .sdd/")
    collect.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    collect.set_defaults(func=cmd_proposals)
    prop_list = proposals_sub.add_parser("list", help="list the collected proposals (absorbed ones hidden)")
    prop_list.add_argument("--all", action="store_true", help="also show proposals absorbed by the kit")
    prop_list.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    prop_list.set_defaults(func=cmd_proposals)
    prop_show = proposals_sub.add_parser("show", help="print one collected proposal in full")
    prop_show.add_argument("id", help="qualified id such as app-a-IP-001")
    prop_show.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    prop_show.set_defaults(func=cmd_proposals)
    prop_send = proposals_sub.add_parser(
        "send", help="package collected proposals for the kit maintainer (never without confirmation)")
    prop_send.add_argument("ids", nargs="*", help="qualified ids to send (default: every proposal not yet absorbed)")
    prop_send.add_argument("--from", dest="source", metavar="FOLDER", help="inbox folder (default: the user inbox)")
    prop_send.add_argument("--via", choices=["file", "url", "issue"], required=True,
                           help="file: write a Markdown package; url: open a pre-filled issue in the browser; "
                                "issue: create it with gh")
    prop_send.add_argument("--all", action="store_true", help="include proposals already absorbed by the kit")
    prop_send.add_argument("--output", metavar="FILE", help="package path for --via file (default: sdd-proposals.md)")
    prop_send.add_argument("--snapshot", metavar="FILE", help="append a `sddkit evaluate --write` snapshot.json")
    prop_send.add_argument("-y", "--yes", action="store_true",
                           help="skip the final send confirmation (never the private-data warnings)")
    prop_send.set_defaults(func=cmd_proposals)

    sc = sub.add_parser("scaffold", help="create missing stage artifacts from a locked spec")
    sc.add_argument("stage", help="stage identifier")
    sc.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    sc.add_argument("--track", help="parallel track slug")
    sc.add_argument("--dry-run", action="store_true", help="show files without writing")
    sc.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    sc.set_defaults(func=cmd_scaffold)

    dep = sub.add_parser("deps", help="manage local cross-project dependencies")
    dep_sub = dep.add_subparsers(dest="deps_command", required=True)
    for name, blurb in (("list", "list recorded dependencies"), ("graph", "print the dependency graph")):
        item = dep_sub.add_parser(name, help=blurb)
        item.add_argument("path", nargs="?", default=".", help="project root (default: .)")
        item.add_argument("--format", choices=("text", "json", "mermaid"), default="text", help="output format")
        item.add_argument("--json", action="store_true", help="emit machine-readable JSON")
        item.set_defaults(func=cmd_deps)
    for name, blurb in (("add", "record a dependency"), ("remove", "remove a recorded dependency")):
        item = dep_sub.add_parser(name, help=blurb)
        item.add_argument("dependency", help="dependency project path")
        item.add_argument("path", nargs="?", default=".", help="project root (default: .)")
        if name == "add":
            item.add_argument("--kind", choices=("requires", "provides"), default="requires", help="relationship type")
            item.add_argument("--stage", help="owning stage")
            item.add_argument("--description", help="human-readable rationale")
        item.set_defaults(func=cmd_deps)

    impact = sub.add_parser("impact", help="find stage artifacts affected by a decision")
    impact.add_argument("decision", help="locked decision id, e.g. D-013")
    impact.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    impact.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    impact.set_defaults(func=cmd_impact)

    health = sub.add_parser("health", help="calculate a deterministic SDD health score")
    health.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    health.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    health.set_defaults(func=cmd_health)

    evaluate = sub.add_parser("evaluate", help="capture local evidence for a future kit evaluation")
    evaluate.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    evaluate.add_argument("--write", action="store_true", help="write .sdd/kit-evaluation/snapshot.json")
    evaluate.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    evaluate.set_defaults(func=cmd_evaluate)

    document = sub.add_parser(
        "document", help="interview the user and record the project's documentation plan",
        description="Ask what documentation the project needs, where each file lives (it may be outside "
                    ".sdd/), how documents are numbered and which stages must refresh them, then save the "
                    "plan to .sdd/documentation.json and turn the Documentation feature on.",
        epilog="examples:\n"
               "  sddkit document                    # interactive interview\n"
               "  sddkit document --resume           # continue an interrupted interview\n"
               "  sddkit document --answers plan.json --create-stubs   # agent/non-interactive\n"
               "  sddkit document --answers plan.json --dry-run        # validate only\n"
               "  sddkit document --refresh          # regenerate the decisions mirror from .sdd/decisions/",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    document.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    document.add_argument("--answers", metavar="FILE", help="JSON plan for non-interactive execution "
                          "(same shape as .sdd/documentation.json)")
    document.add_argument("--resume", action="store_true", help="continue an interrupted interview")
    document.add_argument("--create-stubs", action="store_true", help="create planned markdown stubs without overwriting")
    document.add_argument("--refresh", action="store_true",
                          help="no interview: regenerate the decisions document that mirrors .sdd/decisions/ "
                               "(never overwrites a file someone wrote in)")
    document.add_argument("--dry-run", action="store_true", help="validate and show the plan without writing")
    document.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    document.set_defaults(func=cmd_document)

    dash = sub.add_parser("dashboard", help="open the optional SDD dashboard")
    dash.add_argument("path", nargs="?", default=".", help="project root (default: .)")
    dash.add_argument("--ui", choices=("static", "interactive", "plain", "web", "rich", "textual"),
                      help="renderer: static (one panel) or interactive (live TUI) -- optional extras "
                           "needed -- plain (no dependencies) or web (writes .sdd/dashboard.html, no server). 'rich'/'textual' are deprecated aliases "
                           "for 'static'/'interactive'.")
    dash.add_argument("--out", help="with --ui web: HTML file to write (default: .sdd/dashboard.html)")
    dash.add_argument("--set-default", action="store_true", help="save renderer in manifest")
    dash.set_defaults(func=cmd_dashboard)

    _enrich_help(p)
    return p


def _use_utf8_streams() -> None:
    """Print Unicode (the em dash, section signs) as UTF-8 even when stdout/stderr are
    pipes or files in the console code page (cp1252 on Windows). ``errors="replace"``
    keeps an unencodable character from crashing the command. Streams without
    ``reconfigure`` (a wrapper, a test double) are left alone."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            pass  # closed or detached stream: nothing to fix


def legacy_name_notice(argv0: str | None) -> str | None:
    """Deprecation line when the process was started as the old ``sdd`` command (N-02).

    Only the bare name counts: ``sdd``, ``sdd.exe`` or a path ending in them, any case.
    ``python -m sdd_cli`` (argv[0] is ``__main__.py``) and the new name stay quiet.
    """
    if not argv0 or Path(argv0.replace("\\", "/")).stem.lower() != LEGACY_CLI_NAME:
        return None
    return (f"warning: `{LEGACY_CLI_NAME}` is deprecated and will be removed in v5; "
            f"use `{CLI_NAME}` (same arguments, same output).")


def main(argv: list[str] | None = None) -> None:
    _use_utf8_streams()
    if argv is None:
        notice = legacy_name_notice(sys.argv[0] if sys.argv else None)
        if notice:
            print(notice, file=sys.stderr)
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except KeyboardInterrupt:
        print("\naborted.", file=sys.stderr)
        raise SystemExit(130)
    except BrokenPipeError:
        # `sdd <cmd> | head` closes the pipe early. Redirect any further stdout
        # to devnull so teardown prints do not re-raise BrokenPipeError, then
        # exit 0 -- covers every subcommand, not just `docs`.
        try:
            sys.stdout.close()
        except BrokenPipeError:
            pass
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except OSError:
            pass
        raise SystemExit(0)
    except Exception as exc:
        if os.environ.get("SDD_DEBUG") == "1":
            raise
        die(f"unexpected error: {exc}")


if __name__ == "__main__":
    main()
