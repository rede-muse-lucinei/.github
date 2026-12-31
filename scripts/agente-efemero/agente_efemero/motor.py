"""Motor determinístico de agentes efêmeros sob contrato.

Governança, não execução: o motor cria/recusa efêmeros, impõe teto de
concorrência com fila FIFO, lease com escada registrada, recusa Classe C
e grava tudo num event-log hash-chained reproduzível por replay.
Quem executa de fato (Orchestrator/OpenCode) é integração separada.
O relógio é injetável: em teste, ``RelogioManual`` torna tudo determinístico.
"""
import copy
import time
from datetime import datetime

from .catalogo import CAMPOS_OBRIGATORIOS, CATALOGO
from .erros import (
    AcaoForaDoContratoError,
    AgenteDesconhecidoError,
    ArtefatoDivergenteError,
    ClasseCProibidaError,
    ContratoIncompletoError,
    EstadoInvalidoError,
    PapelDesconhecidoError,
)
from .eventlog import STATUS_OCUPANDO_SLOT, EventLog, replay

ESCADA = ("aviso", "cobranca", "escalacao_ao_dono", "encerramento_sem_artefato")
CLASSES = ("A", "B", "C")
TERMINAIS = ("APROVADO", "REPROVADO", "ENCERRADO_SEM_ARTEFATO", "CANCELADO")


class RelogioManual:
    """Relógio determinístico para teste/simulação."""

    def __init__(self, inicio=0.0):
        self._agora = float(inicio)

    def agora(self):
        return self._agora

    def avancar(self, segundos):
        if segundos < 0:
            raise ValueError("relógio manual não anda para trás")
        self._agora += segundos
        return self._agora


class _RelogioReal:
    def agora(self):
        return time.time()


def _texto(valor):
    return isinstance(valor, str) and bool(valor.strip())


def _validar_contrato(contrato):
    """Devolve o contrato normalizado ou levanta o erro nomeado da recusa."""
    if not isinstance(contrato, dict):
        raise ContratoIncompletoError(faltantes=CAMPOS_OBRIGATORIOS)
    faltantes = [c for c in CAMPOS_OBRIGATORIOS
                 if c not in contrato or contrato[c] is None]
    invalidos = []
    for campo in ("dono", "objetivo", "artefato", "stop", "canal", "papel"):
        if campo not in faltantes and not _texto(contrato[campo]):
            invalidos.append(campo)
    if "checks_aceite" not in faltantes:
        checks = contrato["checks_aceite"]
        if not (isinstance(checks, list) and checks
                and all(_texto(c) for c in checks)):
            invalidos.append("checks_aceite")
    if "deadline" not in faltantes:
        try:
            datetime.fromisoformat(str(contrato["deadline"]).replace("Z", "+00:00"))
        except ValueError:
            invalidos.append("deadline")
    if "classe_maxima" not in faltantes and contrato["classe_maxima"] not in CLASSES:
        invalidos.append("classe_maxima")
    lease = contrato.get("lease_segundos")
    if lease is not None and not (isinstance(lease, (int, float))
                                  and not isinstance(lease, bool) and lease > 0):
        invalidos.append("lease_segundos")
    if faltantes or invalidos:
        raise ContratoIncompletoError(faltantes, invalidos)

    papel = contrato["papel"]
    if papel not in CATALOGO:
        raise PapelDesconhecidoError(
            f"papel desconhecido: {papel!r} (catálogo: {', '.join(sorted(CATALOGO))})")
    if contrato["classe_maxima"] == "C":
        raise ClasseCProibidaError(
            "efêmero não recebe Classe C no contrato (push/PR/merge/publicação "
            "exigem aprovação do dono sobre o pacote exato)")
    if contrato["classe_maxima"] not in CATALOGO[papel]["classes_permitidas"]:
        raise AcaoForaDoContratoError(
            f"papel {papel} permite {CATALOGO[papel]['classes_permitidas']}, "
            f"contrato pediu classe_maxima={contrato['classe_maxima']}")

    normalizado = {campo: copy.deepcopy(contrato[campo])
                   for campo in CAMPOS_OBRIGATORIOS}
    normalizado["lease_segundos"] = (
        lease if lease is not None
        else CATALOGO[papel]["lease_padrao_segundos"])
    return normalizado


class Motor:
    def __init__(self, max_concorrentes=2, relogio=None, graca_escada_segundos=60):
        if not isinstance(max_concorrentes, int) or max_concorrentes < 1:
            raise ValueError("max_concorrentes deve ser inteiro >= 1")
        if graca_escada_segundos <= 0:
            raise ValueError("graca_escada_segundos deve ser > 0")
        self.max_concorrentes = max_concorrentes
        self.graca_escada_segundos = graca_escada_segundos
        self._relogio = relogio if relogio is not None else _RelogioReal()
        self._log = EventLog()
        self._agentes = {}   # id -> estado vivo (snapshot espelha o replay)
        self._sequencia = 0

    # -- infra -----------------------------------------------------------
    def _registrar(self, tipo, agente_id, dados):
        return self._log.registrar(self._relogio.agora(), tipo, agente_id, dados)

    @property
    def eventos(self):
        return self._log.eventos

    def _obter(self, agente_id):
        if agente_id not in self._agentes:
            raise AgenteDesconhecidoError(f"agente desconhecido: {agente_id!r}")
        return self._agentes[agente_id]

    def _ocupando(self):
        return [aid for aid, a in self._agentes.items()
                if a["status"] in STATUS_OCUPANDO_SLOT]

    def _ativar(self, agente_id, promovido):
        agente = self._agentes[agente_id]
        agente["status"] = "ATIVO"
        agente["lease_expira_em"] = (
            self._relogio.agora() + agente["contrato"]["lease_segundos"])
        self._registrar("agente_ativado", agente_id, {
            "lease_expira_em": agente["lease_expira_em"],
            "promovido_da_fila": promovido})

    def _promover_fila(self):
        for aid, agente in self._agentes.items():
            if len(self._ocupando()) >= self.max_concorrentes:
                break
            if agente["status"] == "ENFILEIRADO":
                self._ativar(aid, promovido=True)

    # -- criação ---------------------------------------------------------
    def criar(self, contrato):
        """Cria efêmero com contrato validado; acima do teto, enfileira."""
        try:
            normalizado = _validar_contrato(contrato)
        except Exception as erro:
            self._registrar("criacao_recusada", None, {
                "erro": type(erro).__name__, "motivo": str(erro)})
            raise
        self._sequencia += 1
        agente_id = f"agente-{self._sequencia:04d}"
        self._agentes[agente_id] = {
            "contrato": normalizado, "status": "CRIADO", "evidencia": None,
            "veredito": None, "escada": [], "acoes": [], "lease_expira_em": None}
        self._registrar("agente_criado", agente_id, {"contrato": normalizado})
        if len(self._ocupando()) < self.max_concorrentes:
            self._ativar(agente_id, promovido=False)
        else:
            self._agentes[agente_id]["status"] = "ENFILEIRADO"
            fila = [aid for aid, a in self._agentes.items()
                    if a["status"] == "ENFILEIRADO"]
            self._registrar("agente_enfileirado", agente_id,
                            {"posicao_fila": len(fila)})
        return agente_id

    # -- ações -----------------------------------------------------------
    def executar_acao(self, agente_id, acao, classe):
        """Autoriza e registra uma ação; Classe C é sempre recusada."""
        agente = self._obter(agente_id)
        if agente["status"] != "ATIVO":
            raise EstadoInvalidoError(
                f"{agente_id} está {agente['status']}, não ATIVO")
        if classe == "C":
            self._registrar("acao_recusada", agente_id, {
                "acao": acao, "classe": classe, "motivo": "classe_c_proibida"})
            raise ClasseCProibidaError(
                "nenhum efêmero executa Classe C (push/PR/merge/publicação/"
                "envio externo exigem o dono)")
        papel = agente["contrato"]["papel"]
        if (classe not in CATALOGO[papel]["classes_permitidas"]
                or CLASSES.index(classe)
                > CLASSES.index(agente["contrato"]["classe_maxima"])):
            self._registrar("acao_recusada", agente_id, {
                "acao": acao, "classe": classe, "motivo": "fora_do_contrato"})
            raise AcaoForaDoContratoError(
                f"classe {classe} fora do contrato de {agente_id} "
                f"(papel {papel}, classe_maxima "
                f"{agente['contrato']['classe_maxima']})")
        registro = {"acao": acao, "classe": classe, "em": self._relogio.agora()}
        agente["acoes"].append(registro)
        self._registrar("acao_executada", agente_id,
                        {"acao": acao, "classe": classe})
        return dict(registro)

    # -- entrega e veredito ----------------------------------------------
    def entregar(self, agente_id, artefato, evidencia):
        agente = self._obter(agente_id)
        if agente["status"] != "ATIVO":
            raise EstadoInvalidoError(
                f"{agente_id} está {agente['status']}, não ATIVO")
        if artefato != agente["contrato"]["artefato"]:
            raise ArtefatoDivergenteError(
                f"artefato contratado é {agente['contrato']['artefato']!r}, "
                f"entregue {artefato!r}")
        if not _texto(evidencia):
            raise EstadoInvalidoError("entrega exige evidência não vazia")
        agente["status"] = "ENTREGUE"
        agente["evidencia"] = {"artefato": artefato, "evidencia": evidencia,
                               "entregue_em": self._relogio.agora()}
        self._registrar("artefato_entregue", agente_id,
                        {"artefato": artefato, "evidencia": evidencia})

    def dar_veredito(self, agente_id, aprovado, justificativa):
        agente = self._obter(agente_id)
        if agente["status"] != "ENTREGUE":
            raise EstadoInvalidoError(
                f"veredito exige artefato entregue; {agente_id} está "
                f"{agente['status']}")
        if not _texto(justificativa):
            raise EstadoInvalidoError("veredito exige justificativa")
        agente["status"] = "APROVADO" if aprovado else "REPROVADO"
        agente["veredito"] = {"aprovado": bool(aprovado),
                              "justificativa": justificativa,
                              "em": self._relogio.agora()}
        self._registrar("veredito", agente_id, {
            "aprovado": bool(aprovado), "justificativa": justificativa})
        self._promover_fila()

    def cancelar(self, agente_id, motivo):
        agente = self._obter(agente_id)
        if agente["status"] in TERMINAIS:
            raise EstadoInvalidoError(
                f"{agente_id} já está terminal ({agente['status']})")
        agente["status"] = "CANCELADO"
        self._registrar("agente_cancelado", agente_id, {"motivo": motivo})
        self._promover_fila()

    # -- lease / escada ----------------------------------------------------
    def tick(self):
        """Dispara os passos da escada devidos; devolve os eventos disparados."""
        disparados = []
        agora = self._relogio.agora()
        for agente_id, agente in list(self._agentes.items()):
            if agente["status"] != "ATIVO":
                continue  # enfileirado sem lease; entregue parou a escada
            atraso = agora - agente["lease_expira_em"]
            if atraso <= 0:
                continue
            devidos = min(len(ESCADA),
                          int(atraso // self.graca_escada_segundos) + 1)
            while len(agente["escada"]) < devidos:
                passo = ESCADA[len(agente["escada"])]
                agente["escada"].append(passo)
                disparados.append(self._registrar("escada_lease", agente_id, {
                    "passo": passo, "ordem": len(agente["escada"]),
                    "lease_expira_em": agente["lease_expira_em"],
                    "dono": agente["contrato"]["dono"]}))
                if passo == "encerramento_sem_artefato":
                    agente["status"] = "ENCERRADO_SEM_ARTEFATO"
        self._promover_fila()
        return disparados

    # -- estado / replay ---------------------------------------------------
    def snapshot(self):
        agentes = {}
        for aid, a in self._agentes.items():
            agentes[aid] = {
                "contrato": copy.deepcopy(a["contrato"]),
                "status": a["status"],
                "evidencia": copy.deepcopy(a["evidencia"]),
                "veredito": copy.deepcopy(a["veredito"]),
                "escada": list(a["escada"]),
                "acoes": copy.deepcopy(a["acoes"])}
        return {
            "agentes": agentes,
            "ativos": self._ocupando(),
            "fila": [aid for aid, a in self._agentes.items()
                     if a["status"] == "ENFILEIRADO"]}

    @staticmethod
    def reconstruir(eventos):
        """Replay: reconstrói contrato/evidência/veredito só do event-log."""
        return replay(eventos)

    def salvar_log(self, caminho):
        with open(caminho, "w", encoding="utf-8") as arquivo:
            arquivo.write(self._log.para_jsonl())

    @staticmethod
    def carregar_log(caminho):
        with open(caminho, encoding="utf-8") as arquivo:
            return EventLog.de_jsonl(arquivo.read())
