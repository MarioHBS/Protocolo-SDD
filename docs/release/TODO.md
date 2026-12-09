# TODO — sdd-cli 4.12.0

## Items

- [x] L-01 — level in Settings and manifest; `doctor` and `_set_feature` read the four values
- [x] L-02 — `sdd init` question and `--docs LEVEL`; `documentation_level` in the discovery contract
- [x] L-03 — decisions document mirrors the ADR index in `medium` and `comprehensive`
- [x] Q-01 — skill `sdd-qa` (six-point contract) and the `sdd-close` reference
- [x] Q-02 — specialisation by tool type; native equivalent first
- [x] Q-03 — "Which mechanism" and the delegation rule
- [x] Q-04 — lens name in `audit.md`; `## Verifiers`
- [x] Q-05 — `model: opus` in the audit agent, `--audit-model`, `update` rule, `audit_agent_model` note
- [x] `CHANGELOG.md`, `RELEASE-NOTES.md`, `USAGE.md`
- [x] version in `pyproject.toml` and `content/VERSION`

## Gate

- [x] `python -m pytest -q` and `ruff check src tests` green
- [x] `update --dry-run` and `migrate --dry-run` on a copy of a real project
- [x] `doctor` 4.11.0 × 4.12.0 on the real projects (carried over from 4.11.0)
- [x] `docs/release/NOTES.md`
- [ ] tag `v4.12.0`, fast-forward `main`, push (only with the owner's confirmation)
