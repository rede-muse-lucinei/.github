#!/usr/bin/env python3
"""Validador determinístico do formato permanente de registro (planejamento#88).

Uso: validar_padrao.py <issue|pr|comentario|auditoria>
Lê TITLE e BODY do ambiente. Imprime faltas (uma por linha).
Exit 0 = dentro do formato (ou comentário do próprio validador);
exit 1 = faltas encontradas; exit 2 = uso inválido.
Modo aviso: quem decide bloquear é o workflow. Este script não escreve,
não fecha, não apaga e não move cartão.

Critérios (planejamento#88, comentários 8282714756 e 8282771442):
- Issue = especificação: cabeçalho `## Estado atual` no topo com Status,
  Dono, Auditor, Decisão vigente, Próxima ação e Bloqueio; seções
  Problema, Solução esperada, Critérios de aceite (com checkbox),
  Fora de escopo e Prazo e prova.
- PR = entrega enxuta: título assinado `[AGENTE]`; seções O que e por quê,
  Como, Escopo, Verificação (com comando/exit ou link de evidência),
  Impacto, Rastreabilidade e Decisão requerida nomeada (ou nenhuma);
  auditor nomeado e lacunas nomeadas (ou nenhuma).
- Comentário: assinatura `[AGENTE]` e campos Tipo, Estado, Evidência,
  NÃO VISTO, Próximo e Gate.
- Auditoria = veredito estruturado: assinatura, veredito explícito,
  critério por critério, evidência, NÃO VISTO e próximo/gate. Comentário
  que se declara auditoria/veredito é cobrado também por estes critérios.

Transição (#88): backlog formata na triagem, fechado não se toca,
histórico não se reescreve. O validador só aponta falta em texto novo/
editado; não julga mérito, dono real, Central nem "um registro uma
entrega" — isso é auditoria humana/agente, declarado NÃO VISTO.
"""
import os
import re
import sys
import unicodedata

MARCADOR = "<!-- validador-padrao -->"
CABECALHO_ISSUE = ["status", "dono", "auditor", "decisao vigente",
                   "proxima acao", "bloqueio"]
SECOES_ISSUE = ["problema", "solucao esperada", "criterios de aceite",
                "fora de escopo", "prazo e prova"]
SECOES_PR = ["o que", "como", "escopo", "verificacao", "impacto",
             "rastreabilidade", "decisao requerida"]
CAMPOS_COMENTARIO = ["tipo", "estado", "evidencia", "nao visto", "proximo", "gate"]
VEREDITOS = ["aprovado", "aprovada", "reprovado", "reprovada", "parcial",
             "devolvido", "devolvida"]


def norm(texto):
    texto = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in texto if not unicodedata.combining(c)).lower()


def contem(corpo_norm, *termos):
    return any(norm(t) in corpo_norm for t in termos)


def faltas_issue(titulo, corpo):
    faltas = []
    if not re.match(r"^\[[^\]]+\]\s+.+", titulo or ""):
        faltas.append("título fora do padrão `[tipo] título`")
    if len(titulo or "") > 80:
        faltas.append("título com mais de 80 caracteres")
    b = norm(corpo)
    pos_estado = b.find("estado atual")
    if pos_estado == -1:
        faltas.append("issue sem cabeçalho `## Estado atual` (#88)")
    else:
        pos_problema = b.find("problema")
        if pos_problema != -1 and pos_estado > pos_problema:
            faltas.append("cabeçalho `Estado atual` fora do topo (depois de Problema)")
        fim = pos_problema if pos_problema != -1 else len(b)
        cabecalho = b[pos_estado:fim]
        for campo in CABECALHO_ISSUE:
            if campo not in cabecalho:
                faltas.append(f"cabeçalho Estado atual sem campo `{campo}`")
    for secao in SECOES_ISSUE:
        if secao not in b:
            faltas.append(f"issue sem seção `{secao}` (#88)")
    if "criterios de aceite" in b and not re.search(r"-\s*\[[ xX]\]", corpo or ""):
        faltas.append("critérios de aceite sem checkbox `- [ ]`")
    return faltas


def faltas_pr(titulo, corpo):
    faltas = []
    if not re.match(r"^\[[A-Z]+\]\s+.+", titulo or ""):
        faltas.append("título sem assinatura `[AGENTE]`")
    b = norm(corpo)
    for secao in SECOES_PR:
        if secao not in b:
            faltas.append(f"corpo sem seção `{secao}` (#88 entrega)")
    if "verificacao" in b and not contem(b, "exit", "http"):
        faltas.append("verificação sem comando/exit nem link de evidência")
    if not contem(b, "auditor", "auditoria"):
        faltas.append("corpo sem auditor/auditoria nomeado")
    if not contem(b, "lacuna"):
        faltas.append("corpo sem lacunas nomeadas (ou declarar nenhuma)")
    return faltas


def faltas_auditoria(corpo):
    faltas = []
    if not re.search(r"\[[A-Z]+\]", corpo or ""):
        faltas.append("auditoria sem assinatura `[AGENTE]`")
    b = norm(corpo)
    if not contem(b, *VEREDITOS):
        faltas.append("auditoria sem veredito explícito (aprovado/reprovado/parcial/devolvido)")
    if "criterio" not in b:
        faltas.append("auditoria sem avaliação critério por critério")
    for campo in ["evidencia", "nao visto"]:
        if campo not in b:
            faltas.append(f"auditoria sem campo `{campo}`")
    if not contem(b, "proximo", "gate"):
        faltas.append("auditoria sem próximo dono/gate")
    return faltas


def faltas_comentario(corpo):
    if MARCADOR in (corpo or ""):
        return []
    faltas = []
    if not re.search(r"\[[A-Z]+\]", corpo or ""):
        faltas.append("comentário sem assinatura `[AGENTE]`")
    b = norm(corpo)
    for campo in CAMPOS_COMENTARIO:
        if campo not in b:
            faltas.append(f"comentário sem campo `{campo}`")
    # Só cobra veredito de quem se declara auditoria (Tipo: auditoria/
    # veredito ou abertura "[AGENTE] Auditoria"), não de quem só cita o tema.
    sem_codigo = re.sub(r"`[^`]*`", "", corpo or "")
    declara = re.search(r"tipo:\s*(auditoria|veredito)", norm(sem_codigo)) or re.search(
        r"\[[A-Z]+\]\s+auditoria\b", sem_codigo, re.IGNORECASE)
    if declara:
        for falta in faltas_auditoria(corpo):
            if falta not in faltas:
                faltas.append(falta)
    return faltas


def main(argv):
    modos = ("issue", "pr", "comentario", "auditoria")
    if len(argv) != 2 or argv[1] not in modos:
        print("uso: validar_padrao.py <issue|pr|comentario|auditoria>", file=sys.stderr)
        return 2
    titulo = os.environ.get("TITLE", "")
    corpo = os.environ.get("BODY", "")
    modo = argv[1]
    if modo == "issue":
        faltas = faltas_issue(titulo, corpo)
    elif modo == "pr":
        faltas = faltas_pr(titulo, corpo)
    elif modo == "auditoria":
        faltas = [] if MARCADOR in corpo else faltas_auditoria(corpo)
    else:
        faltas = faltas_comentario(corpo)
    for falta in faltas:
        print(f"- {falta}")
    return 1 if faltas else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
