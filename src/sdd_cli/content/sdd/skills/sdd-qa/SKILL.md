---
name: sdd-qa
description: Cross-cutting SDD recipe for an independent verification persona that checks whether the evidence a stage cites is real, and never edits code. Use when closing a `full` stage (step 1 of `sdd-close`), when the owner asks for QA, a second pair of eyes or an independent check, or when deciding whether a check should be a script, a hook, a skill or an agent. The kit ships no agent file for this: you build the persona in the terms of your own provider, or do the same check inline.
---

# Utility — verify with a persona that cannot fix what it finds

The person who built a stage is the worst one to prove it works. This skill is a **recipe**, not a
file: the kit never writes a QA agent for you (a provider-specific copy would duplicate the
methodology and could not be kept honest by `sddkit doctor`). You read the recipe, then build the
persona in your provider's own mechanism, or run the same check inline.

Write all output in the language set in `constitution.md → Settings → Language`.

## The contract

These six points are fixed. The session that applies the recipe does not renegotiate them.

1. **Role.** Check that the evidence cited in `checklist.md` and `report.md` is real. Never
   implement, never fix, never "just tidy up". A defect found is reported, not repaired.
2. **Inputs.** `evals.md` (when Eval Driven Development is on; else §5 of `spec.md`), `checklist.md`,
   `spec.md`, and the test, lint and build commands the project already declares in the
   constitution. Nothing else is needed; do not hand it the implementer's reasoning.
3. **Tool permission.** Read files and run the declared test commands. **No write access to source
   code.** If the provider can restrict tools, restrict them; if the only way to run tests is a
   general shell, say so in the report: a shell can write, so "read-only" is then a promise, not a
   guarantee.
4. **Output.** One line per criterion (`E-NNN`, or the numbered item of §5): `confirmed`,
   `refuted` or `not verifiable`, followed by the evidence (command and result, or `path:line`).
   `not verifiable` is a valid answer and is never rounded up to `confirmed`.
5. **Reuse or build.** If the provider already has an equivalent persona or skill (the project's own,
   or a native one), use it. Build one only when none exists, and only as much as the recipe says.
6. **Inline fallback.** If the provider has no isolated persona, or you are not sure of its syntax,
   do the same check inline, in the conversation, applying points 1 to 4. Never invent a format
   you cannot verify just to be able to say the step was done.

## Which mechanism

Ask in this order and stop at the first yes:

1. **Is the check deterministic?** (a command with a pass or fail) Make it a **script**, or a
   **hook** when it must run on its own. No judgement is needed, so no persona is needed. Check
   what the tooling already does first (for example, an end-to-end runner that starts and stops its
   own server needs no extra script).
2. **Does it need judgement over the evidence?** (is this log line really proof of that
   criterion?) Use a **skill** or an **agent**: this recipe.
3. **Does it need a guarantee that nothing is edited?** Use a provider tool restriction, not a
   shell. An agent given a shell can write; do not describe it as read-only.

If none applies, the answer is inline.

## Specialising: by tool, not by taxonomy

A persona per kind of test is overhead. Unit and integration tests need none: run the suite the
project already has. Specialise only when the check needs a **different tool or different
judgement** from the generic one:

| Need | Typical tool | Persona? |
| --- | --- | --- |
| Browser / end-to-end | the project's browser test runner | only if judging screens, not just pass/fail |
| Performance | a benchmark or profile command | when numbers need interpretation |
| Security | the provider's security review, if it has one | use the native one first |
| Accessibility | an accessibility checker | when manual judgement is part of the criterion |

The trigger is what `discovery.md` or the constitution already records as a real requirement of
**this** project (accessibility, performance, regulated data), not a fixed list applied to every
project. A project that does not mention accessibility does not get an accessibility persona. Before
building any specialist, check whether the provider already offers an equivalent.

## Delegating costs tokens

A subagent starts cold and reads files again; a "short answer" request does not make it cheap. So:

- Put the **scope** and a **ceiling** in the request: which stage, which files, how many searches
  at most, what shape the answer takes. The ceiling is a request you make, not a limit the provider
  enforces; do not promise more than that.
- When the volume is small (a handful of files, one or two commands), search directly instead of
  delegating.

## Weight

A `light` stage (the `Weight` column of §5) may skip the persona and be checked inline: the walk of
step 1 of `sdd-close` is enough. A `full` stage should use it when it can be isolated, and say in the
report when it was done inline.

## What happens with the answer

- `confirmed`: record the evidence in `checklist.md` or the report as usual.
- `refuted`: the criterion is not met. The stage returns to `IMPLEMENTING`; do not tick it.
- `not verifiable`: record it in `report.md` §7 as a divergence with the reason, and let the owner decide.

You do not fix, close or lock anything: the caller does.
