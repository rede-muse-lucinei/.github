"""Testes dos 14 fluxos da Central (planejamento#49) — um bloco por fluxo."""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import fluxos_central as fc

ITENS = {
    "planejamento#49": {"titulo": "[tarefa] Agentes: alinhar Muse aos fluxos da Central",
                        "url": "https://github.com/Dev-Lucinei/planejamento/issues/49",
                        "status": "Backlog", "agente": "Muse", "labels": ["aprovado"]},
    "planejamento#36": {"titulo": "[MUSE] relatório de progresso", "url": "u36",
                        "status": "Draft", "agente": "Muse", "labels": []},
}
CONTRATO = {"dono": "Muse", "objetivo": "alinhar", "artefato": "~/x",
            "checks": ["suite verde"], "stop": "Classe C",
            "deadline": "2026-12-20", "canal": "relatório"}


def itens_com_drafts(n):
    return {f"r#{i}": {"titulo": f"draft {i}", "status": "Draft",
                       "agente": "Muse", "labels": [], "url": f"u{i}"}
            for i in range(n)}


class TestFluxos(unittest.TestCase):
    # 1 vigia
    def test_vigia_conforme_e_poll_lento(self):
        ok = fc.avaliar_vigia({"silent": True, "mudancas": [], "total_itens": 83}, 180)
        self.assertTrue(ok["conforme"])
        lento = fc.avaliar_vigia({"silent": True, "mudancas": [{"item": "x"}]}, 300, 600)
        self.assertFalse(lento["conforme"])
        self.assertEqual(len(lento["problemas"]), 3)

    # 2 campainha (mecanismo real da fila, base temporária)
    @unittest.skipUnless(os.environ.get("FILA_CONTRATOS_PATH") and os.path.exists(os.environ["FILA_CONTRATOS_PATH"]), "dependência externa FILA_CONTRATOS_PATH ausente (declarada)")
    def test_campainha_toca_e_le(self):
        with tempfile.TemporaryDirectory() as base:
            aviso = fc.tocar_campainha("tamakoshi", "progresso", "fluxos prontos",
                                       referencia="planejamento#49", base=base)
            self.assertFalse(aviso["enviado_externo"])
            lidos = fc.ler_campainha("tamakoshi", base=base)
            self.assertEqual([a["mensagem"] for a in lidos], ["fluxos prontos"])
            with self.assertRaises(ValueError):
                fc.tocar_campainha("tamakoshi", "oi", "x", base=base)
            with self.assertRaises(ValueError):
                fc.tocar_campainha("tamakoshi", "done", "  ", base=base)

    # 3 anti-paralisia
    def test_paralisia_escada(self):
        self.assertFalse(fc.avaliar_paralisia(600)["paralisado"])
        p = fc.avaliar_paralisia(601)
        self.assertEqual((p["degrau"], p["acao"]), (0, "nudge"))
        self.assertEqual(fc.avaliar_paralisia(9999, degrau_atual=99)["degrau"], 5)

    # 4 auditoria Revisar
    def test_auditoria(self):
        item = {"status": "Revisar"}
        self.assertTrue(fc.plano_auditoria(item, "Muse", "Tamakoshi", 95)["pode_auditar"])
        auto = fc.plano_auditoria(item, "Muse", "muse", 80)
        self.assertFalse(auto["pode_auditar"])
        self.assertEqual(len(auto["problemas"]), 2)
        fora = fc.plano_auditoria({"status": "Backlog"}, "Muse", "Shiryu")
        self.assertEqual(len(fora["problemas"]), 2)  # status + cobertura ausente

    # 5 handover
    def test_handover_e_cota90(self):
        h = fc.gerar_handover(CONTRATO, "suite exit 0", [], "auditar", "pai",
                              "relatório entregue", cota_pct=91)
        self.assertTrue(h["motivo_cota"])
        self.assertTrue(fc.handover_por_cota(90))
        self.assertFalse(fc.handover_por_cota(89))
        self.assertFalse(fc.handover_por_cota(None))
        with self.assertRaises(ValueError):
            fc.gerar_handover({"dono": "Muse"}, "x", [], "y", "z", "w")
        with self.assertRaises(ValueError):
            fc.gerar_handover(CONTRATO, "", [], "y", "z", "w")

    # 6 anti-duplicata
    def test_duplicata(self):
        r = fc.buscar_duplicata(ITENS, "Alinhar Muse aos fluxos da Central")
        self.assertTrue(r["duplicata_provavel"])
        self.assertEqual(r["candidatos"][0]["item"], "planejamento#49")
        self.assertFalse(fc.buscar_duplicata(ITENS, "receita de bolo de cenoura")
                         ["duplicata_provavel"])
        self.assertFalse(fc.buscar_duplicata({"r#1": {"titulo": ""}}, "x")
                         ["duplicata_provavel"])

    # 7 alerta de cota
    def test_alerta_cota(self):
        texto = fc.formatar_alerta_cota(
            "janela free esgotada", "OpenCode/modelo-x",
            [{"titulo": "planejamento#49", "url": "https://exemplo/49"}],
            "2026-12-20T18:00-03:00", "decidir provider pago", "Muse",
            "reset da cota")
        for trecho in ("OpenCode/modelo-x", "https://exemplo/49", "Reset:",
                       "Ação necessária de Lucinei", "dono Muse"):
            self.assertIn(trecho, texto)
        with self.assertRaises(ValueError):
            fc.formatar_alerta_cota("429", "", [], "", "", "", "")

    # 8 Draft é Status / executável
    def test_draft_e_executavel(self):
        self.assertTrue(fc.validar_draft("[MUSE] ideia", "Draft", [])["valido"])
        ruim = fc.validar_draft("[draft] ideia", "Draft",
                                ["aprovado", "gate:aguardando-decisao"])
        self.assertEqual(len(ruim["problemas"]), 3)
        self.assertTrue(fc.validar_draft("x", "Draft",
                                         ["gate:aguardando-decisao"],
                                         decisao_nomeada=True)["valido"])
        self.assertFalse(fc.validar_draft("x", "Backlog", [])["valido"])
        self.assertTrue(fc.executavel_por_muse(ITENS["planejamento#49"]))
        self.assertFalse(fc.executavel_por_muse(ITENS["planejamento#36"]))
        com_gate = dict(ITENS["planejamento#49"],
                        labels=["aprovado", "gate:aguardando-decisao"])
        self.assertFalse(fc.executavel_por_muse(com_gate))

    # 9 teto de Draft 10 pull
    def test_teto_draft(self):
        dentro = fc.verificar_teto_draft(itens_com_drafts(10))
        self.assertTrue(dentro["pode_produzir_draft_novo"])
        acima = fc.verificar_teto_draft(itens_com_drafts(11))
        self.assertTrue(acima["acima_do_teto"])
        self.assertFalse(acima["pode_produzir_draft_novo"])
        excecao = fc.verificar_teto_draft(itens_com_drafts(11),
                                          excecao="auditoria_de_draft_existente")
        self.assertTrue(excecao["pode_produzir_draft_novo"])

    # 10 publicação automática em draft (valida, não publica)
    def test_pacote_draft(self):
        pacote = {"titulo": "[MUSE] [tarefa] Central: exemplo", "status": "Draft",
                  "tipo": "tarefa", "prioridade": "media", "agente": "Muse",
                  "frente": "planejamento", "labels": [],
                  "duplicata_verificada": True, "redator_checklist_completo": True}
        self.assertTrue(fc.validar_pacote_draft(pacote)["pronto_para_publicar_draft"])
        ruim = dict(pacote, status="Backlog", labels=["aprovado", "bug"],
                    titulo="sem assinatura", duplicata_verificada=False,
                    redator_checklist_completo=False, frente="")
        self.assertGreaterEqual(
            len(fc.validar_pacote_draft(ruim)["problemas"]), 6)

    # 11 redator 10 itens
    def test_redator(self):
        self.assertEqual(len(fc.CHECKLIST_REDATOR), 10)
        self.assertTrue(fc.validar_redator("[MUSE] [tarefa] Central: x",
                                           [True] * 10)["pode_publicar"])
        ruim = fc.validar_redator("[draft] " + "x" * 90, [True] * 9)
        self.assertEqual(len(ruim["problemas"]), 4)  # checklist, tamanho, draft, assinatura

    # 12 relatório de evidência
    def test_relatorio(self):
        texto = fc.gerar_relatorio_evidencia(
            "alinhamento", "https://exemplo/49", "feito",
            [{"criterio": "suite", "comando": "unittest", "exit": 0,
              "resultado": "OK"}], "claim≠evidência", "transporte campainha",
            "auditar", "pai", "relatório")
        self.assertIn("| suite | `unittest` | 0 | OK |", texto)
        sem_tabela = fc.gerar_relatorio_evidencia("c", "l", "feito", [], "x",
                                                  "y", "z", "d", "g")
        self.assertIn("Veredito: partial", sem_tabela)

    # 13 contrato mínimo
    def test_contrato(self):
        self.assertTrue(fc.validar_contrato(CONTRATO)["valido"])
        self.assertFalse(fc.validar_contrato({"dono": "Muse"})["valido"])
        self.assertFalse(fc.validar_contrato(
            dict(CONTRATO, checks="suite"))["valido"])
        paralelo = dict(CONTRATO, arquivos_permitidos=["a.py"], branch="feat/x",
                        base="abc1234")
        self.assertTrue(fc.validar_contrato(paralelo, paralelo=True)["valido"])
        self.assertFalse(fc.validar_contrato(
            dict(paralelo, base="não-é-sha"), paralelo=True)["valido"])
        self.assertFalse(fc.validar_contrato(CONTRATO, paralelo=True)["valido"])

    # 14 Classe C
    def test_classe_c(self):
        for acao in ("merge", "aplicar_aprovado", "envio_externo", "push"):
            r = fc.classificar_acao(acao)
            self.assertEqual((r["classe"], r["pode_executar"]), ("C", False))
        self.assertTrue(fc.classificar_acao(
            "merge", autorizado_pacote_exato=True)["pode_executar"])
        self.assertEqual(fc.classificar_acao("commit_local")["classe"], "B")
        self.assertEqual(fc.classificar_acao("ler_central")["classe"], "A")

    # CLI
    def test_cli(self):
        with tempfile.TemporaryDirectory() as base:
            snap = os.path.join(base, "snap.json")
            with open(snap, "w", encoding="utf-8") as fh:
                json.dump({"itens": ITENS}, fh)
            saida = io.StringIO()
            with redirect_stdout(saida):
                self.assertEqual(fc.main(["teto-draft", "--snapshot", snap]), 0)
                self.assertEqual(fc.main(["duplicata", "--snapshot", snap,
                                          "alinhar Muse aos fluxos da Central"]), 2)
                self.assertEqual(fc.main(["duplicata", "--snapshot", snap,
                                          "bolo de cenoura"]), 0)
                self.assertEqual(fc.main(["paralisia", "--ocioso-segundos", "60"]), 0)
                self.assertEqual(fc.main(["paralisia", "--ocioso-segundos", "999"]), 2)
                self.assertEqual(fc.main(["teto-draft", "--snapshot",
                                          os.path.join(base, "nada.json")]), 1)
            self.assertIn('"drafts": 1', saida.getvalue())


if __name__ == "__main__":
    unittest.main()
