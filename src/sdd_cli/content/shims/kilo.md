---
description: Drive this project through the SDD methodology in .sdd/
---

# Kilo Code workflow — SDD methodology

This project uses Spec-Driven Development (SDD). The whole methodology is
IDE-agnostic and lives in `.sdd/`.

Trigger `/sdd` in the Kilo Code chat to execute this workflow.

Do this, in order:

1. Read `.sdd/README.md` (methodology, ground-truth principle, state machine).
2. Run `sddkit context` when available — `sddkit` is a Python binary already on PATH (never `npx`/`npm`; if not found, check `where sddkit` / `which sddkit` before assuming it is missing) — otherwise read only `Settings` and `Current state` in `.sdd/constitution.md` (through `## 1.`).
3. Load and follow the skill matching the current state, from `.sdd/skills/`:
   - INITIALIZING -> `sdd-init`
   - DECIDING     -> `sdd-decide`
   - ROADMAP      -> `sdd-roadmap`
   - SPECIFYING   -> `sdd-specify`
   - IMPLEMENTING  -> (executor agent builds; load `sdd-close` when the stage is done)
   - CLOSING      -> `sdd-close`

Cross-cutting utilities, valid in any state: `sdd-reconcile` (realign the
indexes with disk) and `sdd-document` (only when the Documentation feature is
on).
Before locking a spec, a `full` stage is audited cold with `sdd-audit` (step 6 of `sdd-specify`); a `light` stage needs only the basic review.
For an independent check of a stage's evidence at close, `sdd-qa` is the recipe (step 1 of `sdd-close`); `sddkit skills` lists every skill.
Load `sdd-track` only when `Parallel tracks: on`; cold files stay unread unless needed.
Use `sdd-discover` (`sddkit discover` explains it) to re-check the project's scope: it interviews the owner and writes `discovery.md`/`discovery.json`; compare with `sddkit discover --check FILE --against .`.
If the working directory is a linked git worktree (`.git` is a file, not a folder), `.sdd/` here is a stale copy: stop and continue from the main checkout.

Inviolable rule: **no production code while the state is INITIALIZING or
DECIDING.** Disk and live services are the truth; indexes and reports are caches.

Language: skill instructions are in English, but you must talk to the user and
write every artifact in the language set in `Settings > Language`.
