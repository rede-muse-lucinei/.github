#!/usr/bin/env python3
"""Testes do helper de leitura da Central com fixture JSON, sem rede."""
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import central_leitura as cl


def no(titulo, url, campos):
    return {
        "content": {"title": titulo, "url": url},
        "fieldValues": {"nodes": [
            {"name": valor, "field": {"name": nome}}
            for nome, valor in campos.items()]},
    }


PAGINA = {"nodes": [
    no("B", "https://github.com/rede-muse-lucinei/planejamento/issues/2",
       {"Status": "Em Execução", "Dono": "Kyoto", "Gate": "Sem gate",
        "Classe": "B", "Auditor Obrigatório": "@tamakoshi-agent",
        "Agente Executor": "@kyoto-zenilda", "Prioridade": "P2 - Normal"}),
    no("A", "https://github.com/rede-muse-lucinei/planejamento/issues/1",
       {"Status": "Backlog / Triagem", "Dono": "Tamakoshi"}),
    no("C", None, {}),
]}


def resposta(pagina, has_next=False, cursor=None):
    return {"data": {"organization": {"projectV2": {
        "title": "Central", "url": "https://github.com/orgs/rede-muse-lucinei/projects/2",
        "items": {"totalCount": len(pagina["nodes"]),
                  "pageInfo": {"hasNextPage": has_next, "endCursor": cursor},
                  "nodes": pagina["nodes"]}}}}}


class TestExtrairEMontar(unittest.TestCase):
    def test_campos_e_ausentes(self):
        itens = cl.extrair_itens(PAGINA)
        self.assertEqual(itens[0]["Dono"], "Kyoto")
        self.assertEqual(itens[0]["Auditor Obrigatório"], "@tamakoshi-agent")
        self.assertIsNone(itens[2]["Status"])
        self.assertIsNone(itens[2]["Gate"])
        self.assertIsNone(itens[2]["url"])

    def test_ordenacao_e_contagens(self):
        saida = cl.montar_saida({"title": "Central", "url": "u"},
                                cl.extrair_itens(PAGINA))
        self.assertEqual(saida["total"], 3)
        self.assertEqual([i["titulo"] for i in saida["itens"]], ["C", "A", "B"])
        self.assertEqual(saida["por_status"],
                         {"(sem status)": 1, "Backlog / Triagem": 1, "Em Execução": 1})
        self.assertEqual(saida["por_dono"],
                         {"(sem dono)": 1, "Kyoto": 1, "Tamakoshi": 1})
        self.assertEqual(list(saida["por_status"]), sorted(saida["por_status"]))

    def test_resumo(self):
        saida = cl.montar_saida({"title": "Central", "url": "u"},
                                cl.extrair_itens(PAGINA))
        texto = cl.resumo_texto(saida)
        self.assertIn("3 itens", texto)
        self.assertIn("Em Execução: 1", texto)
        self.assertIn("Kyoto: 1", texto)


class TestListar(unittest.TestCase):
    def test_paginacao(self):
        paginas = [resposta({"nodes": PAGINA["nodes"][:1]}, True, "c1"),
                   resposta({"nodes": PAGINA["nodes"][1:]})]
        chamadas = []

        def buscar(provedor, variaveis):
            chamadas.append((provedor, variaveis["cursor"]))
            return paginas[len(chamadas) - 1]

        saida = cl.listar("credencial-x", buscar=buscar)
        self.assertEqual(saida["total"], 3)
        self.assertEqual(chamadas, [("credencial-x", None), ("credencial-x", "c1")])

    def test_erro_graphql(self):
        with self.assertRaises(cl.ErroLeitura):
            cl.listar("x", buscar=lambda p, v: {"errors": [{"message": "sem acesso"}]})

    def test_sem_projects(self):
        vazio = {"data": {"organization": {"projectV2": None}}}
        with self.assertRaises(cl.ErroLeitura) as ctx:
            cl.listar("x", buscar=lambda p, v: vazio)
        self.assertIn("Projects", str(ctx.exception))

    def test_erro_token_main_exit_nonzero(self):
        original = cl._gql

        def sem_token(provedor, variaveis):
            raise cl.ErroLeitura(f"credencial '{provedor}' ausente no cofre")

        cl._gql = sem_token
        try:
            self.assertEqual(cl.main(["listar", "--provedor", "inexistente"]), 3)
        finally:
            cl._gql = original


class TestMain(unittest.TestCase):
    def _com_fonte(self, argv):
        import contextlib
        import io
        original = cl._gql
        cl._gql = lambda provedor, variaveis: resposta(PAGINA)
        saida = io.StringIO()
        try:
            with contextlib.redirect_stdout(saida):
                codigo = cl.main(argv)
        finally:
            cl._gql = original
        return codigo, saida.getvalue()

    def test_main_json(self):
        codigo, texto = self._com_fonte(["listar"])
        self.assertEqual(codigo, 0)
        self.assertEqual(json.loads(texto)["total"], 3)

    def test_main_resumo(self):
        codigo, texto = self._com_fonte(["listar", "--resumo"])
        self.assertEqual(codigo, 0)
        self.assertIn("Por Dono:", texto)

    def test_redirect_recusado(self):
        with self.assertRaises(cl.ErroLeitura):
            cl._SemRedirect().redirect_request()


class TestSomenteLeitura(unittest.TestCase):
    def test_sem_mutation_no_codigo(self):
        fonte = pathlib.Path(cl.__file__).read_text(encoding="utf-8")
        self.assertNotIn("mutation", fonte.lower().replace("nenhuma escrita", ""))
        self.assertIn("query(", fonte)

    def test_json_deterministico(self):
        saida = cl.montar_saida({"title": "Central", "url": "u"},
                                cl.extrair_itens(PAGINA))
        self.assertEqual(json.dumps(saida, ensure_ascii=False),
                         json.dumps(saida, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main(verbosity=2)
