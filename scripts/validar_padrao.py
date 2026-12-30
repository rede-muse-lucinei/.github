#!/usr/bin/env python3
"""Validador determinístico do padrão issue/PR/comentário da rede.

Uso: validar_padrao.py <issue|pr|comentario>
Lê TITLE e BODY do ambiente. Imprime faltas (uma por linha).
Exit 0 = dentro do padrão (ou comentário do próprio validador);
exit 1 = faltas encontradas. Modo aviso: quem decide bloquear é o workflow.
"""
import os
import re
import sys
import unicodedata

MARCADOR = "<!-- validador-padrao -->"


def norm(texto):
    texto = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in texto if not unicodedata.combining(c)).lower()


def contem(corpo_norm, *termos):
    return any(norm(t) in corpo_norm for t in termos)


def faltas_issue(titulo, corpo):
    faltas = []
    if not re.match(r"^\[[^\]]+\]\s+.+:\s+.+", titulo or ""):
        faltas.append("título fora do padrão `[tipo] Escopo: ação`")
    if len(titulo or "") > 80:
        faltas.append("título com mais de 80 caracteres")
    b = norm(corpo)
    for campo in ["dono", "objetivo", "artefato", "checks", "stop", "deadline", "canal"]:
        if not contem(b, campo):
            faltas.append(f"contrato sem campo `{campo}`")
    for campo in ["status", "tipo", "prioridade", "agente", "frente"]:
        if not contem(b, campo):
            faltas.append(f"Central sem campo `{campo}`")
    return faltas


def faltas_pr(titulo, corpo):
    faltas = []
    if not re.match(r"^\[[A-Z]+\]\s+.+", titulo or ""):
        faltas.append("título sem assinatura `[AGENTE]`")
    b = norm(corpo)
    for secao in ["o que", "como", "escopo", "verificacao", "impacto", "rastreabilidade"]:
        if not contem(b, secao):
            faltas.append(f"corpo sem seção `{secao}`")
    if not contem(b, "auditor", "auditoria"):
        faltas.append("corpo sem auditor/auditoria nomeado")
    if not contem(b, "lacuna"):
        faltas.append("corpo sem lacunas nomeadas (ou declarar nenhuma)")
    return faltas


def faltas_comentario(corpo):
    if MARCADOR in (corpo or ""):
        return []  # comentário do próprio validador: anti-loop
    faltas = []
    if not re.search(r"\[[A-Z]+\]", corpo or ""):
        faltas.append("comentário sem assinatura `[AGENTE]`")
    b = norm(corpo)
    for campo in ["tipo", "estado", "evidencia", "nao visto", "proximo", "gate"]:
        if not contem(b, campo):
            faltas.append(f"comentário sem campo `{campo}`")
    return faltas


def main(argv):
    if len(argv) != 2 or argv[1] not in ("issue", "pr", "comentario"):
        print("uso: validar_padrao.py <issue|pr|comentario>", file=sys.stderr)
        return 2
    titulo = os.environ.get("TITLE", "")
    corpo = os.environ.get("BODY", "")
    modo = argv[1]
    faltas = (
        faltas_issue(titulo, corpo)
        if modo == "issue"
        else faltas_pr(titulo, corpo)
        if modo == "pr"
        else faltas_comentario(corpo)
    )
    for falta in faltas:
        print(f"- {falta}")
    return 1 if faltas else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
