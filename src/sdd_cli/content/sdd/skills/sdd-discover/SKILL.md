---
name: sdd-discover
description: Conduct pre-project discovery for SDD and produce the reviewed discovery.md plus a valid discovery.json import contract. Use before a repository exists or before sddkit init --discovery.
---

# SDD discovery

Use this outside a project repository to turn an uncertain idea into a reviewable
project brief and a deterministic input for `sddkit init --discovery`.

## Explain the installation choices first

The owner will have to decide these when the kit is installed in the project
(`sddkit init`), and may not know they exist. Before the interview, explain each
one in plain language, give your recommendation for *this* project with the
reason, and record the owner's answer (or "undecided") in a `## Installation
choices` section of `discovery.md`. Answers that are booleans go into
`features` in `discovery.json` (the documentation answer is a level, see below); a feature left undecided is `false` and is
listed as an open question. All of them can be turned on later by editing the
constitution's Settings, so an "undecided" is safe.

| Choice | What it means | Turn it on when | Cost of turning it on |
| --- | --- | --- | --- |
| `estimation` | The kit keeps `estimates.md`: a living schedule/effort estimate, updated every time a stage closes. | The owner or client needs a forecast, a deadline or a budget conversation. | One more file to keep true; early numbers are rough. |
| `tracks` | Two or more agent sessions work different stages at the same time, each in its own track with a declared file footprint. | You really will run parallel sessions, and stages can be kept disjoint. | Footprint declarations, overlap checks and a merge step per track. Off by default. |
| `documentation` | `sdd-document` plans a documentation set with the owner, and stages refresh it on close. It has a **level**: `off`, `minimal` (SDD artifacts plus README), `medium` (adds architecture, data model, API, glossary and a mirror of the decisions) or `comprehensive` (numbered, versioned corpus, drift section at close). | The project has readers beyond the developers: clients, auditors, new hires. Recommend `minimal` for a small project, `medium` once it has several stages, packages or documents already, `comprehensive` when money, health or regulation are involved. | Documents someone must maintain, growing with the level; a stale document is worse than none. Explain this cost before recording the level. |
| `edd` | Eval Driven Development: each stage has an `evals.md` of testable criteria (`E-NNN`) and closes with evidence in `checklist.md`. | Correctness matters and "done" must be provable; regulated or high-cost-of-error areas. | Writing criteria up front; more ceremony on small projects. |

Also ask, and record in the same section (they are `sddkit init` flags, not part of
the JSON): the **language** for artifacts and conversation (`project.language`),
which **AI tools** will drive the project (`--provider`, list with
`sddkit providers`; one `.sdd/` serves several) and, for the CLI dashboard, the
preferred renderer (`static`, `interactive`, `plain` or `web`, the last one a
plain HTML file). Show the owner the final command, for example
`sddkit init . --provider claude --language pt-BR --discovery discovery.json`.

Interview progressively. Establish the project, audience, outcome, constraints,
features, structural decisions, unresolved questions, delivery slices, each
slice's origin, and initial file/runtime footprints. Do not invent answers:
record uncertainty as an open question or a provisional backlog item.

## What counts as structural

A decision is structural if changing it would force rework in more than one
stage. Use these categories as a checklist when you ask about structural
decisions (adapt to the project). They are the same categories the project's
decision gate (the `sdd-decide` skill) uses later; that skill only becomes
available inside the project, after `sddkit init`, so apply this list yourself:

- Stack, language, main frameworks/libraries
- Overall architecture (layers, monolith vs services, module boundaries)
- Design system / cross-cutting UI conventions (light/dark theme, component
  library, breakpoints, accessibility baseline), when the project has an interface
- Core data model and its main relationships
- Identity: authentication, authorization, roles/profiles
- Fundamental business rules (pricing, critical flows)
- External integrations with side effects (gateways, third-party APIs)
- Global conventions: naming, error format, logging, i18n
- MVP vs post-MVP boundary
- Non-negotiable constraints: deadline, budget, compliance, hosting

Not structural (leave for the stage spec): names inside an already-chosen data
model, internal function details, jobs and tooling, screen layout and microcopy,
report formatting. Note them and move on.

## Ambiguous points: branch before asking

Do this only for a structural decision with no obvious answer, or for an open
question that blocks the gate (`blocks_gate: "yes"`), never for every question.

- Name 2–3 plausible interpretations or options, each with its trade-off, and
  only then ask the owner to choose.
- For a decision that crosses concerns (a design system touches architecture,
  UX and accessibility at once), give each option from the perspective that
  matters for its category (for example architecture, UX, security) instead of
  one flat pros-and-cons list. The perspectives vary by category; do not use a
  fixed set.
- The owner decides. If they cannot yet, record the question as open.

## External references (bounded)

For a design/UI or architecture decision, before presenting the options, you may
look up how comparable products or systems solved the same problem, if you have
a web search tool.

- At most 2 queries; stop as soon as you have 2–3 concrete references. This is
  not a survey.
- Phrase the query as the generic pattern or problem (for example "light/dark
  theme patterns in a marketplace app"), never with text copied from the
  owner's project: a search provider is a third party and the idea may be
  confidential.
- Cite what you found as input to the options, not as the answer. A search
  result is not authority; the owner's decision is.
- Without a search tool, ask the owner for references they already know, or
  proceed and record the gap as an open question. Never block the interview for
  lack of the tool.
- List the references used in `discovery.md`.

Deliver both files in the location the user chooses:

- `discovery.md`: concise human review of the interview, assumptions, decisions,
  open questions, stage order and risks.
- `discovery.json`: UTF-8 JSON consumed by the CLI. It is the import source;
  keep it consistent with the Markdown review.

Use this contract (`schema_version` is literal):

```json
{
  "schema_version": "sdd-discovery/v1",
  "project": {"name": "Example", "language": "pt-BR"},
  "vision": {"what_it_is": "...", "who_it_is_for": "...", "definition_of_done": "..."},
  "features": {"estimation": false, "documentation": false, "tracks": false, "edd": true},
  "documentation_level": "off",
  "decisions": [{"decision": "...", "choice": "...", "rationale": "...", "locked_on": "2026-09-22", "adr": true, "context": "...", "alternatives": ["option: why not"]}],
  "open_questions": [{"question": "...", "blocks_gate": "yes", "status": "open"}],
  "backlog": [],
  "stages": [{"slug": "first-slice", "title": "First end-to-end slice", "origin": "escopo-original", "footprints": ["src/**"], "context": "...", "tasks": ["..."]}]
}
```

`documentation_level` is optional and sits **outside** `features` (older CLIs reject a non-boolean value there): `off`, `minimal`, `medium` or `comprehensive`. Keep `features.documentation` consistent with it (`false` only for `off`); the import fails when the two contradict. With only the boolean `true`, the level stays to be confirmed in the project.

`adr`, `context` and `alternatives` are optional, per decision. Set `adr: true`
only for a decision that passes the record criterion of `sdd-decide` (real
alternatives, a premise that can be refuted, effect on more than one stage, or
expensive to revert), and then fill `context` (why it was needed) and
`alternatives` (each rejected option and why, as strings). The import writes that
decision's record in `.sdd/decisions/` with status `proposta`, next to its
`D-NNN` row; a decision without `adr: true` is only a row. Leave the fields out
when unsure: a file without them is still valid `sdd-discovery/v1`.

`stages` must be non-empty; its first item becomes canonical stage `001` and
active for specification, while later items form the provisional queue.
Allowed `origin` values are `escopo-original`, `lacuna-de-levantamento`,
`mudanca-do-cliente`, `bug-ou-regressao`, and `divida-tecnica`. Stage slugs are
lowercase kebab-case. Ask the user to review `discovery.md` before they run the
import; the CLI will show a second summary and require confirmation (or `--yes`
without a TTY) before writing a project.
