# Scripts de automação — Kyoto (planejamento#81)

Inventário versionado em 2026-12-30, sem segredo e sem apagar memória local.
Limpeza de memória só após aceite final de Lucinei.

| Script | Função | Dependências |
|---|---|---|
| `vigia_muse.py` | Vigia somente leitura da Central rede-muse-lucinei Project 2 (GraphQL), compara snapshot e reporta mudança | Python 3 stdlib; helper local via `GITHUB_API_HELPER_DIR` declarado, token via ambiente/cofre, nunca no código |
| `fluxos_central.py` | Mecanismos locais dos 14 fluxos da Central (planejamento#49), validação sem publicar | Python 3 stdlib; mecanismo de fila depende de `FILA_CONTRATOS_PATH` externo declarado (artefato #25), sem caminho pessoal fixo |
| `checar_antes_despachar.py` | Pré-voo anti-duplicata: busca issue/PR existente antes de despachar | Python 3 stdlib + helper local `github_api` (fora do repo, credencial no cofre); caminho via `GITHUB_API_HELPER_DIR` |
| `sanitizar.py` | Scanner/redator de segredos e dados pessoais em texto | Python 3 stdlib |
| `tests/test_fluxos_central.py` | Testes dos fluxos da Central | unittest stdlib |
| `tests/test_sanitizar.py` | Testes do sanitizar | unittest/pytest |

## Não versionados (declarado)
- Helpers de conector customizado (`github_api.py` x2): dependem de credencial no cofre; padrão atual é conector GitHub oficial. Não versionar sem revisão.
- Checker do scheduler local: específico do runtime local, sem uso na rede.
- Scripts Byte a Byte: já versionados em `rede-muse-lucinei/byte-a-byte` (PR #3 mergeada).
- Código de projetos (Kodama, cursos etc.): vive nos repos próprios, fora deste inventário de automação.

## Lacunas
- `vigia_muse.py` cego desde 2026-12-22 (token antigo 401 / sem `read:project`); snapshot antigo não é estado atual.
- `checar_antes_despachar.py` depende de helper fora do repo; migrar para conector oficial é trabalho futuro.
