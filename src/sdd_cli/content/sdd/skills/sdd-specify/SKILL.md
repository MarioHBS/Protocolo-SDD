---
name: sdd-specify
description: Produces the technical SPEC and detailed todo for ONE stage under the SDD methodology — the self-contained guide the executor agent will follow to implement. Use WHENEVER .sdd/constitution.md is in state SPECIFYING, when the user asks for "the stage spec", "the technical detail", "what to implement now", or when a roadmap stage must become an implementation plan. This skill also governs CHANGES to already-locked decisions (anti-regression procedure). Trigger before any stage implementation.
---

# Phase SPECIFYING — stage spec and todo

Goal: produce, for the **active stage**, two artifacts in `stages/NNN-<slug>/`:

- `spec.md` — all the already-decided technical detail of the stage;
- `todo.md` — the detailed, actionable task list.

The spec must be **self-contained**: the executor implements from it alone, with
no external context.

Write all artifacts in the language set in
`constitution.md → Settings → Language`.

## Steps

1. **Identify the active stage** in the constitution (`Active stage`).
   **Check §5's `Depends on` column for this stage.** If it lists one or
   more track slugs, this is a **join stage** — confirm via
   `### Active tracks` / `tracks/<slug>/` that every listed track has all
   its stages incorporated into the canonical queue before proceeding.
   **MUST NOT** start specifying a join stage while any listed track is
   still open. If blocked, stop and tell the user which track(s) are still
   pending (or invoke `sdd-track`/`sdd-reconcile` to check current status).

2. **Gather the context and embed it in the spec** (copied/summarized, not just
   referenced):
   - the locked decisions from §3 relevant to this stage;
   - the pertinent parts of the `report.md` of stages this one depends on — what
     already exists, with **real names** (files, contracts, functions). Trust a
     report only to the extent it was verified (see empirical verification); if
     in doubt about a critical claim, confirm it against ground truth now;
   - the logical links: what this stage consumes from others and what it
     delivers to future ones.

3. **Decide what was local to this stage** (deferred during DECIDING) and record
   the choices in the spec itself.

4. **Write the spec** from `templates/spec.template.md`. Set `Status: draft`.

   - Read the stage's **weight** in §5 (the `Weight` column; empty or missing
     means `full`). A `light` stage may have a short spec: one or two sentences
     per section, no padding. It never drops the acceptance criteria or the
     ground-truth verification at closing: a light stage is shorter, not
     unchecked. If the work turns out to be more than the reason written in the
     `Weight` cell, or any of the conditions `sdd-roadmap` lists for `light` stops
     holding (data or schema, a security surface, a shared contract, a new test, more
     than about five files), say so and ask the owner to change it back to `full`.

   - Fill **`Origin`** with one value of the closed vocabulary
     (`escopo-original`, `lacuna-de-levantamento`, `mudanca-do-cliente`,
     `bug-ou-regressao`, `divida-tecnica`). It is what later shows how much of a
     project's cost was omission and how much was change — be honest with it.
   - Fill **`Touches`** (paths, shared sequences, exclusive runtime resources,
     stability-sensitive). It is **required** for a stage inside a parallel track:
     run `sddkit track claim <slug> --stage <local stage> --path <glob>...` and then
     `sddkit track check`. **MUST NOT** lock the spec while `sddkit track check` fails —
     sequence the stage after the one it collides with (`Depends on`) instead.
   - If `.sdd/cross-cutting.md` exists (start from
     `templates/cross-cutting.template.md`), turn each item into an acceptance
     criterion or waive it in writing in the spec's §6.

5. **Write the todo** from `templates/todo.template.md`: small, ordered tasks,
   each with a verifiable outcome.

   If **Eval Driven Development** is on (`Settings → Eval Driven Development`),
   also create `evals.md` and `checklist.md` from their templates. Assign stable
   `E-NNN` IDs; an evaluation added later receives the next free ID, never a
   renumbered one. **`evals.md` is the single source of the stage's acceptance
   criteria**: the spec's §5 becomes the line `See evals.md.`, and the checklist
   lists the IDs it covers in its `Evals:` field. An eval has one of five states:
   open `[ ]`, met `[x]`, not applicable `[-]` (with the reason), evaluated and
   not met `[!]` (pointing to `report.md` §7), or met but to be re-verified at
   closing (`[x]` with the note `reverify`).

   A criterion may optionally be worded `WHEN <condition> THE SYSTEM SHALL <behavior>` (EARS), always in English whatever the project's language, inside the same line: the ID, the state and `evidence:` do not change. Use it when the criterion has a trigger and an observable result; plain prose stays valid for the rest ("the build passes without errors"). Never rewrite a criterion that already exists only to fit the form.

   For a **`light`** stage, write `evals.md` with one or two criteria and skip
   `checklist.md`: the evidence goes in `report.md` at closing. There is always
   at least one criterion, and each one needs evidence.

   If `.sdd/backlog.md` has a section for this stage, read it, embed what still
   applies in the spec, then **remove that section** so it cannot be implemented
   twice.

6. **Empirical verification + cold self-audit.** Before locking, review as if you
   had never seen the project:
   - Could an executor with no other context implement from this spec alone?
   - Are the acceptance criteria objectively verifiable?
   - **Has every assertion about the stack been tested against the real system
     rather than recalled from memory?** (database behavior, migration numbers,
     API contracts, what is actually deployed). Actually verify — do not assume.
   - Does anything here contradict or undo an earlier stage? (see anti-regression)
   - If a high-risk operation is involved, isolate it in a dedicated subagent.

   **How much review follows the stage's weight** (the `Weight` column of §5; empty
   or missing means `full`):

   - **`light`:** the basic review above, plus `sddkit doctor` (and `sddkit track
     check` inside a track), is enough. Fix until it passes, then set `Status: locked`.
     If the basic review finds a BLOCKER, raise the stage to `full`.
   - **`full`:** also run the **`sdd-audit`** skill — with a subagent when the host has
     one (Claude Code installs `.claude/agents/sdd-audit.md`), so the reader is not the
     author; otherwise follow the skill yourself and mark the round `Mode: self-audit`.
     Record each round in `stages/NNN-<slug>/audit.md` (from
     `templates/audit.template.md`), fix what it found, and ask for another round until
     the verdict is `READY TO LOCK`. Then set `Status: locked` and add the header line
     `- **Locked-by-audit:** round N · YYYY-MM-DD · fixed B/M · dismissed D`.
   - **A trigger forces `full`.** If `.sdd/audit-lenses.md` (a file the project owns) lists a
     path under `## Triggers` that this stage's `Touches` reaches, the stage is `full`.
     Lowering it to `light` needs a written reason in the `Weight` cell and the owner's
     agreement. `sddkit doctor` reports a `light` stage that hits a trigger.

   Fix until it passes, then set `Status: locked`. `sddkit doctor` notes a locked, still-open
   `full` stage that has no `Locked-by-audit:` line, and warns when the line disagrees
   with `audit.md`.

7. **Release implementation.** Only with the spec `locked`: `State: IMPLEMENTING`,
   `Next action: implement the active stage following stages/NNN-<slug>/spec.md`,
   mark the stage "in progress" in §5, update the date.
   Immediately run `sddkit session sync` so the resumable work context is created.

## Atomicity — the calibration

Scope should be **the smallest slice that delivers end-to-end verifiable
value**. Signs of bad calibration:

- **Too atomic** (stalls the flow): the task delivers nothing testable on its
  own. → Group it.
- **Too broad** (loses focus): it mixes independent capabilities and touches many
  modules. → Split it. Rule of thumb: if you cannot write finite, clear
  acceptance criteria, it is too broad.

## Anti-regression — changing something already locked

If the stage requires changing a decision in §2/§3, or altering something an
earlier stage delivered, **never do it silently**:

1. Stop and tell the user the impact.
2. In the spec, add the header `Supersedes (partially): <stage/decision>` and
   describe exactly what changes and what remains.
3. Update the decision in the constitution and record it in `CHANGELOG.md`
   (and refresh §6's dated-band index to keep pointing there), listing affected
   stages. If the decision has a record (its `Record` cell in §3, or §7's
   `Decision records`), adjust it as an "Amendment N" section at the end of that
   file; when the decision itself changes, create a new record with
   `sddkit adr new "<title>" --decision D-NNN --supersedes ADR-NNN` (the old one
   only changes status). With `external` records, follow the convention §7 names.
4. Verify that completed stages remain valid; if one broke, register a
   reconciliation stage instead of leaving an inconsistency.

## Markdown hygiene

Templates are already correct; drift happens in what gets typed into them
afterward. Keep the spec clean of the most common violations: a blank line
before and after every heading, list and fenced code block; a language on
every fenced code block (` ```text ` when none fits); a heading instead of
bold text standing in for one. No rule on line length — some projects wrap
prose at ~80 columns, others do not; follow whatever the project already
does.

## Rules

- One stage at a time. Never specify the next before closing the current one.
- The spec is the truth of the implementation; the executor should never have to
  guess or ask for extra context.
