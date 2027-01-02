#!/usr/bin/env python3
"""Fila de contratos aprovados + campainha entre agentes (planejamento#25).

Mecanismo local, sem envio externo e sem executar mérito:
- enqueue só aceita contrato completo com ``aprovado is True`` (decisão A:
  fila só de contratos aprovados; sem aprovação, recusa registrada).
- claim é FIFO por dono e só quando o agente declara estar ocioso;
  um contrato reivindicado sai da fila (claim único, sob lock de arquivo).
- registro append-only em ``registro.jsonl`` (nunca reescrito).
- proposta de próximo passo é rascunho: grava arquivo, não enfileira
  e não executa nada.
- campainha: notificação em arquivo por destino
  (tamakoshi|shiryu|muse), tipos duvida|bloqueio|progresso|done|blocked.
  Não envia nada para fora; quem lê é o agente destino no seu jail.

Estado (jail local): ``<base>/fila.json``, ``<base>/registro.jsonl``,
``<base>/propostas/``, ``<base>/campainha/<destino>.jsonl``.
Base padrão: ``estado/`` ao lado deste arquivo; sobrescrevível por
``FILA_CONTRATOS_BASE`` ou parâmetro ``base``.
"""
import argparse
import fcntl
import json
import os
import sys
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

BASE_PADRAO = os.environ.get("FILA_CONTRATOS_BASE") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "estado")

CAMPOS_CONTRATO = ("id", "dono", "objetivo", "artefato", "checks",
                   "stop", "deadline", "canal")
DESTINOS = ("tamakoshi", "shiryu", "muse")
TIPOS_CAMPAINHA = ("duvida", "bloqueio", "progresso", "done", "blocked")


class Recusa(ValueError):
    """Contrato/uso recusado pela regra da fila (sem efeito na fila)."""


def _agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _base(base):
    caminho = os.path.abspath(base or BASE_PADRAO)
    os.makedirs(os.path.join(caminho, "propostas"), exist_ok=True)
    os.makedirs(os.path.join(caminho, "campainha"), exist_ok=True)
    return caminho


@contextmanager
def _lock(base):
    """Lock exclusivo do jail: claim/enqueue concorrentes não duplicam."""
    caminho = os.path.join(base, ".lock")
    with open(caminho, "a+", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _registrar(base, evento):
    """Append-only: só abre em modo 'a', nunca reescreve o registro."""
    linha = {"em": _agora(), **evento}
    with open(os.path.join(base, "registro.jsonl"), "a",
              encoding="utf-8") as fh:
        fh.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return linha


def _ler_fila(base):
    caminho = os.path.join(base, "fila.json")
    if not os.path.exists(caminho):
        return {"pendentes": [], "reivindicados": {}, "concluidos": {}}
    with open(caminho, encoding="utf-8") as fh:
        return json.load(fh)


def _gravar_fila(base, fila):
    caminho = os.path.join(base, "fila.json")
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(fila, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, caminho)


def validar_contrato(contrato):
    """Retorna lista de problemas; vazia = contrato completo e aprovado."""
    if not isinstance(contrato, dict):
        return ["contrato não é um objeto JSON"]
    problemas = []
    if contrato.get("aprovado") is not True:
        problemas.append("sem aprovação: aprovado deve ser true "
                         "(fila só de contratos aprovados)")
    for campo in CAMPOS_CONTRATO:
        valor = contrato.get(campo)
        if campo == "checks":
            if not (isinstance(valor, list) and valor
                    and all(isinstance(c, str) and c.strip()
                            for c in valor)):
                problemas.append("checks: lista não vazia de strings")
        elif not (isinstance(valor, str) and valor.strip()):
            problemas.append(f"{campo}: texto não vazio obrigatório")
    return problemas


def enqueue(contrato, base=None):
    """Enfileira contrato aprovado e completo; senão Recusa registrada."""
    base = _base(base)
    problemas = validar_contrato(contrato)
    with _lock(base):
        fila = _ler_fila(base)
        if not problemas:
            cid = contrato["id"]
            conhecidos = ({c["id"] for c in fila["pendentes"]}
                          | set(fila["reivindicados"])
                          | set(fila["concluidos"]))
            if cid in conhecidos:
                problemas = [f"id duplicado: {cid} já está na fila/registro"]
        if problemas:
            _registrar(base, {"evento": "recusa",
                              "id": (contrato.get("id")
                                     if isinstance(contrato, dict) else None),
                              "problemas": problemas})
            raise Recusa("; ".join(problemas))
        item = {campo: contrato[campo] for campo in CAMPOS_CONTRATO}
        item["aprovado"] = True
        item["enfileirado_em"] = _agora()
        fila["pendentes"].append(item)
        _gravar_fila(base, fila)
        _registrar(base, {"evento": "enqueue", "id": item["id"],
                          "dono": item["dono"]})
        return item


def claim(dono, ocioso=False, base=None):
    """Reivindica o contrato mais antigo do dono (FIFO), só se ocioso.

    Retorna o contrato ou None se a fila do dono está vazia.
    Agente não ocioso é recusado: consumo só ao ficar ocioso.
    """
    base = _base(base)
    if not ocioso:
        with _lock(base):
            _registrar(base, {"evento": "recusa_claim", "dono": dono,
                              "problemas": ["agente não ocioso"]})
        raise Recusa("claim recusado: agente não está ocioso")
    with _lock(base):
        fila = _ler_fila(base)
        for indice, item in enumerate(fila["pendentes"]):
            if item["dono"] == dono:
                reivindicado = fila["pendentes"].pop(indice)
                reivindicado["reivindicado_em"] = _agora()
                fila["reivindicados"][reivindicado["id"]] = reivindicado
                _gravar_fila(base, fila)
                _registrar(base, {"evento": "claim",
                                  "id": reivindicado["id"], "dono": dono})
                return reivindicado
        _registrar(base, {"evento": "claim_vazio", "dono": dono})
        return None


def concluir(cid, resultado, base=None):
    """Fecha contrato reivindicado com resultado; registra no append-only."""
    base = _base(base)
    with _lock(base):
        fila = _ler_fila(base)
        if cid not in fila["reivindicados"]:
            raise Recusa(f"concluir recusado: {cid} não está reivindicado")
        item = fila["reivindicados"].pop(cid)
        item["concluido_em"] = _agora()
        item["resultado"] = resultado
        fila["concluidos"][cid] = item
        _gravar_fila(base, fila)
        _registrar(base, {"evento": "conclusao", "id": cid,
                          "resultado": resultado})
        return item


def listar(base=None):
    base = _base(base)
    with _lock(base):
        return _ler_fila(base)


def registro(base=None):
    """Lê o registro append-only (somente leitura)."""
    base = _base(base)
    caminho = os.path.join(base, "registro.jsonl")
    if not os.path.exists(caminho):
        return []
    with open(caminho, encoding="utf-8") as fh:
        return [json.loads(linha) for linha in fh if linha.strip()]


def propor_proximo_passo(titulo, contexto, sugestao, base=None):
    """Item 3: proposta de próximo passo como RASCUNHO, sem executar.

    Grava ``propostas/<id>.md`` com aprovado=false/executado=false.
    Não enfileira, não toca campainha de execução, não roda nada:
    virar contrato exige aprovação de Lucinei e enqueue explícito.
    """
    base = _base(base)
    pid = "proposta-" + uuid.uuid4().hex[:8]
    caminho = os.path.join(base, "propostas", pid + ".md")
    texto = (f"# [rascunho] {titulo}\n\n"
             f"- id: {pid}\n- status: rascunho\n- aprovado: false\n"
             f"- executado: false\n- criado_em: {_agora()}\n\n"
             f"## Contexto\n{contexto}\n\n"
             f"## Próximo passo sugerido\n{sugestao}\n\n"
             "Para executar: Lucinei aprova, monta-se o contrato completo "
             "(dono/objetivo/artefato/checks/stop/deadline/canal) e só "
             "então `enqueue` com aprovado=true.\n")
    with _lock(base):
        with open(caminho, "w", encoding="utf-8") as fh:
            fh.write(texto)
        _registrar(base, {"evento": "proposta_rascunho", "id": pid,
                          "titulo": titulo})
    return {"id": pid, "caminho": caminho, "status": "rascunho",
            "aprovado": False, "executado": False}


def tocar_campainha(destino, tipo, mensagem, origem="muse",
                    referencia=None, base=None):
    """Campainha: grava notificação no arquivo do destino. Sem envio
    externo real — o agente destino lê ``campainha/<destino>.jsonl``."""
    base = _base(base)
    destino = (destino or "").strip().lower()
    tipo = (tipo or "").strip().lower()
    problemas = []
    if destino not in DESTINOS:
        problemas.append(f"destino inválido: {destino!r} "
                         f"(esperado {'|'.join(DESTINOS)})")
    if tipo not in TIPOS_CAMPAINHA:
        problemas.append(f"tipo inválido: {tipo!r} "
                         f"(esperado {'|'.join(TIPOS_CAMPAINHA)})")
    if not (isinstance(mensagem, str) and mensagem.strip()):
        problemas.append("mensagem vazia")
    if problemas:
        with _lock(base):
            _registrar(base, {"evento": "recusa_campainha",
                              "destino": destino, "tipo": tipo,
                              "problemas": problemas})
        raise Recusa("; ".join(problemas))
    aviso = {"id": "camp-" + uuid.uuid4().hex[:8], "em": _agora(),
             "destino": destino, "tipo": tipo, "origem": origem,
             "mensagem": mensagem, "referencia": referencia,
             "lido": False, "enviado_externo": False}
    with _lock(base):
        caminho = os.path.join(base, "campainha", destino + ".jsonl")
        with open(caminho, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(aviso, ensure_ascii=False) + "\n")
        _registrar(base, {"evento": "campainha", "id": aviso["id"],
                          "destino": destino, "tipo": tipo,
                          "origem": origem})
    return aviso


def ler_campainha(destino, apenas_nao_lidos=False, base=None):
    base = _base(base)
    destino = (destino or "").strip().lower()
    if destino not in DESTINOS:
        raise Recusa(f"destino inválido: {destino!r}")
    caminho = os.path.join(base, "campainha", destino + ".jsonl")
    if not os.path.exists(caminho):
        return []
    with open(caminho, encoding="utf-8") as fh:
        avisos = [json.loads(linha) for linha in fh if linha.strip()]
    if apenas_nao_lidos:
        avisos = [a for a in avisos if not a.get("lido")]
    return avisos


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Fila de contratos aprovados + campainha (#25)")
    parser.add_argument("--base", default=None,
                        help="jail de estado (padrão: estado/ local)")
    sub = parser.add_subparsers(dest="comando", required=True)
    p = sub.add_parser("enqueue", help="enfileira contrato JSON aprovado")
    p.add_argument("arquivo", help="arquivo JSON do contrato (ou - stdin)")
    p = sub.add_parser("claim", help="reivindica próximo contrato (FIFO)")
    p.add_argument("--dono", required=True)
    p.add_argument("--ocioso", action="store_true",
                   help="declara o agente ocioso (obrigatório p/ consumir)")
    p = sub.add_parser("concluir")
    p.add_argument("id")
    p.add_argument("--resultado", required=True)
    sub.add_parser("listar")
    sub.add_parser("registro")
    p = sub.add_parser("proposta", help="rascunho de próximo passo")
    p.add_argument("--titulo", required=True)
    p.add_argument("--contexto", required=True)
    p.add_argument("--sugestao", required=True)
    p = sub.add_parser("tocar", help="toca a campainha de um agente")
    p.add_argument("--destino", required=True, choices=DESTINOS)
    p.add_argument("--tipo", required=True, choices=TIPOS_CAMPAINHA)
    p.add_argument("--mensagem", required=True)
    p.add_argument("--origem", default="muse")
    p.add_argument("--referencia", default=None)
    p = sub.add_parser("campainha", help="lê a campainha de um destino")
    p.add_argument("--destino", required=True, choices=DESTINOS)
    p.add_argument("--nao-lidos", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.comando == "enqueue":
            bruto = (sys.stdin.read() if args.arquivo == "-"
                     else open(args.arquivo, encoding="utf-8").read())
            saida = enqueue(json.loads(bruto), base=args.base)
        elif args.comando == "claim":
            saida = claim(args.dono, ocioso=args.ocioso, base=args.base)
        elif args.comando == "concluir":
            saida = concluir(args.id, args.resultado, base=args.base)
        elif args.comando == "listar":
            saida = listar(base=args.base)
        elif args.comando == "registro":
            saida = registro(base=args.base)
        elif args.comando == "proposta":
            saida = propor_proximo_passo(args.titulo, args.contexto,
                                         args.sugestao, base=args.base)
        elif args.comando == "tocar":
            saida = tocar_campainha(args.destino, args.tipo, args.mensagem,
                                    origem=args.origem,
                                    referencia=args.referencia,
                                    base=args.base)
        else:  # campainha
            saida = ler_campainha(args.destino,
                                  apenas_nao_lidos=args.nao_lidos,
                                  base=args.base)
    except Recusa as exc:
        print(json.dumps({"recusado": True, "motivo": str(exc)},
                         ensure_ascii=False))
        return 2
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"erro": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(saida, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
