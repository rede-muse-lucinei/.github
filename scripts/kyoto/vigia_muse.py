#!/usr/bin/env python3
"""Vigia da Central (Project 2 de rede-muse-lucinei) para o agente Muse.

Implementação própria a partir do contrato da issue planejamento#48.
Script puro, sem modelo: lê a Central via GitHub API (GraphQL), compara
com snapshot próprio e imprime JSON. Silencioso sem mudança; a primeira
execução só semeia o snapshot. Somente leitura: nunca altera itens,
nunca aplica a label `aprovado`.

Uso:
  vigia_muse.py [--dry-run]
  VIGIA_FIXTURE=<arquivo.json> VIGIA_SNAPSHOT=<path> vigia_muse.py

Saída: {"silent": bool, "inicial": bool, "dry_run": bool,
        "total_itens": int, "mudancas": [...]}
Exit: 0 ok; 3 erro de escopo da API (ex.: token sem read:project);
      1 outro erro.
"""
import json
import os
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT = os.environ.get("VIGIA_SNAPSHOT") or os.path.join(
    BASE, "vigia-snapshot-muse.json")
FIXTURE = os.environ.get("VIGIA_FIXTURE")
HELPER_DIR = os.environ.get("GITHUB_API_HELPER_DIR", ".")  # helper local declarado no README

QUERY = """
query($cursor: String) {
  organization(login: "rede-muse-lucinei") {
    projectV2(number: 2) {
      items(first: 100, after: $cursor) {
        totalCount
        pageInfo { hasNextPage endCursor }
        nodes {
          content {
            ... on Issue {
              number title state url
              repository { name }
              labels(first: 20) { nodes { name } }
            }
            ... on PullRequest {
              number title state url
              repository { name }
              labels(first: 20) { nodes { name } }
            }
          }
          fieldValues(first: 20) {
            nodes {
              ... on ProjectV2ItemFieldSingleSelectValue {
                name
                field { ... on ProjectV2SingleSelectField { name } }
              }
            }
          }
        }
      }
    }
  }
}
"""


class ScopeError(RuntimeError):
    pass


def ler_central():
    """Retorna dict chave -> item, da fixture ou da API real."""
    if FIXTURE:
        with open(FIXTURE, encoding="utf-8") as fh:
            dados = json.load(fh)
        return dados.get("itens", dados)
    sys.path.insert(0, HELPER_DIR)
    from github_api import api

    itens, cursor = {}, None
    while True:
        status, resp = api("POST", "/graphql",
                           {"query": QUERY, "variables": {"cursor": cursor}})
        erros = resp.get("errors") if isinstance(resp, dict) else None
        if erros:
            texto = json.dumps(erros, ensure_ascii=False)
            if "INSUFFICIENT_SCOPES" in texto or "read:project" in texto:
                raise ScopeError(
                    "token sem escopo read:project (tem repo, workflow); "
                    "adicionar read:project ao token clássico")
            raise RuntimeError(f"GraphQL: {texto[:300]}")
        if status != 200:
            raise RuntimeError(f"GraphQL HTTP {status}")
        pagina = resp["data"]["organization"]["projectV2"]["items"]
        for node in pagina["nodes"]:
            conteudo = node.get("content")
            if not conteudo:
                continue
            campos = {}
            for valor in node["fieldValues"]["nodes"]:
                campo = (valor.get("field") or {}).get("name")
                if campo:
                    campos[campo] = valor.get("name")
            chave = f"{conteudo['repository']['name']}#{conteudo['number']}"
            itens[chave] = {
                "titulo": conteudo["title"],
                "url": conteudo["url"],
                "estado": conteudo["state"],
                "status": campos.get("Status"),
                "agente": campos.get("Agente"),
                "frente": campos.get("Frente"),
                "prioridade": campos.get("Prioridade"),
                "tipo": campos.get("Tipo"),
                "labels": sorted(l["name"]
                                 for l in conteudo["labels"]["nodes"]),
            }
        info = pagina["pageInfo"]
        if not info["hasNextPage"]:
            return itens
        cursor = info["endCursor"]


def adotado_para_muse(item):
    """Item executável por Muse: dono Muse, adotado, sem gate pendente."""
    return (
        (item.get("agente") or "").strip().lower() == "muse"
        and item.get("status") in ("Backlog", "Fazendo")
        and "aprovado" in item.get("labels", [])
    )


def passo(tipo, item):
    agente = item.get("agente") or "sem dono no campo Agente"
    textos = {
        "adocao": f"Adotado por Lucinei; dono {agente} prepara contrato e "
                  "executa. Classe C continua de Lucinei.",
        "aprovado": "Aprovado por Lucinei; conferir Status Backlog/Fazendo.",
        "inconsistencia": "Sinalizar a Lucinei; agente não corrige gesto "
                          "dela por conta própria.",
        "fazendo": f"Execução do dono {agente}; monitorar artefato e "
                   "paralisia acima de 10 min.",
        "revisar": "Auditoria independente com reexecução; merge é Classe C "
                   "de Lucinei.",
        "feito": "Fechado/feito: registrar evidência e limpar branch "
                 "mergeada se aplicável, com gate.",
        "novo": "Item novo: conferir campos; Draft não executa mérito.",
        "agente": f"Dono mudou para {agente}; repassar contrato/contexto.",
        "generico": "Registrar e seguir dentro do mandato, sem mérito novo.",
    }
    return textos[tipo]


def detectar(antes, depois):
    mudancas = []

    def registrar(chave, tipo, detalhe, item):
        mudancas.append({
            "item": chave,
            "titulo": item.get("titulo"),
            "url": item.get("url"),
            "tipo": tipo,
            "mudanca": detalhe,
            "agente": item.get("agente"),
            "status": item.get("status"),
            "executar_muse": adotado_para_muse(item),
            "proximo_passo": passo(tipo, item),
        })

    for chave in sorted(depois):
        novo = depois[chave]
        velho = antes.get(chave)
        if velho is None:
            registrar(chave, "novo",
                      f"novo na Central, Status {novo.get('status')}", novo)
            continue
        if velho.get("status") != novo.get("status"):
            par = (velho.get("status"), novo.get("status"))
            tipo = ("adocao" if par == ("Draft", "Backlog")
                    else "fazendo" if novo.get("status") == "Fazendo"
                    else "revisar" if novo.get("status") == "Revisar"
                    else "feito" if novo.get("status") == "Feito"
                    else "generico")
            registrar(chave, tipo,
                      f"Status {par[0]} -> {par[1]}", novo)
        if velho.get("estado") != novo.get("estado"):
            tipo = ("feito" if novo.get("estado") in ("CLOSED", "MERGED")
                    else "generico")
            registrar(chave, tipo,
                      f"estado {velho.get('estado')} -> "
                      f"{novo.get('estado')}", novo)
        labels_velhas = set(velho.get("labels", []))
        labels_novas = set(novo.get("labels", []))
        if "aprovado" in labels_novas - labels_velhas:
            registrar(chave, "aprovado",
                      "label aprovado adicionada", novo)
        if "gate:aguardando-decisao" in labels_novas - labels_velhas:
            registrar(chave, "generico",
                      "label gate:aguardando-decisao adicionada", novo)
        if velho.get("agente") != novo.get("agente"):
            registrar(chave, "agente",
                      f"Agente {velho.get('agente')} -> "
                      f"{novo.get('agente')}", novo)
        if any(m["item"] == chave for m in mudancas):
            if "aprovado" in labels_novas and novo.get("status") == "Draft":
                registrar(chave, "inconsistencia",
                          "label aprovado mas Status ainda Draft", novo)
            if ("gate:aguardando-decisao" in labels_novas
                    and novo.get("status") == "Backlog"):
                registrar(chave, "inconsistencia",
                          "Status Backlog mas label gate ainda presente",
                          novo)
    for chave in sorted(antes):
        if chave not in depois:
            registrar(chave, "generico", "saiu da Central", antes[chave])
    return mudancas


def main(argv):
    dry = "--dry-run" in argv
    try:
        depois = ler_central()
    except ScopeError as exc:
        print(json.dumps({"silent": False, "erro": "escopo",
                          "detalhe": str(exc)}, ensure_ascii=False))
        return 3
    except Exception as exc:  # erro de leitura: não tocar no snapshot
        print(json.dumps({"silent": False, "erro": "leitura",
                          "detalhe": str(exc)[:300]}, ensure_ascii=False))
        return 1
    inicial = not os.path.exists(SNAPSHOT)
    antes = {}
    if not inicial:
        with open(SNAPSHOT, encoding="utf-8") as fh:
            antes = json.load(fh).get("itens", {})
    mudancas = [] if inicial else detectar(antes, depois)
    if not dry:
        tmp = SNAPSHOT + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({
                "destino": "muse",
                "atualizado_em": datetime.now(timezone.utc).isoformat(
                    timespec="seconds"),
                "itens": depois,
            }, fh, ensure_ascii=False)
        os.replace(tmp, SNAPSHOT)
    print(json.dumps({
        "destino": "muse",
        "inicial": inicial,
        "dry_run": dry,
        "total_itens": len(depois),
        "mudancas": mudancas,
        "silent": not mudancas,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
