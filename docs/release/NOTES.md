# Notas — sdd-cli 4.10.2

Feito em 2026-11-30 na branch `4.10.2` (de `main` = 4.10.1). Seis correções (K-14, K-16 a K-20; K-15
descartado), 849 testes (baseline 833), `ruff` limpo. **Não publicada:** falta a confirmação do dono para
tag, push e reinstalação.

## Verificação

- **`pytest` e `ruff check src tests`:** 849 passed, ruff limpo, Python 3.12.10. Testes novos em
  `test_adr_init.py` (K-14, K-16), `test_fix_weight.py` (K-17, K-18), `test_constitution_budget.py` (K-19) e
  `test_hooks.py` (K-20).
- **`doctor` 4.10.1 × 4.10.2 sobre o MESMO estado real de 11 projetos** (somente leitura; 4.10.1 = tag
  extraída numa pasta temporária): só `kit_behind` (nota) em P1, P2, P5 e P6, que estavam na 4.10.1.
  A primeira rodada mostrou também `managed_file_edited` em P2 (`.sdd/README.md`), efeito de eu ter
  acrescentado texto ao README gerenciado no K-19; revertido (decisão 3 do PLAN).
- **`update --dry-run` nos 9 projetos que usam o kit atual:** nada gravado (`.sdd/` com a mesma lista de
  arquivos, tamanhos e datas antes e depois). P1, P2, P5 e P6 só trocam `kit_version`; P4 e P11 atualizam
  `templates/audit.template.md`; P7, P9 e P10 atualizam skills (`sdd-close`, `sdd-decide`...).
  Os dois `hand-edited` do P2 são os antigos.
- **`update` real em cópia do P4 (de 4.10.0):** atualiza o template, `kit_version` vai a 4.10.2, as notas
  da versão saem, `doctor` limpo.

## Não verificado

- O texto de `adr init --dry-run` com `--json` vem depois das linhas da entrevista (ela imprime o
  levantamento antes de pedir a primeira resposta); quem lê o JSON precisa começar no `{`.
- O aviso do K-18 depende do `git check-ignore`; sem Git no PATH ele não aparece.
