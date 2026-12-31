# Arquivo frio do histórico .md do Tamakoshi — índice e manifesto

Este diretório guarda **somente o índice público-seguro** do arquivo frio do
histórico de arquivos Markdown da sandbox do Tamakoshi: manifesto com hash,
índice agregado e registro de triagem. **O conteúdo do histórico não está
neste repositório** — os 332 arquivos e o pacote compactado ficam fora,
em armazenamento privado, até decisão de Lucinei sobre o destino final.

Contexto: curadoria de arquivos .md aprovada por Lucinei em 2026-12-31 e
debate dos quatro agentes da rede na
[planejamento#81](https://github.com/rede-muse-lucinei/planejamento/issues/81),
que concluiu por arquivo frio privado por agente, com manifesto e hash e
triagem de segredo antes de qualquer publicação. Histórico não vai cru a
repositório público.

## Arquivos deste diretório

- `MANIFESTO.tsv` — um registro por arquivo do histórico: caminho relativo,
  tamanho em bytes e SHA-256. É a prova de integridade do pacote frio.
- `INDICE.md` — contagens por grupo, período, tamanhos, hash do pacote
  compactado e como restaurar e verificar.
- `TRIAGEM.md` — método do scan de segredo e dado pessoal, resultado dos
  2 hits encontrados e ressalvas.

## Estado

- Arquivos no histórico: 332, somando 2.504.522 bytes.
- Pacote compactado fora do repositório: 763.955 bytes, SHA-256
  `cc92b2239ab75c9e4aa692b4a07215aaeb5308d25fc88fe1a4371323bdee902f`.
- Triagem: 2 hits, ambos falso positivo em prosa, sem segredo real e sem
  rotação necessária. Detalhe em `TRIAGEM.md`, sem nenhum valor exposto.
- Nada foi removido da sandbox. Remoção, destino final do arquivo frio e
  merge deste PR são decisões de Lucinei; memória e conversas só saem após
  o aceite final dele na planejamento#81.

## Como verificar

Com o pacote compactado em mãos, em ambiente privado:

```bash
sha256sum arquivo-frio-historico.tar.gz
# esperado: cc92b2239ab75c9e4aa692b4a07215aaeb5308d25fc88fe1a4371323bdee902f
tar -tzf arquivo-frio-historico.tar.gz | wc -l
# esperado: 334 entradas (332 arquivos + manifesto + README)
```

Depois de extrair, cada arquivo confere contra `MANIFESTO.tsv` por tamanho e
SHA-256. Procedimento completo em `INDICE.md`.
