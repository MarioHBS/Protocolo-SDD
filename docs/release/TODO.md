# TODO — sdd-cli 4.12.0

## Items

- [ ] L-01 — level in Settings and manifest; `doctor` and `_set_feature` read the four values
- [ ] L-02 — `sdd init` question and `--docs LEVEL`; `documentation_level` in the discovery contract
- [ ] L-03 — decisions document mirrors the ADR index in `medium` and `comprehensive`
- [ ] Q-01 — skill `sdd-qa` (six-point contract) and the `sdd-close` reference
- [ ] Q-02 — specialisation by tool type; native equivalent first
- [ ] Q-03 — "Which mechanism" and the delegation rule
- [ ] Q-04 — lens name in `audit.md`; `## Verifiers`
- [ ] Q-05 — `model: opus` in the audit agent, `--audit-model`, `update` rule, `audit_agent_model` note
- [ ] `CHANGELOG.md`, `RELEASE-NOTES.md`, `USAGE.md`
- [ ] version in `pyproject.toml` and `content/VERSION`

## Gate

- [ ] `python -m pytest -q` and `ruff check src tests` green
- [ ] `update --dry-run` and `migrate --dry-run` on a copy of a real project
- [ ] `doctor` 4.11.0 × 4.12.0 on the real projects (carried over from 4.11.0)
- [ ] `docs/release/NOTES.md`
- [ ] tag `v4.12.0`, fast-forward `main`, push (only with the owner's confirmation)
