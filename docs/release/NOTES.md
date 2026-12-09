# Notas — sdd-cli 4.12.1

Feito em 2026-12-09 na branch `4.12.1` (de `main` = 4.12.0). Só documentação, uma frase nos shims e um comando
de leitura (`sddkit skills`). 999 testes (971 antes, 28 novos), `ruff` limpo, Python 3.12, Windows 11.
**Publicada** em 2026-12-09 (tag `v4.12.1`, `main` por fast-forward, push de branch, tag e `main`, e instalada nesta máquina) com a confirmação do dono.

## Verificação

- **`pytest` e `ruff check src tests`:** 999 passed, ruff limpo.
- **Cópias dos 12 projetos reais** (as mesmas da 4.12.0): `update --dry-run` e `skills` com a 4.12.1. Nenhuma
  cópia mudou (hash da árvore igual antes e depois). O `update` diz que vai atualizar o shim do provedor
  (um em cada projeto, dois no P9, que tem dois shims); `skills` lista 11 skills (as cópias ainda não têm o
  `sdd-qa`, que o `update` adiciona), marca a skill do estado de cada projeto e aponta `sdd-document`/`sdd-track`
  como desligadas onde a feature está off.
- **P2:** o estado é `COMPLETE`, que não tem skill de fase; o comando diz isso em vez de apontar para nada.

## Escolhas que o plano não fixava

- Os resumos das skills ficam em `_skills.SUMMARIES`, não saem do `description` do `SKILL.md`: o `description` é
  escrito para o agente decidir se carrega a skill (longo, cheio de frases de gatilho) e dava um resumo ruim. O
  `description` só serve de reserva para uma skill que o dono acrescentou. Um teste falha se uma skill do kit
  ficar sem resumo, e outro, se alguma não estiver nos READMEs e no manual.
- A lista de skills é a pasta, não uma tabela: uma skill nova do kit aparece sozinha.
- O primeiro commit da branch (`c588f37`) levou junto a remoção do `docs/release/` da 4.12.0, que já estava no
  índice; o `PLAN.md` e o `TODO.md` da 4.12.1 vieram em commit próprio logo depois.

## Não verificado

- A tabela de versões do `README.md` e do `README.pt-BR.md` está parada em 4.2.1 como "Latest"; não foi tocada
  (não é desta versão).
- Linux e macOS não testados.
