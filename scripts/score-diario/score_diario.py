#!/usr/bin/env python3
"""ScoreDiario — distribuição de carga e cota por agente (.github#15).

Fórmula adotada (issue .github#15, adoção registrada em 2026-12-30):

    ScoreDiario = (CotaRestante / CotaTotal)
                  * (1 / DiasRestantesNaSemana)
                  * (1 / (1 + TarefasAtivas))

Regras:
- Delegar ao maior ScoreDiario; se todos < limiar (padrão 0.05, ainda sem
  calibração com histórico), pausar ou tarefa leve; score 0 não delega.
- Teto de 3 tarefas atribuídas simultâneas por agente reconcilia com WIP=1:
  WIP=1 é o slot de execução (Em Execução); o teto 3 conta a fila atribuída
  (Pronto para Execução + Em Execução). Itens em Quality Gate/Aceite não
  contam como tarefa ativa (ressalva QA do Kodama na .github#15).
- DiasRestantes=0 é travado em 1 (sem divisão por zero).
- Cota é autorrelato: toda entrada exige `fonte` e `coletado_em`
  (timestamp ISO 8601) para rastreabilidade; sem isso, erro de validação.
- Empate: maior score, depois menos tarefas ativas, depois nome (A→Z),
  de forma determinística. Agente sem cota (restante 0 ou total 0) tem
  score 0 e nunca é escolhido.

Uso CLI: lê JSON (arquivo ou stdin) no formato
{"agentes": [{"nome": ..., "cota_total": ..., "cota_restante": ...,
              "dias_restantes": ..., "tarefas_ativas": ...,
              "fonte": ..., "coletado_em": ...}]}
e imprime o ranking em JSON. Somente leitura; não escreve na Central.
"""
import json
import sys
from dataclasses import dataclass

LIMIAR_PADRAO = 0.05  # sem calibração com histórico ainda (.github#15)
TETO_TAREFAS_ATRIBUIDAS = 3
STATUS_ATIVOS = {"Pronto para Execução", "Em Execução"}
STATUS_EXCLUIDOS = {"Quality Gate", "Aceite Final (Humano)", "Done",
                    "Backlog / Triagem"}


@dataclass(frozen=True)
class Agente:
    nome: str
    cota_total: float
    cota_restante: float
    dias_restantes: int
    tarefas_ativas: int
    fonte: str
    coletado_em: str

    def validar(self):
        if not self.nome:
            raise ValueError("agente sem nome")
        if not self.fonte or not self.coletado_em:
            raise ValueError(
                f"{self.nome}: cota exige fonte e coletado_em (autorrelato rastreável)")
        if self.cota_total < 0 or self.cota_restante < 0:
            raise ValueError(f"{self.nome}: cota negativa")
        if self.cota_restante > self.cota_total:
            raise ValueError(f"{self.nome}: cota_restante maior que cota_total")
        if self.dias_restantes < 0:
            raise ValueError(f"{self.nome}: dias_restantes negativo")
        if self.tarefas_ativas < 0:
            raise ValueError(f"{self.nome}: tarefas_ativas negativo")


def score_diario(agente: Agente) -> float:
    agente.validar()
    if agente.cota_total == 0 or agente.cota_restante == 0:
        return 0.0
    dias = max(1, agente.dias_restantes)
    return (agente.cota_restante / agente.cota_total) * (1 / dias) * (
        1 / (1 + agente.tarefas_ativas))


def contar_tarefas_ativas(statuses) -> int:
    """Conta só Pronto para Execução + Em Execução (exclui Quality Gate/Aceite)."""
    return sum(1 for s in statuses if s in STATUS_ATIVOS)


def ranking(agentes, limiar: float = LIMIAR_PADRAO):
    """Retorna (ordenados, escolhido|None, motivo)."""
    pontuados = sorted(
        ((score_diario(a), a) for a in agentes),
        key=lambda par: (-par[0], par[1].tarefas_ativas, par[1].nome),
    )
    ordenados = [{"nome": a.nome, "score": round(s, 6),
                  "tarefas_ativas": a.tarefas_ativas,
                  "no_teto": a.tarefas_ativas >= TETO_TAREFAS_ATRIBUIDAS}
                 for s, a in pontuados]
    elegiveis = [(s, a) for s, a in pontuados
                 if s > 0 and a.tarefas_ativas < TETO_TAREFAS_ATRIBUIDAS]
    if not elegiveis:
        return ordenados, None, "nenhum agente elegível (score 0 ou no teto de 3)"
    melhor_score, melhor = elegiveis[0]
    if melhor_score < limiar:
        return ordenados, None, f"todos abaixo do limiar {limiar}: pausar ou tarefa leve"
    return ordenados, melhor.nome, "maior ScoreDiario"


def main(argv):
    bruto = open(argv[1], encoding="utf-8").read() if len(argv) > 1 else sys.stdin.read()
    dados = json.loads(bruto)
    agentes = [Agente(**a) for a in dados["agentes"]]
    ordenados, escolhido, motivo = ranking(agentes, dados.get("limiar", LIMIAR_PADRAO))
    print(json.dumps({"ranking": ordenados, "escolhido": escolhido,
                      "motivo": motivo}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
