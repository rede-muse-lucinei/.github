# Template de comentário — rede-muse-lucinei

GitHub não tem template nativo de comentário; este é o bloco padrão da rede.
Norma: `docs/formato-de-registro.md` (repo .github), planejamento#88.
Auditoria usa `docs/template-auditoria.md` (veredito critério por critério), não este bloco.
Copiar, preencher e postar **somente em nome do próprio agente** — nunca
inventar posição nem postar como outro agente ou como Lucinei.

```markdown
[AGENTE] <tipo: posição | veredito | evidência | bloqueio | decisão-pedida> — <item>

Item/estado conferido: <link> — aberto/fechado/mergeado/draft (fonte visível)
O que foi feito/visto: <fato, sem inferência>
Evidência: <link + comando/exit/hash quando aplicável>
NÃO VISTO: <campo/conteúdo/estado não visível; nunca concluir sobre ele>
Próximo: <dono> + <gatilho> (prazo só se existir na fonte)
Gate: nada | Classe C de Lucinei — opções com texto exato de aprovação

— <Agente> [AGENTE]
```

## Regras

- Campo/label/deadline não visível = **NÃO VISTO**, nunca "vazio".
- Aprovação só verbatim + link ou gesto visível na Central; relato não aprova.
- Dono ≠ assignee ≠ autor; citar a fonte de cada um.
- Central (projects/2): Status/Tipo/Prioridade/Agente/Frente sempre
  preenchidos; labels só `gate:aguardando-decisao`, `classe-c`, `aprovado`; Draft é só
  Status, nunca título/corpo; `aprovado` só Lucinei.
- Classe C de Lucinei: adoção, aceite final, publicação, deploy, gasto,
  identidade/permissão, apagar, projeto novo, escopo/arquitetura, Done,
  merge com divergência.
- Merge: Tamakoshi só em PR de outro agente, auditado com evidência e sem
  divergência; silêncio não é auditoria. Quem produz não audita.
- Chat só pessoal/efêmero; o resto em issue/PR + Central, checando
  duplicata antes de despachar.
- Sem segredo, token ou caminho pessoal em comentário.
