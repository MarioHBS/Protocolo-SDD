# Changelog — sdd-cli

## [4.12.1] — 2026-12-09

Each skill is explained where people read, and the kit's history has a way in. No change to how the kit works.

### Added

- I-01: `sddkit skills [PATH] [--json]` lists the kit's skills in two groups (the phases of the state machine in
  order, then the cross-cutting ones), a one-line summary each, marks the skill of the project's current state
  and flags `sdd-document` and `sdd-track` when their feature is off. Read-only; it reads the project's
  `.sdd/skills/` (or the installed kit's outside a project), so a skill you added is listed too.

### Changed

- I-02: the 12 skills are in a table in `README.md`, `README.pt-BR.md` and the manual; the manual's cross-cutting
  line, which lacked `sdd-discover` and `sdd-audit`, is now a table.
- I-03: the provider shims name `sdd-qa` and `sddkit skills` in their list of cross-cutting utilities.
- I-04: the READMEs, the manual and `.sdd/README.md` say that `sddkit update --notes` (and `CHANGELOG.md` in the
  repository) is the kit's history, and that `.sdd/CHANGELOG.md` is the project's own.

## [4.12.0] — 2026-12-09

The documentation has a level, a verification persona has a recipe, and the audit agent has a model.

### Added

- L-01: `Documentation` in the constitution Settings is a level — `off`, `minimal`, `medium` or
  `comprehensive` (`complete` is read as `comprehensive`) — and the manifest records it in
  `documentation_level`, keeping `features.documentation` boolean. `sddkit document` writes the chosen depth
  there. A legacy `on` reads the depth from `documentation.json`, else `minimal`, and `doctor` notes
  `documentation_level_unconfirmed`; `documentation_level_mismatch` and `fix --features` keep the two places
  in step, and `feature_mismatch` no longer fires for a level.
- L-02: `sddkit init --docs [LEVEL]` (a bare `--docs` is `minimal`); an interactive run asks the level, with
  the cost of each and a recommendation from the project's own signals. The discovery contract gains an
  optional `documentation_level` outside `features` (still `sdd-discovery/v1`); a contradiction with
  `features.documentation` fails naming both fields, and only the boolean `true` imports as `on`, level to
  confirm. `sdd-discover` explains the cost per level.
- L-03: at `medium` and `comprehensive` the plan has a decisions document that mirrors `.sdd/decisions/`
  (`DOC-009` when numbered). It is generated, with a marker holding the hash of what was generated;
  `sddkit document --refresh` regenerates it without an interview and refuses a file written in by hand or one
  with no marker. `doctor`: `docs_mirror_stale`, `docs_mirror_edited` and, at `comprehensive`,
  `decision_without_adr`.
- Q-01, Q-02, Q-03: the `sdd-qa` skill, a recipe for an independent verification persona: role, inputs, tool
  permission (no write to source), output (`confirmed`, `refuted`, `not verifiable`), reuse-or-build and an
  inline fallback; specialise by tool (checking the provider's native equivalent first); which mechanism
  (script, hook, skill, agent) and what delegating costs. `sdd-close` step 1 points to it. The kit ships no
  agent file for it.
- Q-04: the `Lens` cell of `audit.md` is the number and the name (a bare number stays valid), and
  `audit-lenses.md` may have a `## Verifiers` section for what the auditor cannot reach; the skill and the
  agent read it, the doctor does not.
- Q-05: the `sdd-audit` agent ships with `model: opus`. `sddkit init` asks whether to keep it or write
  `inherit` (`--audit-model`; without a terminal, `opus`). `doctor` note `audit_agent_model` when an installed
  agent has no `model:` line.

### Changed

- The manifest hash of a managed file leaves out the front matter's `model:` line, so choosing the model is
  never an edit (`managed_file_edited`); `sddkit update` keeps the model a project chose and never adds the
  line to an agent that has none.
- A bare `--docs` writes `Documentation: minimal` instead of `on`.

## [4.11.0] — 2026-12-09

The EDD parser reads real-project formats, and a criterion may follow a fixed grammar.

### Added

- V-01: optional wording `WHEN <condition> THE SYSTEM SHALL <behavior>` (EARS, in English whatever the
  project's language) inside the same `evals.md` line. The ID, the state and `evidence:` do not change,
  prose stays valid, and nothing has to be migrated. The evals template and the `sdd-specify` skill show it.

### Fixed

- V-02: `migrate --edd-source-of-truth` no longer answers `ambiguous` for a project that writes section 5
  as `## 5. Critérios de aceitação` or an `evals.md` line as `E-001 text` (no dash). The heading may be
  English or Portuguese, the separator an em dash, an en dash, a hyphen, a colon or a space, and the
  pointer keeps the project's own heading. `scaffold` and `doctor` read section 5 the same way.

## [4.10.3] — 2026-12-07

With more than a hundred stages, the open ones are at the bottom of the list.

### Added

- `sddkit active <on|off|sync>`, opt-in: one link per open stage in `.sdd/stages/_active/` and the same in
  `.sdd/ACTIVE`, both git-ignored. A view only: stages never move and only links are removed. The choice is
  `features.active_view` in the manifest, so it adds nothing to a session's context.
- Once on, the `post-edit` hook (edits under `.sdd/`), `context` and `session sync` refresh it silently.
- `doctor` note `active_view_recommended` above 100 stages, until the owner decides.

### Changed

- Scans of `.sdd/` (`fix`, `impact`, mojibake, track link checks) skip `stages/_active/`, and stage counts
  skip folders that start with `_`.

## [4.10.2] — In progress

Small fixes from the friction logs of 2026-11-27 and 2026-11-28 (P1, P2 and P5). No new command and no
file of yours rewritten.

### Fixed

- K-14: `sddkit adr init --dry-run` in a session that cannot answer (no terminal, or the input ends) lists
  what it found (decisions, rows without a record) and exits 0. Without a dry run and with no answer
  given, the error names `--answers FILE.json` instead of promising `--resume`.
- K-16: a record `adr init` reconstructs is born with `[unknown: not recorded in the source]` under
  `Consequences`, not the template's guidance; the body of an accepted record is immutable.
- K-17: `fix --weight --dry-run` (and `--slim`) say what the change costs: tables, lines and bytes
  (`lines` and `bytes_added` in `--json`).
- K-18: when `fix` creates `.sdd/.pre-fix-backup/` and Git sees it, it says so and names
  `fix --gitignore`; it still does not edit `.gitignore` by itself.
- K-19: the `cold_file_oversized` hint gives the exact `Settings` line and the kit version that reads it
  (4.9.6). The kit's `USAGE.md` already documents both ceilings.
- K-20: editing `CLAUDE.md`, `AGENTS.md` or a shim folder (`.claude`, `.cursor`, `.kilo`,
  `.github/prompts`) no longer triggers "outside this track's declared footprint" in the `pre-edit`
  hook, nor `track_unclaimed_touch` in `track verify`.

### Not changed

- K-15 (a section 7 field with text after "no ADRs"): kept as "not applicable". A 4.10.0 test fixes that
  reading on purpose, and the project did say it has no ADRs.

## [4.10.1] — In progress

Fixes only: what the 4.10.0 review left for later and what real projects reported on 2026-11-26 and
2026-11-27.

### Fixed

- K-08: an escaped `\|` inside a table cell is part of the cell. Rewriting a decision row no longer
  moves the cells after it, an `audit.md` finding whose Lens or Where holds `\|` is read again, and
  `init --discovery` escapes the `|` of its values; a backslash in one of them (a Windows path) no longer
  aborts the import.
- K-09: `abs_file_links` reports only a `file:///` link with a target, outside Markdown code, and
  `fix --links` applies the same test (it leaves code as written).
- K-10: `mojibake_v1` skips the `?` written as code in Markdown (a regex, a command), and `doctor`
  prints line, column and snippet without `--all` when there are at most 10 hits. The deterministic
  `mojibake_v2` is unchanged.
- K-11: the closing line of `doctor` counts every kind of warning shown, including those printed in
  their own sections; a track warning alone no longer ends in "clean.", and a closed track not yet
  archived is shown as a note.
- K-12: `templates/audit.template.md` had bare `|` inside a table cell, which fails markdownlint
  (MD056) in a project that lints Markdown.
- K-13: an `Active stage` value that starts by saying there is none ("(none)", "nenhuma", a lone dash)
  names no stage, even when the text after it cites stage numbers (`context`, `session sync`, `doctor`).

## [4.10.0] — In progress

Decision records (ADRs) become part of the kit: a folder of their own, a command, a link from the
constitution's decision table, a field that says where they live, doctor checks, and an interview that
rebuilds them for projects that decided things before the folder existed. (The project plan calls this
"stage 12"; the numbers 4.11.0 and 4.12.0 go to the stages that were planned there.)

### Added

- M-01: `.sdd/decisions/ADR-NNN-<slug>.md`, one file per record, with a frontmatter (`id`, `status`,
  `date`, `stage`, `decision`, `supersedes`, `superseded_by`, `implemented_in`, `reconstructed`,
  `source`), the status cycle `proposta → aceita → implementada → substituída | obsoleta`, and the
  managed template `templates/adr.template.md`. `sddkit adr new TITLE` creates the next record
  (`--decision`, `--stage`, `--status`, `--context`, `--alternative`, `--supersedes`, `--dry-run`).
  Numbers come from the lock and the ledger `seq next` uses, so a number is never handed out twice,
  even after its file is deleted; superseding changes only the old record's frontmatter.
- M-02: `sddkit adr index` writes `.sdd/decisions/README.md` from the frontmatter (byte-for-byte the
  same when nothing changed; `--check` exits 1 when it is out of date). Section 3 of the constitution
  template gains a `Record` column that links the decision's record (`adr new --decision` fills it);
  a table without the column keeps being read. `sdd-decide` says when a decision also gets a record.
- M-05: section 7's `Decision records` field is `internal`, `external — <path>` or "not applicable";
  the doctor checks records against section 3, section 7 and the index (`adr_duplicate_id` is an
  error; `adr_status_invalid`, `adr_without_decision`, `decision_row_adr_missing`,
  `adr_implemented_without_ref`, `adr_superseded_without_successor`, `adr_index_stale` and
  `adr_external_path_missing` are warnings; `decisions_dir_missing` is a note). A project that keeps no
  ADRs by choice never gets more than a note.
- M-03: a discovery decision may carry `adr: true`, `context` and `alternatives` (all optional;
  `sdd-discovery/v1` files without them import as before). `init --discovery` writes that decision's
  record with status `proposta`, next to its `proposed` row; `sdd-decide` moves it to `aceita` with the
  row, and `sdd-close` to `implementada`. `discover --check` validates the three fields.
- M-04: `sddkit adr init` rebuilds records for a project that decided things before the folder: an
  interview (or `--answers`, contract `sdd-adr-init/v1`) that links ADRs kept elsewhere, imports a
  folder with one file per ADR, or builds records from the `D-NNN` rows the owner confirms. Every
  record it writes is `reconstructed: true` with a `source:`; what the sources do not say stays marked
  as unknown. It only creates files, copies the constitution first and keeps its line endings,
  resumes (`--resume`), has `--dry-run`, and a second run changes nothing.

### Changed

- `sdd-specify`, `sdd-init`, `sdd-close`, `sdd-document` and `sdd-discover` (and the standalone copy)
  point at `sddkit adr` instead of "follow the project's convention, do not invent a format". The
  managed `.sdd/README.md` is deliberately left as it was: a project whose manifest holds an old hash
  for it would see `managed_file_edited` forever (the IP-018 family), and the skills already carry
  the instructions.
- `init --discovery` writes six cells per decision row (the new `Record` column); the template's
  `Decision records (ADRs)` free-text line became the `Decision records` field.
- `sddkit update` and `sddkit migrate` still never create `.sdd/decisions/` (M-01, M-04); the record is a
  file you own, so `adr new --supersedes` copies the old one to `.sdd/.pre-fix-backup/` and changes only its
  `status:` and `superseded_by:` lines (M-01).
- `adr init` leaves the constitution untouched when the answers build and link nothing, never creates a
  second record for a decision that already has one, and numbers new records after ADR files kept elsewhere (M-04).

## [4.9.6] — In progress

One release for everything planned for 4.9.2 to 4.9.6 (those numbers were skipped on purpose): line
endings fixed at the source, safer writes in tracks and hooks, a doctor that says what it knows, and
a constitution measured by what a session reads.

### Fixed

- F-01: the kit writes LF into projects whatever the package holds. A package built from a Windows
  checkout (`core.autocrlf`) carried CRLF in 44 of 46 `content/` files, and `init`/`update` copied
  those bytes into projects whose `.gitattributes` says `eol=lf`. Text is now written as LF, and the
  repository pins `eol=lf`.
- F-02: `sddkit doctor` notes managed files that are in CRLF (`eol_crlf`); `sddkit fix --eol` also
  covers the managed shims and leaves `.sdd/.pre-fix-backup/` and `.sdd/.pre-migrate-backup/` alone.
  `sddkit fix --eol --manifest` repairs and re-records the hashes in one run.
- TK-01: `track close` no longer cuts a multi-line `State:` or `Last updated:` bullet: the old first
  line moves to a `Previous state:` / `Previous update:` line and the continuation lines stay. A state
  already closed in prose (CLOSED, FECHADA, encerrada) is kept. `--dry-run` prints the diff.
- TK-02: the doctor reads `CLOSED (date) — text` as closed.
- TK-03: `track close --archive` lists the links in `.sdd/` that still point at the old folder; the
  doctor notes them in the live indexes (`track_link_stale`).
- TK-04: `sddkit evaluate` does not count `tracks/_closed/` as a track.
- D-04: the `nested_worktree_copies_ignored` advice follows the stack (Dart: `analyzer.exclude`;
  JavaScript: vitest, eslint, tsconfig; otherwise a generic line) and stops once that config names
  the folder.

### Added

- E-01: `sddkit fix --slim` removes from `constitution.md` the comments that are still exactly the
  bundled template's (opt-in, `--dry-run`, backup, line endings kept). It frees 0 to 1.7 KB on the
  ten real projects.
- E-02: `sddkit doctor --slim` (read-only) prints the bytes of each section, every line over 600
  bytes with the file it belongs in and an instruction for the agent. The kit edits none of it.
- H-05: `sddkit hooks install` and `uninstall` take `--dry-run`; `install` says when the settings
  file is versioned in Git and suggests `--local`.
- D-01: note `weight_column_missing` for a project that runs the audit gate (some `audit.md`) and
  whose stage index has no `Weight` column.
- D-02: `sddkit doctor --all` lists every occurrence of a repeated finding and, for `mojibake_v1`,
  each hit with line, column and snippet.
- D-03: `doctor` and `context` run from a subfolder audit the nearest `.sdd/` above and say which.
- D-05: a session whose branch is already merged into the current one is the note
  `session_branch_merged`, not a warning.
- B-02: optional Settings lines set a project's own ceilings: `- **Constitution max size:** 75 KB`
  and `- **Cold file max size:** 60 KB`.

### Changed

- B-01: `constitution_oversized` (warn) now measures the part a session reads at start (Settings and
  Current state, the cut `sddkit context` makes; limit 8 KiB). A big constitution is a
  `cold_file_oversized` note against 24 KiB (or the project's ceiling), with the hot size, the
  biggest sections and what `fix --slim` would recover. Messages show the limit in use.
- B-03: `long_table_cell` advises by section: a locked decision (3) or history (6) goes to
  `CHANGELOG.md` with a pointer, never to `backlog.md`; a stage-index row (5) goes to `backlog.md`.

## [4.9.1] — In progress

Two blind spots of `sddkit doctor` found by running it on ten real projects.

### Added

- K-06: `sddkit doctor` notes a project whose kit is older than the installed CLI (`kit_behind`),
  naming both versions and pointing to `sddkit update --notes` and `sddkit update --dry-run`. Until
  now only the opposite direction (`cli_older_than_project`) was checked, so a project left on 4.0.0
  under a 4.9.0 CLI came out clean. Always a note: the exit status never changes.

### Fixed

- K-07: with EDD on, a stage closed before the project turned EDD on (a `report.md`, no `evals.md`
  and a `done` row in section 5) gets one note, `edd_closed_without_evals`, instead of
  `edd_missing_evals` and `edd_missing_checklist`, which no weight or fix could silence. An open
  stage, a `done` row without a report, or a stage missing from the index keep the warnings.

## [4.9.0] — In progress

Checks that depended on someone remembering to run a command now run by themselves, through
Claude Code hooks, where the provider has them. The commands stay as they are.

### Added

- H-01: `sddkit track guard FILE` reports which active tracks claim a file (exit 1 when two do), and
  the `pre-edit` hook turns that into an `ask`, so the owner confirms an edit that can collide. It
  never denies.
- H-02: the `post-edit` hook runs `doctor` when a stage `report.md` is written and hands the counts
  to the agent in the same session. Other `.md` files do not trigger it.
- H-03: with the session's track known (`--track`, `SDD_TRACK`, or the branch recorded by
  `track claim --branch`), the same hook warns when the edited file is outside that track's footprint.
- H-04: `sddkit hooks install|uninstall|status` registers and removes the hooks in
  `.claude/settings.json` (or `settings.local.json`) by merging, never overwriting; invalid
  settings are refused and left untouched. Opt-in: `init` and `update` do not register hooks.

## [4.8.2] — In progress

One adjustment found when four projects took 4.8.1 (P2, P3, P4, P7).

### Fixed

- K-05: a kit backup folder that Git already tracks (`.sdd/.pre-migrate-backup/` committed before
  the project ignored it) is no longer reported as `backup_not_ignored`, whose fix
  (`fix --gitignore`) wrote the line but left the folder tracked, so the note came back unchanged.
  `sddkit doctor` now notes `backup_tracked` and names `git rm -r --cached <folder>`. `fix --gitignore`
  asks Git about the rules alone (`check-ignore --no-index`), so it no longer appends the same
  line on every run when the folder is tracked and already listed, and it reports a tracked folder
  as unfixable: the kit never edits your Git index.

## [4.8.1] — In progress

Adjustments found by applying 4.8.0 to the first real project (P1, KNN Warehouse).

### Added

- K-01: `sddkit doctor` notes `backup_not_ignored` when `.sdd/.pre-fix-backup/` or
  `.sdd/.pre-migrate-backup/` exists in a Git repository that does not ignore it, and
  `sddkit fix --gitignore` appends the missing entries (never rewriting the owner's lines).
  4.8.0 introduced the `fix --weight` backup without telling Git to leave it alone.

### Fixed

- K-02: the manifest records the hash of a file's content with every line ending as LF
  (`manifest.hash_file`). The raw bytes were hashed before, so a file the kit wrote in CRLF and
  Git then normalised to LF drifted from the manifest, and `manifest_eol_drift` came back after
  `fix --manifest`. `matches_recorded` still accepts the raw and CRLF forms, so manifests written
  by older kits keep working; `fix --manifest` rewrites them once.
- K-03: `lock_without_audit` skips a stage the constitution or a track has moved to `CLOSING`
  and a stage whose `todo.md` has no open item. The kit cannot tell when a spec was locked, and
  asking for an audit of an implemented spec guards nothing. A `Locked-by-audit:` line that
  disagrees with `audit.md` is still a warning.
- K-04: the accent-loss (v1) detector ignores a `?` followed by `name=` (a URL query string such
  as `/reports?range=2026-13`); `m?s` and `Decis?es` are still reported (P1/IP-013).

## [4.8.0] — In progress

The release that absorbs the planned 4.7.1 (U-02 to U-05) and the spec-lock gate (S-01 to S-05).

### Added

- U-02: `sddkit update` prints the release notes between the installed kit and the bundled
  one (`content/RELEASE-NOTES.md`, one short line per change, a `Manual action:` line
  marked `!` when the project has to do something by hand), also on `--dry-run`.
  `sddkit update --notes` reads them again without touching the project. Motivated by a
  real project that learned what 4.5.0 to 4.7.0 brought only by reading the diff of the skills.
- U-03: `sddkit fix --weight` (opt-in, never part of `--all`) adds an empty `Weight` column
  to the canonical stage table and the provisional queue of the constitution's section 5.
  An empty cell reads as `full`, so no stage changes behaviour. It is idempotent, keeps
  the file's line endings, skips tables inside HTML comments, honours `--dry-run`, and
  keeps an exact copy in `.sdd/.pre-fix-backup/` that the mojibake scan and the EOL repair
  never touch.
- U-05: `sddkit doctor` notes a global Claude Code `sdd` skill that predates the kit
  (`global_skill_stale`); `sddkit update --global-skill` rewrites it from
  `content/shims/claude-global-skill.md` with a backup, and nothing outside the project is
  ever written without that flag. The global skill now says what the project shims say:
  `sddkit` is a binary on PATH, never `npx`/`npm`.
- S-01, S-02: the `sdd-audit` skill (gate checks, verification ledger with `path:line`, 14
  lenses, a two-value verdict, delta rounds after the first, the author's correction rule,
  premises with proof, a self-audit mode for hosts without subagents), the
  `audit.template.md` per-stage record, and a read-only Claude Code subagent
  `.claude/agents/sdd-audit.md`, installed by `init`, `migrate` and `update` only where no
  file exists (an agent of the owner's own is never overwritten and never recorded in the
  manifest). Project lenses and the paths that force a full audit live in
  `.sdd/audit-lenses.md`, a file the project owns.
- S-03: a `Locked-by-audit:` line in the spec header records the round that locked it;
  `sdd-close` copies the numbers into the report. For stages still open, `sddkit doctor`
  notes a locked `full` stage without the line (`lock_without_audit`) and warns when the
  line disagrees with `audit.md` (`lock_audit_mismatch`).
- S-04: the stage weight decides the review. `light` keeps the basic review; `full` (or an
  empty cell) needs the audit; a path under `## Triggers` in `audit-lenses.md` forces
  `full`, and `sddkit doctor` warns when a `light` stage's `Touches` reaches one
  (`light_hits_audit_trigger`).
- S-05: an optional "To measure before implementing" subsection in section 6 of the spec
  template, for premises about systems the files cannot show.

### Changed

- U-04: `sdd-roadmap` replaces "more than one module" with five conditions that can be
  checked against files before a stage is `light`; `sdd-specify` sends a stage back to `full`
  when one stops holding; `sdd-close` re-weighs the rest of the queue before promoting.
- `sdd-specify` step 6 follows the weight (see S-03/S-04). The kit README counts five
  cross-cutting utilities and every provider shim names `sdd-audit`.
- The test suite isolates `Path.home()`, so it never reads or writes a developer's real
  `~/.claude`.

## [4.7.0] — In progress

### Added

- W-01: an optional `Weight` column in the stage index (section 5), in the canonical
  table and in the Provisional queue. Empty or `full` is the default; `light:
  <one-sentence reason>` marks a trivial stage (a typo, a copy tweak, a
  configuration flip). `Peso`, `leve` and `completo` are accepted as aliases, and
  anything unrecognized, including a misspelling, reads as `full`, so a typo never
  relaxes a rule. A constitution without the column behaves exactly as before.
  `sdd-roadmap` decides the weight when it enqueues a stage and requires the
  reason, `sdd-specify` lets a light stage have a short spec (never without
  acceptance criteria), `sdd-close` carries the column when it promotes a stage,
  and `sddkit doctor` reports `weight_light_without_reason` for a `light` without
  its reason.
- W-02: with Eval Driven Development on, the doctor reads each stage's weight. A
  closed `light` stage no longer gets `edd_missing_checklist` when its `report.md`
  already covers every `E-NNN` of `evals.md`; `sdd-specify` and `sdd-close` say the
  same (one or two criteria, evidence in the report, no separate `checklist.md`).
  The floor does not move: `evals.md` is still required (`edd_missing_evals`) and
  every criterion still needs evidence (`edd_eval_uncovered`). A `full` stage is
  checked exactly as before.

### Fixed

- W-02: a closed stage whose `evals.md` has no criterion id at all passed the EDD
  checks silently, since there was nothing to find uncovered. The doctor now
  reports `edd_no_criteria` for it, for any weight. Any `E1`, `E-01` or `E-001`
  style id counts as a criterion, because a real project numbers them `E1`..`E7`.

## [4.6.0] — In progress

### Added

- G-03: `sdd-decide` names 2-3 perspectives (architecture, UX, security; the set
  varies by category) and gives each option from each one before asking the owner
  to choose. Only for a structural decision with no obvious answer, never for
  every question.
- G-04: `sdd-decide` and `sdd-discover` suggest a bounded web search before a
  design/UI or architecture decision: at most 2 queries, stop at 2-3 concrete
  references, a generic query that never copies text from the owner's project, the
  result as input and not as the answer. Without a search tool the skill asks the
  owner for references or records the gap, and never blocks.
- G-05: `sdd-discover` branches 2-3 plausible interpretations, each with its
  trade-off, before asking about a structural point with no obvious answer or an
  open question that blocks the gate.

### Changed

- G-01: design system / cross-cutting UI conventions (light/dark theme,
  component library, breakpoints, accessibility baseline) is now a structural
  category in `sdd-decide`. `sdd-discover` carries the same checklist, and a test
  compares the categories across `sdd-decide`, `sdd-discover` and the standalone
  copy so they cannot drift apart. Motivated by a real project whose theme
  requirement, never treated as structural, cost nine correction stages.
- G-02: `sddkit init --discovery` no longer jumps to `SPECIFYING`. The project
  starts in `DECIDING` and the decisions imported into section 3 read
  `proposed (agreed <date>)` in the `Locked on` column, because nobody had run
  the gate's cold self-audit on them. `sdd-decide` has a section for this case:
  run only the audit (not the interview again), ask only about gaps and blocking
  questions, replace each `proposed` marker with the lock date, then go straight
  to `SPECIFYING` since the stage index already exists. Projects created before
  4.6.0 are not touched by `sddkit update`.

## [4.5.0] — In progress

### Changed

- N-01: the executable is now `sddkit`, a second entry point of the same
  program. The name `sdd` collided with an npm package (`npx sdd` ran third
  party code in a real project), and `sddkit` is free on npm and PyPI. The
  distribution is still called `sdd-cli`; the project folder is still `.sdd/`.
- N-02: `sdd` stays installed as a deprecated alias. Started under that name it
  prints one warning line on stderr and runs normally; stdout and `--json` are
  identical under both names, and `python -m sdd_cli` and the new name print
  nothing extra. It is removed in v5, together with `sdd docs`.
- N-03: every command the kit teaches now reads `sddkit <command>`: the provider
  shims, the installed `.sdd/README.md`, the skills and templates, the manual,
  `--help` examples, CLI messages, the repository READMEs and the install
  guides. The "never `npx`/`npm`" sentence names `sddkit`, and the manual and the
  installed README say `sdd` is a deprecated alias. `sddkit update` refreshes
  the managed files; what the project owns (`CLAUDE.md`, agent permissions such
  as `Bash(sdd ...)`) is not touched and keeps working through the alias. A test
  reads the real subcommands from the parser and fails if any managed file or
  help text teaches the old spelling again.

## [4.4.0] — In progress

### Added

- C-01: `sdd proposals collect [PROJECT...] [--scan ROOT]` gathers the
  improvement proposals each project keeps in `.sdd/improvement-proposals.md`
  into one local inbox, one file per `## IP-NNN` entry, named
  `<project>-IP-NNN.md`. Entry ids restart at `IP-001` in every project, so an
  entry is identified by (project, id); the content hash only tells an edited
  entry from an unchanged one. A changed entry is updated, an unchanged one is
  left alone and one that vanished from its source is kept. An entry ends at
  the next `##` heading of any kind, so `## Resolvidas` and `## Como registrar`
  never leak into it. The inbox is the user data folder (resolved with the
  standard library only; the kit still has no dependencies) or
  `SDD_PROPOSALS_INBOX`. Nothing is ever written to the projects.
- C-02: `sdd proposals list [--all]` and `sdd proposals show <project>-IP-NNN`
  read the inbox. `list` hides proposals already absorbed by the kit unless
  `--all` is given; the status is read by its leading keyword, not a closed list.
- C-03: `sdd proposals send --via file|url|issue` packages proposals for the
  kit maintainer following the sections of `kit-evaluation.template.md`.
  `file` writes a Markdown package and sends nothing; `url` shows the exact
  text, asks, then opens a pre-filled issue in the browser; `issue` creates it
  with `gh` and, when `gh` is missing, not logged in or failing, says why and
  writes the file instead. `--snapshot` appends a `sdd evaluate --write`
  snapshot.
- C-04: each project gets an anonymous code (`P1`, `P2`...) on first collect,
  kept only in the inbox; the package uses it instead of the folder name. Before
  anything leaves, `send` scans the text for e-mails, absolute system paths,
  secret-looking words and the real project names, and asks about every hit
  separately; `--yes` never skips those questions and an unanswered prompt
  counts as no. The scan is a heuristic, not a guarantee.
- C-05: `collect` prints an informational note, and `--json` a `note` field, for
  a project that has `.sdd/` but no `improvement-proposals.md`. The file name is
  exact: a misspelt one (`improvements-proposals.md`) is reported, not guessed.

## [4.3.2] — In progress

### Fixed

- U-01: a hand-edited managed file no longer disappears from view after the
  first `sdd update`. The update keeps such a file and says so once, then
  records the new `kit_version`; the next run stopped at "Already up to date"
  and `sdd doctor` said clean, while skills already cited a README section the
  old copy did not have (seen in `antologias_bilo_app`). Now `sdd update` on an
  up-to-date project lists the managed files that differ from the kit, and
  `sdd doctor` reports `managed_file_edited` (file differs from both the
  manifest and the bundled kit) and `readme_anchor_missing` (a skill or
  template cites "Who rules when artifacts disagree" but `.sdd/README.md`
  lacks it). Nothing is written to the project.

## [4.3.1] — In progress

### Added

- M-06: the kit says, once, who rules when documentation, a locked decision
  and the code disagree. The new section "Who rules when artifacts disagree"
  in the installed `.sdd/README.md` classifies the divergence — intent (the
  code obeys the decision), observable reality (the documentation follows the
  code) or refuted premise (the evidence reopens the decision through an
  excursion to `DECIDING`) — under the rule "decisions descend, evidence
  rises". `sdd-close` step 12 and the `report.md` template (§7) ask for the
  class of each divergence found, and `sdd-document` states that
  documentation never outranks a locked decision. The table exists only in the
  README; the other three files cite it by heading so there is no second copy
  to drift. Text only: nothing in an existing project changes except the
  managed files `sdd update` already refreshes.

## [4.3.0] — In progress

### Fixed

- R3-01: every provider shim, the installed `.sdd/README.md` and the kit's own
  README now say that `sdd` is a Python binary already on PATH and must never
  be invoked through `npx`/`npm`, with the `where sdd`/`which sdd` fallback —
  all with the exact same core wording, so none can drift from the others.
  `sdd context` and `sdd doctor` also print the path of the running
  executable. The command name is now a single `CLI_NAME` constant (used by
  `prog=`/`--version`), so the planned rename (stage 4.5.0) touches one line.
- R3-06: the dashboard's missing-dependency message now names the exact
  Python interpreter (`sys.executable`) running `sdd`, since a manual
  `import rich` check can pass in a different interpreter than the one the
  command actually uses. The manual's `--ui` option list (`static`,
  `interactive`, `plain`, `web`, with `rich`/`textual` as deprecated
  aliases) was reverified against `cli.py` and is already correct — no
  change needed there.
- R3-04: the `backlog_orphan`/`queue_row_without_section` doctor findings now
  name the format the detector actually parses — a Provisional-queue table
  row with a literal `Slug` column, not a bullet list or a bare
  `backlog.md#slug` link. `backlog.template.md` and the `sdd-roadmap` skill
  carry the same concrete example row.
- R3-05: `sdd-specify`, `sdd-implement` and `sdd-close` each gained a short
  "Markdown hygiene" checklist (blank lines around headings/lists/fences, a
  language on every fence, a heading instead of bold text) — the templates
  were already correct; the drift was in what agents typed into them
  afterward. Deliberately no line-length rule: evaluated projects disagree
  on it.

- R3-03: `nested_worktree_copies` now checks `git check-ignore` first. Once
  Git already ignores the worktree folder, the doctor downgrades to the note
  `nested_worktree_copies_ignored` and names the real remaining gap —
  Vitest/ESLint/tsc still scan the folder by path, which `.gitignore` cannot
  stop — instead of repeating the same WARN forever. Degrades to the
  pre-existing WARN whenever Git's answer cannot be determined (no `git` on
  PATH, not a repository).

- R3-02: `sdd track close <slug>` (with `--archive`) gives a track a real
  end: refuses unless every local stage is incorporated and no claim
  remains, marks `state.md` CLOSED, and drops its row from `### Active
  tracks` under the same lock `incorporate` uses — automating what the
  `sdd-reconcile` narrative used to leave to memory. `--archive` moves the
  folder to `.sdd/tracks/_closed/<slug>`. `sdd doctor` gains the note
  `track_closed_in_place` for a closed track still sitting outside
  `_closed/`, where it used to be silent (indistinguishable from an open
  one without opening every `state.md`).

- R3-07: `sdd doctor` now warns (`tracks_setting_missing`) when a project has
  real track activity — an `Active tracks` row, or any `tracks/*/state.md`
  on disk — but no explicit `**Parallel tracks:**` line in `Settings` at
  all. `feature_mismatch` only compares values when the line already
  exists; this catches the line being absent, which is what let P2/IP-010
  turn concurrency on just to unblock a skill check for a track that had
  none. **Design note for the owner:** implemented the plan's cheaper
  alternative (one boolean, validated) rather than splitting "coordinates
  claims between agents" from "groups sequential local stages" into two
  separate questions — the bigger split stays open if this proves
  insufficient.

- `track_closed_in_place` printed its own code as the message
  (`track_closed_in_place: track_closed_in_place`, no fix hint) because
  `_findings.py` had no entry for it. Found while running `sdd doctor` on a
  real project copy for the gate check; it has no R3 item.

## [4.2.2] — In progress

### Fixed

- R2-01: `sdd migrate` previews the non-table roadmap content at risk and backs
  up the original roadmap. Migration and reconciliation instructions require
  a full diff and explicit approval before removing unique narrative, block
  groupings or custom columns.
- R2-02: track and stage-index detectors recognize the kit's English and
  Portuguese headings. The doctor recognizes `ENCERRADA` in track state and
  treats an explicit "nenhuma trilha aberta hoje" row as an empty active list.
- R2-03: `track incorporate` validates the section 5 stage and slug columns
  before moving files, recognizes localized column names and refuses an
  unrecognized table. `track verify` allows a claimless track with no
  unclaimed external changes and names the file needing a claim otherwise.
- R2-04: `sdd migrate` lists files the manifest records as `manual` on their own line
  ("kept in place, not replaced") instead of announcing them as replaced. The safety copy
  is still made.
- R2-05: the installed `.sdd/README.md` title no longer carries a hard-coded kit version.
  `.migration-todo.md` opens with `<from> -> <to>` and names the tasks it omits.
- R2-06: `sdd doctor` reports the note `migration_todo_pending` while
  `.sdd/.migration-todo.md` exists.
- R2-07: `sdd` reconfigures `stdout` and `stderr` to UTF-8 (`errors="replace"`) at start-up, so
  the em dash and `§` no longer come out as `?` or `\ufffd` when output is piped on Windows.
- `sdd migrate --dry-run --fix-mojibake` no longer repairs the files: it reports how many
  spans it would repair and writes nothing, as the "DRY RUN -- nothing written" line says.
  Found while running the gate checks; it has no R2 item.

## [4.2.1] — Unreleased

### Added

- `sdd discover` explains the discovery flow and prints where the `sdd-discover` skill
  file lives (this project's copy and the installed kit's), so it can be handed to any AI
  provider. `sdd discover --check FILE` validates a `sdd-discovery/v1` file and prints its
  summary without writing; `--against PROJECT` also compares the planned stage slugs with
  the project's canonical index and provisional queue (missing / not covered).

- `sdd update` now refreshes the provider shims (`.claude/commands/sdd.md`, `AGENTS.md`, ...) that
  are still as recorded in the manifest; an edited shim is preserved. Before, a shim change reached
  existing projects only through `sdd migrate` or `sdd init --force`.
- `sdd doctor` reports `manifest_eol_drift` (note) when managed files differ from the manifest only
  by line endings, and `sdd fix --manifest` re-records those hashes (part of `--all`).
- A track parked on purpose can be marked `on hold` / `em espera` in its `Active tracks` row; the
  doctor no longer reports it as `track_not_started`.

### Fixed

- `sdd update` (and `migrate`'s hand-edit detection) compared raw file hashes, so a project whose
  files had their line endings rewritten by Git or an editor (CRLF <-> LF) saw every managed file
  as "hand-edited" and refused to refresh it. Hashes now match ignoring line endings; a real edit
  still counts. Found on a real project: 19 of 26 managed files were being preserved.

### Changed

- The `sdd-discover` skill first explains the choices the owner must make at install time
  (estimates/schedule, parallel tracks, documentation, EDD, language, AI providers, dashboard
  renderer), recommends for the project and records the answers in `discovery.md` and `features`.
- Every provider shim and the kit README list `sdd-discover` as a cross-cutting utility, so
  an agent inside an existing project knows it can re-check the scope. Before, the skill was
  installed but nothing pointed to it.

## [4.2.0] — Unreleased

### Added

- `sdd-discover` produces reviewed `discovery.md` and versioned
  `sdd-discovery/v1` JSON. `sdd init PATH --discovery FILE.json` validates,
  previews and confirms that import before it bootstraps project artifacts.
- `sdd migrate --edd-source-of-truth` is an explicit, previewable and
  idempotent EDD conversion. Ambiguous stages are reported without writes.

- `sdd dashboard --ui web [--out FILE]` writes a self-contained, read-only HTML
  snapshot (default `.sdd/dashboard.html`; no server, no dependencies) built from
  the same data as the other renderers; re-run it to refresh.
- `sdd document` asks directly whether money, health or regulation are involved; the
  answer sets the recommended depth and beats the vocabulary guess (which remains the
  fallback for `--answers` runs).
- Migration coverage for historical formats: v1 (no manifest, accent-loss `?`) and v2
  (double-encoded UTF-8) projects are exercised end to end in the test suite.

### Fixed

- `sdd migrate --dry-run` announced the removal of any `AGENTS.md`, even a real,
  hand-written one; the real run only removed byte-identical kit shims. Preview
  and run now share one check (`_stale_shims`) and list only files that would go.

### Changed

- EDD templates reference `evals.md` as the authoritative E-NNN criteria list;
  report evidence uses the same identifiers.

All notable changes to the sdd-cli kit. Versions follow a pragmatic
`MAJOR.MINOR.PATCH`: breaking changes bump MAJOR, additive changes bump MINOR,
small additive content changes and fixes bump PATCH. Any `estimates.md`
produced by an older version remains valid — the templates are additive.

## [4.1.0] — Unreleased

Driven by two real projects (one on kit 3.3.0 with 102 stages, one on
kit 4.0.0) and their improvement proposals. Minor release: additive, nothing in the
CLI or the manifest format breaks; `sdd update` (from 4.0.0) or
`sdd migrate --to v4` (from v2/v3) brings a project up to date.

### Added

- **Smaller sessions.** `sdd context [--budget] [--json]` prints only Settings and
  Current state, the active stage's files and what each file costs (hot vs cold).
  Shims and the kit README now say: read the constitution *through `## 1.`*, load
  `sdd-track` only when tracks are on, keep `roadmap.md`, `estimates.md`,
  `CHANGELOG.md` and inactive `tracks/*/state.md` cold. On the larger project the
  startup read drops from ~25k to ~5k estimated tokens; on the smaller one from ~12k to ~4.7k.
  Section 5 rows carry no per-row links (paths are conventional) and stay under
  200 bytes; narrative belongs in `CHANGELOG.md`, not in sections 5 or 6.
- **Parallel tracks are checked, not trusted.** Stages in different tracks must be
  unable to affect each other. `sdd track claim|check|verify|incorporate` declares
  each track's footprint (paths, shared sequences, exclusive runtime resources),
  fails on overlap, compares real Git changes with the claims and moves a closed
  stage into the queue **atomically** (file lock, next free number).
  `sdd seq next <name>` hands out shared numbers (database migrations) once;
  sequences are declared in the constitution. `doctor` reports `track_overlap`,
  `sequence_duplicate`, `session_branch_mismatch`, a linked git worktree and nested
  agent worktree copies (Kilo creates full copies with their own stale `.sdd/`);
  `sdd fix --gitignore` ignores them. `sdd-track` is rewritten around this.
- **`sdd document`** — documentation as an active tool. It interviews the user (depth
  recommended from the real project, audience, where files live — outside `.sdd/`
  and even outside the project after confirmation — document list, numbering and
  header conventions, which stages refresh each document, existing docs to adopt),
  is resumable (`--resume`), accepts `--answers FILE` for agents and writes
  `.sdd/documentation.json`. `sdd init --docs` offers it.
- **Eval Driven Development and backlog in the skills.** `evals.md` is the single
  source of a stage's criteria; `[-]` (not applicable) and `[!]` (evaluated, not
  met) count as resolved; mid-stage evals get the next `E-NNN`; `backlog.md` is a
  first-class artifact (one section per provisional stage); a frozen-scope gate and
  an `Origin` field in the spec; an optional cross-cutting checklist; a credentials
  audit when adopting the kit on an existing project. The README lists the
  artifacts. New `doctor` findings: `edd_eval_uncovered`,
  `edd_milestone_without_evaluation`, `milestone_not_contiguous`, `backlog_orphan`,
  `queue_row_without_section`.
- **Sturdier diagnostics.** Findings for an oversized constitution, duplicate
  section headings, over-long table rows, absolute `file:///` links,
  constitution/manifest feature drift, unmanaged provider shims and a CLI older than
  its project. `sdd fix --links` writes links relative to `.sdd/`; `--features`
  syncs the manifest from the constitution.
- **`sdd dashboard`** has real views (overview and health, constitution sizes, stages
  and tracks, EDD gaps, findings with their fix, session) in `static` (one panel,
  built on `rich`), `interactive` (a live TUI, built on `textual`) or `plain` (no
  dependencies) form. `--ui plain` needs no extras; a missing extra is an explained
  error and `interactive` without a terminal refuses instead of hanging. The
  renderers are named by what they do rather than by the library behind them —
  `rich`/`textual` still work as deprecated aliases for `static`/`interactive` (a
  real user found the library-named flags misleading: `rich` sounded like the more
  capable, interactive one).
- Tests for `init`, `migrate`, `update` and `main`; headless dashboard tests; a CI job
  that installs the dashboard extras and fails on any skipped dashboard test.

### Changed

- **`sdd doctor` (human mode) lists every finding**, grouped by code with the command
  that fixes it, and exits non-zero on any error. It used to print "clean." while
  `--json` listed problems.
- **`--help` and the manual are complete.** Every command and subcommand has a
  description and runnable examples; `USAGE.md` documents all commands, the doctor
  codes and exit codes; `sdd manual` is the name of the manual and `sdd docs` a
  deprecated alias (removed in v5). INSTALL (en, pt-BR, es) requires Python 3.12 and
  shows the dashboard extras.
- The v1 language heuristic scores language-specific markers case-insensitively.
- Ruff rules are pinned in `pyproject.toml` so a new ruff release cannot turn CI red.

### Fixed

- `sdd context` no longer fails when `Active stage` is prose (`Etapa 091 (`slug`) ...`).
- Concluded tracks (dropped from `Active tracks`) are no longer reported as
  `track_not_started`; a dead track scanner that referenced an undefined constant
  (`NameError` since 3.2.0) was removed.
- The Kilo shim's opening sentence had become a heading.
- `sdd docs --md`/`sdd manual --md` with no `FILE` now write `.sdd/SDD-USAGE.md`
  instead of dropping `SDD-USAGE.md` in the project root (it was the one command
  that didn't scope itself to `.sdd/`, and the loose file showed up untracked in
  every `git status`). Falls back to `./SDD-USAGE.md` outside a project. The
  success message now prints the resolved path, and `sdd docs -h` states the v5
  removal itself instead of only the full manual.

### Deferred

Not in this release, recorded with the reason and the trigger to resume in the
maintainer's notes (`ADIADOS-SDD-CLI.md`): a `sdd-discover` phase, splitting the
kit README into a session card plus reference, a live edit guard for tracks (hook),
an opt-in worktree mode, `sdd ws doctor`, a type-checker, per-major migrator matrix,
and the package-distribution decision (PyPI or npm).

## [4.0.0] — 2026-09-15

### Added

- Structured sessions (`sdd session`), JSON diagnostics (`sdd doctor --json`),
  `sdd fix`, optional dashboard, EDD templates, stage scaffolding
  (`sdd scaffold`), local dependencies (`sdd deps`), decision impact
  (`sdd impact`) and a health score (`sdd health`).
- Major migration support from v2/v3 (`sdd migrate --to v4`,
  `sdd update --major`) with safer provider refresh.

### Changed

- The package requires Python 3.12 (PEP 701 f-strings); dashboard
  dependencies are extras.

## [3.3.0] — 2026-08-31

### Added
- **Kilo Code provider.** New `kilo` entry in `providers.py`, with its own
  content shim (`content/shims/kilo.md`, same `/sdd` trigger pattern as the
  other providers). The stale-shim cleanup in `sdd migrate` was generalized
  from a single hardcoded case (`AGENTS.md`/`generic`) into a loop that
  covers any registered provider, `kilo` included.
- **Provisional queue for stage numbering.** Mitigates the letter-suffix
  convention (`010-A`): future stages not yet up for specification are now
  recorded by slug alone, with no canonical `NNN`, in a new "Provisional
  queue" subsection of §5. A stage only receives its canonical number at
  **promotion** — normally when `sdd-close` points to the next stage, or
  sooner if the user deliberately fast-tracks an independent one. This
  removes the need for renumbering or letter suffixes to advance an
  independent stage, or to insert one ahead of another that has no number
  yet. The letter suffix stays reserved for inserting **among
  already-canonical stages**: an urgent stage next to one already `in
  progress`, or a late adjustment right before a stage that just turned
  canonical. The canonical-number pool is explicitly shared with parallel
  tracks: a promoted solo stage and an incorporated track stage draw from
  the same "next free `NNN`", assigned strictly in the order stages actually
  finish — never in planning order. A whole future track can also sit in the
  Provisional queue as a `track candidate` row until it is actually opened
  via `sdd-track`. Touches `README.md`, `constitution.md` (§5),
  `roadmap.md` + `templates/roadmap.template.md`, and the `sdd-roadmap`,
  `sdd-close`, `sdd-track` skills.
- **Parallel tracks become an opt-in feature.** Follows the same pattern as
  `Estimation tracking`/`Documentation`: a new `--tracks` flag and
  interactive prompt in `sdd init`, a `Parallel tracks` line in the
  constitution's `## Settings` (off by default), and a matching feature gate
  in the `sdd-track` skill (refuses to open a track when the setting is
  off). Lets projects that want a simpler flow skip tracks entirely.

## [3.2.1] — 2026-08-27

### Changed
- **Tracks isolate the index, not the build — made explicit.** The parallel
  tracks feature (3.2.0) isolates each track's `.sdd/` scratch area, but two
  tracks still share one working tree, build, runtime and device. That
  boundary was never stated, so a **stability-sensitive stage** (manual/
  on-device QA, a release build, e2e, benchmarking — anything accepted by
  *running the app*) could be opened as a parallel sibling of a track that
  mutates shared code, and then get blocked by that track leaving the build
  red. `sdd-track` now spells out what tracks do and do not isolate, and
  classifies such stages.
- **Parallelization test in `sdd-roadmap` corrected.** "Independent slices of
  work" now explicitly means independent in **data/order AND in the shared
  build/runtime/device** — not just data/order. A stability-sensitive stage
  is planned as a *sequenced* stage, never a parallel sibling of a mutating
  track.
- **`Depends on` (§5) documented for both reasons.** The existing join-stage
  column now also carries stability sequencing: a stage may depend on tracks
  because it needs their *result* or because it needs the shared build
  *stable*. Same MUST-NOT-start enforcement in `sdd-specify`/`sdd-implement`,
  no new mechanism.
- **Opening a track gained a stability check** (`sdd-track` step 1): before
  forking, confirm no candidate track's stage needs a stable build while a
  sibling mutates shared code in the same window — if it does, sequence it
  instead of parallelizing it.
- **`track-state.template.md`** gained "Mutates shared code / build" and
  "Needs build stability" fields so the collision is declared up front.

## [3.2.0] — 2026-08-17

### Added
- **Parallel tracks** — two or more stages can now be worked at the same
  time by separate agent sessions, without git worktrees (not every project
  using this kit is under version control). Governed by the new
  `sdd-track` skill (a third cross-cutting utility, alongside
  `sdd-reconcile`/`sdd-document`). Each track gets its own scratch area
  (`.sdd/tracks/<slug>/state.md` + `.sdd/tracks/<slug>/stages/` with local
  numbering) that only its own agent session writes to; `constitution.md
  §5` stays the single canonical index — a track's stages are only
  appended there (moved into the shared `stages/` queue) at incorporation,
  never a second permanent index. `sdd init` now scaffolds an empty
  `.sdd/tracks/` alongside `.sdd/stages/`.
- **Fork/join** — a stage in §5 can declare (`Depends on` column) that it
  must wait for one or more tracks to finish before starting. `sdd-roadmap`
  declares the dependency when the plan is drawn; `sdd-specify` and
  `sdd-implement` both refuse to start a join stage while a listed track is
  still open. This composes: the queue can fork into tracks and join back
  to sequential as many times as the roadmap needs.
- **Track hygiene checks** in `sdd doctor` / `sdd-reconcile` — an opened
  track with no stage ever started, a track idle 14+ days with unfinished
  stages, or a completed stage still sitting under `tracks/<slug>/stages/`
  instead of being incorporated. Report-only, never blocking; produces zero
  output for a project that has never opened a track.

### Changed
- `sdd-close` (step 5) and `sdd-reconcile` (steps 1-3) gained conditional
  notes for the tracked-stage case: incorporation (move + append to §5)
  replaces a plain index update, and `roadmap.md` regeneration is
  deliberately deferred from per-track close to `sdd-reconcile`'s single
  pass, so two tracks incorporating around the same time never race on
  that file. The untracked path (stages living directly under `stages/`,
  with or without the existing out-of-order letter suffix) is unaffected.
- `constitution.md`'s `## Current state` gained an optional `### Active
  tracks` sub-table, only present once a track is opened — a project that
  never opens one keeps the exact same `Current state` shape as before.

## [3.1.0] — 2026-08-17

### Added
- **`sdd update`** — new command for syncing patch/minor kit changes within
  the same major version, as an alternative to `sdd migrate` for small
  bumps. Unlike `migrate` (which always does a full `.sdd/skills/` +
  `.sdd/templates/` wipe and recopy), `update` diffs each managed file's
  old-bundled vs. new-bundled content and only touches files that actually
  changed: hand-edited files are detected and preserved (backed up under
  `.sdd/.pre-migrate-backup/<timestamp>/`, never silently overwritten),
  files removed upstream are flagged rather than deleted, and files added
  upstream (e.g. a new template) are copied in. Requires an existing
  `.sdd/.sdd-manifest.json` as a diff baseline — legacy v1 projects should
  run `sdd migrate --to v2` first. Refuses to run across a major-version
  boundary, pointing at `sdd migrate --to vN` instead. Supports `--dry-run`.
- `manifest.parse_version()` — small stdlib-only semver tuple parser/compare
  used by `sdd update` to decide major vs. minor/patch (no new dependency).
- `tests/test_update.py` — first automated test coverage for the
  upgrade-path commands (`migrate` had none); also adds a regression guard
  asserting `pyproject.toml`'s version and `content/VERSION` never drift
  apart again (this exact drift happened once before, see 3.0.1).

## [3.0.2] — 2026-08-11

### Added
- **`templates/estimates.template.md`** — canonical living-estimate template.
  Until v3.0.1 the skills (`sdd-roadmap` step 5, `sdd-close` step 10) referenced
  `estimates.md` but no template existed; each project built its own. Now the
  kit ships the structure: per-stage projection (by effort block), accumulated
  closed, pending, calendar projection, and three forecast tables —
  **final conclusion**, **per-block** and **intermediate milestones**.
- **Per-block forecast** in the estimates template — granular intermediate
  between per-stage and final-conclusion. Chained in roadmap order; each block
  starts at the previous block's realistic end, so the last block's realistic
  date matches the final-conclusion realistic date. Recalculated in the same
  pass as the final conclusion.

### Changed
- **`sdd-roadmap` step 5** now points to `templates/estimates.template.md` and
  seeds the two forecast tables for `sdd-close`/`sdd-reconcile` to keep alive.
- **`sdd-close` step 10** spells out the recalculation (cadence, per-block sum,
  chaining, milestone migration) and makes explicit that both forecast tables
  are overwritten on every close — one close, one recalc; no stale forecasts.

### Fixed
- None.

## [3.0.1]

- Maintenance release. `content/VERSION` marker aligned with `pyproject.toml`.

## [3.0.0]

- Kit v3 baseline (skills, templates, constitution settings, language-aware
  generation, mojibake tooling, `sdd doctor`).
