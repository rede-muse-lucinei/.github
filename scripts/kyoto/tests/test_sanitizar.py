#!/usr/bin/env python3
"""T2 (TAREFA-161/F2): fixture suja reprova sem imprimir valor, limpa
passa, bloco de configuracao do incidente 2026-12-17, falso positivo com
allowlist passa, quarentena move o reprovado."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "sanitizar.py"
SEGREDO = "valor-sintetico-de-teste-123"


def rodar(texto, extras=()):
    with tempfile.TemporaryDirectory() as td:
        arq = Path(td) / "relatorio.md"
        arq.write_text(texto, encoding="utf-8")
        args = [sys.executable, str(SCRIPT), str(arq)]
        for flag, conteudo in extras:
            extra = Path(td) / flag.strip("-")
            if conteudo is not None:
                extra.write_text(conteudo, encoding="utf-8")
            args += [flag, str(extra)]
        r = subprocess.run(args, capture_output=True, text=True)
        return r, arq


class TestSanitizar(unittest.TestCase):
    def test_fixture_suja_reprova_sem_imprimir_valor(self):
        texto = (f"token = '{SEGREDO}'\n"
                 "contato pessoa@exemplo-real.com.br cpf 123.456.789-09\n"
                 "telefone (11) 98765-4321\n")
        r, _ = rodar(texto)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn(SEGREDO, r.stdout)
        tipos = {a["tipo"] for a in json.loads(r.stdout)["achados"]}
        self.assertTrue({"segredo_atribuido", "email", "cpf", "telefone"} <= tipos)

    def test_bloco_configuracao_incidente(self):
        texto = ('{\n  "host": "vm",\n  "password": "' + SEGREDO + '"\n}\n')
        r, _ = rodar(texto)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn(SEGREDO, r.stdout)

    def test_fixture_limpa_passa(self):
        r, _ = rodar("# Relatorio\nSem segredo. senha=<redigido> token=${TOKEN}\n")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(json.loads(r.stdout)["achados"], [])

    def test_falso_positivo_allowlist_passa(self):
        r, _ = rodar("contato equipe@exemplo.com\n",
                     extras=[("--allowlist", "# dono: Shiryu; revisao: 2026-12-29\n"
                              "equipe@exemplo.com\n")])
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_quarentena_move_reprovado(self):
        with tempfile.TemporaryDirectory() as td:
            arq = Path(td) / "relatorio.md"
            arq.write_text(f"secret = {SEGREDO}\n", encoding="utf-8")
            q = Path(td) / "quarentena"
            r = subprocess.run([sys.executable, str(SCRIPT), str(arq),
                                "--quarentena", str(q)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertFalse(arq.exists())
            self.assertEqual(len(list(q.iterdir())), 1)


class TestBypassTarefa197(unittest.TestCase):
    """Regressao TAREFA-197: bypass provado na auditoria TAREFA-165/161."""

    def test_substring_placeholder_nao_isenta(self):
        for texto in ("password = valor-real-exemplo-123456\n",
                      "token = abcxxxdef123456789\n",
                      "secret = prefixo-redigido-sufixo123\n",
                      "api_key = seu-valor-real-123456\n"):
            r, _ = rodar(texto)
            self.assertEqual(r.returncode, 1, texto)
            self.assertNotIn("valor-real", r.stdout)

    def test_placeholder_inteiro_continua_limpo(self):
        r, _ = rodar("senha=<redigido> token=${TOKEN} secret=exemplo\n"
                     "password: xxx\napi_key = seu-token\n")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_senha_com_espacos_entre_aspas_reprova(self):
        for texto in ('"password": "curta frase secreta longa"\n',
                      "senha = 'curta frase secreta longa'\n"):
            r, _ = rodar(texto)
            self.assertEqual(r.returncode, 1, texto)
            self.assertNotIn("frase secreta", r.stdout)

    def test_senha_com_espacos_sem_aspas_reprova(self):
        for texto in ("senha: curta frase secreta longa\n",
                      "senha = curta frase secreta longa\n",
                      "- token: curta frase secreta longa\n"):
            r, _ = rodar(texto)
            self.assertEqual(r.returncode, 1, texto)
            self.assertNotIn("frase secreta", r.stdout)

    def test_prosa_com_token_nao_vira_falso_positivo(self):
        r, _ = rodar("Migracao conta antiga/token: pulses accurate, "
                     "sem fato novo.\n")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_prosa_senha_reticencias_nao_vira_falso_positivo(self):
        r, _ = rodar("regex de atribuicao (`senha=\u2026`) nao pega despejo\n")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_quarentena_invalida_json_valido_exit2(self):
        with tempfile.TemporaryDirectory() as td:
            arq = Path(td) / "relatorio.md"
            arq.write_text(f"secret = {SEGREDO}\n", encoding="utf-8")
            nao_dir = Path(td) / "arquivo-nao-dir"
            nao_dir.write_text("x", encoding="utf-8")
            r = subprocess.run([sys.executable, str(SCRIPT), str(arq),
                                "--quarentena", str(nao_dir)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            dados = json.loads(r.stdout)  # JSON valido, sem traceback
            self.assertEqual(dados["veredito"], "reprovado")
            self.assertIn("quarentena_erro", dados)
            self.assertNotIn(SEGREDO, r.stdout)
            self.assertTrue(arq.exists())  # nao moveu, nao apagou


class TestResidualTarefa200(unittest.TestCase):
    """Regressao TAREFA-200: residual da auditoria TAREFA-199.

    Frase com espacos comecando com palavra de placeholder (exemplo/xxx)
    isentava valor real, inclusive entre aspas e chave ancorada. Isencao
    de primeira palavra restrita a reticencias/redigido na forma inline
    apos "="; configuracao (aspas/ancorada) nunca isenta por marcador.
    """

    def test_frase_comeca_placeholder_reprova_4_casos(self):
        for texto in ("senha = exemplo curta frase secreta longa\n",
                      "senha = xxx curta frase secreta longa\n",
                      "senha: exemplo curta frase secreta longa\n",
                      '"password": "exemplo curta frase secreta longa"\n'):
            r, _ = rodar(texto)
            self.assertEqual(r.returncode, 1, texto)
            self.assertNotIn("frase secreta", r.stdout)

    def test_frase_comeca_placeholder_outras_formas_reprova(self):
        for texto in ("- token: xxx curta frase secreta longa\n",
                      "senha = 'xxx curta frase secreta longa'\n",
                      "secret = placeholder curta frase secreta longa\n"):
            r, _ = rodar(texto)
            self.assertEqual(r.returncode, 1, texto)
            self.assertNotIn("frase secreta", r.stdout)

    def test_marcador_em_configuracao_nao_isenta(self):
        for texto in ('"password": "redigido curta frase secreta longa"\n',
                      "senha: redigido curta frase secreta longa\n",
                      "senha: \u2026 curta frase secreta longa\n"):
            r, _ = rodar(texto)
            self.assertEqual(r.returncode, 1, texto)
            self.assertNotIn("frase secreta", r.stdout)

    def test_prosa_reticencias_redigido_continua_limpa(self):
        for texto in ("regex de atribuicao (`senha=\u2026`) nao pega despejo\n",
                      "regex de atribuicao (`senha=...`) nao pega despejo\n",
                      "regex de atribuicao (`senha=redigido`) nao pega despejo\n"):
            r, _ = rodar(texto)
            self.assertEqual(r.returncode, 0, texto + r.stdout)

    def test_marcador_prosa_em_processo(self):
        sys.path.insert(0, str(SCRIPT.parent))
        import sanitizar
        for palavra in ("\u2026`)", "...", "redigido", "<redigido>",
                        "[redigido]", "redacted"):
            self.assertTrue(sanitizar.eh_marcador_prosa(palavra), palavra)
        for palavra in ("exemplo", "xxx", "placeholder", "curta"):
            self.assertFalse(sanitizar.eh_marcador_prosa(palavra), palavra)
        self.assertEqual(
            sanitizar.varrer("senha = exemplo curta frase secreta\n", set()),
            [{"linha": 1, "tipo": "segredo_atribuido"}])
        self.assertEqual(
            sanitizar.varrer("`senha=\u2026`) nao pega despejo\n", set()), [])


class TestInterno(unittest.TestCase):
    """Chamadas em processo para cobertura executavel do modulo."""

    def test_varrer_e_main(self):
        sys.path.insert(0, str(SCRIPT.parent))
        import sanitizar
        achados = sanitizar.varrer(f"token = {SEGREDO}\nlimpo\n", set())
        self.assertEqual(achados, [{"linha": 1, "tipo": "segredo_atribuido"}])
        self.assertEqual(sanitizar.varrer("nada aqui\n", set()), [])
        with tempfile.TemporaryDirectory() as td:
            arq = Path(td) / "r.md"
            arq.write_text("limpo\n", encoding="utf-8")
            self.assertEqual(sanitizar.main([str(arq)]), 0)
            arq.write_text(f"secret: {SEGREDO}\n", encoding="utf-8")
            self.assertEqual(sanitizar.main([str(arq)]), 1)
            self.assertEqual(sanitizar.main([str(Path(td) / "ausente.md")]), 2)
            allow = Path(td) / "allow.txt"
            allow.write_text("# dono: Shiryu\nequipe@exemplo.com\n", encoding="utf-8")
            self.assertEqual(sanitizar.carregar_allowlist(str(allow)),
                             {"equipe@exemplo.com"})
            self.assertEqual(sanitizar.carregar_allowlist(None), set())
            arq.write_text(f"secret: {SEGREDO}\n", encoding="utf-8")
            q = Path(td) / "q"
            self.assertEqual(
                sanitizar.main([str(arq), "--quarentena", str(q)]), 1)
            self.assertFalse(arq.exists())
            self.assertEqual(len(list(q.iterdir())), 1)
            arq.write_text(f"secret: {SEGREDO}\n", encoding="utf-8")
            nao_dir = Path(td) / "arquivo-nao-dir"
            nao_dir.write_text("x", encoding="utf-8")
            self.assertEqual(
                sanitizar.main([str(arq), "--quarentena", str(nao_dir)]), 2)
            self.assertTrue(arq.exists())
        self.assertEqual(
            sanitizar.varrer("senha=<redigido>\ncontato a@b.com\n",
                             {"a@b.com"}), [])


if __name__ == "__main__":
    unittest.main()
