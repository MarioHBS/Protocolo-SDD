# TODO — sdd-cli 4.10.3

## Items

- [x] A-01 — `sddkit active <on|off|sync>`
- [x] A-02 — atualização por `post-edit`, `context` e `session sync`
- [x] A-03 — nota `active_view_recommended`
- [x] A-04 — varreduras e contagens ignoram `_active/`
- [x] `RELEASE-NOTES.md`, `CHANGELOG.md`, `USAGE.md`
- [x] versão em `pyproject.toml` e `content/VERSION`

## Gate

- [x] `python -m pytest -q` e `ruff check src tests` verdes
- [x] ponta a ponta numa cópia com mais de 200 etapas
- [x] `doctor` 4.10.2 × 4.10.3 nos projetos e `update --dry-run`
- [x] `docs/release/NOTES.md`
- [ ] tag `v4.10.3`, fast-forward `main`, push (só com confirmação do dono)
