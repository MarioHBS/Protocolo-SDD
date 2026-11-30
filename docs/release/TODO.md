# TODO — sdd-cli 4.10.2

## Items

- [x] K-14 — `adr init --dry-run` sem entrada lista e sai 0; erro cita `--answers`
- [x] K-15 — descartado (comportamento decidido na 4.10.0; ver PLAN.md)
- [x] K-16 — `Consequences` marcado como desconhecido no registro reconstruído
- [x] K-17 — custo do `fix --weight`/`--slim` no relatório
- [x] K-18 — aviso do backup do `fix` que o Git vê
- [x] K-19 — dica do `doctor` com a linha de `Constitution max size` e a versão
- [x] K-20 — arquivo de processo fora do aviso de footprint
- [x] `RELEASE-NOTES.md` e `CHANGELOG.md`; `USAGE.md` onde o comportamento muda
- [x] versão em `pyproject.toml` e `content/VERSION`

## Gate

- [x] `python -m pytest -q` e `ruff check src tests` verdes; um teste por item
- [x] `doctor` 4.10.1 × 4.10.2 sobre o MESMO estado real dos projetos: só `kit_behind` nos que estão na 4.10.1
- [x] `update --dry-run` nos projetos: nada gravado; `update` real em cópia (P4)
- [x] revisão do material complementar, limitada ao que mudou (`USAGE.md`, notas, `CHANGELOG`, dica do `doctor`); skills e template não mudaram
- [x] `docs/release/NOTES.md`
- [x] tag `v4.10.2`, fast-forward `main`, push de branch, tag e `main` (só com confirmação do dono)
