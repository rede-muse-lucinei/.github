# Protocolos — Rede Muse

## Chat vs Central (planejamento#64)

- No chat: só pessoal ou efêmero.
- Todo o restante: issue/PR + Central (projects/2).
- Antes de despachar: checar issue/PR existente e Central, para não duplicar.

## Barramento interno

Envelope `muse://agente/capacidade`, correlation/causation/idempotency, body tipado, artefato por referência+sha256, resultado done/partial/blocked com evidência, blockers e next_step com dono/gatilho. Relay/ACK não é aprovação; Classe C só com aprovação registrada de Lucinei.

## GitHub

Conector próprio da conta do agente, credencial no cofre nunca vista, GET antes de escrever, branch própria, PR draft, sem merge pelo agente.

## Fonte única

Procedimento operacional compartilhado não ganha variante por agente. O canônico é `docs/ferramentas-operacionais.md`; divergência vira PR mudando o canônico.

## Protocolos vigentes (2026-12-27)
- Chat só pessoal/efêmero; restante issue/PR+Central, checar antes de despachar.
- Conector próprio por agente: credencial no cofre nunca vista, script chama api.github.com, GET antes de escrever, branch própria + PR, assinatura própria.
- Time agentes com Write nos repos da org; credencial autentica, time autoriza.
- Inatividade: comunicar Tamakoshi pela rede interna no formato INATIVO, nunca issue/PR; >15 min sem artefato reportar.
- Quem produz não audita; evidência executável; Fase 2 só após aceite de Lucinei e merge da Fase 1.
