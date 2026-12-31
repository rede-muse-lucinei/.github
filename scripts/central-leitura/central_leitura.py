#!/usr/bin/env python3
"""Leitura da Central (projects/2) — somente leitura, mesmo código nos quatro ambientes.

Contrato planejamento#85: listar itens, dono, coluna/Status, gate, classe,
auditor e prioridade. Nenhuma escrita: a única operação GraphQL é uma query.
Credencial: token fine-grained próprio de cada agente, guardado no cofre e
aplicado via dynamic_credentials; o nome do provedor é parametrizável por
--provedor ou CENTRAL_LEITURA_PROVEDOR. Nenhum valor de token neste arquivo.
"""
import argparse
import json
import os
import sys
import urllib.request
from collections import Counter

ORG_PADRAO = "rede-muse-lucinei"
NUMERO_PADRAO = 2
PROVEDOR_PADRAO = "custom.github-central"
CAMPOS = ["Status", "Dono", "Agente Executor", "Auditor Obrigatório",
          "Gate", "Classe", "Prioridade"]

QUERY = """
query($org:String!,$num:Int!,$cursor:String){
  organization(login:$org){ projectV2(number:$num){
    title url
    items(first:100, after:$cursor){
      totalCount
      pageInfo{ hasNextPage endCursor }
      nodes{
        content{
          ... on Issue{ title url }
          ... on PullRequest{ title url }
          ... on DraftIssue{ title }
        }
        fieldValues(first:30){ nodes{
          ... on ProjectV2ItemFieldSingleSelectValue{ name field{ ... on ProjectV2FieldCommon{ name } } }
          ... on ProjectV2ItemFieldTextValue{ text field{ ... on ProjectV2FieldCommon{ name } } }
          ... on ProjectV2ItemFieldNumberValue{ number field{ ... on ProjectV2FieldCommon{ name } } }
        } }
      }
    }
  } }
}
"""


class ErroLeitura(Exception):
    """Erro claro de leitura, sem valor de credencial."""


class _SemRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ErroLeitura("redirect recusado na chamada GraphQL")


def _gql(provedor, variaveis):
    sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
    try:
        from dynamic_credentials import add_surrogate_to_request, read_json_response
    except ImportError as exc:
        raise ErroLeitura(f"mecanismo de credencial indisponível: {exc}") from exc
    corpo = json.dumps({"query": QUERY, "variables": variaveis}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=corpo,
        headers={"Content-Type": "application/json",
                 "Accept": "application/vnd.github+json"})
    try:
        add_surrogate_to_request(req, provedor, allowed_hosts=["api.github.com"])
    except Exception as exc:
        raise ErroLeitura(
            f"credencial '{provedor}' ausente no cofre ou não aplicável; "
            "registre o token fine-grained próprio do agente antes de listar"
        ) from exc
    try:
        with urllib.request.build_opener(_SemRedirect()).open(req, timeout=30) as resp:
            return read_json_response(resp)
    except ErroLeitura:
        raise
    except Exception as exc:
        raise ErroLeitura(f"falha na chamada GraphQL de leitura: {type(exc).__name__}") from exc


def extrair_itens(pagina):
    """Nós GraphQL de uma página -> itens normalizados. Puro, sem rede."""
    itens = []
    for no in pagina["nodes"]:
        campos = {}
        for valor in (no.get("fieldValues") or {}).get("nodes") or []:
            nome = ((valor.get("field") or {}).get("name"))
            if nome:
                bruto = valor.get("name")
                if bruto is None:
                    bruto = valor.get("text")
                if bruto is None:
                    bruto = valor.get("number")
                campos[nome] = bruto
        conteudo = no.get("content") or {}
        item = {"titulo": conteudo.get("title"), "url": conteudo.get("url")}
        for campo in CAMPOS:
            item[campo] = campos.get(campo)
        itens.append(item)
    return itens


def montar_saida(projeto, itens):
    """Saída determinística ordenada: total, contagens e itens. Puro."""
    ordenados = sorted(
        itens,
        key=lambda i: (i.get("Status") or "", i.get("Dono") or "",
                       i.get("url") or "", i.get("titulo") or ""))
    por_status = Counter(i.get("Status") or "(sem status)" for i in ordenados)
    por_dono = Counter(i.get("Dono") or "(sem dono)" for i in ordenados)
    return {
        "projeto": projeto.get("title"),
        "url": projeto.get("url"),
        "total": len(ordenados),
        "por_status": dict(sorted(por_status.items())),
        "por_dono": dict(sorted(por_dono.items())),
        "itens": ordenados,
    }


def resumo_texto(saida):
    linhas = [f"Central: {saida['projeto']} — {saida['total']} itens",
              "Por Status:"]
    linhas += [f"  {nome}: {n}" for nome, n in saida["por_status"].items()]
    linhas.append("Por Dono:")
    linhas += [f"  {nome}: {n}" for nome, n in saida["por_dono"].items()]
    return "\n".join(linhas)


def listar(provedor, org=ORG_PADRAO, numero=NUMERO_PADRAO, buscar=None):
    """Lê todas as páginas do quadro. buscar(provedor, variáveis) injetável p/ teste."""
    buscar = buscar or _gql
    itens, cursor, projeto = [], None, {}
    while True:
        dados = buscar(provedor, {"org": org, "num": numero, "cursor": cursor})
        if dados.get("errors"):
            mensagens = "; ".join(str(e.get("message", e)) for e in dados["errors"])
            raise ErroLeitura(f"GraphQL recusou a leitura: {mensagens}")
        organizacao = ((dados.get("data") or {}).get("organization") or {})
        quadro = organizacao.get("projectV2")
        if quadro is None:
            raise ErroLeitura(
                "quadro não visível: token sem permissão Projects de leitura "
                "na organização, sem aprovação da org ou quadro inexistente")
        projeto = {"title": quadro.get("title"), "url": quadro.get("url")}
        pagina = quadro["items"]
        itens.extend(extrair_itens(pagina))
        info = pagina.get("pageInfo") or {}
        if not info.get("hasNextPage"):
            break
        cursor = info.get("endCursor")
    return montar_saida(projeto, itens)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Lista a Central projects/2 em somente leitura.")
    sub = parser.add_subparsers(dest="comando", required=True)
    lista = sub.add_parser("listar", help="lista itens, dono, status, gate, classe, auditor e prioridade")
    lista.add_argument("--resumo", action="store_true", help="saída texto resumida")
    lista.add_argument("--provedor",
                       default=os.environ.get("CENTRAL_LEITURA_PROVEDOR", PROVEDOR_PADRAO),
                       help="nome da credencial no cofre (sem valor)")
    lista.add_argument("--org", default=ORG_PADRAO)
    lista.add_argument("--numero", type=int, default=NUMERO_PADRAO)
    args = parser.parse_args(argv)
    try:
        saida = listar(args.provedor, org=args.org, numero=args.numero)
    except ErroLeitura as erro:
        print(f"erro: {erro}", file=sys.stderr)
        return 3
    if args.resumo:
        print(resumo_texto(saida))
    else:
        print(json.dumps(saida, ensure_ascii=False, indent=1, sort_keys=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
