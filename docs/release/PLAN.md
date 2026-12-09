# Plan — sdd-cli 4.12.1

**Theme:** say what each skill does and where to read what changed. No change to how the kit works: one
read-only command, documentation, and one sentence in the shims. Base: `main` = 4.12.0 (the `sdd-qa` skill
was added there but named only in the kit README and the manual).

**Exit gate:** `pytest` and `ruff check src tests` green; `sddkit update --dry-run` on copies of real projects
changes nothing outside the preview.

| Item | What | Where |
|------|------|-------|
| I-01 | `sddkit skills [PATH] [--json]`: the kit's skills in two groups (the phases of the state machine, and the cross-cutting ones), a one-line summary each, the skill of the current state marked, skills whose feature is off flagged; read-only. The list comes from the skills folder, the summaries from `_skills.SUMMARIES` (a test fails when a kit skill has none) | `cli.py`, `_skills.py` |
| I-02 | A table of the 12 skills in `README.md`, `README.pt-BR.md` and `USAGE.md` (the manual); the cross-cutting line of the manual becomes a table that includes `sdd-discover` and `sdd-audit`, which it lacked | READMEs, `USAGE.md` |
| I-03 | The shims name `sdd-qa` and `sddkit skills` in their list of cross-cutting utilities | `content/shims/*` |
| I-04 | How to read what changed: `sddkit update --notes` and `CHANGELOG.md` for the kit, and that `.sdd/CHANGELOG.md` is the project's own history | READMEs, `USAGE.md`, `.sdd/README.md` |
