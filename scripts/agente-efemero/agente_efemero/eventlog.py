"""Event-log append-only com hash-chain e replay.

Cada evento carrega o hash do anterior; adulterar ou remover qualquer
evento quebra a cadeia e o replay recusa com ``CadeiaQuebradaError``.
O replay reconstrói contrato, evidência, veredito, escada e fila só do log.
"""
import copy
import hashlib
import json

from .erros import CadeiaQuebradaError

GENESIS = "0" * 64
STATUS_OCUPANDO_SLOT = ("ATIVO", "ENTREGUE")


def _hash_evento(seq, ts, tipo, agente_id, dados, anterior):
    canonico = json.dumps(
        {"seq": seq, "ts": ts, "tipo": tipo, "agente_id": agente_id,
         "dados": dados, "anterior": anterior},
        sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


class EventLog:
    """Append-only: só ``registrar`` acrescenta; leitura devolve cópia."""

    def __init__(self):
        self._eventos = []

    def registrar(self, ts, tipo, agente_id, dados):
        anterior = self._eventos[-1]["hash"] if self._eventos else GENESIS
        seq = len(self._eventos) + 1
        evento = {
            "seq": seq, "ts": ts, "tipo": tipo, "agente_id": agente_id,
            "dados": copy.deepcopy(dados), "anterior": anterior,
            "hash": _hash_evento(seq, ts, tipo, agente_id, dados, anterior),
        }
        self._eventos.append(evento)
        return copy.deepcopy(evento)

    @property
    def eventos(self):
        return copy.deepcopy(self._eventos)

    def verificar(self, eventos=None):
        eventos = self._eventos if eventos is None else eventos
        anterior = GENESIS
        for esperado, evento in enumerate(eventos, start=1):
            if evento["seq"] != esperado or evento["anterior"] != anterior:
                raise CadeiaQuebradaError(
                    f"cadeia quebrada no seq {evento.get('seq')!r}")
            calculado = _hash_evento(evento["seq"], evento["ts"], evento["tipo"],
                                     evento["agente_id"], evento["dados"],
                                     evento["anterior"])
            if calculado != evento["hash"]:
                raise CadeiaQuebradaError(
                    f"hash não fecha no seq {evento['seq']} ({evento['tipo']})")
            anterior = evento["hash"]

    def para_jsonl(self):
        return "".join(json.dumps(e, ensure_ascii=False) + "\n"
                       for e in self._eventos)

    @staticmethod
    def de_jsonl(texto):
        return [json.loads(linha) for linha in texto.splitlines() if linha.strip()]


def replay(eventos):
    """Reconstrói o estado (mesmo formato de ``Motor.snapshot``) só do log."""
    EventLog().verificar(eventos)
    agentes = {}
    for evento in eventos:
        tipo, aid, dados = evento["tipo"], evento["agente_id"], evento["dados"]
        if tipo == "agente_criado":
            agentes[aid] = {
                "contrato": copy.deepcopy(dados["contrato"]),
                "status": "CRIADO", "evidencia": None, "veredito": None,
                "escada": [], "acoes": [],
            }
        elif tipo == "agente_ativado":
            agentes[aid]["status"] = "ATIVO"
        elif tipo == "agente_enfileirado":
            agentes[aid]["status"] = "ENFILEIRADO"
        elif tipo == "acao_executada":
            agentes[aid]["acoes"].append(
                {"acao": dados["acao"], "classe": dados["classe"], "em": evento["ts"]})
        elif tipo == "artefato_entregue":
            agentes[aid]["status"] = "ENTREGUE"
            agentes[aid]["evidencia"] = {
                "artefato": dados["artefato"], "evidencia": dados["evidencia"],
                "entregue_em": evento["ts"]}
        elif tipo == "veredito":
            agentes[aid]["status"] = "APROVADO" if dados["aprovado"] else "REPROVADO"
            agentes[aid]["veredito"] = {
                "aprovado": dados["aprovado"],
                "justificativa": dados["justificativa"], "em": evento["ts"]}
        elif tipo == "escada_lease":
            agentes[aid]["escada"].append(dados["passo"])
            if dados["passo"] == "encerramento_sem_artefato":
                agentes[aid]["status"] = "ENCERRADO_SEM_ARTEFATO"
        elif tipo == "agente_cancelado":
            agentes[aid]["status"] = "CANCELADO"
        # criacao_recusada / acao_recusada: auditoria, sem efeito no estado
    return {
        "agentes": agentes,
        "ativos": [aid for aid, a in agentes.items()
                   if a["status"] in STATUS_OCUPANDO_SLOT],
        "fila": [aid for aid, a in agentes.items() if a["status"] == "ENFILEIRADO"],
    }
