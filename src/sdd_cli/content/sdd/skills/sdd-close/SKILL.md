---
name: sdd-close
description: Closes a completed stage under the SDD methodology by producing the stage REPORT and preparing context for the next stage. Use WHENEVER a stage finishes implementation, when the user says "the stage is done", "I finished this part", "close the stage", or when the constitution is in IMPLEMENTING and the work has ended. Verifies claims against ground truth, produces report.md, regenerates the roadmap from §5, and points to the next stage. Trigger when concluding any stage before starting the next.
---

# Phase CLOSING — report and handoff

Goal: record what was built, **verified against reality**, and prepare the next
stage's context. The report becomes input context for the next specification —
so it must contain no unverified claims.

Write all artifacts in the language set in
`constitution.md → Settings → Language`.

## Steps

1. **Confirm the acceptance criteria.** Walk §5 of the `spec.md`. Every criterion
   must be met **with evidence** or carry a recorded divergence. If something is
   pending, do not close — return to `IMPLEMENTING`.

   If **Eval Driven Development** is on, `evals.md` is the **single source** of
   the criteria (the spec's §5 is only a pointer): walk every `E-NNN` in it and
   record its evidence in `checklist.md` (its `Evals:` field lists the IDs it
   covers) or in the report. Do not close while an evaluation is absent from both
   records, or while one marked "reverify" has not been re-verified now. An
   evaluation that failed stays `[!]` and points to `report.md` §7 — it is
   resolved by being documented, never by being ticked `[x]`.

   For a `full` stage, an **independent check** of this walk is worth its cost when the
   evidence is hard to eyeball (many criteria, logs, deploys): the `sdd-qa` skill is the
   recipe for a verifier that reads and runs tests but never edits code, or for doing the
   same check inline. Its answers (`confirmed`, `refuted`, `not verifiable`) feed the
   same records; a `refuted` criterion sends the stage back to `IMPLEMENTING`.

   For a **`light`** stage (the `Weight` column of §5), the same walk applies
   with less paper: its `evals.md` may hold only one or two criteria, and the
   evidence of each `E-NNN` may live in `report.md` alone, with no separate
   `checklist.md`. Every criterion still needs evidence, and `sddkit doctor`
   still fails a light stage whose criterion has none. If the work was bigger
   than the reason in the `Weight` cell, treat the stage as `full`.

2. **Ground-truth verification (mandatory).** For **each** artifact the report
   will claim was created/changed (migrations by number, functions, deploys,
   endpoints, files, jobs), **confirm it actually exists** — on the filesystem
   and/or in the live system (database, service). Use the operations subagent if
   one exists. Nothing may be "assumed done": an unverified claim is a
   divergence, not a conclusion. This step exists because optimistic reports have
   propagated false "done" into later stages.

3. **Write `report.md`** from `templates/report.template.md`, including the
   **Ground-truth verification** section (each claim → how it was confirmed).
   Record divergences from the spec (§7 of the report) and deliberately deferred
   debt (§8). If the spec carries a `Locked-by-audit:` line, copy it into the report
   (rounds, `fixed B/M`, dismissed) next to what the stage actually delivered, and note any
   gap the audit missed that surfaced during implementation: that is what shows whether
   the audit paid for itself.

4. **Verify `todo.md` is fully checked off.** Walk the stage's `todo.md` and
   confirm every task is resolved: `- [x]` done, `- [-]` not applicable (with
   the reason) or `- [!]` evaluated and not met (pointing to `report.md` §7). The
   marking should already be current from implementation (skill
   `sdd-implement`), not done here retroactively.
   - If **all** items are resolved: proceed.
   - If **any** item is `- [ ]`: do **not** auto-mark it. If the work for that
     item was actually done and just not checked, mark it now and note it. If the
     work is genuinely incomplete, the stage is not ready to close — **suggest
     returning to IMPLEMENTING** (the divergence belongs in `report.md §7` if it
     is a real scope change, not a silent checkbox fix). The canonical proof of
     "done" remains `report.md` on disk; `todo.md` is its mirror.

5. **Update the canonical index (§5).** Mark the stage `done` **only because
   `report.md` exists on disk**. No per-row links: the spec and report paths are
   conventional (`stages/NNN-<slug>/`).

   > **If this stage's folder lives under `tracks/<slug>/stages/`** (a
   > parallel track, see `sdd-track`), this step is the "incorporate" step
   > instead. First run `sddkit track verify <slug>` (every changed file must fall
   > inside a declared claim). Then run `sddkit track incorporate <slug> <stage>`:
   > atomically, under a lock, it picks the next free number, moves the folder
   > into the canonical `stages/` queue and appends the §5 row — two sessions can
   > no longer take the same number. **Skip step 6** (roadmap regeneration is
   > deferred to `sdd-reconcile` — see `sdd-track` step 3). Without the CLI, do the
   > same by hand with the next free number. A stage folder directly
   > under `stages/` (with or without an out-of-order letter suffix) is
   > unaffected by this note — its close is byte-identical to before.

6. **Synchronize `roadmap.md` with §5.** Derive statuses, slugs and counts from
   §5 (or invoke `sdd-reconcile`). Compare the full current roadmap with the
   proposed result. Preserve prose, block groupings and custom columns that
   exist only there. Show the exact diff and get explicit owner confirmation
   before removing any such content; if declined, leave it intact and report
   the divergence.

7. **Trim `Current state`.** It is a pointer (~5 lines). All closing narrative
   belongs in `report.md` and, if structural, in `CHANGELOG.md` (see step 8) —
   **not** in `Current state`.

8. **Append a `CHANGELOG.md` entry (when structural).** If this stage touched a
   locked decision (§2/§3), took a mid-flight excursion back to DECIDING, or
   renumbered/inserted a stage, append one dated entry under `## Entries` (newest
   at the top) in `.sdd/CHANGELOG.md`, format
   `- [YYYY-MM-DD] — [what changed and why] — affected stages: [NNN, ...]`.
   Write the entry text in the **project language**; keep the date format, em
   dashes and `affected stages:` label as the English skeleton. If nothing
   structural changed (a routine close), **skip** — the changelog is not a diary
   of ordinary closes. **Narrative never goes into §5 or §6** — incorporation
   notes, renumberings and scope changes belong here, as one dated entry; a §5/§6
   that accumulates prose is read in full at every session start and is the
   costliest file to carry. Then, if a new dated band is warranted, update §6 of the
   constitution so it keeps pointing at `CHANGELOG.md` (§6 is the index, never
   the long history). Never rewrite the changelog's English skeleton.

   **Decision records.** For each decision this stage delivered that has a record
   (the `Record` cell of its `D-NNN` row in §3, records in `.sdd/decisions/`), move
   the record from `aceita` to `implementada` and set `implemented_in:` to this
   stage in its frontmatter; a record whose decision this stage replaced is
   superseded by a new record (`sddkit adr new ... --supersedes ADR-NNN`), not
   edited. Then run `sddkit adr index`. The record's body stays as it was, and
   `sddkit doctor` flags a record that says `implementada` without
   `implemented_in`.

9. **Point to the next stage.** First **re-weigh the queue**: read the `Weight` of the
   stages still waiting against what this stage taught (a refactor that just landed may
   make a pending stage trivial; a contract discovered along the way may make a `light`
   one `full`) and change the cell, with its reason, when the answer changed. Never
   lighten a stage just to go faster. Then pick the next stage with satisfied
   dependencies — normally the next row in the Provisional queue, in order,
   unless the user asks to fast-track a different independent one instead.
   **Promote it:** assign it the next free canonical `NNN` (the same shared
   pool a track incorporation draws from — see §5), append its row to the
   canonical table (status `pending`, carrying over its slug, `Depends
   on` and `Weight`), and remove it from the Provisional queue. Leave its section in
   `backlog.md` for `sdd-specify` to consume and remove. A row noted as a track
   candidate is not promoted this way — it is opened as a track instead, via
   `sdd-track`. If stages remain: `State: SPECIFYING`, `Active stage: <NNN
   just promoted>`, `Next action: load the sdd-specify skill`. If none
   remain: `State: COMPLETE`. Update the date.

10. **(If the Estimation feature is on)** update `estimates.md` with this stage's
    real duration and adjust the remaining ones. Recalculate **both** forecast
    tables in the same pass:
    1. Update **Closed**/**Remaining**/**Reference date** (today).
    2. Recompute the observed cadence = (today − stage 001 close date) ÷ closed
       stages.
    3. For each remaining block: sumRealistic(block) ÷ cadence → calendar days.
    4. Chain blocks in roadmap order (each starts at the previous block's
       realistic end); the last block's realistic date is the final conclusion.
    5. Overwrite the **Final conclusion forecast** and **Per-block forecast**
       tables; migrate any milestone just reached from "projected" to its real
       date in **Intermediate milestones**.
    No future close should leave the forecasts stale — one close, one recalc.
    Always record the stage's start and end dates in the report even when the
    feature is off — that is what makes estimation reconstructible if it is
    enabled later.

11. **Final check:** run `sdd-reconcile` to confirm `Current state`, §5,
    `roadmap.md`, `todo.md` and disk all agree. (Reconcile's todo audit will flag
    any closed stage that still has open checkboxes.)

12. **(If the Documentation feature is on)** read `.sdd/documentation.json`
    (created by `sddkit document`) and list the documents whose `covers` include this
    stage or whose subject it changed; update them, or record in the report why
    they stay as they are, and invoke `sdd-document` for anything new. The plan's
    paths may live outside `.sdd/`.

    For every divergence you find between documentation, a locked decision and
    the code, write one line in `report.md → §7` naming its class from the
    precedence table in `.sdd/README.md` ("Who rules when artifacts disagree"):
    intent (the code is the defect), observable reality (the documentation is
    outdated) or refuted premise (reopen the decision through an excursion to
    `DECIDING`). With the Documentation feature off, a line is only needed
    when a divergence actually exists.

13. **Evaluation feedback (optional).** When the stage exposed kit friction,
    run `sddkit evaluate --write` and record a sanitized observation in
    `.sdd/kit-evaluation/README.md`; this local directory is normally ignored.

After the stage state leaves IMPLEMENTING, run `sddkit session sync` to clear the
formal interruption context (or use `sddkit session close` after the report exists).

## Markdown hygiene

Templates are already correct; drift happens in what gets typed into them
afterward. Keep `report.md` and `checklist.md` clean of the most common
violations: a blank line before and after every heading, list and fenced code
block; a language on every fenced code block (` ```text ` when none fits); a
heading instead of bold text standing in for one. No rule on line length —
some projects wrap prose at ~80 columns, others do not; follow whatever the
project already does.

## Rules

- The report must suffice as context: whoever specifies the next stage should not
  need to inspect the code to understand what exists.
- Do not start the next stage's specification here — only point to it.
