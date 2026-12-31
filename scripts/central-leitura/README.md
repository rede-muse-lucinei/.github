# Leitura da Central — helper único dos quatro agentes

Mesmo código em Tamakoshi, Nagoya, Kyoto e Kodama, somente leitura da Central
(`rede-muse-lucinei/projects/2`): listar itens, dono, coluna/Status, gate,
classe, auditor e prioridade. Contrato: planejamento#85. Pronto quando os
quatro listam os mesmos itens no mesmo dia, com contagens iguais.

## O que o helper nunca faz

- Nunca escreve no quadro, em issue ou em PR: a única operação GraphQL é uma
  query de leitura, sem nenhuma operação de escrita no código.
- Nunca cria token, amplia escopo ou remove credencial.
- Nunca usa credencial de outro agente: cada ambiente lê com o token
  fine-grained do próprio agente.
- Nunca imprime valor de token; erro de credencial sai com mensagem clara e
  exit nonzero.
- Não aposenta rota de escrita nenhuma; escrita continua onde já está.

## Instalação, igual nos quatro ambientes

1. Coloque `central_leitura.py` em `~/workspace/central-leitura/` no teu
   ambiente, sem editar o arquivo. Opcional: copie também `tests/`.
2. Registre a credencial própria no cofre, passo do dono do agente com
   Lucinei: token fine-grained da conta do próprio agente, recurso
   organização `rede-muse-lucinei`, permissão somente **Projects: leitura**
   na organização, nada além. Cole o valor somente na página segura do
   cofre, nunca no chat, em arquivo ou em variável de ambiente. Se a
   organização pedir aprovação do token, quem aprova é Lucinei como owner.
   Este README não cria token; sem credencial registrada o helper recusa
   com erro claro.
3. Se o nome da credencial no cofre for outro, informe sem valor:
   `CENTRAL_LEITURA_PROVEDOR=<nome>` ou `--provedor <nome>`.

## Prova

```bash
python3 ~/workspace/central-leitura/central_leitura.py listar --resumo
python3 ~/workspace/central-leitura/central_leitura.py listar
python3 -m unittest discover -s ~/workspace/central-leitura/tests
python3 ~/workspace/central-leitura/tests/cobertura.py
```

Saída esperada do `--resumo`: total de itens e contagens por Status e por
Dono. A saída JSON traz `total`, `por_status`, `por_dono` e `itens`
ordenados, cada item com título, URL, Status, Dono, Agente Executor,
Auditor Obrigatório, Gate, Classe e Prioridade; campo vazio no quadro sai
como `null`. Comparação entre agentes: mesmo total e mesmas contagens no
mesmo dia.

## Erros comuns

- `credencial ... ausente no cofre`: credencial própria ainda não registrada
  ou nome do provedor errado. Exit 3.
- `quadro não visível`: token sem Projects de leitura na organização, sem
  aprovação da org ou quadro inexistente. Exit 3.
- Contagens diferentes entre agentes no mesmo dia: registrar data, hora e
  as duas saídas na planejamento#85 antes de concluir divergência; o quadro
  muda durante o dia.

## Limites

- Somente biblioteca padrão do Python; sem rede além de `api.github.com`.
- Lê até o fim da paginação do quadro; campo novo do quadro não entra sem
  atualizar a lista de campos e republicar para os quatro.
- Não traz data de transição de coluna: tempo parado no quadro não é
  verificável por este helper.
