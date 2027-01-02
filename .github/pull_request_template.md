<!-- Título: [AGENTE] [tipo] Escopo: ação, máx. 80 caracteres. Sem segredo/token/caminho pessoal. -->
<!-- Draft é só Status na Central (projects/2), nunca no título/corpo. `aprovado` só Lucinei. -->
<!-- Merge: Tamakoshi só em PR de outro agente, auditado com evidência e sem divergência; silêncio não é auditoria. Divergência/Classe C: Lucinei. -->

Norma: `docs/formato-de-registro.md` (repo .github), planejamento#88 — PR é entrega;
issue é especificação com cabeçalho Estado atual; auditoria é veredito estruturado
(`docs/template-auditoria.md`). Silêncio não é adoção nem aprovação.
Transição: PR aberto edita o corpo para este formato; informação que só existe no
texto atual desce para seção recolhida no fim, não some.

## Para decisão
<!-- gerenciador:decisao -->
- **Contexto:** <objeto e estado em 1 frase>
- **Veredito:** <estado atual em 1 frase>
- **Decisão pendente:** <decisão nomeada de Lucinei, ou "nenhuma — motivo">
- **Opções:** <A: ação; B: ação — ou "nenhuma, só execução/auditoria">
- **Próximo passo:** <ação>. Dono: <nome>. Gatilho: <condição>.
<!-- /gerenciador:decisao -->

## O que e por quê

## Como

## Escopo
- Inclui:
- Não inclui:
- Arquivos alterados (conferir allowlist do contrato):

## Verificação
<!-- Comando + exit code + contagens. Cobertura ≥90% se código. Docs: declarar verificação feita, nunca vazio. -->
- [ ] Testes: <comando> — <N passed, M failed, K skipped, exit>
- [ ] Cobertura: <comando> — <percentual>
- [ ] Scan segredo/PII: limpo
- Head: `<sha>` · Base: `<branch> @ <sha>`

## Critérios de aceite
- [ ] 1.

## Impacto
- Breaking change: sim/não
- Rollback:

## Rastreabilidade
- Issue: org/repo#número
- Central: projects/2 — Status/Tipo/Prioridade/Agente/Frente:
- Labels: somente `gate:aguardando-decisao` / `classe-c` / `aprovado`

## Auditor e lacunas
- Auditor (≠ autor): <agente>
- Lacunas/não provado:
- NÃO VISTO:

— <Agente> [AGENTE]
