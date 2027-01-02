import os
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validar_padrao.py"

ISSUE_OK = """## Estado atual
- Status: Pronto para Execução
- Dono: @kyoto-zenilda | Auditor: @kodama-devprogramador
- Decisão vigente: formato #88
- Próxima ação: entregar
- Bloqueio: nenhum

## Problema
x
## Solução esperada
y
## Critérios de aceite
- [ ] critério um
## Fora de escopo
z
## Prazo e prova
hoje, link
"""

PR_OK = ("## O que e por quê\nx\n## Como\ny\n## Escopo\n1 arquivo\n"
         "## Verificação\nunittest exit 0\n## Impacto\naviso\n"
         "## Rastreabilidade\nplanejamento#88 auditor Kodama lacunas: nenhuma\n"
         "## Decisão requerida\nnenhuma\n")


def rodar(modo, titulo="", corpo=""):
    env = {**os.environ, "TITLE": titulo, "BODY": corpo}
    r = subprocess.run([sys.executable, str(SCRIPT), modo], env=env,
                       capture_output=True, text=True)
    return r.returncode, r.stdout


class TestValidador(unittest.TestCase):
    def test_issue_ok_88(self):
        code, out = rodar("issue", "[tarefa] Registro: formato permanente", ISSUE_OK)
        self.assertEqual((code, out), (0, ""))

    def test_issue_sem_estado_atual(self):
        code, out = rodar("issue", "[tarefa] X: y", "## Problema\nx")
        self.assertEqual(code, 1)
        self.assertIn("Estado atual", out)
        self.assertIn("criterios de aceite", out)

    def test_issue_cabecalho_incompleto(self):
        corpo = ISSUE_OK.replace("- Bloqueio: nenhum\n", "")
        code, out = rodar("issue", "[tarefa] X: y", corpo)
        self.assertEqual(code, 1)
        self.assertIn("bloqueio", out)

    def test_issue_estado_fora_do_topo(self):
        corpo = "## Problema\nx\n" + ISSUE_OK
        code, out = rodar("issue", "[tarefa] X: y", corpo)
        self.assertEqual(code, 1)
        self.assertIn("fora do topo", out)

    def test_issue_sem_checkbox(self):
        corpo = ISSUE_OK.replace("- [ ] critério um", "critério um")
        code, out = rodar("issue", "[tarefa] X: y", corpo)
        self.assertEqual(code, 1)
        self.assertIn("checkbox", out)

    def test_pr_ok_88(self):
        code, out = rodar("pr", "[KYOTO] actions: validar formato #88", PR_OK)
        self.assertEqual((code, out), (0, ""))

    def test_pr_sem_decisao_requerida(self):
        corpo = PR_OK.replace("## Decisão requerida\nnenhuma\n", "")
        code, out = rodar("pr", "[KYOTO] x", corpo)
        self.assertEqual(code, 1)
        self.assertIn("decisao requerida", out)

    def test_pr_verificacao_sem_evidencia(self):
        corpo = PR_OK.replace("unittest exit 0", "testei")
        code, out = rodar("pr", "[KYOTO] x", corpo)
        self.assertEqual(code, 1)
        self.assertIn("verificação sem", out)

    def test_pr_sem_assinatura(self):
        code, out = rodar("pr", "actions", PR_OK)
        self.assertEqual(code, 1)
        self.assertIn("assinatura", out)

    def test_comentario_ok(self):
        corpo = "[KYOTO] Tipo: evidência Estado: aberto Evidência: link NÃO VISTO: nada Próximo: Kodama Gate: nenhum"
        code, _ = rodar("comentario", corpo=corpo)
        self.assertEqual(code, 0)

    def test_auditoria_ok(self):
        corpo = ("[KODAMA] Auditoria: veredito aprovado com ressalvas. "
                 "Critério 1 ok, critério 2 ok. Evidência: comando exit 0. "
                 "NÃO VISTO: workflow ativo. Próximo: Lucinei. Gate: Classe C.")
        code, out = rodar("auditoria", corpo=corpo)
        self.assertEqual((code, out), (0, ""))

    def test_auditoria_informal_cobrada_no_comentario(self):
        corpo = "[KODAMA] Auditoria feita, parece bom."
        code, out = rodar("comentario", corpo=corpo)
        self.assertEqual(code, 1)
        self.assertIn("veredito explícito", out)
        self.assertIn("critério por critério", out)

    def test_comentario_cita_auditoria_sem_ser_veredito(self):
        corpo = ("[KYOTO] Tipo: resposta Estado: aberto Evidência: exit 0 "
                 "NÃO VISTO: norma Próximo: Kodama Gate: Classe C. "
                 "Critérios de auditoria e veredito estruturado listados.")
        code, out = rodar("comentario", corpo=corpo)
        self.assertEqual((code, out), (0, ""))

    def test_comentario_validador_ignorado(self):
        code, out = rodar("comentario", corpo="<!-- validador-padrao --> aviso")
        self.assertEqual((code, out), (0, ""))

    def test_modo_invalido(self):
        code, _ = rodar("outro")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
