# sdd-cli

Scaffolding for **Spec-Driven Development (SDD)** with AI coding agents.

`sdd-cli` installs a small, IDE-agnostic methodology kit into a project (a `.sdd/` folder) and
a thin shim for your agent (Claude Code, Copilot, Cursor, Codex, Gemini CLI and more). The
agent then works through a state machine — decide, roadmap, specify, implement, close — where
the **constitution** and the **stage specs** are the source of truth and the disk is the
ground truth. The CLI itself is deliberately dumb: it copies files, records a manifest and
audits the result. All the reasoning lives in skills that run inside your agent.

[Português (Brasil)](README.pt-BR.md)

## Quick start

Requires **Python 3.12 or newer**. Not an npm package: install it with `pipx` or `uv`.

```bash
pipx install git+https://github.com/MarioHBS/Protocolo-SDD.git   # latest version (main)
# or pin a release:
pipx install git+https://github.com/MarioHBS/Protocolo-SDD.git@v4.2.1

cd your-project
sddkit init            # choose language and AI providers
sddkit doctor          # audit the result
sddkit manual          # full manual
```

The command is `sddkit` (since 4.5.0). The former name `sdd` is still installed as a deprecated
alias that prints one warning line on stderr and will be removed in v5.

Per-OS guides (Windows, macOS, Linux × pipx, uv) are in [docs/install/](docs/install/):
[English](docs/install/INSTALL.en.md) ·
[Português](docs/install/INSTALL.pt-BR.md) ·
[Español](docs/install/INSTALL.es.md).

Optional dashboard dependencies (`rich`, `textual`):
`pipx install "sdd-cli[dashboard] @ git+https://github.com/MarioHBS/Protocolo-SDD.git"`
(or `pipx install ".[dashboard]"` from a clone).

## What it manages, and what it leaves alone

| Managed by the kit (replaced on `update`/`migrate`) | Yours (never overwritten) |
|-----------------------------------------------------|----------------------------|
| `.sdd/README.md`, `.sdd/skills/`, `.sdd/templates/`, provider shims | `.sdd/constitution.md`, `.sdd/roadmap.md`, `.sdd/stages/`, `.sdd/CHANGELOG.md` (your project's history, not the kit's) |

Edits to managed files are detected through the manifest and backed up before replacement.
Skill instructions are in English (reliability across agents); your artifacts use the
language chosen at `init`.

## Commands

| Purpose | Commands |
|---------|----------|
| Set up | `init`, `discover`, `providers`, `update`, `migrate` |
| Diagnose | `doctor`, `fix`, `health`, `context`, `evaluate` |
| Work | `session`, `scaffold`, `track`, `seq`, `deps`, `impact` |
| Document | `document`, `adr`, `skills`, `manual` |
| Observe | `dashboard` |

Run `sddkit <command> --help` for details, or `sddkit manual` for everything. For a project that
does not exist yet, the `sdd-discover` skill produces a reviewed `discovery.md` plus a
`discovery.json` that `sddkit init PATH --discovery discovery.json` imports.

## Skills

The method lives in skills: one file each under `.sdd/skills/`, loaded by your agent from the
project's state. `sddkit skills` lists them with a one-line summary, marks the one for the
current state and shows which are off in the project (read-only).

Six are the **phases** of the state machine (`INITIALIZING -> DECIDING -> ROADMAP -> SPECIFYING ->
IMPLEMENTING -> CLOSING`, repeating per stage):

| Skill | State | What it does |
|---|---|---|
| `sdd-init` | INITIALIZING | Starts a project: ingests your description or TODO file and bootstraps `.sdd/` |
| `sdd-decide` | DECIDING | The gate: asks the right questions and locks the structural decisions before any code |
| `sdd-roadmap` | ROADMAP | Splits the project into stages and fills the canonical stage index |
| `sdd-specify` | SPECIFYING | Writes the self-contained spec and detailed todo of one stage; audits it before locking |
| `sdd-implement` | IMPLEMENTING | Builds the stage from the spec, keeping `todo.md` honest while the work happens |
| `sdd-close` | CLOSING | Verifies the stage against ground truth, writes the report, points to the next stage |

Six are **cross-cutting** and valid in any state:

| Skill | What it does |
|---|---|
| `sdd-audit` | Cold audit of a spec before it is locked (full stages), recorded in `audit.md` |
| `sdd-discover` | Pre-project interview that writes `discovery.md` and the `discovery.json` that `init` imports |
| `sdd-document` | Plans and produces the project's documentation set (only while Documentation is on) |
| `sdd-qa` | Recipe for an independent verifier that checks a stage's evidence and never edits code |
| `sdd-reconcile` | Realigns the indexes (Current state, section 5, `roadmap.md`) with what is on disk |
| `sdd-track` | Opens, governs and merges parallel tracks worked by separate sessions (only while tracks are on) |

## Versions

Each release has its own branch, and `main` always shows the latest one. Releases are also
tagged (`vX.Y.Z`). See [docs/branching.md](docs/branching.md) for how branches are organized
and [CHANGELOG.md](CHANGELOG.md) for what changed in the kit. Inside a project, `sddkit update --notes`
prints the same notes between the installed kit and the one you have (the project's own
`.sdd/CHANGELOG.md` is a different file: its history, not the kit's).

| Version | Branch | Tag | Status |
|---------|--------|-----|--------|
| 4.2.1 | [`4.2.1`](https://github.com/MarioHBS/Protocolo-SDD/tree/4.2.1) | `v4.2.1` | **Latest** — `main` |
| 4.2.0 | [`4.2.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/4.2.0) | `v4.2.0` | Discovery, dashboard `--ui web`, EDD source of truth |
| 4.1.0 | [`4.1.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/4.1.0) | `v4.1.0` | Session context, verifiable tracks, active documentation |
| 4.0.0 | [`4.0.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/4.0.0) | `v4.0.0` | Sessions, diagnostics, project intelligence |
| 3.3.0 | [`3.3.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/3.3.0) | `v3.3.0` | Providers and opt-in parallel tracks |
| 3.2.0 | [`3.2.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/3.2.0) | `v3.2.0` | Parallel tracks without git worktrees |
| 3.1.0 | [`3.1.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/3.1.0) | `v3.1.0` | `sdd update` |
| 3.0.0 | [`3.0.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/3.0.0) | `v3.0.0` | Pre-Git snapshot |
| 2.2.0 | [`2.2.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/2.2.0) | `v2.2.0` | Pre-Git snapshot |
| 2.1.0 | [`2.1.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/2.1.0) | `v2.1.0` | Pre-Git snapshot |
| 2.0 | [`2.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/2.0) | `v2.0` | Pre-Git snapshot |

Versions 2.0 through 3.0.0 predate this repository's Git history: each branch is a single
commit unpacked from the archived release zip, with no commit-by-commit history.

The planned next releases are described on the [`roadmap`](https://github.com/MarioHBS/Protocolo-SDD/tree/roadmap)
branch.

## Repository layout

```text
src/sdd_cli/         CLI code; content/ holds the kit that is copied into projects
tests/               pytest suite
docs/                install guides, branching model, and (on version branches) release notes
CHANGELOG.md         what changed in each version
CONTRIBUTING.md      how to report problems and propose changes
```

## Contributing

Friction found while using the kit is the most valuable input. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) © 2026 Mário Henrique
