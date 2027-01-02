"""Erros nomeados do motor de agentes efêmeros.

Toda recusa é um erro com nome próprio (nunca um ``ValueError`` genérico
disfarçado), para o chamador — e o event-log — saberem exatamente o motivo.
"""


class ErroAgenteEfemero(Exception):
    """Base de todas as recusas do motor."""


class ContratoIncompletoError(ErroAgenteEfemero):
    """Contrato sem todos os campos obrigatórios, ou com campos inválidos."""

    def __init__(self, faltantes=(), invalidos=()):
        self.campos_faltantes = list(faltantes)
        self.campos_invalidos = list(invalidos)
        partes = []
        if self.campos_faltantes:
            partes.append("faltando: " + ", ".join(self.campos_faltantes))
        if self.campos_invalidos:
            partes.append("inválidos: " + ", ".join(self.campos_invalidos))
        super().__init__("contrato incompleto (" + "; ".join(partes) + ")")


class PapelDesconhecidoError(ErroAgenteEfemero):
    """Papel fora do catálogo (auditor/despachante/revisor/executor)."""


class ClasseCProibidaError(ErroAgenteEfemero):
    """Classe C (push/PR/merge/publicação/envio externo) nunca é de efêmero."""


class AcaoForaDoContratoError(ErroAgenteEfemero):
    """Ação/classe acima do que o papel ou o contrato permitem."""


class AgenteDesconhecidoError(ErroAgenteEfemero):
    """Id de agente que o motor não conhece."""


class EstadoInvalidoError(ErroAgenteEfemero):
    """Operação incompatível com o estado atual do agente."""


class ArtefatoDivergenteError(ErroAgenteEfemero):
    """Artefato entregue em caminho diferente do contratado."""


class CadeiaQuebradaError(ErroAgenteEfemero):
    """Event-log adulterado: hash-chain não fecha no replay."""
