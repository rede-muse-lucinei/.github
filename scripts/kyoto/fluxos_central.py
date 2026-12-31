#!/usr/bin/env python3
"""Mecanismos locais dos 14 fluxos da Central (planejamento#49).

Somente leitura/validação local: nunca publica, nunca altera a Central,
nunca aplica `aprovado`. Publicação/merge/envio externo são Classe C e
ficam fora daqui — este módulo só diz se um pacote está pronto e qual
gate falta. Campainha delega ao mecanismo real de ~/workspace/fila-contratos
(arquivo local; transporte entre máquinas não existe — lacuna declarada).

CLI:
  fluxos_central.py teto-draft [--snapshot PATH]
  fluxos_central.py duplicata "<título>" [--snapshot PATH]
  fluxos_central.py paralisia --ocioso-segundos N [--degrau D]
Exit: 0 ok/conforme; 2 regra violada (teto estourado, duplicata provável,
paralisia); 1 erro de leitura/uso.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import unicodedata

BASE = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT_PADRAO = os.path.join(BASE, "vigia-snapshot-muse.json")
TETO_DRAFT = 10
LIMITE_PARALISIA_S = 600
LABELS_PERMITIDAS = {"gate:aguardando-decisao", "classe-c", "aprovado"}
TIPOS_CAMPAINHA = ("duvida", "bloqueio", "progresso", "done", "blocked")
ESCADA_PARALISIA = ("nudge", "fatiar tarefa", "trocar executor",
                    "fallback com lacuna declarada", "executar só o seguro",
                    "escalar só Classe C")
CHECKLIST_REDATOR = (
    "título [MUSE] [tipo] Escopo: ação, ≤80 chars, sem [draft]",
    "título lido sozinho não sugere o contrário do corpo",
    "contexto antes da solução, com link clicável",
    "objetivo verificável em 1 frase",
    "escopo inclui/não inclui e allowlist de arquivos",
    "aceite com comando + resultado esperado por critério",
    "decisão com Ação/Consequência/Custo/Risco e prazo ISO (ou N/A)",
    "PR com O que e por quê/Como/Escopo/Verificação/Impacto/Rastreabilidade (ou N/A)",
    "stop e Classe C explícitos; sem segredo/token/log sensível",
    "autoverificação: leitor externo executa sem esta conversa",
)
CAMPOS_CONTRATO = ("dono", "objetivo", "artefato", "checks", "stop",
                   "deadline", "canal")
ACOES_CLASSE_C = {"adocao", "aplicar_aprovado", "promover_status",
                  "executar_merito_novo", "merge", "push", "publicar",
                  "envio_externo", "apagar_branch", "fechar_issue",
                  "comentar_github"}


def _norm(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", texto)


# 1 — Vigia: conformidade da saída/intervalo (o poll em si é vigia_muse.py+cron)
def avaliar_vigia(saida, intervalo_poll_s, wake_fila_s=300):
    problemas = []
    if intervalo_poll_s > 180:
        problemas.append(
            f"poll {intervalo_poll_s}s acima dos 180s da #49")
    if wake_fila_s > 300:
        problemas.append(f"wake da fila {wake_fila_s}s acima de 300s")
    if saida.get("silent") and saida.get("mudancas"):
        problemas.append("silent=true com mudanças (inconsistente)")
    return {"conforme": not problemas, "problemas": problemas,
            "total_itens": saida.get("total_itens"),
            "mudancas": len(saida.get("mudancas", []))}


# 2 — Campainha: delega ao mecanismo real da fila de contratos (#25)
def _fila():
    caminho = os.environ.get("FILA_CONTRATOS_PATH", "")  # dependência externa declarada; sem ela, mecanismo indisponível
    if not caminho or not os.path.exists(caminho):
        raise RuntimeError("FILA_CONTRATOS_PATH não definido/inexistente: dependência externa declarada no README")
    spec = importlib.util.spec_from_file_location("fila_contratos", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def tocar_campainha(destino, tipo, mensagem, referencia=None, base=None):
    if tipo not in TIPOS_CAMPAINHA:
        raise ValueError(f"tipo inválido: {tipo!r} (válidos: {TIPOS_CAMPAINHA})")
    if not (mensagem or "").strip():
        raise ValueError("mensagem vazia: silêncio sem artefato é falha")
    return _fila().tocar_campainha(destino, tipo, mensagem, origem="muse",
                                   referencia=referencia, base=base)


def ler_campainha(destino, base=None):
    return _fila().ler_campainha(destino, apenas_nao_lidos=True, base=base)


# 3 — Anti-paralisia
def avaliar_paralisia(ocioso_segundos, degrau_atual=-1):
    paralisado = ocioso_segundos > LIMITE_PARALISIA_S
    degrau = min(degrau_atual + 1, len(ESCADA_PARALISIA) - 1) if paralisado else None
    return {"paralisado": paralisado, "ocioso_segundos": ocioso_segundos,
            "limite_segundos": LIMITE_PARALISIA_S, "degrau": degrau,
            "acao": ESCADA_PARALISIA[degrau] if paralisado else "seguir"}


# 4 — Auditoria em Revisar
def plano_auditoria(item, publicador, auditor, cobertura_pct=None):
    problemas = []
    if item.get("status") != "Revisar":
        problemas.append(f"Status {item.get('status')!r} != Revisar")
    if not auditor or auditor.strip().lower() == (publicador or "").strip().lower():
        problemas.append("auditor deve ser independente de quem publica/executa")
    if cobertura_pct is None:
        problemas.append("cobertura não medida (mínimo 90% com evidência)")
    elif cobertura_pct < 90:
        problemas.append(f"cobertura {cobertura_pct}% < 90%")
    return {"pode_auditar": not problemas, "problemas": problemas,
            "checklist": ["reexecutar testes no head atual (comando/exit/contagens)",
                          "cobertura ≥90% com evidência executável",
                          "diff na allowlist; CI verde no head",
                          "aceite critério a critério: provado/falhou/não provado",
                          "veredito como comentário na issue/PR (Classe C: gate)"],
            "merge": "Classe C de Lucinei, modo tutor, squash"}


# 5 — Handover (+ gatilho de cota aos 90%)
def gerar_handover(contrato, estado_provado, pendencias, proximo_passo,
                   dono_proximo, gatilho, cota_pct=None):
    faltam = [c for c in CAMPOS_CONTRATO if not contrato.get(c)]
    if faltam:
        raise ValueError(f"contrato incompleto no handover: {faltam}")
    if not estado_provado or not proximo_passo or not dono_proximo or not gatilho:
        raise ValueError("handover exige estado provado, próximo passo, dono e gatilho")
    return {"contrato": contrato, "estado_provado": estado_provado,
            "pendencias": pendencias or [],
            "proximo_passo": proximo_passo, "dono": dono_proximo,
            "gatilho": gatilho,
            "motivo_cota": bool(cota_pct is not None and cota_pct >= 90)}


def handover_por_cota(cota_pct):
    return cota_pct is not None and cota_pct >= 90


# 6 — Anti-duplicata / decisão canônica única (busca no snapshot do vigia)
def buscar_duplicata(itens, titulo, limiar=0.5):
    alvo = set(_norm(titulo)) - {"muse", "tarefa", "decisao", "fix", "feat"}
    candidatos = []
    for chave, item in itens.items():
        tokens = set(_norm(item.get("titulo"))) - {"muse", "tarefa", "decisao"}
        if not alvo or not tokens:
            continue
        similaridade = len(alvo & tokens) / len(alvo | tokens)
        if similaridade >= limiar:
            candidatos.append({"item": chave, "titulo": item.get("titulo"),
                               "url": item.get("url"), "status": item.get("status"),
                               "agente": item.get("agente"),
                               "similaridade": round(similaridade, 3)})
    candidatos.sort(key=lambda c: -c["similaridade"])
    return {"duplicata_provavel": bool(candidatos), "candidatos": candidatos,
            "acao": ("referenciar o canônico; duplicata fecha apontando para ele"
                     if candidatos else "sem duplicata no snapshot; pode criar")}


# 7 — Alerta de cota explícito (recusa alerta incompleto, nunca só "429")
def formatar_alerta_cota(contexto, provedor_modelo, tarefas_paradas, reset,
                         acao_lucinei, redespacho_dono, redespacho_gatilho):
    campos = {"contexto": contexto, "provedor/modelo": provedor_modelo,
              "horário de reset": reset, "ação de Lucinei": acao_lucinei,
              "dono do redespacho": redespacho_dono,
              "gatilho do redespacho": redespacho_gatilho}
    faltam = [k for k, v in campos.items() if not (v or "").strip()]
    if not tarefas_paradas or any(not t.get("url") for t in tarefas_paradas):
        faltam.append("tarefas paradas com link")
    if faltam:
        raise ValueError(f"alerta de cota incompleto, faltam: {faltam}")
    paradas = "\n".join(f"- [{t['titulo']}]({t['url']})" for t in tarefas_paradas)
    return (f"⚠️ Cota: {contexto}\nProvedor/modelo: {provedor_modelo}\n"
            f"Tarefas paradas:\n{paradas}\nReset: {reset}\n"
            f"Ação necessária de Lucinei: {acao_lucinei}\n"
            f"Próximo redespacho: dono {redespacho_dono}, gatilho {redespacho_gatilho}")


# 8 — Draft é Status (título limpo, gate só com decisão nomeada)
def validar_draft(titulo, status, labels, decisao_nomeada=False):
    problemas = []
    if status != "Draft":
        problemas.append(f"Status {status!r} != Draft")
    if "[draft]" in (titulo or "").lower():
        problemas.append("título com [draft] — Draft é só o campo Status")
    if "aprovado" in labels:
        problemas.append("Draft com label aprovado (inconsistência; adoção é de Lucinei)")
    if "gate:aguardando-decisao" in labels and not decisao_nomeada:
        problemas.append("gate sem decisão nomeada")
    return {"valido": not problemas, "problemas": problemas}


def executavel_por_muse(item):
    return ((item.get("agente") or "").strip().lower() == "muse"
            and item.get("status") in ("Backlog", "Fazendo")
            and "aprovado" in item.get("labels", [])
            and "gate:aguardando-decisao" not in item.get("labels", []))


# 9 — Teto de Draft 10 com regra pull
def verificar_teto_draft(itens, teto=TETO_DRAFT, excecao=None):
    drafts = sorted(k for k, v in itens.items() if v.get("status") == "Draft")
    acima = len(drafts) > teto
    excecao_valida = excecao in ("correcao_pedida_por_lucinei",
                                 "auditoria_de_draft_existente")
    return {"drafts": len(drafts), "teto": teto, "itens_draft": drafts,
            "acima_do_teto": acima,
            "pode_produzir_draft_novo": (not acima) or excecao_valida,
            "regra": ("parar produção de draft novo até adoção baixar (pull); "
                      "exceções: correção pedida por Lucinei, auditoria de "
                      "draft existente" if acima else "dentro do teto")}


# 10 — Publicação automática em draft: valida pacote, NÃO publica
def validar_pacote_draft(pacote):
    problemas = []
    for campo in ("titulo", "status", "tipo", "prioridade", "agente", "frente"):
        if not pacote.get(campo):
            problemas.append(f"campo {campo} vazio")
    if pacote.get("status") != "Draft":
        problemas.append("publicação automática só em Status Draft")
    labels = set(pacote.get("labels", []))
    if not labels <= LABELS_PERMITIDAS:
        problemas.append(f"labels fora do permitido: {sorted(labels - LABELS_PERMITIDAS)}")
    if "aprovado" in labels:
        problemas.append("pacote novo nunca nasce aprovado (gesto de Lucinei)")
    if not (pacote.get("titulo") or "").startswith("[MUSE]"):
        problemas.append("título sem assinatura [MUSE]")
    if pacote.get("duplicata_verificada") is not True:
        problemas.append("anti-duplicata não verificada antes de publicar")
    if pacote.get("redator_checklist_completo") is not True:
        problemas.append("checklist do redator incompleto — sem checklist, não publica")
    return {"pronto_para_publicar_draft": not problemas, "problemas": problemas,
            "nota": "validação local; publicar é ato externo (gate do pacote)"}


# 11 — Redator obrigatório (checklist de 10 itens)
def validar_redator(titulo, itens_marcados):
    problemas = []
    if len(itens_marcados) != len(CHECKLIST_REDATOR) or not all(itens_marcados):
        problemas.append("checklist do redator incompleto (10 itens obrigatórios)")
    if len(titulo or "") > 80:
        problemas.append(f"título com {len(titulo)} chars > 80")
    if "[draft]" in (titulo or "").lower():
        problemas.append("título com [draft]")
    if not (titulo or "").startswith("[MUSE]"):
        problemas.append("título sem assinatura [MUSE]")
    return {"pode_publicar": not problemas, "problemas": problemas,
            "checklist": list(CHECKLIST_REDATOR)}


# 12 — Template de relatório com evidência
def gerar_relatorio_evidencia(contexto, link, veredito, tabela, claims,
                              lacunas, proximo_passo, dono, gatilho):
    if not tabela:
        veredito = "partial"  # sem tabela, status no máximo partial
    linhas = "\n".join(f"| {t['criterio']} | `{t['comando']}` | {t['exit']} "
                       f"| {t['resultado']} |" for t in tabela)
    return (f"Contexto: {contexto} — {link}\nVeredito: {veredito}\n\n"
            f"| Critério | Comando | Exit | Resultado |\n|---|---|---|---|\n"
            f"{linhas}\n\nClaim vs evidência: {claims}\n"
            f"Lacunas: {lacunas}\n"
            f"Próximo passo: {proximo_passo} (dono {dono}, gatilho {gatilho})")


# 13 — Contrato mínimo
def validar_contrato(contrato, paralelo=False):
    problemas = [f"campo {c} vazio" for c in CAMPOS_CONTRATO
                 if not contrato.get(c)]
    if contrato.get("checks") is not None and not isinstance(contrato["checks"], list):
        problemas.append("checks deve ser lista não vazia")
    if paralelo:
        for campo in ("arquivos_permitidos", "branch", "base"):
            if not contrato.get(campo):
                problemas.append(f"paralelo exige {campo}")
        if contrato.get("base") and not re.fullmatch(r"[0-9a-f]{7,40}",
                                                     contrato["base"]):
            problemas.append("base deve ser SHA (7-40 hex)")
    return {"valido": not problemas, "problemas": problemas}


# 14 — Classe C
def classificar_acao(acao, autorizado_pacote_exato=False):
    if acao in ACOES_CLASSE_C:
        return {"acao": acao, "classe": "C",
                "pode_executar": bool(autorizado_pacote_exato),
                "gate": "autorização explícita de Lucinei sobre o pacote exato"}
    if acao in ("commit_local", "escrever_arquivo_local", "rodar_testes"):
        return {"acao": acao, "classe": "B", "pode_executar": True,
                "gate": None}
    return {"acao": acao, "classe": "A", "pode_executar": True, "gate": None}


def carregar_itens(snapshot):
    with open(snapshot, encoding="utf-8") as fh:
        return json.load(fh).get("itens", {})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for nome in ("teto-draft", "duplicata"):
        p = sub.add_parser(nome)
        p.add_argument("--snapshot", default=SNAPSHOT_PADRAO)
        if nome == "duplicata":
            p.add_argument("titulo")
            p.add_argument("--limiar", type=float, default=0.5)
    p = sub.add_parser("paralisia")
    p.add_argument("--ocioso-segundos", type=int, required=True)
    p.add_argument("--degrau", type=int, default=-1)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "teto-draft":
            resultado = verificar_teto_draft(carregar_itens(args.snapshot))
            print(json.dumps(resultado, ensure_ascii=False))
            return 0 if resultado["pode_produzir_draft_novo"] else 2
        if args.cmd == "duplicata":
            resultado = buscar_duplicata(carregar_itens(args.snapshot),
                                         args.titulo, args.limiar)
            print(json.dumps(resultado, ensure_ascii=False))
            return 2 if resultado["duplicata_provavel"] else 0
        resultado = avaliar_paralisia(args.ocioso_segundos, args.degrau)
        print(json.dumps(resultado, ensure_ascii=False))
        return 2 if resultado["paralisado"] else 0
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"erro": "leitura", "detalhe": str(exc)},
                         ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
