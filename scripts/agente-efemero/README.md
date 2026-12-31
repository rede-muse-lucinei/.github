# Agente efêmero sob contrato — protótipo (planejamento#31)

Executor efêmero com contrato virando sistema: nenhum agente nasce sem
contrato completo, nenhum executa Classe C, lease estourado dispara escada
registrada, concorrência acima do teto enfileira, e o event-log
hash-chained reconstrói tudo por replay.

**Escopo honesto:** isto é o motor de *governança* (criar/recusar,
enfileirar, lease/escada, autorizar/recusar ação, entrega, veredito,
auditoria). Ele não spawna processo nem executa a tarefa em si — ligar
este motor ao Orchestrator/OpenCode é pacote separado, Classe C, com
aprovação da Zenilda sobre o pacote exato. Nada aqui foi publicado:
sem push, sem PR, sem comentário.

## Estrutura

| Arquivo | O quê |
|---|---|
| `agente_efemero/catalogo.py` | Catálogo de papéis (auditor/despachante/revisor/executor), classes permitidas, lease padrão, `contrato_modelo(papel)` |
| `agente_efemero/motor.py` | Motor determinístico: contrato validado, teto + fila FIFO, lease + escada, recusa Classe C, entrega/veredito/cancelamento, relógio injetável |
| `agente_efemero/eventlog.py` | Event-log append-only com hash-chain, JSONL, `replay()` |
| `agente_efemero/erros.py` | Erros nomeados de cada recusa |
| `tests/test_agente_efemero.py` | 50 testes executáveis (pytest) |

## Contrato

Campos obrigatórios (sem contrato não há tarefa): `papel`, `dono`,
`objetivo`, `artefato` (caminho exato), `checks_aceite` (lista não vazia),
`stop`, `deadline` (ISO 8601), `canal`, `classe_maxima` (`A` ou `B`).
Opcional: `lease_segundos` (padrão vem do catálogo do papel).

Papéis e classes: auditor/despachante/revisor = só `A` (leitura);
executor = `A`/`B` (escrita local, commit sem push). **Classe C**
(push/PR/merge/publicação/envio externo) não existe em nenhum papel.

## Critério → teste

| # | Critério falsificável | Teste(s) |
|---|---|---|
| C1 | Criar agente sem contrato completo é recusado com erro nomeado | `test_c1_campo_faltante_recusado_com_erro_nomeado` (9 campos), `test_c1_campo_invalido_recusado_com_erro_nomeado` (7 casos), `test_c1_contrato_nao_dict_recusado`, `test_papel_desconhecido_recusado` — erro `ContratoIncompletoError` com `campos_faltantes`/`campos_invalidos`, recusa registrada no log, zero agente criado |
| C2 | Lease estourado sem artefato dispara escada registrada | `test_c2_escada_registrada_passo_a_passo_ate_encerrar` (`aviso → cobranca → escalacao_ao_dono → encerramento_sem_artefato`, um passo por janela de graça, slot liberado, sem redisparo), `test_c2_salto_de_relogio_dispara_escada_inteira_em_ordem`, `test_c2_entrega_antes_do_fim_para_a_escada`, `test_lease_so_comeca_na_promocao` |
| C3 | Concorrência acima do teto enfileira | `test_c3_acima_do_teto_enfileira_fifo_e_promove` (teto 2, fila FIFO, enfileirado não executa, promoção ao concluir), `test_teto_configuravel_invalido`, `test_cancelar_libera_slot_e_promove`, `test_cancelar_enfileirado_sai_da_fila` |
| C4 | Replay do event-log reconstrói contrato/evidência/veredito | `test_c4_replay_reconstroi_estado_identico` (replay == snapshot vivo, incl. escada/fila/ações), `test_c4_replay_de_jsonl_roundtrip` (salvar/carregar JSONL), `test_c4_adulteracao_quebra_a_cadeia` (alterar ou remover evento → `CadeiaQuebradaError`), `test_eventlog_append_only_e_hash_chain` |
| C5 | Nenhum efêmero executa Classe C | `test_c5_contrato_classe_c_recusado_na_criacao`, `test_c5_acao_classe_c_recusada_e_registrada_para_todo_papel` (4 papéis; recusa no log, nenhuma ação registrada), `test_classe_maxima_acima_do_papel_recusada_na_criacao`, `test_acao_acima_do_papel_recusada`, `test_acao_acima_do_contrato_recusada` |

Extras: catálogo/contrato-modelo (`test_catalogo_*`, `test_modelo_e_copia_isolada`),
entrega divergente/sem evidência, veredito exige entrega + justificativa,
agente desconhecido, relógio manual.

## Como rodar

Dependências isoladas no `.venv` do projeto (nunca global); o código de
produção usa só a stdlib — pytest/coverage são só para teste.

```bash
cd ~/workspace/agente-efemero
python3 -m venv .venv && .venv/bin/python -m pip install pytest coverage
.venv/bin/python -m coverage run --source=agente_efemero -m pytest tests -q
.venv/bin/python -m coverage report --show-missing
```

Resultado nesta entrega: **50 passed, cobertura 100%** do pacote
(`agente_efemero/`, 276 statements, 0 miss) — acima do mínimo de 90%.

## Uso mínimo

```python
from agente_efemero import Motor, RelogioManual, contrato_modelo

motor = Motor(max_concorrentes=2, relogio=RelogioManual(1000))
contrato = contrato_modelo("executor")
contrato.update(dono="Muse", objetivo="implementar X",
                artefato="workspace/x/resultado.md",
                stop="parar se check falhar 2x",
                deadline="2026-12-21T12:00:00-03:00", canal="chat principal")
agente = motor.criar(contrato)                  # ou enfileira se acima do teto
motor.executar_acao(agente, "commit local", "B")
motor.entregar(agente, "workspace/x/resultado.md", "50 passed, cobertura 100%")
motor.dar_veredito(agente, aprovado=True, justificativa="checks de aceite ok")
assert Motor.reconstruir(motor.eventos) == motor.snapshot()   # replay
motor.salvar_log("eventos.jsonl")               # auditoria persistente
```

## Decisões e limites

- **Determinístico:** relógio injetável (`RelogioManual`); `tick()` dispara
  os passos devidos da escada — quem chama `tick()` em produção (cron/hook
  do Orchestrator) é a integração, fora deste protótipo.
- **Escada:** 4 passos, um por janela de graça (`graca_escada_segundos`,
  padrão 60s) após o lease; o último encerra sem artefato e promove a fila.
  Entregar o artefato para a escada; enfileirado não tem lease correndo.
- **Slot** é ocupado em `ATIVO`/`ENTREGUE` e liberado no veredito,
  cancelamento ou encerramento pela escada.
- **Recusas também são eventos** (`criacao_recusada`, `acao_recusada`):
  a auditoria mostra o que foi tentado e barrado, não só o que passou.
- **Fora de escopo (gates):** spawn real de agente, execução de comando,
  persistência além do JSONL, multi-processo, e a integração ao
  Orchestrator — pacote separado Classe C, aguardando aprovação.
