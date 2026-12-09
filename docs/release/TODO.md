# TODO — sdd-cli 4.11.0

## Items

- [x] V-02 — parser de EDD aceita cabeçalho em português e `E-NNN` sem travessão
- [x] V-01 — gramática opcional `WHEN … THE SYSTEM SHALL …` no template e na skill `sdd-specify`
- [x] `RELEASE-NOTES.md`, `CHANGELOG.md`, `USAGE.md`
- [x] versão em `pyproject.toml` e `content/VERSION`

## Gate

- [x] `python -m pytest -q` e `ruff check src tests` verdes
- [x] fixture com critério em prosa e em EARS no mesmo `evals.md`
- [x] fixture no formato do KNN (sem travessão, cabeçalho em português) migra sem `ambiguous`
- [x] `docs/release/NOTES.md`
- [ ] tag `v4.11.0`, fast-forward `main`, push (só com confirmação do dono)
