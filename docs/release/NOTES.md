# Notas — sdd-cli 4.10.3

Feito em 2026-12-07 na branch `4.10.3` (de `main` = 4.10.2). Um recurso opcional (A-01 a A-04), 864 testes,
`ruff` limpo. **Não publicada:** falta a confirmação do dono para tag, push e reinstalação.

## Verificação

- **`pytest` e `ruff check src tests`:** 864 passed, ruff limpo, Python 3.12, Windows 11. Testes novos em
  `test_active.py`.
- **Ponta a ponta numa cópia de P2 (208 etapas):** a nota aparece e some após `active on`; o hook
  `post-edit` cria o link sem imprimir nada; um mojibake plantado na etapa aberta é contado em 1 arquivo;
  `impact` devolve 1 ocorrência; a busca e o glob do Claude Code mostram a etapa uma vez; `git status` não
  vê `_active/` nem `ACTIVE`; `active off` remove os dois e a etapa fica intacta.
- **Tempo:** atualizar a vista com 209 etapas leva cerca de 24 ms. A primeira versão levava 245 ms (um
  `stat` por pasta e por arquivo); passou a usar `scandir` e a consultar `report.md` antes de `spec.md`.
- **`doctor` 4.10.2 × 4.10.3 sobre o mesmo estado real de 12 projetos** (somente leitura): só `kit_behind`
  (nota) e, em P2, `active_view_recommended`.
- **`update --dry-run` nos 12:** `.sdd/` com os mesmos arquivos, tamanhos e datas antes e depois.

## Não verificado

- Linux e macOS: o caminho de link simbólico não foi executado.
- Apagar `_active/` pelo Explorer do Windows. Por linha de comando (6 formas) a etapa não foi apagada.
- Disco sem suporte a junction (FAT, rede): o `sync` registra o aviso e segue; não testado.
