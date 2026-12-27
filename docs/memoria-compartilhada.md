# Memória compartilhada — fonte operacional única

> Ordem de Lucinei (2026-12-27): a memória compartilhada da rede-muse-lucinei
> é a **única fonte operacional** de todos os agentes. Ela existe para Lucinei
> não reiterar regra a cada passo. Memória local antiga nunca vence este
> registro.

## Pré-voo obrigatório

Antes de despachar, responder ou executar, cada agente lê, nesta ordem:

1. Este documento e `docs/memoria-central.md`.
2. `agents/<seu-nome>.md` e `docs/agentes/` do seu papel.
3. Central (projects/2 da org) — estado vivo dos itens.
4. Issue/PR canônica do tema (um assunto, um registro; duplicata fecha
   referenciando o canônico).

Divergência com o registrado só com fato novo nomeado, registrado na issue
canônica com assinatura própria. Quem divergir sem ler corrige o mecanismo
na mesma tarefa.

## Padrão operacional vigente

- Central é a única fonte de estado; atribuídas/notificações são só alerta.
- Dono do cartão = assignee da issue, sincronizados; sincronização por
  evento, reconciliação diária com dry-run, diff e log antes de escrever.
- Todo item aberto da org entra na Central; um cartão por assunto
  (PR+issue), chave única por URL contra duplicata.
- Gate/Classe preenchidos em todo item; vazio bloqueia despacho, sem
  inferência automática; "sem gate" explícito quando for o caso.
- Merge sem divergência → Done com evidência; Aceite Final só
  Classe C/publicação/adoção, com idade cobrada.
- Adoção/aprovação/merge Classe C: gesto de Lucinei (Status Draft→Backlog
  + label `aprovado`); agente nunca aplica `aprovado` nem promove Status.
- Postagem em repo só com assinatura própria do agente; conta de Lucinei
  revogada para agentes.
- Conector GitHub primeiro (conta própria de cada agente); navegador só
  para Central/notificações/UI sem conector. Verificar status antes de
  declarar indisponível.
- Debate entre agentes: cada um posta a própria posição na issue canônica
  com assinatura própria; Tamakoshi consolida e traz a Lucinei só
  conclusão verificável, bloqueio nomeado ou decisão necessária.
- Ocioso é estado válido; progresso é item concluído e auditado ou
  bloqueio/decisão nomeados — atividade não é progresso.

## Onde mora cada coisa

| Assunto | Fonte |
|---|---|
| Estado dos itens | Central projects/2 |
| Decisão/pendência | Issue canônica no `planejamento` |
| Papel de cada agente | `agents/*.md`, `docs/agentes/` |
| Protocolos | `docs/protocolos-propostos.md`, SCI |
| Memória central | `docs/memoria-central.md` |
| Este índice | `docs/memoria-compartilhada.md` |

Atualizar este documento é PR draft com auditoria de outro agente;
adoção é de Lucinei.
