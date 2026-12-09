# Plan — sdd-cli 4.12.0

**Theme:** two stages released together at the owner's request (2026-12-09): `sdd-qa`, a recipe for an
on-demand verification persona (stage 11), and a documentation **level** instead of an on/off switch
(stage 13). Base: `main` = 4.11.0.

**Exit gate:** `pytest` and `ruff check src tests` green; tests for each item; `sddkit update --dry-run` and
`sddkit migrate --dry-run` on a copy of a real project change no file outside the preview.

## Documentation level (stage 13)

| Item | What | Where |
|------|------|-------|
| L-01 | `Documentation: off \| minimal \| medium \| comprehensive` in the constitution Settings and the manifest (`complete` read as `comprehensive`); legacy `on` reads the depth from `documentation.json`, else `minimal` plus a "level not confirmed" warning; `doctor` and `_set_feature` learn the four values | `cli.py`, `constitution.md` |
| L-02 | `sdd init` asks the level (recommendation from `recommend_depth`); `--docs LEVEL`; discovery contract gains `documentation_level` outside `features`; contradiction between the two fields fails with a message naming both | `cli.py`, `sdd-discover` |
| L-03 | `medium` and `comprehensive` plans include a decisions document that mirrors the `.sdd/decisions/` index (generated, never hand-edited; regenerated only when it carries the generated marker); `doctor` compares the dates | `_docs_plan.py`, `sdd-document` |

## `sdd-qa` and the audit agent (stage 11)

| Item | What | Where |
|------|------|-------|
| Q-01 | New cross-cutting skill `sdd-qa`: role, inputs, tool permission, output (`confirmed`/`refuted`/`not verifiable`), reuse-or-build, inline fallback; `sdd-close` step 1 points to it | `content/sdd/skills/sdd-qa` |
| Q-02 | Specialise only by what needs a different tool or judgement; check the provider's native equivalent first | `sdd-qa` |
| Q-03 | "Which mechanism" (script, hook, skill, agent) and a delegation rule (scope and search cap in the request) | `sdd-qa` |
| Q-04 | `audit.md` `Lens` cell takes "number and name"; optional `## Verifiers` section in `sdd-audit` and its agent | template, skill, agent |
| Q-05 | The `sdd-audit` agent ships with `model: opus`; `sdd init` asks whether to keep it or write `inherit`; `update` never adds or overwrites a `model:` line; `doctor` note `audit_agent_model`, and a diff confined to the `model:` line is not `managed_file_edited` | agent, `cli.py` |
