# Notas — sdd-cli 4.12.0

Feito em 2026-12-09 na branch `4.12.0` (de `main` = 4.11.0). Dois estágios reunidos a pedido do dono: o nível
de documentação (L-01 a L-03) e o `sdd-qa` com o agente de auditoria (Q-01 a Q-05). 971 testes (882 antes, 89
novos), `ruff` limpo, Python 3.12, Windows 11. **Publicada** em 2026-12-09 (tag `v4.12.0`, `main` por fast-forward, push de branch, tag e `main`) com a confirmação do dono.

## Verificação

- **`pytest` e `ruff check src tests`:** 971 passed, ruff limpo.
- **Cópias dos 12 projetos reais** (`.sdd/`, `.claude/agents`, shims; fora do repositório de cada um):
  `doctor` 4.11.0 × 4.12.0, `update --dry-run` e `migrate --to v4 --dry-run` com a 4.12.0. Nenhum dos três
  mudou a cópia (hash da árvore igual antes e depois), `doctor` sai com o mesmo status (0) nos 12, e nenhuma
  nota some. O que aparece de novo, por projeto:
  - `audit_agent_model` (nota) em 10 projetos (P1, P2, P4 a P7 e P9 a P12), que têm o agente do kit sem a linha
    `model:`; `update` atualiza o texto do agente e **não** acrescenta a linha. P3 já tem `model: opus` (escrito
    à mão em 2026-12-04; a 4.12.0 o lê como escolha, não como edição) e o agente do P8 não é
    gerenciado (é do dono), então nenhum dos dois gera a nota;
  - `documentation_level_unconfirmed` (nota) onde `Documentation: on` e não há `documentation.json` (P1, P3, P4,
    P8, P11, P12): o nível é lido como `minimal` até o dono escolher;
  - P2: `managed_file_edited` (aviso) no `.sdd/README.md`. O README do P2 é idêntico ao da 4.11.0 e o manifest
    guarda um hash mais antigo, então o `doctor` da 4.11.0 o aceitava por igualar o pacote; com o README novo da
    4.12.0 ele passa a divergir dos dois. Não vem da mudança de nível nem do `model:`: o `update` o preserva como
    "hand-edited" (já o fazia com o `track-state.template.md`). Resolver é decisão do dono (restaurar ou mesclar).
- **Ponta a ponta em pasta nova:** `init --provider claude --docs comprehensive -y` grava `Documentation:
  comprehensive`, `documentation_level` no manifest e o agente com `model: opus`; `--audit-model inherit` grava
  `inherit`; `doctor` sai limpo nos dois.

## Decisões do dono desta release

- **Q-05:** o kit instala `model: opus`, mas pergunta se o projeto prefere `inherit` (`sdd init`, `--audit-model`;
  sem terminal = `opus`). Um agente que o `update` acrescenta a projeto sem agente também recebe `opus` e o diz.

## Escolhas de implementação que o plano não fixava

- O hash do manifest ignora só a linha `model:` do front matter (`manifest.hash_file` e `hash_variants`). Assim
  escolher o modelo à mão nunca vira `managed_file_edited`, e o `update` troca o texto do agente sem mexer no
  `model:` do projeto (mantém o valor; não cria a linha). É a única forma de cumprir "a atualização não pode
  sobrescrever um `model:` que o projeto já fixou" sem tocar em cada comparação de hash do `cli.py`.
- `audit_agent_model` é nota só quando **falta** a linha. Com `opus` ou `inherit` escrito não há nota: a escolha
  já está feita e repeti-la a cada `doctor` seria ruído (o plano falava em "nota com o valor").
- L-03: o espelho guarda no marcador o hash do que gerou. É isso que distingue "defasado" (regenera) de "editado
  à mão" (recusa) mesmo com o marcador presente. Um plano antigo, sem o campo `mirror`, não muda: o
  `decisions.md` escrito à mão continua do dono.
- L-03: `comprehensive` ganha `DOC-009-decisions.md` no fim do preset, sem renumerar os outros oito.
- L-02: `--docs` sem valor passou a gravar `minimal` (antes `on`); com `Documentation: on` o `doctor` continua
  aceitando, e o teste de `init` que fixava `on` foi atualizado.

## Não verificado

- As perguntas interativas do `init` (nível e modelo) foram exercitadas com `input` simulado, não num terminal
  real (o ambiente desta sessão não tem TTY).
- `fix --features` com `Documentation:` em nível foi coberto por teste, não rodado em projeto real.
- O espelho de decisões não foi gerado em projeto real (nenhum dos 12 tem plano `medium` com ADR; é caminho novo).
- Linux e macOS não testados (as suítes de `sdd-cli` rodam só no Windows aqui).
