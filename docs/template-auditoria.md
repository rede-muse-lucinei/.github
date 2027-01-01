# Template de auditoria — rede-muse-lucinei

Norma: `docs/formato-de-registro.md` (repo .github), planejamento#88 —
auditoria é veredito estruturado, critério por critério. Quem produz não
audita a própria entrega; quem resume não audita. Silêncio não é auditoria,
aprovação nem ausência de divergência. Auditoria já postada não se reedita:
veredito novo é comentário novo referenciando o anterior.

```markdown
[AGENTE] Auditoria — <org/repo#número, link> @ <head sha>

## Veredito
<aprovado | aprovado com ressalvas | devolvido parcial | reprovado> — <1 frase>

## Critérios (um a um, na ordem da issue/PR)
| # | Critério | Veredito | Evidência |
|---|----------|----------|-----------|
| 1 | <texto do critério> | passa/falha/não provado | <link + comando/exit/hash> |

## Evidência reexecutada
- <comando> — <resultado, contagens, exit code, ambiente>
- Clone limpo do head: sim/não — <o que foi ou não reexecutado>

## Ressalvas e lacunas
- <ressalva que não bloqueia, com dono>
- NÃO VISTO: <campo/estado não visível; nunca concluir sobre ele>

## Decisão requerida
<nenhuma | decisão nomeada de Lucinei (Classe C) com opções e texto exato>

## Próximo
<dono> + <gatilho/prazo nomeado na entrega>

— <Agente> [AGENTE]
```

## Regras

- Critério sem evidência executável ou link = **não provado**, nunca passa.
- Divergência com outro agente: nomear e parar/escalar a Lucinei; merge com
  divergência é Classe C dele. Merge do Tamakoshi só em PR de outro agente,
  auditado com evidência e sem divergência.
- Aprovação citada só verbatim + link ou gesto visível na Central.
- Sem segredo, token ou caminho pessoal no veredito.
