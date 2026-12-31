# Índice do arquivo frio do histórico .md do Tamakoshi

Índice agregado e público-seguro: contagens, tamanhos e hashes, sem conteúdo
do histórico, sem caminho pessoal e sem dado sensível. O detalhe arquivo a
arquivo está em `MANIFESTO.tsv`, só com caminho relativo, bytes e SHA-256.

## Resumo

- Arquivos: 332 documentos Markdown de histórico (relatórios datados de
  tarefas encerradas, backups de enxugamento de memória, pacotes já
  publicados e registros arquivados de automação).
- Tamanho total descompactado: 2.504.522 bytes.
- Período dos arquivos: 2026-12-11 a 2026-12-31, pela data de modificação
  registrada na cópia do arquivo frio.
- Pacote compactado: `arquivo-frio-historico.tar.gz`, 763.955 bytes,
  334 entradas, SHA-256
  `cc92b2239ab75c9e4aa692b4a07215aaeb5308d25fc88fe1a4371323bdee902f`.
  O pacote **não** acompanha este índice no repositório; fica em
  armazenamento privado até decisão de Lucinei sobre o destino final.

## Contagens por grupo

Grupo é o diretório de segundo nível do caminho relativo no manifesto.

| Grupo | Arquivos | Bytes |
|---|---:|---:|
| `workspace/proactivity` | 213 | 1.824.821 |
| `workspace/publicacao-automatica` | 33 | 118.824 |
| `workspace/cron.d` | 26 | 43.988 |
| `workspace/arquivo` | 25 | 320.484 |
| `workspace/orquestracao` | 20 | 40.680 |
| `workspace/_backup-sync-20261215` | 15 | 155.725 |
| **Total** | **332** | **2.504.522** |

## Como restaurar e verificar

Pré-requisito: acesso ao pacote compactado no armazenamento privado e a este
`MANIFESTO.tsv`. Restaurar é operação privada; não publicar o conteúdo
restaurado sem nova triagem e decisão de Lucinei.

1. Conferir o pacote antes de extrair:

   ```bash
   sha256sum arquivo-frio-historico.tar.gz
   # esperado: cc92b2239ab75c9e4aa692b4a07215aaeb5308d25fc88fe1a4371323bdee902f
   tar -tzf arquivo-frio-historico.tar.gz | wc -l
   # esperado: 334
   ```

2. Extrair em diretório vazio e privado:

   ```bash
   mkdir arquivo-frio-restaurado
   tar -xzf arquivo-frio-historico.tar.gz -C arquivo-frio-restaurado
   ```

3. Conferir cada arquivo contra o manifesto: para cada linha de
   `MANIFESTO.tsv`, o arquivo extraído no caminho relativo indicado precisa
   ter o mesmo tamanho em bytes e o mesmo SHA-256. Divergência em qualquer
   arquivo invalida a restauração como prova e deve ser registrada, não
   corrigida em silêncio.

4. Só depois dessa conferência o material restaurado pode ser consultado
   como histórico. Ele não volta automaticamente para a sandbox nem substitui
   memória vigente, que segue na memória compartilhada da rede e no aceite
   final de Lucinei na planejamento#81.
