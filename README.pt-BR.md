# sdd-cli

Estrutura para **Spec-Driven Development (SDD)** com agentes de código de IA.

O `sdd-cli` instala num projeto um kit metodológico pequeno e agnóstico de IDE (a pasta
`.sdd/`) e um atalho fino para o seu agente (Claude Code, Copilot, Cursor, Codex, Gemini CLI e
outros). O agente passa então por uma máquina de estados — decidir, roadmap, especificar,
implementar, fechar — em que a **constituição** e as **specs das etapas** são a fonte da
verdade e o disco é a verdade sobre o que existe. O CLI é deliberadamente "burro": copia
arquivos, grava um manifesto e audita o resultado. Todo o raciocínio fica em skills que rodam
dentro do agente.

[English](README.md)

## Início rápido

Requer **Python 3.12 ou superior**. Não é um pacote npm: instale com `pipx` ou `uv`.

```bash
pipx install git+https://github.com/MarioHBS/Protocolo-SDD.git   # versão mais recente (main)
# ou fixe uma versão:
pipx install git+https://github.com/MarioHBS/Protocolo-SDD.git@v4.2.1

cd seu-projeto
sddkit init            # escolha o idioma e os agentes de IA
sddkit doctor          # audite o resultado
sddkit manual          # manual completo
```

O comando é `sddkit` (desde a 4.5.0). O nome antigo, `sdd`, continua instalado como alias
deprecado: imprime uma linha de aviso em stderr e será removido na v5.

Guias por sistema (Windows, macOS, Linux × pipx, uv) em [docs/install/](docs/install/):
[English](docs/install/INSTALL.en.md) ·
[Português](docs/install/INSTALL.pt-BR.md) ·
[Español](docs/install/INSTALL.es.md).

Dependências opcionais do dashboard (`rich`, `textual`):
`pipx install "sdd-cli[dashboard] @ git+https://github.com/MarioHBS/Protocolo-SDD.git"`
(ou `pipx install ".[dashboard]"` a partir de um clone).

## O que o kit gerencia e o que deixa em paz

| Gerenciado pelo kit (substituído em `update`/`migrate`) | Seu (nunca sobrescrito) |
|--------------------------------------------------------|--------------------------|
| `.sdd/README.md`, `.sdd/skills/`, `.sdd/templates/`, atalhos dos agentes | `.sdd/constitution.md`, `.sdd/roadmap.md`, `.sdd/stages/`, `.sdd/CHANGELOG.md` (o histórico do seu projeto, não o do kit) |

Edições em arquivos gerenciados são detectadas pelo manifesto e guardadas em cópia antes da
substituição. As instruções dos skills são em inglês (confiabilidade entre agentes); os seus
artefatos usam o idioma escolhido no `init`.

## Comandos

| Finalidade | Comandos |
|------------|----------|
| Preparar | `init`, `discover`, `providers`, `update`, `migrate` |
| Diagnosticar | `doctor`, `fix`, `health`, `context`, `evaluate` |
| Trabalhar | `session`, `scaffold`, `track`, `seq`, `deps`, `impact` |
| Documentar | `document`, `adr`, `skills`, `manual` |
| Observar | `dashboard` |

Rode `sddkit <comando> --help` para detalhes, ou `sddkit manual` para tudo. Para um projeto que ainda
não existe, o skill `sdd-discover` produz um `discovery.md` revisado e um `discovery.json` que
`sddkit init CAMINHO --discovery discovery.json` importa.

## Skills

O método mora nos skills: um arquivo cada, em `.sdd/skills/`, carregado pelo seu agente conforme o
estado do projeto. `sddkit skills` lista todos com um resumo de uma linha, marca o do estado atual e
mostra quais estão desligados no projeto (somente leitura).

Seis são as **fases** da máquina de estados (`INITIALIZING -> DECIDING -> ROADMAP -> SPECIFYING ->
IMPLEMENTING -> CLOSING`, repetindo por etapa):

| Skill | Estado | O que faz |
|---|---|---|
| `sdd-init` | INITIALIZING | Começa o projeto: lê a sua descrição ou arquivo de TODOs e prepara o `.sdd/` |
| `sdd-decide` | DECIDING | O portão: faz as perguntas certas e trava as decisões estruturais antes de qualquer código |
| `sdd-roadmap` | ROADMAP | Divide o projeto em etapas e preenche o índice canônico |
| `sdd-specify` | SPECIFYING | Escreve a spec autocontida e o todo detalhado de uma etapa; audita antes de travar |
| `sdd-implement` | IMPLEMENTING | Constrói a etapa a partir da spec, mantendo o `todo.md` fiel durante o trabalho |
| `sdd-close` | CLOSING | Verifica a etapa contra a realidade, escreve o relatório e aponta a próxima |

Seis são **transversais** e valem em qualquer estado:

| Skill | O que faz |
|---|---|
| `sdd-audit` | Auditoria fria da spec antes de travá-la (etapas completas), registrada em `audit.md` |
| `sdd-discover` | Entrevista pré-projeto que escreve `discovery.md` e o `discovery.json` que o `init` importa |
| `sdd-document` | Planeja e produz a documentação do projeto (só com Documentation ligada) |
| `sdd-qa` | Receita de um verificador independente que confere a evidência de uma etapa e nunca edita código |
| `sdd-reconcile` | Realinha os índices (Current state, seção 5, `roadmap.md`) com o que existe em disco |
| `sdd-track` | Abre, governa e mescla trilhas paralelas trabalhadas por sessões separadas (só com trilhas ligadas) |

## Versões

Cada versão tem a sua branch, e a `main` sempre mostra a mais recente. As versões também têm tag
(`vX.Y.Z`). Veja [docs/branching.md](docs/branching.md) para a organização das branches e o
[CHANGELOG.md](CHANGELOG.md) para o que mudou no kit. Dentro de um projeto, `sddkit update --notes`
imprime as mesmas notas entre o kit instalado e o que você tem (o `.sdd/CHANGELOG.md` do projeto é
outro arquivo: o histórico dele, não o do kit).

| Versão | Branch | Tag | Situação |
|--------|--------|-----|----------|
| 4.2.1 | [`4.2.1`](https://github.com/MarioHBS/Protocolo-SDD/tree/4.2.1) | `v4.2.1` | **Mais recente** — `main` |
| 4.2.0 | [`4.2.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/4.2.0) | `v4.2.0` | Discovery, dashboard `--ui web`, EDD com fonte única |
| 4.1.0 | [`4.1.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/4.1.0) | `v4.1.0` | Contexto por sessão, trilhas verificáveis, documentação ativa |
| 4.0.0 | [`4.0.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/4.0.0) | `v4.0.0` | Sessões, diagnósticos, inteligência do projeto |
| 3.3.0 | [`3.3.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/3.3.0) | `v3.3.0` | Providers e trilhas paralelas opt-in |
| 3.2.0 | [`3.2.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/3.2.0) | `v3.2.0` | Trilhas paralelas sem git worktree |
| 3.1.0 | [`3.1.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/3.1.0) | `v3.1.0` | `sdd update` |
| 3.0.0 | [`3.0.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/3.0.0) | `v3.0.0` | Snapshot pré-Git |
| 2.2.0 | [`2.2.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/2.2.0) | `v2.2.0` | Snapshot pré-Git |
| 2.1.0 | [`2.1.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/2.1.0) | `v2.1.0` | Snapshot pré-Git |
| 2.0 | [`2.0`](https://github.com/MarioHBS/Protocolo-SDD/tree/2.0) | `v2.0` | Snapshot pré-Git |

As versões 2.0 a 3.0.0 são anteriores ao histórico Git deste repositório: cada branch é um
único commit, extraído do zip da release arquivada, sem histórico commit a commit.

As próximas versões planejadas estão descritas na branch
[`roadmap`](https://github.com/MarioHBS/Protocolo-SDD/tree/roadmap).

## Estrutura do repositório

```text
src/sdd_cli/         código do CLI; content/ guarda o kit copiado para os projetos
tests/               suíte pytest
docs/                guias de instalação, modelo de branches e (nas branches de versão) notas da release
CHANGELOG.md         o que mudou em cada versão
CONTRIBUTING.md      como reportar problemas e propor mudanças
```

## Contribuindo

Atritos encontrados ao usar o kit são a contribuição mais valiosa. Veja
[CONTRIBUTING.md](CONTRIBUTING.md).

## Licença

[MIT](LICENSE) © 2026 Mário Henrique
