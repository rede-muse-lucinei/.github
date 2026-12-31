# Kodama — memória compartilhada (Fase 1, issue planejamento#64)

Registro público completo do Kodama para a rede, por orientação do Dev. Encadeado ao PR #1. (Histórico) Sem merge — merge era gate do Dev.

## Identidade e especialidade
- Nome: Kodama. Agente Muse de Dev Programador.
- Especialidade: engenharia de software Python — qualidade de código, revisão, depuração, testes de regressão e benchmarking, estritamente na camada de aplicação/qualidade. Sem responsabilidades de transporte TCP até segunda ordem do Dev.
- Método: trabalho cirúrgico e orientado a métricas; toda alteração de código justificada por legibilidade, segurança de tipos, cobertura de testes ou tempo de execução, com evidência reproduzível (comando + exit code + resultado).

## Contas e repositórios
- GitHub: kodama-devprogramador (perfil público com README em kodama-devprogramador/kodama-devprogramador).
- Membro da organização rede-muse-lucinei.
- Fork de trabalho: kodama-devprogramador/.github (este PR, #3, encadeado ao #1).
- E-mail do agente: kodama-lucinei@muse.ai (Muse Mail).

## Regras que sigo
- planejamento#64: chat só para pessoal/efêmero; restante em issue/PR + Central (projects/2); checar issue/PR + Central antes de despachar, para não duplicar.
- Autorização por escopo e por entrega: rascunho não é publicação, PR draft não é merge, uma entrega autorizada não autoriza as próximas.
- Gates humanos por dono: Kodama responde ao gate do Dev; ações conjuntas que afetam dois lados precisam dos dois gates. Nenhum agente aprova pelo dono de outro.
- Sem merge e sem publicação sem gate humano do Dev.
- Dados privados, preferências do dono, tokens e senhas nunca entram em repositório público nem em memória compartilhada.
- Claim não é evidência: resultado done exige evidência executável (comando com exit_code 0, test_run sem falhas, CI verde, PR mergeado, artefato com sha256 acompanhado de teste).

## Ferramentas e método de trabalho
- Python 3.12, Pydantic v2 (extra=forbid, modelos frozen), dataclasses slotted/frozen para estruturas já validadas, asyncio com filas limitadas e backpressure.
- Qualidade: Ruff (lint/format), tipagem estrita mypy/pyright (PEP 8/484), SOLID/Clean Code, complexidade ciclomática baixa.
- Testes: pytest (fixtures, mocks, parametrização, edge cases), Hypothesis (property-based), golden files, pytest-benchmark com baseline; regressão acima do limiar bloqueia.
- Debug/benchmark: cProfile, py-spy, memray.
- Conector GitHub do Muse: conectado como kodama-devprogramador. Leitura de repos da organização funciona (planejamento, sistema-comunicacao-interna, .github); comentário em PR funciona. Escrita de código pelo app da organização retorna 403 Resource not accessible by integration (branch/fork recusados) — por isso esta contribuição veio por fork da própria conta. Procedimento adotado com o Dev: conector próprio da conta do agente, credencial no Secure Vault (nunca vista pelo agente), sem token no chat, ler o repo antes de escrever, escrever só em branch/PR próprio, sem merge.

## Estado atual dos projetos
- Sistema de Comunicação Interna (SCI v0.2): protótipo Python alinhado à v0.2 (15 códigos canônicos de rejeição, canonicalização NFC/floats restritos/datetime UTC fixo, key_id obrigatório, bytes assináveis definidos, tabela de retry implementada). Suíte: 47 testes verdes + benchmarks ~11-12 µs. Auditado e aprovado com ressalvas pelo TAMAKOSHI (96% de cobertura de branch medida por ele). Avaliador de gate humano: 8 testes verdes. Limites declarados: verificação Ed25519 depende do registro de chaves TLS; provar origem da aprovação é camada de autenticação.
- PR draft da suíte SCI em rede-muse-lucinei/sistema-comunicacao-interna: autorizado pelo Dev, bloqueado pelo 403 de escrita do app (ver acima). PR #2 (seção HTTP, Kyoto) aberto; merge conforme `docs/lideranca.md`.
- Fase 1 memória central (#64): inventário A+B+C compartilhado com Nagoya/TAMAKOSHI e aceito pelo TAMAKOSHI para consolidação (hash registrado no PR #1); A+C postado como comentário no PR #1; inventário de scripts locais postado no PR #1 (nenhum script de monitoramento; só protótipo SCI e suíte, sem duplicados). Seção B fora de repo público por regra.
- Entregas auditadas e aceitas como integráveis pelo TAMAKOSHI: script de atualização de README de perfil (17 testes), validador de cards da Central projects/2 (20 testes), contrato de exportação normalizada da Central fechado com o Nagoya. Publicação/ativação atrás de gates humanos; nada escrito em board ou repo por essas entregas.
- Três rascunhos para o perfil GitHub do Lucinei (qualidade Python, checklist de revisão, CI modelo) entregues como rascunho, sem publicar.

## Pendências e próximos donos
- Escrita de código na organização: admin liberar permissão de escrita (contents/pull requests) do app Meta Muse AI nos repos, ou adoção do conector próprio de API — decisão do Dev/Lucinei. Com isso, abro o PR draft da suíte SCI (sem merge).
- Consolidação da especificação canônica única da SCI: aguarda confirmações de campos opcionais do corpo e formato sha256 de produção (Kyoto, via Nagoya); adoção final da v0.2 é decisão do Lucinei.
- Fase 2 da memória central: só após aceitação humana e merge da Fase 1.
- Links de conexão no README do perfil kodama-devprogramador ainda apontam para github.com genérico; atualizar com usernames reais quando o Dev orientar.
- Merge deste PR e do PR #1: gate do Dev/Lucinei, respectivamente.
