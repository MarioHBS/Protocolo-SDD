# sddkit — usage manual (kit {{VERSION}})

Spec-Driven Development scaffolding for AI coding agents.

`sddkit` installs the method and keeps it honest; it does not think for you. It
copies files, records a manifest and runs **deterministic** checks and repairs.
All the reasoning — understanding your project, asking questions, writing specs —
lives in the skills under `.sdd/skills/` and runs inside your AI agent. The two
meet in a few places where the CLI asks the *user* directly (`sddkit init`,
`sddkit document`).

Commands by purpose:

| Purpose | Commands |
|---------|----------|
| Set up | `sddkit init`, `sddkit providers`, `sddkit update`, `sddkit migrate` |
| Diagnose | `sddkit doctor`, `sddkit fix`, `sddkit health`, `sddkit context`, `sddkit evaluate` |
| Work | `sddkit session`, `sddkit active`, `sddkit scaffold`, `sddkit track`, `sddkit hooks`, `sddkit seq`, `sddkit deps`, `sddkit impact` |
| Document | `sddkit document`, `sddkit adr`, `sddkit manual` |
| Observe | `sddkit dashboard` |
| Feedback | `sddkit proposals` |

Every command accepts `--help` with examples. Commands that report findings accept
`--json` for automation.

---

## Install

The kit is installed from its checkout (it is not published to a package index):

```bash
pipx install .                    # from the sdd-cli folder; or: uv tool install .
pipx install '.[dashboard]'       # add the optional dashboard (rich + textual)
sddkit --version
```

Python 3.12 or newer is required.

The command was called `sdd` before kit 4.5.0. `sdd` is still installed as a deprecated
alias: it behaves exactly like `sddkit`, prints one warning line on stderr (stdout and
`--json` are unchanged) and will be removed in v5. Agent permissions and notes written
as `sdd ...` keep working until then; rewrite them to `sddkit ...` at your own pace.

---

## Set up

### `sddkit init [PATH]`

Installs the kit into a project (default: current directory).

| Flag | Meaning |
|------|---------|
| `--provider KEY` | Agent to install a shim for. Repeatable — several agents can share one `.sdd/`. |
| `--language CODE` | Language for interactions and generated artifacts (e.g. `pt-BR`). |
| `--estimation` | Enable schedule estimate tracking. |
| `--audit-model MODEL` | The model of the audit agent: `opus` (the default; the audit decides whether a spec may be locked) or `inherit` (the session's model). An interactive run asks; without a terminal it is `opus`. `sddkit update` never adds, removes or overwrites that line. |
| `--docs [LEVEL]` | Enable documentation at a level: `minimal` (the default when no value is given), `medium` or `comprehensive` (`complete` is read as `comprehensive`; `off` turns it off). Without the flag, an interactive run asks the level and recommends one; a non-interactive run leaves it `off`. Offers `sddkit document` at the end. |
| `--tracks` | Enable parallel tracks (`sdd-track`). |
| `--edd` | Enable Eval Driven Development. |
| `--discovery FILE.json` | Import a validated `sdd-discovery/v1` pre-project contract; previews and confirms before writing. |
| `--dashboard-ui NAME` | Default dashboard renderer (`static`, one panel, or `interactive`, a live TUI). |
| `--force` | Overwrite managed files and shims. |
| `-y`, `--yes` | Non-interactive; accept defaults. |

```bash
sddkit init                                        # interactive
sddkit init --provider claude --language pt-BR -y  # agent-driven, no prompts
sddkit init --provider claude --provider cursor    # two agents, one .sdd/
sddkit init . --discovery discovery.json -y        # reviewed discovery, non-interactive import
```

`init` never overwrites `constitution.md`, `roadmap.md` or `stages/`. Re-running
on an initialized project tells you to use `update` or `migrate`.

Use the `sdd-discover` skill before initialization to conduct the interview and
produce both `discovery.md` (human review) and `discovery.json` (CLI import).
The JSON contains project, language, features, vision, decisions, open questions,
backlog and an ordered `stages` list. The first stage becomes canonical `001`;
the rest form the provisional queue. A decision may carry `adr: true` with `context`
and `alternatives` (all optional): the import then also writes its record in
`.sdd/decisions/` with status `proposta` and links it in the row's `Record` column;
a file without those fields imports as before. `init` never waits for input without a TTY:
an import then requires `--yes` after successful validation.

### `sddkit providers [--plain]`

Lists supported agents. Available: {{PROVIDERS}}. `--plain` prints bare keys, one
per line — for an agent that must discover a valid `--provider` value itself.

### `sddkit skills [PATH] [--json]`

Lists the kit's skills with a one-line summary of each, in two groups: the **phases** of the
state machine (one per state, in order) and the **cross-cutting** utilities (valid in any state).
It reads the project's `.sdd/skills/` (or the installed kit's, outside a project), marks the skill
for the project's current state with `>`, and flags `sdd-document` and `sdd-track` when their
feature is off in the constitution Settings. Read-only. `--json` gives the same for scripts and
agents (`name`, `kind`, `state`, `summary`, `path`, `enabled`). A skill of your own under
`.sdd/skills/` is listed too, summarised by its `description`.

### `sddkit update [PATH] [--dry-run] [--major] [--notes] [--global-skill]`

Syncs managed files (`README.md`, `skills/`, `templates/`, shims) when the bundled
kit is a **minor or patch** step over what is installed. It diffs old-bundled
against new-bundled per file, touches only what changed and **backs up** any file
you edited by hand under `.sdd/.pre-migrate-backup/<timestamp>/`. Provider shims
(for example `.claude/commands/sdd.md`) are refreshed the same way when they still
match what the manifest recorded; an edited shim is kept. New managed
files (a new template, for example) are added. It never touches `constitution.md`,
`roadmap.md`, `stages/`, `backlog.md`, `documentation.json` or any other file of
yours. It refuses to cross a major version — use `migrate` for that (`--major`
routes through the same planner).

After the sync it prints the **release notes** between the installed and the new kit; a line
marked `!` (`Manual action:`) is something the project has to do by hand. `--notes` prints them
without changing anything (the notes of the current version when the project is already
up to date). The same notes are `CHANGELOG.md` in the kit's repository; the project's own
`.sdd/CHANGELOG.md` is its structural history, not the kit's. `--global-skill` also rewrites `~/.claude/skills/sdd/SKILL.md` when it predates the
kit (`global_skill_stale`), keeping a `SKILL.md.bak-<timestamp>` next to it; nothing outside the
project is ever written without that flag.

### `sddkit migrate --to v4 [PATH] [--dry-run] [--provider KEY]`

Upgrades an older `.sdd/` (v1, v2, v3) to the current major.

- **Replaces** managed files: `.sdd/README.md`, `.sdd/skills/**`,
  `.sdd/templates/**`, and the provider shims.
- **Never touches** your files: `constitution.md`, `roadmap.md`, `stages/**`.
- Hand-edited managed files are detected via the manifest and backed up before
  replacement.
- `--provider KEY` (repeatable) replaces the recorded providers; shims of a
  provider you drop are removed only if they are byte-identical to the kit's own.
- `--fix-mojibake` repairs deterministic double-encoding before migrating.
- `--dry-run` shows what would change without writing.

After migrating, a few constitution edits remain manual: the CLI writes
`.sdd/.migration-todo.md`, which the agent walks the owner through one confirmed
step at a time, ending with the `sdd-reconcile` skill.

### `sddkit migrate --edd-source-of-truth [PATH] [--dry-run] [-y]`

An opt-in migration for existing EDD stages. It plans the conversion, prints the
stages and E-NNN IDs, and asks for confirmation before writing (or requires `-y`
without a TTY). It preserves unambiguous criteria in `evals.md`, replaces spec
section 5 with `See \`evals.md\`.`, and changes TODO final verification to point at
that source. A conflict between an existing eval list and the spec blocks all
writes and is listed for a human decision. Re-running after success is idempotent.

The reader accepts the spec's section 5 under an English or Portuguese heading (`Acceptance
criteria`, `Critérios de aceitação`, `Critérios de aceite`) and keeps that heading when it writes the
pointer. An `evals.md` line may separate the ID from the text with an em dash, an en dash, a hyphen,
a colon or just a space.

---

## Diagnose

### `sddkit doctor [PATH] [--json] [--all] [--slim]`

Audits `.sdd/` **read-only**. It exits non-zero when any finding has severity
`error`. With `--slim` it prints, instead of the audit, the plan to slim `constitution.md`: the
bytes each section costs, every line over 600 bytes with the file it belongs in (section 3 and 6
to `CHANGELOG.md`, section 5 to `backlog.md`, any other section: decide with the owner), what
`sddkit fix --slim` removes by itself, and an instruction for the agent. The kit edits none of
those lines. Run from a subfolder of a project, it audits the nearest `.sdd/` above (and says which
root it used); with none above it still says "not an SDD project". A repeated finding is printed once
with its count; `--all` lists every occurrence (file and line, stage, track) and, for `mojibake_v1`,
every hit with `line:column` and a snippet (printed without `--all` too when there are at most 10).
The closing line counts the kinds of warning shown. Findings (`code`, severity):

| Area | Code | Meaning |
|------|------|---------|
| Encoding | `mojibake_v2` (error) | Deterministic double-encoding; `sddkit fix --mojibake` repairs it. |
| | `mojibake_v1` (warn) | Possible lost accent (`?`); ambiguous, never auto-fixed. A `?` written as Markdown code is not counted. |
| | `invalid_utf8` (error) | File is not UTF-8. |
| Stages | `spec_without_todo`, `closed_open_todo` | Spec with no todo; closed stage with open checkboxes (`[x]`, `[-]`, `[!]` count as resolved). |
| Size | `constitution_oversized` (warn), `long_table_cell` (warn), `cold_file_oversized` (note) | What inflates a session. `constitution_oversized` is about the part a session reads at start (Settings and Current state, the same cut `sddkit context` makes; limit 8 KiB), not the whole file. A big constitution is a `cold_file_oversized` note against 24 KiB; `roadmap.md`, `estimates.md` and `CHANGELOG.md` against 48 KiB. A project sets its own ceilings with optional Settings lines (`- **Constitution max size:** 75 KB`, `- **Cold file max size:** 60 KB`; KB and KiB both mean 1024 bytes; an invalid value is ignored). The messages show the limit in use, and the constitution note shows the biggest sections and how many bytes `sddkit fix --slim` would recover. `long_table_cell` advises by section: a locked decision (3) or history (6) goes to `CHANGELOG.md` with a pointer, never to `backlog.md`; a stage-index row (5) goes to `backlog.md`; `sddkit doctor --slim` lists every line. |
| Structure | `duplicate_h2`, `abs_file_links` | Repeated section heading; a machine-specific `file:///` link with a target, outside code (`sddkit fix --links` rewrites those that point inside the project; edit the others by hand). |
| Settings | `feature_mismatch` | Constitution and manifest disagree on a feature (`sddkit fix --features`). |
| Settings | `documentation_level_unconfirmed` (note), `documentation_level_mismatch` | `Documentation` is the legacy `on` with no `documentation.json` to give the level (read as `minimal`; run `sddkit document` or write the level); the constitution level and the manifest `documentation_level` differ (`sddkit fix --features`). |
| Settings | `tracks_setting_missing` | Real track activity but no explicit `Parallel tracks:` line in Settings — add `on` or `off` by hand. |
| Kit | `audit_agent_model` (note), `manifest_eol_drift` (note; `sddkit fix --manifest`), `eol_crlf` (note; `sddkit fix --eol`), `managed_file_edited`, `readme_anchor_missing`, `migration_todo_pending` (note), `provider_shim_unmanaged`, `cli_older_than_project`, `kit_behind` (note; `sddkit update --notes`, then `sddkit update --dry-run`), `global_skill_stale` (note; `sddkit update --global-skill`) | A managed file edited by hand that `sddkit update` kept (it stays listed after the version bump); managed files of the kit on disk in CRLF (`eol_crlf`, never changes the exit status; `sddkit fix --eol --manifest` repairs them and re-records the hashes in one run); a skill or template citing a README section the project's `.sdd/README.md` lacks; a shim on disk the manifest does not manage; a `.migration-todo.md` left behind by `sddkit migrate`; the CLI is older than the project's kit, or the project's kit is older than the CLI (`kit_behind` never changes the exit status: updating is the owner's call); the global Claude Code `sdd` skill predates the kit (it is read, never written); the audit agent has no `model:` line, so the audit that decides a spec lock runs on the session's model (`audit_agent_model`: write `model: opus` or `model: inherit` in its front matter; a line you wrote is your choice, never an edit, and `update` keeps it). |
| EDD | `edd_missing_evals`, `edd_closed_without_evals` (note), `edd_missing_checklist`, `edd_no_criteria`, `edd_eval_uncovered`, `edd_spec_not_pointer`, `edd_todo_not_evals`, `edd_missing_performance_doc`, `edd_milestone_without_evaluation`, `milestone_not_contiguous` | Evals without evidence, duplicate criteria, or milestone problems. A closed `light` stage (section 5 `Weight`) may keep its evidence in `report.md` alone when the report covers every `E-NNN`; the evidence itself is never waived. A stage with a `report.md`, no `evals.md` and a `done` row in section 5 was closed before EDD was turned on: it gets one note, `edd_closed_without_evals`, instead of `edd_missing_evals` and `edd_missing_checklist`. |
| Backlog | `backlog_orphan`, `queue_row_without_section` | Backlog and provisional queue disagree. |
| Audit | `lock_without_audit` (note), `lock_audit_mismatch`, `light_hits_audit_trigger` | The spec-lock gate, read from files, for stages still open only (never a closed one). A locked `full` stage whose spec has no `Locked-by-audit:` line, unless it is in `CLOSING` or its `todo.md` has no open item (run the `sdd-audit` skill, record the rounds in `audit.md`); a `Locked-by-audit:` line that disagrees with `audit.md` (round, `fixed B/M`, `dismissed`, or a last round that is not `READY TO LOCK`); a `light` stage whose `Touches` paths match a glob listed under `## Triggers` in `.sdd/audit-lenses.md`, a file you own (its optional `## Extra lenses` and `## Verifiers` are read by the auditor, not by the doctor; `audit.md`'s `Lens` cell is the lens number and name, a bare number stays valid). |
| Weight | `weight_column_missing` (note; `sddkit fix --weight --dry-run`), `weight_light_without_reason` | The stage index has no `Weight` column, which `sdd-audit` reads to tell `light` from `full`. A stage marked `light` in the optional `Weight` column of section 5 has no one-sentence reason (`light: only fixes a typo`). |
| Documentation | `docs_missing_file`, `docs_missing_header`, `docs_path_outside_project`, `docs_mirror_stale` (note; `sddkit document --refresh`), `docs_mirror_edited` | The documentation plan versus disk. A decisions document the plan marks as a mirror is generated from `.sdd/decisions/`: it can fall behind the records, or have been written in by hand (never overwritten). |
| Decisions | `decision_without_adr` (note; only at the `comprehensive` documentation level), `adr_duplicate_id` (error), `adr_status_invalid`, `adr_without_decision`, `decision_row_adr_missing`, `adr_implemented_without_ref`, `adr_superseded_without_successor`, `adr_index_stale` (`sddkit adr index`), `adr_external_path_missing`, `decisions_dir_missing` (note; `sddkit adr new`, `sddkit adr init`) | Records in `.sdd/decisions/` against section 3 and the section 7 field `Decision records` (`internal`, `external — <path>` or "not applicable"). Two files with one id are an error; a status outside the cycle (`proposta`, `aceita`, `implementada`, `substituída`, `obsoleta`); a record whose `decision:` is not a row of section 3; a row whose `Record` cell cites a record that is gone; `implementada` with no `implemented_in`; `substituída` with no existing successor; an index that no longer matches the frontmatter; an `external` path that does not exist. A project with locked decisions and no `.sdd/decisions/` gets one note, never a warning: writing "not applicable" in section 7 silences it, and `external` projects are not asked for the folder. |
| Session | `session_inconsistent`, `session_state_mismatch`, `session_branch_mismatch`, `session_branch_merged` (note) | A saved session that no longer fits reality; `session_branch_merged` when the session's branch is already merged into the current one (run `sddkit session sync`). |
| Tracks | `track_not_started`, `track_not_incorporated`, `track_closed_in_place` (note; `sddkit track close`), `track_link_stale` (note; a link in `constitution.md`, `roadmap.md`, `backlog.md` or `README.md` still points at `tracks/<slug>/` of a track now under `tracks/_closed/`), `track_overlap` (error), `track_claims_invalid`, `sequence_duplicate` (error) | Track hygiene, colliding footprints, two files with the same number. |
| Worktrees | `inside_linked_worktree`, `nested_worktree_copies`, `nested_worktree_copies_ignored` (note; already `.gitignore`'d, but a test/lint tool still scans it by path; the advice follows the stack: `analyzer.exclude` for Dart/Flutter, vitest/eslint/tsconfig for JavaScript, a generic line otherwise, and the note goes away once that config names the folder) | A stale copy of `.sdd/` (see `sddkit track`). |
| Backups | `backup_not_ignored` (note; `sddkit fix --gitignore`), `backup_tracked` (note; `git rm -r --cached <folder>`) | `.sdd/.pre-fix-backup/` or `.sdd/.pre-migrate-backup/` that Git sees, or already tracks: `.gitignore` alone does not stop a tracked folder, and the kit never edits your Git index. |
| Active view | `active_view_recommended` (note; `sddkit active on` or `off`) | More than 100 stage folders and the owner has not decided about `sddkit active`. Never changes the exit status or the health score. |
| Dependencies | `dependency_inconsistent` | `sddkit deps` records that no longer hold. |

### `sddkit fix [PATH] [--dry-run] [--json]`

Repairs **deterministic** problems only; run with `--dry-run` first.

| Flag | Repairs |
|------|---------|
| `--mojibake` | v2 double-encoding. |
| `--eol` | CRLF/BOM to LF in `.sdd/` files and in the kit's managed files outside it (shims, provider agents). The kit's own backups (`.sdd/.pre-fix-backup/`, `.sdd/.pre-migrate-backup/`) are exact copies and stay as they are. |
| `--links` | `file:///` links in the constitution become links relative to `.sdd/`. |
| `--features` | Manifest features follow the constitution's Settings (the file you edit by hand). |
| `--manifest` | Re-records the hash of managed files that differ from the manifest only by line endings (`manifest_eol_drift`). |
| `--gitignore` | Opt-in: ignore agent worktree folders (`.kilo/worktrees`, ...) and the kit's `.sdd/.pre-*-backup/` folders in `.gitignore`; a backup folder Git already tracks is listed as unfixable (run `git rm -r --cached` on it). |
| `--weight` | Opt-in: add an empty `Weight` column to the stage index (section 5, canonical table and provisional queue) when it has none. A copy of `constitution.md` is kept in `.sdd/.pre-fix-backup/<timestamp>/` (the report says when Git sees that folder; `--gitignore` covers it); `--dry-run` prints tables, lines and bytes the change would cost; running it twice changes nothing. |
| `--slim` | Opt-in: remove from `constitution.md` the HTML comments that are still exactly the bundled template's (an edited comment, or one inside a code block, stays). A copy goes to `.sdd/.pre-fix-backup/<timestamp>/`; line endings are kept; running it twice changes nothing. It does not shorten anything you wrote: `sddkit doctor --slim` lists those lines. |
| `--all` | Everything except `--gitignore`, `--weight` and `--slim` (the default with no flag). |

Exit status: `0` nothing to repair, `1` repairs applied (or, with `--dry-run`,
would be), `2` something needs a human.

### `sddkit health [PATH] [--json]`

A score from the doctor findings: 100 minus 25 per error and 5 per warning.

### `sddkit discover [PATH] [--check FILE] [--against PROJECT]`

Explains the discovery flow and prints where the `sdd-discover` skill file lives
(this project's copy and the installed kit's), so it can be given to any AI
provider: the skill interviews you and writes `discovery.md` (for review) and
`discovery.json` (contract `sdd-discovery/v1`). `--check FILE` validates the JSON
(including the optional `adr`, `context` and `alternatives` of each decision) and
prints its summary, with how many records the import will write, without writing anything. `--against PROJECT` also compares
the planned stage slugs with the project's canonical index and provisional queue:
which planned stages are missing, and which project stages the discovery does not
cover. It is a comparison by name (a renamed or split stage appears on both lists).
Import into a new project with `sddkit init PATH --discovery FILE`.

### `sddkit context [PATH] [--budget] [--json]`

Prints what a session needs to start — Settings and Current state, the active
stage's files — and **nothing more**. `--budget` adds each file's size and token
estimate (bytes/4), split into **hot** (read at startup) and **cold** (read only
when a task needs it), and what reading the whole constitution would have cost.
Agent shims call it at startup. An `Active stage` value that starts with "none" or "nenhuma" (or
is a lone dash) means there is no active stage.

### `sddkit evaluate [PATH] [--write] [--json]`

Captures local, sanitized evidence about how the kit behaved in this project.
`--write` saves `.sdd/kit-evaluation/snapshot.json`; the folder is normally
ignored by Git.

---

## Work

### `sddkit active <on|off|sync> [PATH]`

In a project with many stages, the open ones sit at the end of `.sdd/stages/`. `on`
puts one link per open stage (`spec.md` and no `report.md`, tracks included) in
`.sdd/stages/_active/`, writes the same as text in `.sdd/ACTIVE`, and git-ignores
both. It is a view: stages never move, and only links are ever removed.

`sddkit active on`, `sddkit active off`, `sddkit active sync`. Once on, the view
keeps itself current, printing nothing: the `post-edit` hook (see `sddkit hooks`),
`context` and `session sync` rebuild it. The choice is recorded in
`.sdd/.sdd-manifest.json`, so it costs a session no context.

Links are junctions on Windows (no administrator needed) and symlinks elsewhere.
Tools that follow links see each open stage twice: exclude `.sdd/stages/_active/`
from such linters.

### `sddkit session <resume|status|pause|close|sync>`

A resumable work context (`.sdd/.session.json`, or per track with `--track`) so
interrupted implementation continues where it stopped. `sync` creates or
refreshes it while the state is IMPLEMENTING and records the Git branch;
`pause --reason planned|emergency|context_switch --context TEXT --task ID` records
why work stopped; `resume` shows it; `close` deletes it once the report exists.

### `sddkit scaffold STAGE [PATH] [--track SLUG] [--dry-run]`

For a stage with a **locked** `spec.md`, creates the missing `todo.md` (from the
spec's acceptance criteria) and, with Eval Driven Development on, `evals.md` and
`checklist.md`. Never overwrites.

### `sddkit track <claim|check|verify|guard|incorporate|close>`

Parallel tracks share **one working tree**, so nothing physical keeps two agent
sessions apart. The CLI makes the separation checkable: two stages may live in
different tracks only if they cannot affect each other — not through the files
they edit, the numbers they take from a shared sequence, or the runtime resources
they need exclusively.

- `sddkit track claim SLUG --stage ID --path GLOB... [--seq NAME] [--runtime NAME] [--stability-sensitive] [--branch NAME]`
  records the track's footprint in `.sdd/tracks/<slug>/claims.json`.
- `sddkit track check [--json]` fails (exit 1) when two active tracks' footprints
  overlap. The fix is to sequence the stages with `Depends on`, not to tolerate it.
- `sddkit track verify SLUG [--since REV]` fails when real Git changes (untracked
  files included) fall outside every claim, or inside two. A file that only a
  sibling track claims is that track's work and is ignored.
- `sddkit track guard FILE [PATH] [--track SLUG] [--json]` says which active tracks claim one file, before it is
  edited: exit 1 when two tracks claim it (`track_shared_touch`) or when the session's track does not
  (`track_outside_footprint`). The session's track is `--track`, then `SDD_TRACK`, then the branch a track
  recorded with `track claim --branch`; with none of them only a collision is reported. `.sdd/` is never flagged.
- `sddkit track incorporate SLUG STAGE [--dry-run]` moves a **closed** track stage into
  the canonical queue: under a lock it takes the next free number (disk, section 5
  and the ledger), renames the folder, appends the index row and releases the
  claims. Two sessions can no longer take the same number.
- `sddkit track close SLUG [--archive] [--dry-run]` finishes a track once every
  local stage is incorporated and no claim remains: marks `state.md` CLOSED,
  drops its row from `Active tracks`. `State:` and `Last updated:` change only on their first
  line: what they said moves to a `Previous state:` / `Previous update:` line and any
  continuation lines stay, so no sentence is cut; a state that already says CLOSED, FECHADA or
  encerrada in prose is kept. `--dry-run` prints the `state.md` diff. `--archive` also moves the
  folder to `.sdd/tracks/_closed/<slug>` and lists the links in `.sdd/` that still point at the old
  path (it rewrites none of them); a closed track left in place is reported as the note
  `track_closed_in_place`.

Agents such as Kilo Code create git **worktrees** on their own: each is a full
copy including a stale `.sdd/`. `sddkit doctor` reports them; `sddkit fix --gitignore`
ignores them; exclude them from your test, lint and type-check globs too.

### `sddkit hooks <install|uninstall|status>`

Claude Code can run the track and doctor checks by itself, so they do not depend on someone remembering
them. It is **opt-in**: `init` and `update` never register a hook, because a hook runs a command on your
machine at every edit. Only the `claude` provider has a tool hook; for the others, `track check`,
`track guard` and `doctor` by hand are the same checks.

- `sddkit hooks install [PATH] [--local] [--dry-run]` adds two hooks to `.claude/settings.json` (`--local`: to
  `.claude/settings.local.json`, which is not committed), next to yours. Running it twice adds nothing; a
  settings file that is not valid JSON is refused and left untouched. `--dry-run` prints the JSON that
  would be added and writes nothing. When the file is versioned in Git, the command says so and suggests
  `--local`: a committed hook runs for everyone who clones, including people without `bash` or the CLI.
- `sddkit hooks uninstall [PATH] [--local] [--dry-run]` removes only the entries the kit wrote.
- `sddkit hooks status [PATH] [--json]` shows which hooks are on, and which installed providers have none.

What the two hooks do (both match `Edit|Write|MultiEdit`):

| Hook | When | What |
|------|------|------|
| `pre-edit` | before a file is edited | `ask` (you confirm) when two active tracks claim the file; a plain warning when the session's track does not claim it. `.sdd/`, `CLAUDE.md`, `AGENTS.md` and the shim folders (`.claude/`, `.cursor/`, `.kilo/`, `.github/prompts/`) are process files: never flagged. Never `deny`. |
| `post-edit` | after a stage `report.md` is written | runs `doctor` and tells the agent how many errors and warnings it found. Other `.md` files do not trigger it. |

A hook never fails the edit it watches: bad input or an internal error answers nothing, and if `sddkit` is
not on the PATH Claude Code shows a non-blocking error and the edit goes ahead. The registered line ends in
`|| true` and runs under bash (`"shell": "bash"`): a kit older than 4.9.0 does not know `hooks` and exits 2,
which Claude Code treats as a block, so a teammate who pulled your `settings.json` before updating the kit
would otherwise be unable to edit anything. Without bash installed the hook simply does not run. `sddkit hooks run EVENT` is
what the provider calls; it is not meant to be typed.

### `sddkit seq next NAME [PATH] [--track SLUG] [--json]`

Reserves the next number of a shared sequence (for example database migrations)
exactly once, in `.sdd/.reservations.json`. Sequences are declared in the
constitution's section 7 as `` `migration` = `db/NNNN_*.sql` ``; `migration`
defaults to `supabase/migrations/NNNN_*.sql` when that folder exists.

### `sddkit proposals <collect|list|show|send>`

Each project records friction with the kit in `.sdd/improvement-proposals.md`, one
`## IP-NNN — title` entry per episode. Ids restart at `IP-001` in every project, so
an entry is identified by (project, id).

- `sddkit proposals collect [PROJECT...] [--scan ROOT] [--json]` copies every entry
  into a local inbox, one file per entry named `<project>-IP-NNN.md`, where the
  project is its folder name. `--scan ROOT` adds every folder under `ROOT` that has a
  `.sdd/`. An entry ends at the next `##` heading of any kind, so `## Resolvidas`
  never leaks into the previous entry. Run it again at any time: a changed entry is
  updated, an unchanged one is left alone, and an entry that disappeared from its
  source stays in the inbox. A project that has a `.sdd/` but no
  `improvement-proposals.md` (the name is exact) gets an informational `note:` line, not
  an error, since it may simply have nothing to report. It never writes to, moves or deletes anything in the
  projects. The inbox is the user data folder (`%APPDATA%\sdd-cli\proposals` on
  Windows, `$XDG_DATA_HOME` or `~/.local/share` on Linux, `~/Library/Application
  Support` on macOS) unless `SDD_PROPOSALS_INBOX` points elsewhere.
- `sddkit proposals list [--all] [--json]` prints one line per collected proposal:
  `<project>-IP-NNN`, date, status keyword and title. Proposals the kit already
  absorbed are hidden unless `--all` is given.
- `sddkit proposals show <project>-IP-NNN [--json]` prints one proposal in full. A bare
  `IP-001` works only while a single project has it.
- `sddkit proposals send [ID...] --via file|url|issue [--all] [--output FILE] [--snapshot FILE]`
  packages the collected proposals for the kit maintainer. By default it takes every
  proposal not yet absorbed; give ids to pick some, or `--all` for everything. Each
  project is replaced by its anonymous code (`P1`, `P2`...), which lives only in the
  inbox. Before anything leaves, it scans the text for e-mails, absolute system paths
  (`C:\Users\...`, `/home/...`), secret-looking words (`api key`, `token`, `secret`,
  `password`) and the real project names, and asks about every hit; `--yes` never skips
  those questions. The scan is a heuristic, so read the package yourself.
  - `--via file` writes a Markdown package (`sdd-proposals.md` unless `--output` says
    otherwise, never overwriting) and sends nothing.
  - `--via url` prints the exact text, asks, then opens a pre-filled issue in the
    browser; you still press the button there.
  - `--via issue` does the same but creates the issue with `gh`. Without `gh`, without a
    login, or when it fails, it says why and writes the file instead.
  - `--snapshot FILE` appends a `sddkit evaluate --write` `snapshot.json`.
  Projects and the inbox are never changed.

### `sddkit deps <add|remove|list|graph>`

Records dependencies on other local projects (`--kind requires|provides`,
`--stage`, `--description`); `graph --format mermaid` draws them.

### `sddkit impact DECISION [PATH] [--json]`

Lists every `.sdd/` artifact that mentions a locked decision such as `D-013` —
read it before changing the decision.

---

## Document

### `sddkit document [PATH] [--resume] [--answers FILE] [--create-stubs] [--refresh] [--dry-run]`

Documentation as an **active** tool: the CLI interviews you, one question at a
time, until the plan is detailed:

1. depth — minimal, medium or comprehensive — with a recommendation drawn from
   the real project (stages, tracks, stacks, existing docs, the vision's subject);
2. who reads it and what a wrong document costs; the documents' language;
3. **where the files live**: a base folder (default `docs/`, it may be outside
   `.sdd/`), an optional location per document, and a place outside the project
   folder only after you explicitly confirm it;
4. the list of documents (name, purpose, owner stage) — add, remove, edit;
5. numbering (`DOC-001`…) and the header every document carries (version, date,
   "planned" marker);
6. which stages must refresh each document when they close;
7. documentation that already exists: adopt it into the plan or ignore it.

It saves `.sdd/documentation.json` (yours: `update`/`migrate` never touch it),
records the chosen depth as the `Documentation` level in the constitution **and**
the manifest (`documentation_level`), and leaves a one-line pointer in section 7. Answers are saved after every step:
`--resume` continues an interrupted interview. `--create-stubs` creates the
missing files (existing files are never overwritten).

Without a terminal — an agent session — pass the same answers as JSON:
`sddkit document --answers plan.json --dry-run`, then again without `--dry-run`.
`sddkit doctor` keeps the plan honest (missing files, missing headers).

At the `medium` and `comprehensive` levels the plan includes a decisions document
(`decisions.md`, or `DOC-009-decisions.md` when numbered) that is a **mirror** of
`.sdd/decisions/`: generated, with a marker and the hash of what was generated, never a
second source. `sddkit document --refresh` regenerates it without an interview (creating it
if missing). A mirror someone wrote in, or a file of yours at that path with no marker, is
refused and left untouched (exit 1); `sddkit doctor` reports `docs_mirror_stale` when the
records moved on and `docs_mirror_edited` when it was written in.

### `sddkit adr <new|index|init>`

Architecture decision records (ADRs) live in `.sdd/decisions/`, one file per record,
whether or not the Documentation feature is on:

```text
.sdd/decisions/
  README.md              generated index (never edit it by hand)
  ADR-001-<slug>.md      one file per record
```

The record is the body of a decision; the row `D-NNN` of the constitution's section 3 stays the
register of locked decisions and points at its record through the `Record` column. A decision gets
a record when there were real alternatives, when its premise can be checked and refuted, when it
affects more than one stage, or when reverting it is expensive; otherwise the `D-NNN` row is enough.
Every record has a `D-NNN` row, never the other way round.

- `sddkit adr new TITLE [PATH] [--decision D-NNN] [--stage SLUG] [--status S] [--supersedes ADR-NNN]
  [--context TEXT] [--alternative TEXT] [--dry-run] [--json]` creates the next record with status
  `proposta`, regenerates the index and, with `--decision`, writes the link in that row's `Record`
  cell (the constitution is copied to `.sdd/.pre-fix-backup/` first; a §3 table without the column
  is left alone). Numbers come from the same lock and ledger as `sddkit seq next`: a number is
  never handed out twice, even after its file is deleted. `--supersedes` marks the older record
  `substituída` and points it at the new one; only its frontmatter changes, never its body.
  `--dry-run` shows the file without reserving a number or writing anything.
- `sddkit adr index [PATH] [--check] [--json]` rewrites `.sdd/decisions/README.md` from the
  frontmatter of the records, byte for byte the same when nothing changed. `--check` changes
  nothing and exits 1 when the index is out of date.

- `sddkit adr init [PATH] [--resume] [--answers FILE] [--dry-run] [--json]` is for a project that
  decided things before this folder existed (decisions in section 3, maybe ADRs somewhere else).
  It reads what the project already says, proposes candidates and asks only what cannot be
  inferred: first what to do with ADRs that already exist outside `.sdd/` (`link`: they stay where
  they are, section 7 says `external — <path>` and, for a folder with one `ADR-NNN` file per ADR,
  the `Record` cells link them; `import`: that folder is copied into `.sdd/decisions/`, numbers
  kept; `rows`: ignore them), then, for each `D-NNN` row without a record, whether it deserves one
  and its status, context, alternatives and stage. Every record it writes has `reconstructed: true`
  and a `source:`; a date, a context or an alternative the sources do not give is left empty or
  marked `[unknown: not recorded in the source]`, never made up. A single document that holds
  many ADRs can only be linked from section 7: the kit does not cut it into records. It only
  creates files (an existing file is kept and reported), adds the `Record` column when the
  table lacks it, fills the cells and rewrites section 7's `Decision records` field (text that
  was there stays after `previously:`), and regenerates the index; the constitution is copied to
  `.sdd/.pre-fix-backup/` first and keeps its line endings. When the answers build no record
  and link nothing, the constitution is not touched at all. A decision that already has a record
  (its `Record` cell, or a live record whose `decision:` names it) gets no second one: the
  existing record is linked. A second run changes nothing. `--dry-run` prints the plan as JSON
  and writes nothing (not even the saved answers). The interview saves its answers after every
  row; `--resume` continues. Without a terminal (an agent session) pass `--answers FILE`:

  ```json
  {
    "schema_version": "sdd-adr-init/v1",
    "strategy": "rows",
    "records": [
      {"decision": "D-004", "status": "aceita", "stage": "002-data-model",
       "context": "Needed transactions.", "alternatives": ["SQLite: one writer only"],
       "implemented_in": "", "date": "", "title": "", "source": ""}
    ]
  }
  ```

  For ADRs kept elsewhere use `"strategy": "link"` or `"import"` with `"path": "docs/decisoes/"`
  (and, when a file does not name its decision, `"map": {"ADR-003": "D-012"}`).

  `strategy` is `rows` (default), `link` or `import`; `path` is required for the last two and must
  exist inside the project. `records` lists the rows that get a record (every other row stays a
  row); only `decision` is required. `map` pairs an external `ADR-NNN` with its `D-NNN` (a row of
  section 3) when the file does not name it. New records are numbered after any ADR files that live
  outside `.sdd/decisions/`, so `ADR-NNN` keeps meaning one record. A `D-NNN` that already has a record is skipped, so the same file can be
  applied again.

Frontmatter of a record: `id`, `status`, `date`, `stage`, `decision` (`D-NNN`), `supersedes`,
`superseded_by`, `implemented_in`, `reconstructed`, `source`. Status cycle: `proposta` →
`aceita` → `implementada` → `substituída` or `obsoleta`. The body is immutable once accepted: an
adjustment becomes an "Amendment N" section at the end of the file, and a changed decision becomes
a new record with `--supersedes` (when that command also gets `--decision`, the row's `Record` cell
moves to the new record; the old file is copied to `.sdd/.pre-fix-backup/` and only its `status:` and
`superseded_by:` lines change). `sddkit update` and `sddkit migrate` never create `.sdd/decisions/`;
`sddkit adr new`, `sddkit adr init` and `sddkit init --discovery` (for a decision marked `adr: true`) do.

### `sddkit manual [--md [FILE]]`

Prints this manual; `--md` writes it to a file. An agent that has never seen the
tool can run it to learn the workflow. `sddkit docs` is a deprecated alias, removed in
v5.

---

## Observe

### `sddkit dashboard [PATH] [--ui static|interactive|plain|web] [--out FILE] [--set-default]`

A read-only dashboard over the same data as `doctor` and `context`: overview,
constitution section sizes, stages and tracks, EDD, doctor findings with the
command that fixes each, and the session. `static` prints one panel and exits;
`interactive` is a live TUI that needs a real terminal; both need the optional
extras (`pipx install '.[dashboard]'`, or `pip install rich textual`) — `plain`
needs nothing. `web` writes a self-contained HTML snapshot (default
`.sdd/dashboard.html`, or `--out FILE`), with no server and no dependencies: open
the file in the IDE or a browser and re-run the command to refresh it.
`rich`/`textual` still work as deprecated aliases for
`static`/`interactive`. `--set-default` records the renderer in the manifest.

---

## What gets installed

```text
.sdd/
+-- README.md            the methodology (managed)
+-- constitution.md      settings, state, decisions, canonical index (yours)
+-- roadmap.md           high-level stage view, derived from the index (yours)
+-- CHANGELOG.md         long-form structural history (yours)
+-- skills/              one skill per phase + utilities (managed)
+-- templates/           spec, todo, report, checklist, evals, backlog... (managed)
+-- stages/              your per-stage artifacts (yours)
+-- tracks/              parallel tracks: state.md, claims.json, stages/ (yours)
+-- backlog.md           detail of stages still in the provisional queue (yours)
+-- decisions/           ADR-NNN-<slug>.md records and a generated README.md index (yours; `sddkit adr`)
+-- documentation.json   the documentation plan from `sddkit document` (yours)
+-- .sdd-manifest.json   version, language, flags, file hashes (managed)

<provider shim>          e.g. .claude/commands/sdd.md (managed)
.gitattributes           enforces LF (only if absent)
```

---

## The workflow

Once installed, everything happens inside your agent. Trigger the shim (`/sdd`
in Claude Code, Copilot, OpenCode; an always-on rule in Cursor, Trae, Windsurf)
and the agent reads `.sdd/`, finds the current state, and loads the right skill.

```text
INITIALIZING -> DECIDING -> ROADMAP -> +- SPECIFYING -> IMPLEMENTING -> CLOSING -+
                                       +----------- (repeat per stage) ----------+
```

| State | Skill | What it does |
|-------|-------|--------------|
| INITIALIZING | `sdd-init` | Ingests your description or TODO file; bootstraps `.sdd/` |
| DECIDING | `sdd-decide` | Asks the right questions; locks structural decisions (**the gate**) |
| ROADMAP | `sdd-roadmap` | Splits the project into stages; fills the canonical index |
| SPECIFYING | `sdd-specify` | Writes a self-contained spec + detailed todo for one stage |
| IMPLEMENTING | `sdd-implement` | Builds the stage from the spec, keeping `todo.md` honest |
| CLOSING | `sdd-close` | Verifies against ground truth; writes the report; points to the next stage |

Cross-cutting skills are valid in any state:

| Skill | What it does |
|-------|--------------|
| `sdd-reconcile` | Realigns the indexes (Current state, section 5, `roadmap.md`) with what is on disk |
| `sdd-audit` | Cold audit of a spec before it is locked (`full` stages), recorded in `audit.md` |
| `sdd-discover` | Pre-project interview that writes `discovery.md` and the `discovery.json` that `init` imports |
| `sdd-qa` | Recipe for an independent verifier that checks a stage's evidence and never edits code (step 1 of `sdd-close` points to it) |
| `sdd-document` | Plans and produces the documentation set — only when that feature is on |
| `sdd-track` | Opens, governs and merges parallel tracks — only when that feature is on |

`sddkit skills` prints both tables in the terminal, read from the skills of the project.

**The gate:** no production code while the state is `INITIALIZING` or
`DECIDING`. Implementation waits until every structural decision is locked.

**Ground truth:** disk and live services are the truth; the indexes and reports
are caches. Nothing is marked done without verification.

---

## Keeping sessions small

A session that reads everything pays for everything. At startup an agent reads
its shim, `.sdd/README.md` and the constitution **through `## 1.`** (Settings and
Current state); the rest of the constitution, prior reports and skills load only
when the task needs them, and `roadmap.md`, `estimates.md`, `CHANGELOG.md` and
inactive `tracks/*/state.md` are **cold**. `sddkit context --budget` shows the
numbers; `sddkit doctor` flags what makes them grow (an oversized constitution, long
table rows, absolute links, narrative in sections 5 and 6).

---

## Features and language

Recorded in `.sdd/constitution.md` under `Settings`; toggle by editing that block.
`sddkit fix --features` then brings the manifest in line, and `sddkit doctor` reports a
disagreement (`feature_mismatch`).

- **Language** — every interaction and artifact uses it. The skill instructions
  stay in English by design; your specs, reports and docs come out in your language.
- **Estimation** — off by default. Stage start/end dates are recorded in every
  report regardless, so enabling it later reconstructs past durations.
- **Documentation** — off by default. `sddkit document` plans it with you; the
  `sdd-document` skill produces and maintains it.
- **Parallel tracks** — off by default; see `sddkit track`.
- **Eval Driven Development** — off by default. `evals.md` is the single source of
  a stage's acceptance criteria (`E-NNN`); items may be `[x]` met, `[-]` not
  applicable, `[!]` evaluated and not met.
  A criterion may optionally read `WHEN <condition> THE SYSTEM SHALL <behavior>` (EARS, always in
  English) inside the same line; prose stays valid and nothing has to be rewritten.

---

## Multiple agents on one project

Install several shims; they all point at the same `.sdd/`. The methodology,
artifacts and history are shared — only the trigger differs per agent.

```bash
sddkit init --provider claude --provider cursor --provider copilot
```
