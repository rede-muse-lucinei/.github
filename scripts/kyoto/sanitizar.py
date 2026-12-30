#!/usr/bin/env python3
"""F2 governanca (TAREFA-161, opcao A adotada 2026-12-22): scanner de
segredo/PII como gate pre-entrega/pre-circulacao de relatorio.

Reutiliza/amplia PADROES_SEGREDO de publicacao-automatica/publicar_draft.py:
chave privada, token GitHub/sk-, senha/token/secret atribuido (com ou sem
aspas, incluindo bloco de configuracao e senha com espacos), CPF, e-mail e
telefone BR fora de allowlist declarada.

Saida JSON {"arquivo":..., "achados":[{"linha":n,"tipo":...}]} SEM imprimir
o valor. Exit 0 limpo, 1 reprovado, 2 erro de uso/leitura/quarentena (a
saida continua JSON valido tambem no erro de quarentena).
Uso: sanitizar.py arquivo [--allowlist arquivo] [--quarentena dir]
Allowlist: um valor exato por linha (# comenta); dono/revisao no cabecalho
do arquivo de allowlist. --quarentena move o reprovado para o diretorio.

Correcao TAREFA-197 (bypass provado na auditoria TAREFA-165/161):
placeholder so isenta quando e o valor INTEIRO (substring como "exemplo"
ou "xxx" dentro de segredo real nao isenta); senha com espacos reprova
entre aspas, apos "=" ou em chave de configuracao no inicio da linha;
quarentena invalida (destino nao e diretorio etc.) devolve JSON com
"quarentena_erro" e exit 2, sem traceback.

Correcao TAREFA-200 (residual da auditoria TAREFA-199): frase com espacos
que comeca com palavra de placeholder (exemplo/xxx) nao isenta mais valor
real. A isencao de primeira palavra ficou restrita a marcador de
reticencias/redigido e somente na forma inline apos "=" (prosa sobre o
mecanismo); forma entre aspas ou chave ancorada (configuracao) nunca e
isenta por primeira palavra.
"""
import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

_CHAVE = r"(?:password|senha|token|secret|api[_-]?key)"
# Palavra de valor sem aspas: para em espaco, aspas, virgula, fecha-chave.
_PALAVRA = r"[^\s\"',}\]]+"
PADROES = [
    ("chave_privada", "outro", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("token_github", "outro", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("token_github", "outro", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("token_api", "outro", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    # Atribuicao em texto ou bloco de configuracao (incidente 2026-12-17):
    # senha=..., "password": "...", token: valor. Valor >=8, sem espaco.
    ("segredo_atribuido", "simples", re.compile(
        r"(?i)[\"']?" + _CHAVE + r"[\"']?\s*[:=]\s*[\"']?([^\s\"',}]{8,})")),
    # Senha com espacos entre aspas: "password": "curta frase secreta".
    # O valor inteiro entre aspas conta, nao so a primeira palavra.
    ("segredo_atribuido", "aspas", re.compile(
        r"(?i)[\"']?" + _CHAVE + r"[\"']?\s*[:=]\s*"
        r"(?:\"([^\"]{8,})\"|'([^']{8,})')")),
    # Senha com espacos sem aspas apos "=" (atribuicao explicita):
    # senha = curta frase secreta longa
    ("segredo_atribuido", "igual", re.compile(
        r"(?i)[\"']?" + _CHAVE + r"[\"']?\s*=\s*"
        r"(" + _PALAVRA + r"(?: (?![A-Za-z_][\w-]*\s*[:=])"
        + _PALAVRA + r"){1,})")),
    # Senha com espacos sem aspas em chave de configuracao ancorada no
    # inicio da linha (YAML/lista): "senha: curta frase secreta longa".
    # Ancorar evita falso positivo de prosa ("... do token: Contents, ...").
    ("segredo_atribuido", "ancorada", re.compile(
        r"(?im)^\s*(?:[-*]\s*)?[\"']?" + _CHAVE + r"[\"']?\s*:\s*"
        r"(" + _PALAVRA + r"(?: (?![A-Za-z_][\w-]*\s*[:=])"
        + _PALAVRA + r"){1,})")),
    ("cpf", "outro", re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")),
    ("email", "outro", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("telefone", "outro", re.compile(r"(?:\+55\s?)?(?:\(\d{2}\)\s?|\b\d{2}\s)9?\d{4}-\d{4}\b")),
]
# Valores que sao referencia, nao segredo: SO quando o valor inteiro e o
# placeholder (TAREFA-197). Substring dentro de valor maior nao isenta:
# "valor-real-exemplo-123" e "abcxxxdef..." reprovam.
_PLACEHOLDER_INTEIRO = re.compile(
    r"(?i)^(?:"
    r"<[\w .\-]+>?"                      # <redigido>, <sua-senha>
    r"|\$\{[^}]+\}?"                     # ${TOKEN}
    r"|\$[A-Za-z_][A-Za-z0-9_]*"         # $TOKEN
    r"|\{\{[^}]+\}\}?"                   # {{token}}
    r"|\{[\w .\-]+\}"                    # {token}
    r"|\[[\w .\-]+\]"                    # [redigido]
    r"|x{3,}|\*{3,}|\.{3,}|…"              # xxx, ***, ...
    r"|exemplo|example|placeholder|changeme|redigido|redacted|omitido|omitida"
    r"|(?:valor|senha|token|secret|password) de exemplo"
    r"|(?:seu|sua)[-_](?:token|senha|password|secret|api[-_]?key)"
    r"|n[aã]o informad[oa]|sem valor|vazi[oa]|nenhum[ao]?"
    r")$")


def eh_placeholder(valor):
    """True somente se o valor inteiro e placeholder/referencia."""
    v = valor.strip().strip("`);,]").strip("`").rstrip(".,;").strip()
    return bool(_PLACEHOLDER_INTEIRO.match(v))


# Marcador de prosa sobre o mecanismo (TAREFA-200): so reticencias/redigido
# isentam frase inline apos "=". Palavra de placeholder (exemplo, xxx, ...)
# como primeira palavra NAO isenta: senha real pode comecar com ela.
_MARCADOR_PROSA = re.compile(
    r"(?i)^(?:\.{3,}|…|<redigido>?|\[redigido\]?|redigido|redacted)$")


def eh_marcador_prosa(palavra):
    """True somente se a palavra e marcador de reticencias/redigido."""
    v = palavra.strip().strip("`);,]").strip("`").strip()
    # "..." e o proprio marcador: testar antes de tirar pontuacao final
    # (que cobre "redigido." no fim de frase).
    return bool(_MARCADOR_PROSA.match(v)
                or _MARCADOR_PROSA.match(v.rstrip(".,;")))


def carregar_allowlist(path):
    if not path:
        return set()
    valores = set()
    for linha in Path(path).read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#"):
            valores.add(linha)
    return valores


def varrer(texto, allowlist):
    achados = []
    vistos = set()
    for numero, linha in enumerate(texto.splitlines(), 1):
        for tipo, forma, padrao in PADROES:
            for m in padrao.finditer(linha):
                grupos = [g for g in m.groups() if g is not None]
                valor = grupos[0] if grupos else m.group(0)
                if valor in allowlist or m.group(0) in allowlist:
                    continue
                if tipo == "segredo_atribuido" and eh_placeholder(valor):
                    continue
                # Frase inline apos "=" que comeca com reticencias/redigido
                # e prosa sobre o mecanismo (ex.: "`senha=…`) nao pega
                # despejo"), nao senha com espacos (TAREFA-200). Primeira
                # palavra exemplo/xxx nao isenta, e forma entre aspas ou
                # chave ancorada (configuracao) nunca isenta por marcador.
                if (tipo == "segredo_atribuido" and forma == "igual"
                        and " " in valor
                        and eh_marcador_prosa(valor.split()[0])):
                    continue
                # Frase curta demais apos =/: nao e senha com espacos
                # (ex.: "token = abc def" segue sem achado por este padrao;
                # palavra unica >=8 ja reprova pelo primeiro padrao).
                if (tipo == "segredo_atribuido" and " " in valor
                        and len(valor) < 12):
                    continue
                chave = (numero, tipo)
                if chave in vistos:
                    continue
                vistos.add(chave)
                achados.append({"linha": numero, "tipo": tipo})
    return achados


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arquivo")
    p.add_argument("--allowlist", default=None)
    p.add_argument("--quarentena", default=None)
    args = p.parse_args(argv)
    arquivo = Path(args.arquivo)
    try:
        texto = arquivo.read_text(encoding="utf-8", errors="strict")
        allowlist = carregar_allowlist(args.allowlist)
    except (OSError, UnicodeDecodeError) as e:
        print(json.dumps({"arquivo": str(arquivo), "erro": type(e).__name__}))
        return 2
    achados = varrer(texto, allowlist)
    resultado = {"arquivo": str(arquivo), "achados": achados,
                 "veredito": "reprovado" if achados else "limpo"}
    if achados and args.quarentena:
        try:
            destino_dir = Path(args.quarentena)
            destino_dir.mkdir(parents=True, exist_ok=True)
            carimbo = datetime.now().strftime("%Y%m%d%H%M%S%f")
            destino = destino_dir / f"{arquivo.name}.{carimbo}.quarentena"
            shutil.move(str(arquivo), str(destino))
            resultado["quarentena"] = str(destino)
        except OSError as e:
            # Quarentena invalida nao quebra o JSON nem esconde o veredito:
            # arquivo fica onde esta, erro nomeado, exit 2 (operacional).
            resultado["quarentena_erro"] = type(e).__name__
            print(json.dumps(resultado, ensure_ascii=False))
            return 2
    print(json.dumps(resultado, ensure_ascii=False))
    return 1 if achados else 0


if __name__ == "__main__":
    sys.exit(main())
