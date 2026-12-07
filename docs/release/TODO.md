# TODO — sdd-cli 4.10.3

## Items

- [ ] A-01 — `sddkit active <on|off|sync>`
- [ ] A-02 — atualização por `post-edit`, `context` e `session sync`
- [ ] A-03 — nota `active_view_recommended`
- [ ] A-04 — varreduras e contagens ignoram `_active/`
- [ ] `RELEASE-NOTES.md`, `CHANGELOG.md`, `USAGE.md`
- [ ] versão em `pyproject.toml` e `content/VERSION`

## Gate

- [ ] `python -m pytest -q` e `ruff check src tests` verdes
- [ ] ponta a ponta numa cópia com mais de 200 etapas
- [ ] `doctor` 4.10.2 × 4.10.3 nos projetos e `update --dry-run`
- [ ] `docs/release/NOTES.md`
- [ ] tag `v4.10.3`, fast-forward `main`, push (só com confirmação do dono)
