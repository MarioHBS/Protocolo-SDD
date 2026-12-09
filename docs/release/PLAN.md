# Estágio 10 — 4.11.0: gramática fixa opcional para critérios de `evals.md` (EARS)

**Tema:** um critério de aceitação pode, opcionalmente, seguir uma gramática fixa — inspirada na
notação EARS do Kiro — dentro da mesma linha que já existe hoje, tornando o critério mais fácil
de checar mecanicamente, sem obrigar nenhum projeto já escrito em prosa livre a migrar.
**Pré-requisito:** nenhum técnico. Reaproveita e corrige o parser de EDD já existente
(`_edd_migration_plan`/`_acceptance_section`, `cli.py`), que esta mesma avaliação (2026-10-01)
achou frágil num projeto real.
**Gate de saída:** suíte e ruff verdes; fixture com critério em prosa livre e um em EARS, ambos
válidos para o parser de EDD; fixture reproduzindo o formato exato do projeto real (sem travessão,
cabeçalho em português) migrando sem "ambiguous".

## Contexto

Pedido do dono (2026-10-01): incorporar uma gramática fixa junto aos critérios como eles
funcionam hoje, mantendo compatibilidade — "não tem problema se a lógica do teste for em inglês".
A pergunta de compatibilidade tem resposta direta: a gramática entra **dentro** do campo de texto
que já existe na linha (`E-NNN <estado> <texto> — evidence: ...`); o ID, o estado (`[x]`/`[-]`/
`[!]`) e o campo `evidence:` não mudam. É aditivo, não substitui o formato livre.

---

### V-01 — Sintaxe opcional "WHEN ... THE SYSTEM SHALL ..." dentro da linha de eval existente

- **Status:** planejado
- **Origem:** pedido do dono (2026-10-01), inspirado na notação EARS do Kiro ("WHEN [condição]
  THE SYSTEM SHALL [comportamento]"; ver pesquisa externa da mesma sessão).
- **Evidência:** hoje uma linha de `evals.md` é `- [x] E-001 texto livre — evidence: ...`; a
  IP-006 (absorvida na 4.1.0) corrigiu os estados, mas não a gramática do "texto livre". O
  parser de EDD (`_edd_migration_plan`, `cli.py:2211`) já depende de uma forma mínima de
  pontuação (`E-\d{3}\s+[—-]\s+texto`) para funcionar — ou seja, já existe uma gramática
  implícita no código; ela só não está declarada nem ensinada ao agente que escreve o critério.
- **Causa raiz:** a convenção de pontuação do parser nunca foi promovida a formato documentado;
  cada projeto escreve o "texto" como narrativa solta, sem estrutura.
- **Solução provável:** manter a linha exatamente como hoje (ID, estado, evidência); dentro do
  campo de texto, oferecer como convenção **opcional** a forma `WHEN <condição> THE SYSTEM SHALL
  <comportamento>`, mantida literalmente em inglês por design — mesmo tratamento que
  `schema_version` já recebe no contrato de descoberta (`sdd-discovery/v1`): convenção fixa,
  independente do idioma do projeto. A forma livre continua válida ao lado dela.
  `sdd-specify`/`templates/evals.template.md` passam a mostrar os dois exemplos lado a lado.
  Nenhum projeto existente precisa migrar.
- **Riscos e testes:** gramática forçada demais vira ruído para um critério simples ("build
  passa sem erro"). Mantê-la opcional, nunca exigida, resolve isso. Teste: fixture com um
  critério em prosa livre e um em EARS no mesmo `evals.md`, ambos continuam válidos para o
  parser de EDD.
- **Dependências:** nenhuma.
- **Propaga por:** `sdd update` (template, skill `sdd-specify`).

### V-02 — Corrigir a fragilidade real do parser de EDD achada nesta sessão

- **Status:** planejado
- **Origem:** achado ao medir `sdd migrate --edd-source-of-truth --dry-run` num projeto real
  (KNN) nesta sessão (2026-10-01) — achado direto da avaliação, não um `IP-NNN` já registrado no
  projeto.
- **Evidência:** o comando falhou com `ambiguous: existing evals.md has no parseable E-NNN
  criteria` nas 3 etapas fechadas do projeto porque o parser (`cli.py:2215`, regex em
  `_edd_migration_plan`) só reconhece `E-NNN <travessão> texto`, e o projeto escreve `E-NNN
  texto`, sem travessão; a quarta etapa falhou com `spec.md has no §5 Acceptance criteria`
  (`cli.py:2205`) porque o parser procura o cabeçalho literal em inglês `## 5. Acceptance
  criteria`, e a spec do projeto usa `## 5. Critérios de aceitação`. A correção que o próprio
  `doctor` recomenda (`sdd migrate --edd-source-of-truth`) não roda nesse projeto por causa
  disso.
- **Causa raiz:** este parser foi escrito contra um formato e um idioma únicos, sem reaproveitar
  o reconhecimento de cabeçalho localizado que o kit já tem em outro detector (R2-02, para
  trilhas e índice de etapas).
- **Solução provável:** alinhar este parser ao mesmo mecanismo de reconhecimento de cabeçalho
  localizado que o R2-02 já introduziu; aceitar travessão e hífen simples como separador entre o
  ID e o texto.
- **Riscos e testes:** teste de fixture com o formato exato do projeto real (sem travessão,
  cabeçalho em português) migrando sem `ambiguous`.
- **Dependências:** nenhuma; útil fazer antes de ou junto com V-01, mas não bloqueia.
- **Propaga por:** só código.
