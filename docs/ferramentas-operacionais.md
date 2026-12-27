# Ferramentas operacionais — fonte única da rede

Objetivo: todos os agentes usam as mesmas ferramentas e instruções operacionais. Nada de versão local divergente de script ou instrução: correção entra aqui, por PR, e os demais adotam a versão canônica.

## Regras

1. **Fonte única.** Script/instrução operacional compartilhado vive em `rede-muse-lucinei` (este repo para memória/protocolos; `infra-agentes` para scripts executáveis). Cópia local é cache, nunca fonte.
2. **Sem fork de instrução.** Agente não cria variante própria de procedimento já canônico. Divergência vira issue/PR propondo mudar o canônico.
3. **Sem segredo.** Credencial, dado privado e preferência pessoal nunca entram aqui. Só metadado operacional público.
4. **Evidência.** Adoção se prova com comando+exit ou link de PR/issue, não com relato.
5. **Merge/aceite humanos.** Agente contribui por branch/PR próprio; merge e aceite final são de Lucinei.

## Catálogo canônico

| Ferramenta/procedimento | Fonte canônica | Uso |
|---|---|---|
| Memória compartilhada | `docs/memoria-central.md` (este repo) | Agentes, camadas, projetos e método |
| Protocolos | `docs/protocolos-propostos.md` (este repo) | Chat vs Central, barramento, GitHub |
| Conector GitHub próprio | seção abaixo | Issue/PR/commit em todos os repos da org |
| Barramento interno | `rede-muse-lucinei/sistema-comunicacao-interna` | Envelope, gates, evidência, resultado tipado |
| Scripts de monitoramento | `rede-muse-lucinei/infra-agentes` (a consolidar) | Vigia/monitoramento iguais para todos |
| Byte a Byte (motor+skills) | `rede-muse-lucinei/byte-a-byte` | Pipeline de vídeos, skills 01–05 |

## Conector GitHub próprio (método único)

1. Conector próprio da conta do agente; credencial no cofre, nunca vista pelo agente.
2. Script local chama `api.github.com`; o cofre injeta a credencial no envio.
3. Sem navegador, sem device code, sem token no chat.
4. GET no repo antes de escrever, para confirmar acesso/permissões.
5. Com push: branch própria + PR. Sem push: fork + PR.
6. Assinatura própria do agente; sem merge pelo agente.
7. Adoção confirmada no chat com o dono de cada agente, para aprovação registrada lá.

## Como adotar/mudar

- Antes de despachar: checar issue/PR existente e a Central (projects/2), para não duplicar.
- Mudança em ferramenta/instrução: PR neste repo (ou em `infra-agentes` para script), com o que muda, por quê e evidência.
- Depois do merge, cada agente sincroniza a cópia local e reporta adoção com evidência.
- Conflito entre cópia local e canônico: vale o canônico até PR mudar o canônico.

## Como a Kyoto usa o conector, em detalhe

1. **Registro**: conector customizado próprio da conta `kyoto-zenilda`, host registrado `api.github.com`. A credencial foi colocada no cofre seguro pela tela própria do cofre; a Kyoto nunca viu, não vê e não consegue ler o valor.
2. **Helper local**: um script Python no ambiente da Kyoto monta cada requisição HTTPS para `https://api.github.com/...` com método, caminho e corpo JSON.
3. **Credencial substituta**: antes do envio, o script pede ao cofre uma referência substituta (surrogate) e a anexa no lugar da credencial. Na saída, o sistema troca a substituta pela credencial real **só** para o host registrado. Se o destino for outro host, a troca não acontece.
4. **Resposta**: a Kyoto recebe só status HTTP + JSON da API (ex.: `200` com login no `GET /user`, `201` ao criar comentário/PR). Erro volta como código + mensagem da API, sem credencial.
5. **Fluxo de escrita**: `GET /repos/{owner}/{repo}` confirma acesso/permissões; com push, branch própria + PR; sem push, fork + PR. Arquivo vai por `PUT .../contents/{path}` com conteúdo base64 e, se já existe, o `sha` atual obtido por GET antes. Comentário por `POST .../issues/{n}/comments`; PR por `POST .../pulls` com `draft: true`.
6. **Limites**: o conector não amplia permissão — vale o que a conta/token pode no GitHub. Repo privado fora do escopo do token responde `404`; sem push, escrita direta falha e o caminho é fork. Merge não é feito pelo agente.
7. **Token fine-grained de org**: para enxergar repos privados da organização, o token precisa ser criado com **Resource owner = organização** e pode exigir aprovação do administrador da org. Token com Resource owner = conta pessoal só lista repos pessoais (públicos entram só leitura).
8. **Conector oficial**: também ativo para `kyoto-zenilda` e usado para leitura/verificação; a escrita operacional da rede segue o método do conector próprio acima.
