#!/usr/bin/env python3
"""Testes executáveis planejamento#25: recusa/FIFO/claim único/registro/
proposta-rascunho/campainha/CLI. Rodar: python3 -m unittest discover -s tests -v"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import fila_contratos as fc  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "fila_contratos.py")


def contrato(cid="c1", dono="muse", **extra):
    base = {"id": cid, "dono": dono, "objetivo": "fazer X",
            "artefato": "~/workspace/fila-contratos/x.md",
            "checks": ["teste verde"], "stop": "gate Classe C",
            "deadline": "2026-12-21", "canal": "central",
            "aprovado": True}
    base.update(extra)
    return base


class CasoBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()


class TestRecusa(CasoBase):
    def test_sem_aprovacao_recusa_e_registra(self):
        for variante in ({"aprovado": False}, {"aprovado": "true"},
                         {"aprovado": 1}):
            c = contrato(**variante)
            with self.assertRaises(fc.Recusa):
                fc.enqueue(c, base=self.base)
        c = contrato()
        del c["aprovado"]
        with self.assertRaises(fc.Recusa):
            fc.enqueue(c, base=self.base)
        self.assertEqual(fc.listar(self.base)["pendentes"], [])
        eventos = [r["evento"] for r in fc.registro(self.base)]
        self.assertEqual(eventos, ["recusa"] * 4)

    def test_contrato_incompleto_recusa(self):
        for campo in fc.CAMPOS_CONTRATO:
            c = contrato()
            del c[campo]
            with self.assertRaises(fc.Recusa, msg=campo):
                fc.enqueue(c, base=self.base)
        for checks in ([], "ok", [""], [1]):
            with self.assertRaises(fc.Recusa):
                fc.enqueue(contrato(checks=checks), base=self.base)
        with self.assertRaises(fc.Recusa):
            fc.enqueue("não-objeto", base=self.base)
        with self.assertRaises(fc.Recusa):
            fc.enqueue(contrato(objetivo="  "), base=self.base)
        self.assertEqual(fc.listar(self.base)["pendentes"], [])

    def test_id_duplicado_recusa(self):
        fc.enqueue(contrato("c1"), base=self.base)
        with self.assertRaises(fc.Recusa):
            fc.enqueue(contrato("c1"), base=self.base)
        fc.claim("muse", ocioso=True, base=self.base)
        with self.assertRaises(fc.Recusa):  # duplicado mesmo reivindicado
            fc.enqueue(contrato("c1"), base=self.base)


class TestFifoClaim(CasoBase):
    def test_fifo_por_dono(self):
        fc.enqueue(contrato("a1", dono="muse"), base=self.base)
        fc.enqueue(contrato("b1", dono="shiryu"), base=self.base)
        fc.enqueue(contrato("a2", dono="muse"), base=self.base)
        self.assertEqual(fc.claim("muse", True, self.base)["id"], "a1")
        self.assertEqual(fc.claim("muse", True, self.base)["id"], "a2")
        self.assertIsNone(fc.claim("muse", True, self.base))
        self.assertEqual(fc.claim("shiryu", True, self.base)["id"], "b1")

    def test_claim_sem_ocioso_recusa(self):
        fc.enqueue(contrato("c1"), base=self.base)
        with self.assertRaises(fc.Recusa):
            fc.claim("muse", ocioso=False, base=self.base)
        with self.assertRaises(fc.Recusa):
            fc.claim("muse", base=self.base)  # padrão: não ocioso
        self.assertEqual(len(fc.listar(self.base)["pendentes"]), 1)

    def test_claim_unico_concorrente(self):
        fc.enqueue(contrato("unico"), base=self.base)
        resultados = []
        def tentar():
            resultados.append(fc.claim("muse", True, self.base))
        threads = [threading.Thread(target=tentar) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        ganhos = [r for r in resultados if r is not None]
        self.assertEqual(len(ganhos), 1)
        self.assertEqual(ganhos[0]["id"], "unico")

    def test_concluir(self):
        fc.enqueue(contrato("c1"), base=self.base)
        with self.assertRaises(fc.Recusa):
            fc.concluir("c1", "cedo demais", base=self.base)
        fc.claim("muse", True, self.base)
        feito = fc.concluir("c1", "ok evidência", base=self.base)
        self.assertEqual(feito["resultado"], "ok evidência")
        fila = fc.listar(self.base)
        self.assertIn("c1", fila["concluidos"])
        self.assertEqual(fila["reivindicados"], {})


class TestRegistroAppendOnly(CasoBase):
    def test_registro_so_cresce_prefixo_intacto(self):
        caminho = os.path.join(self.base, "registro.jsonl")
        fc.enqueue(contrato("c1"), base=self.base)
        with open(caminho, encoding="utf-8") as fh:
            antes = fh.read()
        fc.claim("muse", True, self.base)
        fc.tocar_campainha("tamakoshi", "progresso", "andando",
                           base=self.base)
        with open(caminho, encoding="utf-8") as fh:
            depois = fh.read()
        self.assertTrue(depois.startswith(antes))
        self.assertGreater(len(depois), len(antes))
        eventos = [r["evento"] for r in fc.registro(self.base)]
        self.assertEqual(eventos, ["enqueue", "claim", "campainha"])

    def test_registro_vazio(self):
        self.assertEqual(fc.registro(self.base), [])
        self.assertEqual(fc.listar(self.base)["pendentes"], [])


class TestProposta(CasoBase):
    def test_proposta_rascunho_nao_enfileira_nem_executa(self):
        p = fc.propor_proximo_passo("Fiar relatório #36", "piloto existe",
                                    "ligar ao vigia", base=self.base)
        self.assertEqual(p["status"], "rascunho")
        self.assertFalse(p["aprovado"])
        self.assertFalse(p["executado"])
        with open(p["caminho"], encoding="utf-8") as fh:
            texto = fh.read()
        self.assertIn("aprovado: false", texto)
        self.assertIn("executado: false", texto)
        self.assertEqual(fc.listar(self.base)["pendentes"], [])
        self.assertEqual(fc.registro(self.base)[0]["evento"],
                         "proposta_rascunho")


class TestCampainha(CasoBase):
    def test_todos_destinos_e_tipos(self):
        for destino in fc.DESTINOS:
            for tipo in fc.TIPOS_CAMPAINHA:
                aviso = fc.tocar_campainha(destino, tipo, f"{tipo} p/ {destino}",
                                           origem="muse",
                                           referencia="planejamento#25",
                                           base=self.base)
                self.assertFalse(aviso["enviado_externo"])
                self.assertFalse(aviso["lido"])
        for destino in fc.DESTINOS:
            avisos = fc.ler_campainha(destino, base=self.base)
            self.assertEqual([a["tipo"] for a in avisos],
                             list(fc.TIPOS_CAMPAINHA))
            self.assertEqual(len(fc.ler_campainha(
                destino, apenas_nao_lidos=True, base=self.base)), 5)

    def test_campainha_invalida_recusa(self):
        for destino, tipo, msg in (("lucinei", "done", "x"),
                                   ("muse", "urgente", "x"),
                                   ("muse", "done", "  "),
                                   (None, "done", "x")):
            with self.assertRaises(fc.Recusa):
                fc.tocar_campainha(destino, tipo, msg, base=self.base)
        with self.assertRaises(fc.Recusa):
            fc.ler_campainha("ninguem", base=self.base)
        self.assertEqual(fc.ler_campainha("shiryu", base=self.base), [])
        eventos = [r["evento"] for r in fc.registro(self.base)]
        self.assertEqual(eventos, ["recusa_campainha"] * 4)


class TestCli(CasoBase):
    def rodar(self, *args, entrada=None):
        return subprocess.run(
            [sys.executable, SCRIPT, "--base", self.base, *args],
            input=entrada, capture_output=True, text=True, timeout=30)

    def test_cli_fluxo_completo(self):
        r = self.rodar("enqueue", "-", entrada=json.dumps(contrato("c1")))
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.rodar("enqueue", "-",
                       entrada=json.dumps(contrato("c2", aprovado=False)))
        self.assertEqual(r.returncode, 2)  # recusa sem aprovação
        self.assertTrue(json.loads(r.stdout)["recusado"])
        r = self.rodar("claim", "--dono", "muse")  # sem --ocioso
        self.assertEqual(r.returncode, 2)
        r = self.rodar("claim", "--dono", "muse", "--ocioso")
        self.assertEqual(json.loads(r.stdout)["id"], "c1")
        r = self.rodar("claim", "--dono", "muse", "--ocioso")
        self.assertEqual(json.loads(r.stdout), None)
        r = self.rodar("concluir", "c1", "--resultado", "feito")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.rodar("listar")
        self.assertIn("c1", json.loads(r.stdout)["concluidos"])
        r = self.rodar("registro")
        self.assertGreaterEqual(len(json.loads(r.stdout)), 4)
        r = self.rodar("proposta", "--titulo", "T", "--contexto", "C",
                       "--sugestao", "S")
        self.assertEqual(json.loads(r.stdout)["status"], "rascunho")
        r = self.rodar("tocar", "--destino", "shiryu", "--tipo", "duvida",
                       "--mensagem", "pode revisar?")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.rodar("campainha", "--destino", "shiryu", "--nao-lidos")
        self.assertEqual(len(json.loads(r.stdout)), 1)

    def test_cli_arquivo_e_erro_json(self):
        caminho = os.path.join(self.base, "contrato.json")
        with open(caminho, "w", encoding="utf-8") as fh:
            json.dump(contrato("c9"), fh)
        self.assertEqual(self.rodar("enqueue", caminho).returncode, 0)
        r = self.rodar("enqueue", "-", entrada="{quebrado")
        self.assertEqual(r.returncode, 1)
        r = self.rodar("enqueue", "/nao/existe.json")
        self.assertEqual(r.returncode, 1)


class TestMainEmProcesso(CasoBase):
    """main() em processo (cobertura da CLI sem subprocesso)."""

    def chamar(self, *args, entrada=None):
        import contextlib
        import io
        saida = io.StringIO()
        antigo = sys.stdin
        if entrada is not None:
            sys.stdin = io.StringIO(entrada)
        try:
            with contextlib.redirect_stdout(saida):
                codigo = fc.main(["--base", self.base, *args])
        finally:
            sys.stdin = antigo
        return codigo, saida.getvalue()

    def test_main_fluxo_e_recusas(self):
        codigo, _ = self.chamar("enqueue", "-",
                                entrada=json.dumps(contrato("c1")))
        self.assertEqual(codigo, 0)
        codigo, saida = self.chamar(
            "enqueue", "-", entrada=json.dumps(contrato("c2",
                                                        aprovado=False)))
        self.assertEqual(codigo, 2)
        self.assertTrue(json.loads(saida)["recusado"])
        self.assertEqual(self.chamar("claim", "--dono", "muse")[0], 2)
        codigo, saida = self.chamar("claim", "--dono", "muse", "--ocioso")
        self.assertEqual(json.loads(saida)["id"], "c1")
        self.assertEqual(self.chamar("concluir", "c1",
                                     "--resultado", "ok")[0], 0)
        self.assertEqual(self.chamar("listar")[0], 0)
        self.assertEqual(self.chamar("registro")[0], 0)
        codigo, saida = self.chamar("proposta", "--titulo", "T",
                                    "--contexto", "C", "--sugestao", "S")
        self.assertEqual(json.loads(saida)["executado"], False)
        self.assertEqual(self.chamar("tocar", "--destino", "tamakoshi",
                                     "--tipo", "blocked",
                                     "--mensagem", "gate")[0], 0)
        codigo, saida = self.chamar("campainha", "--destino", "tamakoshi",
                                    "--nao-lidos")
        self.assertEqual(len(json.loads(saida)), 1)
        self.assertEqual(self.chamar("enqueue", "-",
                                     entrada="{quebrado")[0], 1)


if __name__ == "__main__":
    unittest.main()
