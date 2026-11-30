# Plan — sdd-cli 4.10.2

**Branch:** `4.10.2` (de `main` = 4.10.1) · **Idioma:** português

Tema: correções pequenas. Atritos registrados em 2026-11-27 e 28 por P1 (IP-022), P2 (IP-016) e P5
(IP-015), lidos na vistoria de 2026-11-30. Escopo pedido pelo dono: "atualização rápida de correção de
pequenos problemas"; as melhorias grandes foram para os estágios 11, 16 e 23 do plano.

## Itens

- **K-14** (P1/IP-022, 1) `adr init --dry-run` sem entrada útil lista o levantamento e sai 0; sem resposta
  alguma, o erro cita `--answers` e não promete `--resume`.
- **K-15** (P1/IP-022, 2) **descartado**: um §7 com texto depois de "não há ADRs" ser lido como "não se
  aplica" é o comportamento decidido na 4.10.0 (`tests/test_adr.py:302-305`); o projeto disse que não tem
  ADRs. Mudar isso é decisão, não defeito.
- **K-16** (P5/IP-015) registro reconstruído nasce com `[unknown: ...]` em `Consequences`.
- **K-17** (P2/IP-016, 2 e 3; P11/IP-001) `fix --weight`/`--slim` dizem o custo (tabelas, linhas, bytes).
- **K-18** (P2/IP-016, 4) aviso quando o `fix` cria `.pre-fix-backup/` e o Git o vê.
- **K-19** (P2/IP-016, 5) dica do `doctor` com a linha exata de `Constitution max size` e a versão do kit.
- **K-20** (P2/IP-016, 7) arquivo de processo (`CLAUDE.md`, `AGENTS.md`, pastas de shim) não aciona o
  aviso de footprint do hook `pre-edit` nem o `track_unclaimed_touch` do `track verify`.

## Decisões

1. **K-17 é resumo, não diff** (a coluna `Weight` mexe em uma célula por linha; um diff seria ruído).
2. **K-18 só avisa**; o `fix --gitignore` segue separado (A-17 adiado).
3. **K-19 não mexe no README gerenciado do kit.** Primeiro mexi, e o gate mostrou `managed_file_edited` novo
   no P2 (que editou o README à mão, IP-018). O `USAGE.md` já documenta as duas linhas de Settings.
4. **K-20 vale também para o `track verify`**, para o hook e o `verify` não discordarem.
5. **P11/IP-008 descartado:** a marca do atalho global não é defeito.

## Fora desta release

P11/IP-005, 006, 007; P2/IP-016 itens 9, 10, 11; P5/IP-014; P1/IP-023. Estão no plano privado (estágios 11,
16, 23 e adiados).

## Gate de saída

Suíte e `ruff` verdes com um teste por item; `doctor` 4.10.1 × 4.10.2 sobre o mesmo estado real dos 11
projetos, só com as diferenças previstas; `update --dry-run` nos projetos sem gravar nada; `update` real em
cópia.
