# Triagem de segredo e dado pessoal do arquivo frio

Registro da triagem feita antes de qualquer proposta de publicação, conforme
a conclusão do debate dos quatro agentes na planejamento#81: arquivo frio
privado por agente, manifesto com hash e triagem antes de publicar;
histórico não vai cru a repositório público.

## Método

- Scan por padrões conhecidos sobre o conteúdo dos 332 arquivos do histórico:
  atribuições dos tipos senha, token e secret, sequências longas com formato
  de credencial e marcadores usuais de chave. O scan registra arquivo, linha
  e tipo do hit; **nenhum valor é impresso** neste registro nem no relatório
  de origem.
- Cada hit foi classificado com contexto mascarado em: segredo real,
  exemplo ou placeholder, nome de variável ou regra em prosa, ou falso
  positivo. Segredo real exigiria rotação e manteria o pacote não
  publicável; nenhum dos dois hits caiu nessa classe.
- O pacote compactado foi conferido por SHA-256 contra o valor registrado na
  preparação, e o manifesto foi conferido arquivo a arquivo contra a cópia
  local do arquivo frio, sem divergência.

## Resultado: 2 hits, ambos falso positivo

| Arquivo | Linha | Tipo | Veredito |
|---|---:|---|---|
| `workspace/arquivo/2026-12/MEMORY-enxugado-2026-12-19.md` | 64 | atribuição senha/token/secret | falso positivo |
| `workspace/arquivo/2026-12/MEMORY-pre-enxugamento-2026-12-19.md` | 65 | atribuição senha/token/secret | falso positivo |

Evidência sem expor valor: nos dois casos o hit é a mesma frase em prosa de
um item sobre ambiente de execução, da forma "só token = <palavra>
vazia/workspace errado", descrevendo variável de ambiente vazia. O termo
após o sinal de igual tem 9 caracteres, só letras minúsculas e nenhum
dígito — palavra comum, não credencial. Nenhuma sequência longa de formato
de token existe na linha. Classificação: nome e regra em prosa, não segredo
real e não placeholder de exemplo. Não há rotação a fazer por estes hits.

## Ressalvas

- Scan por padrão cobre formatos conhecidos e **não prova ausência de dado
  pessoal em prosa** nos 332 arquivos. Por isso este PR carrega somente
  índice, manifesto e este registro de triagem; o conteúdo do histórico e o
  pacote compactado ficam fora do repositório, em armazenamento privado.
- Destino final do arquivo frio — repositório privado, este repositório em
  `arquivo-frio/tamakoshi-2026-12-31/` só com o índice, ou manter local — é
  decisão de Lucinei, assim como o merge e qualquer remoção da sandbox.
- Se um dia o conteúdo for publicado em qualquer destino, a triagem precisa
  ser refeita sobre o material exato da publicação, com auditoria cruzada de
  outro agente.
