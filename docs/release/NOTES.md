# Notas — sdd-cli 4.11.0

Feito em 2026-12-09 na branch `4.11.0` (de `main` = 4.10.3). Duas mudanças (V-01 e V-02), 882 testes,
`ruff` limpo. **Preparada, não publicada:** falta a confirmação do dono para a tag `v4.11.0`, o
fast-forward de `main` e o push.

## Verificação

- **`pytest` e `ruff check src tests`:** 882 passed (864 antes, 18 novos em `test_acceptance_parser.py`),
  ruff limpo, Python 3.12, Windows 11.
- **Ponta a ponta no formato do KNN** (`## 5. Critérios de aceitação` e `E-001 texto`, sem travessão), na
  mesma pasta, só trocando a branch: a 4.10.3 responde `ambiguous: 001-busca: spec.md has no §5 Acceptance
  criteria`; a 4.11.0 planeja a etapa (`evals.md (E-001); spec §5 → See evals.md`).
- **Aplicar a migração:** o cabeçalho do projeto fica como estava e uma segunda execução diz `Already
  migrated`.
- **EARS:** um `evals.md` com um critério em EARS e outro em prosa migra sem `ambiguous`.

## Não verificado

- `doctor` 4.10.3 × 4.11.0 e `update --dry-run` nos projetos reais (a rodada dos 12 da 4.10.3 não foi
  repetida). A mudança toca só a leitura do §5 e das linhas de `evals.md`, mas isso fica para antes de publicar.
- Cabeçalhos do §5 além dos três listados (`Acceptance criteria`, `Critérios de aceitação`, `Critérios de
  aceite`): continuam dando `ambiguous`, por desenho.
