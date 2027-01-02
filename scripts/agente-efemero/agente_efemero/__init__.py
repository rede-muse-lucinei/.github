"""Agente efêmero sob contrato (planejamento#31): protótipo local.

Catálogo de papéis + motor determinístico (contrato validado, teto de
concorrência com fila, lease com escada, event-log hash-chained com
replay, recusa estrutural de Classe C). Integração ao Orchestrator é
pacote separado, Classe C.
"""
from .catalogo import CATALOGO, contrato_modelo
from .motor import ESCADA, Motor, RelogioManual

__all__ = ["CATALOGO", "ESCADA", "Motor", "RelogioManual", "contrato_modelo"]
