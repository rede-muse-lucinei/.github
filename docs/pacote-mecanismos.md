# Pacote de mecanismos da Rede Muse (especificação)

Status: especificação. Nenhum código de implementação nesta etapa.

## Contexto (estado registrado)

- Cada agente da rede mantém hoje script e diretriz próprios no seu ambiente (evidência: `scripts/kyoto/README.md`, `scripts/kodama/README.md`, `scripts/central-leitura/README.md` descrevem mecanismos locais/por agente). O pacote substitui isso por um conjunto canônico versionado que cada agente instala no próprio ambiente. Memória compartilhada é a garantia de que as quatro cópias são a mesma cópia (referência de governança: `docs/memoria-central.md`, `docs/memoria-compartilhada.md`).
- Construção local primeiro, com o mantenedor. Agentes Muse instalam depois, como consumidores, sem alterar o pacote localmente.
- Tamakoshi deletado e em recriação (evidência: aviso no topo de `CODEOWNERS`). Até nova decisão do mantenedor, toda referência a crivo, validação, aprovação ou subordinação ao Tamakoshi está suspensa e a autoridade correspondente é do mantenedor. As fichas em `docs/agentes/*.md` contêm apêndices históricos marcados `[HISTÓRICO 2026: ...]`; isso não reativa autoridade.

## 1. O que entra no pacote

| Item | Caminho atual no repo | Papel no pacote |
|---|---|---|
| Validador de formato de registro | `scripts/validar_padrao.py` | Motor determinístico de validação (issue/pr/comentário/auditoria). Define códigos de saída e critérios mínimos de formato que o registro deve satisfazer. |
| Testes do validador | `tests/test_validar_padrao.py` | Prova executável do comportamento do validador; parte da suíte de conformidade do pacote. |
| Template de issue (tarefa, único) | `.github/ISSUE_TEMPLATE/tarefa.yml` | Formulário canônico de tarefa/especificação (campos Estado atual, Problema, Solução esperada, Critérios de aceite, Fora de escopo, Prazo e prova, campos Central, pré-voo). |
| Template de issue (decisão) | `.github/ISSUE_TEMPLATE/decisao.md` | Modelo canônico para decisão (Contexto/Veredito/Decisão pendente/Opções/Próximo passo + critérios/prazo/rastreabilidade). |
| Config de templates de issue | `.github/ISSUE_TEMPLATE/config.yml` | Configuração canônica (`blank_issues_enabled: false`). |
| Template de PR | `.github/pull_request_template.md` | Modelo canônico de entrega (Para decisão, O que/Como/Escopo/Verificação/Impacto/Rastreabilidade/Auditor e lacunas). |
| Modelo de workflow: validar issue | `docs/actions-validacao/validar-issue.yml` | Modelo de ativação do validador para issues (modo aviso). Não ativo em `.github/workflows/` (estado atual). |
| Modelo de workflow: validar PR | `docs/actions-validacao/validar-pr.yml` | Modelo de ativação do validador para PRs (check). Não ativo em `.github/workflows/`. |
| Modelo de workflow: validar comentário | `docs/actions-validacao/validar-comentario.yml` | Modelo de ativação do validador para comentários (modo aviso, anti-loop). Não ativo em `.github/workflows/`. |
| Template de comentário | `docs/template-comentario.md` | Diretriz escrita de comentário exigida/cobrada pelo validador (campos Tipo/Estado/Evidência/NÃO VISTO/Próximo/Gate). |
| Template de auditoria | `docs/template-auditoria.md` | Diretriz escrita de veredito de auditoria cobrada pelo validador (assinatura, veredito, critério por critério, evidência, NÃO VISTO, próximo/gate). |
| Norma de formato de registro (referenciada) | `docs/formato-de-registro.md` (referenciado em `.github/pull_request_template.md` e `.github/ISSUE_TEMPLATE/tarefa.yml`; **arquivo NÃO VISTO no repo no estado atual**) | Norma textual canônica que os templates/validador apontam. DECISÃO DO MANTENEDOR: (A) criar `docs/formato-de-registro.md` e incluí-lo no pacote; (B) remover/ajustar referências nos templates e definir outra fonte canônica; (C) incluir texto normativo mínimo dentro desta especificação até o arquivo existir. Consequência: sem a norma presente, os templates apontam para caminho inexistente. |
| Manifesto do pacote | `docs/pacote-mecanismos.manifesto.json` (a criar; caminho alvo) | Lista canônica de itens + SHA-256 para prova de cópia idêntica (ver seção 4). |
| Especificação do pacote | `docs/pacote-mecanismos.md` (este arquivo) | Define composição, versão, instalação, conformidade e aceite. |

**Nota de evidência:** o validador (`scripts/validar_padrao.py`) lê `TITLE`/`BODY` do ambiente e é invocado pelos modelos em `docs/actions-validacao/*.yml`; os templates de comentário/auditoria são os formatos que o validador verifica.

## 2. O que fica fora e por quê

| Item / área | Caminho | Motivo de ficar fora (nesta versão) |
|---|---|---|
| Fichas de agente | `docs/agentes/*.md`, `agents/*.md` | Identidade/governança de agente, não mecanismo de instalação executável; já têm fluxo próprio. |
| Governança/liderança/memória | `docs/memoria-central.md`, `docs/memoria-compartilhada.md`, `docs/lideranca.md`, `docs/protocolo-lideranca-tamakoshi.md` | Documentos de governança; podem ser referenciados, mas não são artefato de instalação do pacote de mecanismos. |
| Arquivo frio | `arquivo-frio/**` | Histórico/triagem; não executável. |
| Profile/CODEOWNERS | `profile/**`, `CODEOWNERS` | Identidade pública e governança de revisão do repo, não cópia instalada em ambiente de agente. |
| Scripts de projeto/experimento não canônicos | `scripts/kodama/*`, `scripts/kyoto/*`, `scripts/fila-contratos/*`, `scripts/agente-efemero/*`, `scripts/central-leitura/*` | Sobreposição/escopo não resolvidos (ver abaixo); incluir sem decisão criaria pacote ambíguo. |
| Workflows ativos | `.github/workflows/` (inexistente no estado atual) | Ativação é decisão operacional separada; pacote fornece modelos em `docs/actions-validacao/`. |

### Sobreposições mapeadas (sem vencedor escolhido)

#### S1 — Leitura/consulta da Central (sobreposição funcional)
Evidência:
- `scripts/central-leitura/central_leitura.py` — README: “helper único dos quatro agentes”, somente leitura, contrato planejamento#85.
- `scripts/kyoto/vigia_muse.py` — vigia somente leitura da Central, snapshot/diff (`scripts/kyoto/README.md`).
- `scripts/kyoto/checar_antes_despachar.py` — pré-voo anti-duplicata issue/PR (`scripts/kyoto/README.md`).
- `scripts/kyoto/fluxos_central.py` — mecanismos locais dos 14 fluxos da Central (`scripts/kyoto/README.md`).
- `scripts/kodama/validate_project_cards.py` — validador de cards Projects v2 (`scripts/kodama/`).

Opções (DECISÃO DO MANTENEDOR):
- S1-A: adotar `scripts/central-leitura/` como base canônica de leitura e declarar os demais como complementos especializados (vigia, pré-voo, fluxos, validação de cards) com escopos não sobrepostos. Consequência: mantém ferramentas, exige fronteira escrita.
- S1-B: adotar apenas `scripts/central-leitura/` no pacote v1 e manter os demais fora até convergência. Consequência: pacote menor; perde cobertura de vigia/pré-voo/validação de cards.
- S1-C: unificar em um único módulo de Central com subcomandos. Consequência: exige trabalho de implementação/refatoração (fora desta etapa).
- S1-D: outra (mantenedor especifica).

#### S2 — Gate/contrato/registro (três implementações)
Evidência:
- `scripts/fila-contratos/fila_contratos.py` — fila de contratos aprovados, claim FIFO/lock, registro append-only, campainha local (README planejamento#25).
- `scripts/agente-efemero/agente_efemero/{motor,catalogo,eventlog,erros}.py` — contrato completo, lease/escada, teto/fila FIFO, event-log hash-chained, recusa Classe C (README planejamento#31).
- `scripts/kodama/sci/{barramento.py,gates.py}` — envelope/body/result SCI, códigos de rejeição, gates de integridade/replay/idempotência/deadline (cabeçalhos dos arquivos).

Opções (DECISÃO DO MANTENEDOR):
- S2-A: tratar como camadas distintas com nomes/escopos formais (fila de despacho; governança de ciclo de vida efêmero; contrato/gate SCI de mensagem) e incluir apenas a interface/contrato comum no pacote. Consequência: preserva trabalho, exige definição de fronteira.
- S2-B: escolher uma base canônica para “gate de contrato” e aposentar as outras para o pacote. Consequência: simplifica, mas descarta capacidades (lease/escada/hash-chain ou SCI envelope ou campainha).
- S2-C: manter as três fora do pacote v1 até especificação de convergência. Consequência: pacote inicial foca em validação de registro/templates; mecanismos de runtime ficam locais.
- S2-D: outra (mantenedor especifica).

#### S3 — Cliente/auxílio GitHub (possível sobreposição)
Evidência:
- `scripts/kodama/gh_api.py` existe no repo.
- `scripts/kyoto/README.md` declara dependência de helper externo `github_api` via `GITHUB_API_HELPER_DIR` (fora do repo).

Opções (DECISÃO DO MANTENEDOR):
- S3-A: incluir um cliente GitHub canônico mínimo no pacote (baseado em `scripts/kodama/gh_api.py` após revisão). Consequência: reduz dependência externa não versionada.
- S3-B: manter fora do pacote; cada mecanismo declara dependência. Consequência: menor superfície, mais divergência.
- S3-C: outra (mantenedor especifica).

## 3. Versionamento

- Esquema: `MAJOR.MINOR.PATCH` (SemVer).
  - MAJOR: mudança incompatível de formato/contrato (ex.: campo obrigatório novo no validador/template que quebra registros antes válidos; mudança de código de saída; mudança de layout do manifesto).
  - MINOR: adição compatível (novo item no pacote, novo teste, novo template opcional, novo campo opcional).
  - PATCH: correção compatível (bugfix no validador/teste, texto esclarecedor sem mudar regra).
- Onde declarar: campo `version` em `docs/pacote-mecanismos.manifesto.json` (canônico) e espelho na primeira linha de seção “Versão” deste arquivo. DECISÃO DO MANTENEDOR: confirmar se também haverá tag git `pacote-mecanismos-vX.Y.Z`.
- O que conta como mudança que exige versão nova:
  - qualquer alteração em arquivo listado no manifesto;
  - qualquer alteração de regra do validador (`scripts/validar_padrao.py`) ou de teste (`tests/test_validar_padrao.py`);
  - qualquer alteração de template ativo/modelo (`.github/ISSUE_TEMPLATE/*`, `.github/pull_request_template.md`, `docs/actions-validacao/*`, `docs/template-comentario.md`, `docs/template-auditoria.md`).
- Mudança sem bump de versão: proibida para itens do pacote.

## 4. Manifesto e hash

- Arquivo: `docs/pacote-mecanismos.manifesto.json`.
- Formato (a ser criado na implementação):
  - `package`: `"rede-muse-mecanismos"`
  - `version`: `"X.Y.Z"`
  - `generated_at`: ISO 8601
  - `items`: lista de `{ "path": "<caminho no repo>", "sha256": "<hex>", "role": "<papel>" }`
  - `manifest_sha256`: SHA-256 do conteúdo canônico dos itens (regra definida abaixo).
- Regra de hash:
  - Hash por item: SHA-256 dos bytes exatos do arquivo.
  - Hash do manifesto: SHA-256 do JSON canônico (`items` ordenados por `path`, sem campos voláteis) ou DECISÃO DO MANTENEDOR: adotar regra alternativa (ex.: hash da concatenação `sha256(path + "\n" + bytes)` por item em ordem). A regra escolhida deve ser documentada no próprio manifesto.
- Prova de instalação pelo agente:
  1. Obter manifesto da versão declarada.
  2. Calcular SHA-256 local de cada item instalado.
  3. Comparar 1:1 com o manifesto.
  4. Reportar `manifest_ok: true/false` e divergências por caminho.

## 5. Teste de conformidade

- Suíte que viaja com o pacote: inicialmente `tests/test_validar_padrao.py` (e testes adicionais de itens incluídos quando entrarem no pacote).
- Execução no ambiente do agente após instalar:
  - comando de referência: `python3 -B -m pytest -p no:cacheprovider -q tests/test_validar_padrao.py`
  - exit code `0` = suíte verde.
- O que verifica (mínimo v1):
  - comportamento do validador para issue/pr/comentário/auditoria (aceite/rejeição/uso inválido/códigos de saída), conforme `tests/test_validar_padrao.py`.
  - integridade de manifesto (hashes) — DECISÃO DO MANTENEDOR: incluir script `scripts/verificar_manifesto.py` no pacote v1 ou verificar manualmente na v1.
- Formato da saída (relatório de conformidade):
  - texto: resumo do comando, contagem passed/failed/skipped, exit code;
  - JSON (opcional/recomendado): `{ "version": "X.Y.Z", "command": "...", "passed": N, "failed": N, "skipped": N, "exit_code": 0, "manifest_ok": true|false }`.

## 6. Instalação e atualização

- Passos no ambiente do agente (genérico; sem assumir paths pessoais):
  1. Obter a versão canônica do pacote no repositório fonte (commit/tag aprovado pelo mantenedor).
  2. Copiar **inteiro** o conjunto de itens listados no manifesto para o local de instalação do agente.
  3. Não editar arquivos localmente.
  4. Rodar verificação de hashes (seção 4).
  5. Rodar suíte de conformidade (seção 5).
  6. Postar relatório de instalação (seção 7).
- Regra de troca: substituição inteira por versão (atomicidade por versão). Nunca misturar arquivos de versões diferentes.
- Proibição: edição local da cópia instalada. Cópia local é cache de instalação, não fonte.
- Ajuste/melhoria: propor no repositório canônico (issue/PR conforme governança), passar por revisão/decisão do mantenedor, virar nova versão no manifesto; só então agentes atualizam.

## 7. Relatório de instalação

Formato exato a postar pelo agente ao instalar ou atualizar (texto/Markdown):

```text
[AGENTE] Relatório de instalação — pacote-mecanismos
- Versão: X.Y.Z
- Origem: <repo>@<commit/tag>
- Data/hora: <ISO 8601>
- Manifesto: docs/pacote-mecanismos.manifesto.json
- SHA-256 do manifesto: <hex>
- Verificação de hashes: OK|FALHA (<n> divergências: <paths>)
- Conformidade: <comando> => <N passed, M failed, K skipped>, exit <code>
- Resultado: INSTALADO|BLOQUEADO
- NÃO VISTO: <lacunas ou "nenhuma">
```

Campos mínimos obrigatórios: Versão, Origem, SHA-256 do manifesto, Verificação de hashes, Conformidade (comando+contagens+exit), Resultado. Ausência = relatório inválido.

## 8. Critérios de aceite do pacote pronto

- [ ] 1. Manifesto existe em `docs/pacote-mecanismos.manifesto.json` com `version`, `items[].path`, `items[].sha256`, regra de hash documentada.
- [ ] 2. Todo item do manifesto existe no caminho declarado e o SHA-256 calculado confere (exit 0 do verificador).
- [ ] 3. `python3 -B -m pytest -p no:cacheprovider -q tests/test_validar_padrao.py` passa (exit 0) no ambiente de referência.
- [ ] 4. Modelos de workflow em `docs/actions-validacao/` chamam `scripts/validar_padrao.py` com os argumentos/modos válidos (`issue|pr|comentario`) — conferência por leitura/grep.
- [ ] 5. Templates ativos em `.github/ISSUE_TEMPLATE/` contêm apenas `config.yml`, `decisao.md`, `tarefa.yml` (sem `tarefa.md`).
- [ ] 6. `docs/formato-de-registro.md` existe OU a referência foi resolvida conforme DECISÃO DO MANTENEDOR registrada (sem caminho quebrado não decidido).
- [ ] 7. DECISÃO DO MANTENEDOR registrada para S1/S2/S3 (sobreposições) antes de incluir scripts de runtime no pacote.
- [ ] 8. Relatório de instalação de pelo menos um agente segue o formato da seção 7 com hashes OK e conformidade exit 0.
- [ ] 9. Nenhuma cópia instalada contém edição local divergente do manifesto da versão declarada.

## Decisões pendentes do mantenedor (índice)

- D1: `docs/formato-de-registro.md` ausente mas referenciado por `.github/pull_request_template.md` e `.github/ISSUE_TEMPLATE/tarefa.yml` (seção 1).
- D2: S1 — sobreposição de scripts de Central (`scripts/central-leitura/`, `scripts/kyoto/vigia_muse.py`, `scripts/kyoto/checar_antes_despachar.py`, `scripts/kyoto/fluxos_central.py`, `scripts/kodama/validate_project_cards.py`) (seção 2).
- D3: S2 — três implementações de gate/contrato/registro (`scripts/fila-contratos/`, `scripts/agente-efemero/`, `scripts/kodama/sci/`) (seção 2).
- D4: S3 — cliente GitHub (`scripts/kodama/gh_api.py` vs helper externo declarado por `scripts/kyoto/README.md`) (seção 2).
- D5: tag git para versão do pacote (`pacote-mecanismos-vX.Y.Z`?) (seção 3).
- D6: regra de cálculo do hash do manifesto (JSON canônico vs concatenação) (seção 4).
- D7: incluir `scripts/verificar_manifesto.py` no pacote v1 ou verificação manual (seção 5).
