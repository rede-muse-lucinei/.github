"""Testes do ScoreDiario (.github#15): exemplo da issue + ressalvas QA Kodama."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "score-diario"))
from score_diario import Agente, contar_tarefas_ativas, ranking, score_diario


def agente(nome, total, restante, dias, tarefas):
    return Agente(nome, total, restante, dias, tarefas,
                  fonte="teste", coletado_em="2026-12-30T12:00:00Z")


class TestScoreDiario(unittest.TestCase):
    def test_exemplo_da_issue(self):
        casos = [("TAMAKOSHI", 10, 8, 3, 2, 0.089), ("NAGOYA", 8, 8, 3, 0, 0.333),
                 ("KYOTO", 6, 3, 3, 3, 0.042), ("KODAMA", 7, 4, 3, 1, 0.095)]
        for nome, total, restante, dias, tarefas, esperado in casos:
            self.assertAlmostEqual(
                score_diario(agente(nome, total, restante, dias, tarefas)),
                esperado, places=3)

    def test_dias_zero_nao_divide_por_zero(self):
        self.assertAlmostEqual(score_diario(agente("A", 10, 10, 0, 0)), 1.0)

    def test_sem_cota_score_zero_e_nao_escolhido(self):
        _, escolhido, _ = ranking([agente("A", 10, 0, 3, 0), agente("B", 0, 0, 3, 0)])
        self.assertIsNone(escolhido)

    def test_cota_exige_fonte_e_timestamp(self):
        with self.assertRaises(ValueError):
            score_diario(Agente("A", 10, 5, 3, 0, fonte="", coletado_em=""))

    def test_tarefas_ativas_exclui_quality_gate_e_aceite(self):
        statuses = ["Em Execução", "Pronto para Execução", "Quality Gate",
                    "Aceite Final (Humano)", "Done", "Backlog / Triagem"]
        self.assertEqual(contar_tarefas_ativas(statuses), 2)

    def test_teto_tres_nao_recebe(self):
        _, escolhido, _ = ranking([agente("A", 10, 10, 1, 3), agente("B", 10, 5, 1, 0)])
        self.assertEqual(escolhido, "B")

    def test_abaixo_do_limiar_pausa(self):
        _, escolhido, motivo = ranking([agente("A", 10, 1, 7, 2)])
        self.assertIsNone(escolhido)
        self.assertIn("limiar", motivo)

    def test_empate_deterministico(self):
        _, escolhido, _ = ranking([agente("B", 10, 5, 2, 1), agente("A", 10, 5, 2, 1)])
        self.assertEqual(escolhido, "A")


if __name__ == "__main__":
    unittest.main()
