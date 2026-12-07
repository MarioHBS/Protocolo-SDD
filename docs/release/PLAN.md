# Plan — sdd-cli 4.10.3

**Branch:** `4.10.3` (de `main` = 4.10.2) · **Idioma:** português

Tema: numa pasta com mais de cem etapas, as abertas ficam no fim da lista. Pedido do dono depois de um
teste em P2: mostrar as etapas abertas primeiro, ligável e desligável, recomendado acima de 100 etapas,
gastando o mínimo de tokens.

## Itens

- **A-01** `sddkit active <on|off|sync>`: um link por etapa aberta (`spec.md` sem `report.md`, trilhas
  inclusive) em `.sdd/stages/_active/`, e `.sdd/ACTIVE` com o mesmo em texto.
- **A-02** Atualização sozinha e sem saída: hook `post-edit` (arquivos de `.sdd/`), `context` e
  `session sync`.
- **A-03** Nota `active_view_recommended` no `doctor` acima de 100 etapas, até o dono ligar ou desligar.
- **A-04** O `rglob` atravessa junction no Windows: as varreduras do kit ignoram `stages/_active/`, e as
  contagens de etapas ignoram pastas que começam com `_`.

## Decisões

1. **É só visualização.** Nenhuma etapa muda de lugar e o estado continua na constituição.
2. **A chave fica no manifesto** (`features.active_view`), não nas Settings: não custa tokens por sessão.
3. **Junction no Windows, link simbólico nos demais.** Não exige administrador. Só links são removidos.
4. **Nada em skills, templates, shims ou README gerenciado.** O agente não precisa saber do recurso.
5. **Arquivar etapas fechadas (`stages/_closed/`) foi descartado:** medido em cópia, quebrava 332
   referências em 54 arquivos e `scaffold` deixava de resolver a etapa.

## Gate de saída

Suíte e `ruff` verdes; ponta a ponta numa cópia de projeto com mais de 200 etapas; `doctor` 4.10.2 × 4.10.3
sobre o mesmo estado real dos projetos, só com `kit_behind` e a nota nova; `update --dry-run` sem gravar.
