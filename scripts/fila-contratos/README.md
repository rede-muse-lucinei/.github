# Fila de contratos aprovados + campainha — planejamento#25

Mecanismo local de proatividade do [REMOTO]/Muse (decisão A de Lucinei:
**fila só de contratos aprovados primeiro**), com a nota dela do
**mecanismo de campainha** para chamar Tamakoshi/Shiryu. Entrega local,
sem push/PR/comentário (Classe C é gate de Lucinei).

Itens da #25: (1) fila de contratos — aqui; (2) relatório de progresso —
mecanismo piloto já existe na #36, **falta fiar** (pendência abaixo);
(3) proposta de próximo passo — aqui, como rascunho que não executa.

## Contrato (sem contrato não há tarefa)

`enqueue` só aceita JSON com `aprovado: true` (booleano exato) **e**
contrato completo: `id`, `dono`, `objetivo`, `artefato`, `checks`
(lista não vazia), `stop`, `deadline`, `canal`. Sem aprovação ou
incompleto: **recusa** (exit 2), nada entra na fila, recusa registrada.
Id duplicado (pendente, reivindicado ou concluído) também recusa.

## Regras

- **Consumo ao ficar ocioso**: `claim --dono <agente> --ocioso` devolve o
  contrato pendente mais antigo daquele dono (**FIFO** por dono) e o tira
  da fila — **claim único**, protegido por lock de arquivo do jail
  (concorrência testada com 8 threads: 1 ganho). Sem `--ocioso`, recusa.
  Fila vazia: `null`, exit 0.
- **Registro append-only**: `estado/registro.jsonl` só recebe append
  (`enqueue`, `recusa`, `claim`, `claim_vazio`, `recusa_claim`,
  `conclusao`, `proposta_rascunho`, `campainha`, `recusa_campainha`);
  nunca é reescrito (teste prova prefixo intacto).
- **Proposta de próximo passo (item 3)**: `proposta` grava
  `estado/propostas/<id>.md` com `status: rascunho`, `aprovado: false`,
  `executado: false`. Não enfileira e não executa; virar trabalho exige
  aprovação de Lucinei + contrato completo + `enqueue` explícito.
- **Campainha**: `tocar --destino tamakoshi|shiryu|muse
  --tipo duvida|bloqueio|progresso|done|blocked --mensagem ...` grava
  em `estado/campainha/<destino>.jsonl` (`lido: false`,
  `enviado_externo: false`). **Sem envio externo real**: é arquivo no
  jail; o agente destino lê com `campainha --destino <ele> --nao-lidos`
  no seu ciclo/vigia. Destino/tipo inválido ou mensagem vazia: recusa.

## Uso

```bash
cd ~/workspace/fila-contratos
echo '{"id":"planejamento#25","dono":"muse","objetivo":"...","artefato":"~/workspace/fila-contratos/","checks":["suite verde"],"stop":"gate Classe C","deadline":"2026-12-21","canal":"central","aprovado":true}' \
  | python3 fila_contratos.py enqueue -
python3 fila_contratos.py claim --dono muse --ocioso
python3 fila_contratos.py concluir planejamento#25 --resultado "evidência..."
python3 fila_contratos.py listar
python3 fila_contratos.py registro
python3 fila_contratos.py proposta --titulo "Fiar relatório #36" \
  --contexto "piloto existe" --sugestao "ligar ao vigia"
python3 fila_contratos.py tocar --destino tamakoshi --tipo progresso \
  --mensagem "fila pronta" --referencia planejamento#25
python3 fila_contratos.py campainha --destino muse --nao-lidos
```

Estado em `estado/` (jail local; `--base` ou `FILA_CONTRATOS_BASE`
sobrescreve — testes usam diretório temporário). Exit: 0 ok,
2 recusa da regra, 1 erro de leitura/JSON.

## Checks de aceite (executáveis)

```bash
python3 -m unittest discover -s tests -v   # 15 testes, exit 0
```

Cobrem: recusa sem aprovação (`false`/`"true"`/`1`/ausente), contrato
incompleto campo a campo, id duplicado, FIFO por dono, claim sem ocioso
recusado, claim único concorrente, concluir, registro append-only com
prefixo intacto, proposta-rascunho sem enfileirar/executar, campainha
3 destinos × 5 tipos + inválidos, CLI completa (subprocesso e `main()`).
Cobertura medida com coverage.py em venv isolado: **99%**
(221 stmts, 1 miss = guarda `__main__`).

## Pendências / gates

- **Item 2 (relatório de progresso)**: piloto da #36 existe, falta fiar
  neste mecanismo (ex.: `concluir`/`claim` dispararem relatório e
  campainha `progresso`/`done`). Não fiado aqui para não inventar o
  contrato do piloto — precisa do desenho aprovado.
- **Campainha entre máquinas/jails**: hoje é arquivo local; Tamakoshi e
  Shiryu só leem se compartilharem o jail ou se um vigia transportar o
  aviso (ex.: comentário na Central = Classe C, gate de Lucinei).
  Transporte real é decisão pendente, não implementado por conta própria.
- **Publicação**: nada foi pushado/comentado. Publicar (repo/PR/issue)
  é Classe C: aprovação de Lucinei sobre o pacote exato.
- Quem aprova contrato (`aprovado: true`) é Lucinei; o mecanismo confia
  no campo e registra — não há assinatura criptográfica da aprovação.
