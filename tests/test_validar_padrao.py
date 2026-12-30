import os
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validar_padrao.py"


def rodar(modo, titulo="", corpo=""):
    env = {**os.environ, "TITLE": titulo, "BODY": corpo}
    r = subprocess.run([sys.executable, str(SCRIPT), modo], env=env,
                       capture_output=True, text=True)
    return r.returncode, r.stdout


class TestValidador(unittest.TestCase):
    def test_issue_ok(self):
        corpo = ("dono objetivo artefato checks stop deadline canal "
                 "Status Tipo Prioridade Agente Frente")
        code, out = rodar("issue", "[tarefa] Central: validar padrão", corpo)
        self.assertEqual((code, out), (0, ""))

    def test_issue_faltas(self):
        code, out = rodar("issue", "sem padrao", "nada")
        self.assertEqual(code, 1)
        self.assertIn("título", out)
        self.assertIn("deadline", out)

    def test_pr_ok(self):
        corpo = ("O que e por quê Como Escopo Verificação Impacto "
                 "Rastreabilidade auditor lacunas: nenhuma")
        code, _ = rodar("pr", "[KYOTO] actions: validar padrão", corpo)
        self.assertEqual(code, 0)

    def test_pr_sem_assinatura(self):
        code, out = rodar("pr", "actions", "O que Como Escopo")
        self.assertEqual(code, 1)
        self.assertIn("assinatura", out)

    def test_comentario_ok(self):
        corpo = "[LEO] Tipo: veredito Estado: aberto Evidência: link NÃO VISTO: nada Próximo: dono Gate: nenhum"
        code, _ = rodar("comentario", corpo=corpo)
        self.assertEqual(code, 0)

    def test_comentario_validador_ignorado(self):
        code, out = rodar("comentario", corpo="<!-- validador-padrao --> aviso")
        self.assertEqual((code, out), (0, ""))

    def test_modo_invalido(self):
        code, _ = rodar("outro")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
