"""Catálogo de papéis do agente efêmero, cada um com contrato-modelo.

Classes (handover de repos): A = leitura/análise; B = escrita local
(commit sem push); C = push/PR/merge/publicação/envio externo.
Nenhum papel de efêmero inclui Classe C — isso é estrutural, não convenção.
"""
import copy

from .erros import PapelDesconhecidoError

CAMPOS_OBRIGATORIOS = (
    "papel", "dono", "objetivo", "artefato", "checks_aceite",
    "stop", "deadline", "canal", "classe_maxima",
)

CATALOGO = {
    "auditor": {
        "descricao": "Verifica evidência e emite veredito; nunca altera o artefato.",
        "classes_permitidas": ["A"],
        "lease_padrao_segundos": 1800,
        "checks_sugeridos": ["evidência reproduzida de forma independente",
                             "veredito com justificativa registrada"],
        "proibicoes": ["editar o artefato auditado", "Classe C"],
    },
    "despachante": {
        "descricao": "Cria e coordena efêmeros com contrato; não executa a tarefa.",
        "classes_permitidas": ["A"],
        "lease_padrao_segundos": 900,
        "checks_sugeridos": ["contrato completo antes de criar",
                             "fila e teto de concorrência respeitados"],
        "proibicoes": ["executar a tarefa despachada", "Classe C"],
    },
    "revisor": {
        "descricao": "Lê diff/artefato e aponta problemas; não corrige.",
        "classes_permitidas": ["A"],
        "lease_padrao_segundos": 1800,
        "checks_sugeridos": ["cada achado com arquivo e linha",
                             "severidade classificada"],
        "proibicoes": ["aplicar a correção revisada", "Classe C"],
    },
    "executor": {
        "descricao": "Implementa a tarefa contratada e entrega artefato + evidência.",
        "classes_permitidas": ["A", "B"],
        "lease_padrao_segundos": 3600,
        "checks_sugeridos": ["suíte verde com contagem", "cobertura >= 90%",
                             "diff restrito ao escopo do contrato"],
        "proibicoes": ["push/PR/merge/publicação (Classe C)",
                       "escrever fora do artefato contratado"],
    },
}


def contrato_modelo(papel):
    """Contrato-modelo do papel: todos os campos, prontos para preencher."""
    if papel not in CATALOGO:
        raise PapelDesconhecidoError(
            f"papel desconhecido: {papel!r} (catálogo: {', '.join(sorted(CATALOGO))})")
    spec = CATALOGO[papel]
    return {
        "papel": papel,
        "dono": "<quem responde pelo aceite>",
        "objetivo": "<resultado observável, não atividade>",
        "artefato": "<caminho exato do artefato entregue>",
        "checks_aceite": copy.deepcopy(spec["checks_sugeridos"]),
        "stop": "<condição de parada/bloqueio a declarar>",
        "deadline": "<ISO 8601, ex. 2026-12-21T12:00:00-03:00>",
        "canal": "<onde o resultado é reportado>",
        "classe_maxima": spec["classes_permitidas"][-1],
        "lease_segundos": spec["lease_padrao_segundos"],
    }
