import io,json,os,sys,tempfile,types,unittest
from contextlib import redirect_stdout
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__),".."))
# mock helper antes de importar checar
fake=types.ModuleType("github_api"); fake.api=lambda *a,**k:(200,{"total_count":0,"items":[]}); sys.modules["github_api"]=fake
import vigia_muse as v
import checar_antes_despachar as c

def item(status="Draft",estado="OPEN",labels=None,agente="Muse"):
 return {"titulo":"t","url":"u","estado":estado,"status":status,"agente":agente,"labels":labels or []}

class TestVigia(unittest.TestCase):
 def test_fixture_e_main_inicial_e_mudanca(self):
  with tempfile.TemporaryDirectory() as d:
   fx=os.path.join(d,"f.json"); snap=os.path.join(d,"s.json")
   json.dump({"itens":{"r#1":item()}},open(fx,"w"))
   with mock.patch.object(v,"FIXTURE",fx),mock.patch.object(v,"SNAPSHOT",snap):
    out=io.StringIO()
    with redirect_stdout(out): self.assertEqual(v.main([]),0)
    self.assertTrue(json.loads(out.getvalue())["inicial"])
    json.dump({"itens":{"r#1":item("Backlog",labels=["aprovado"]),"r#2":item()}},open(fx,"w"))
    out=io.StringIO()
    with redirect_stdout(out): self.assertEqual(v.main(["--dry-run"]),0)
    r=json.loads(out.getvalue()); self.assertFalse(r["silent"]); self.assertEqual(r["total_itens"],2)
 def test_detectar_tipos(self):
  antes={"a#1":item(),"a#2":item("Backlog"),"a#3":item("Fazendo"),"a#4":item("Revisar"),"a#5":item(),"a#6":item(),"a#7":item()}
  depois={"a#1":item("Backlog",labels=["aprovado"]),"a#2":item("Fazendo"),"a#3":item("Revisar"),"a#4":item("Feito","CLOSED"),"a#5":item("Draft",labels=["aprovado","gate:aguardando-decisao"],agente="Nagoya"),"a#6":item("Backlog",labels=["gate:aguardando-decisao"])}
  tipos={m["tipo"] for m in v.detectar(antes,depois)}
  self.assertTrue({"adocao","fazendo","revisar","feito","aprovado","inconsistencia","agente","generico"}<=tipos)
  self.assertTrue(v.adotado_para_muse(item("Backlog",labels=["aprovado"])))
  for t in ["adocao","aprovado","inconsistencia","fazendo","revisar","feito","novo","agente","generico"]:
   self.assertTrue(v.passo(t,item()))
 def _api_resp(self,pages):
  it=iter(pages); return lambda *a,**k: next(it)
 def test_ler_central_api_paginacao_e_erros(self):
  node={"content":{"number":1,"title":"t","state":"OPEN","url":"u","repository":{"name":"r"},"labels":{"nodes":[{"name":"aprovado"}]}},"fieldValues":{"nodes":[{"name":"Backlog","field":{"name":"Status"}},{"name":None,"field":None}]}}
  page=lambda nodes,has: {"data":{"organization":{"projectV2":{"items":{"nodes":nodes,"pageInfo":{"hasNextPage":has,"endCursor":"c"}}}}}}
  fake.api=self._api_resp([(200,page([node,{"content":None,"fieldValues":{"nodes":[]}}],True)),(200,page([],False))])
  with mock.patch.object(v,"FIXTURE",None):
   self.assertIn("r#1",v.ler_central())
   fake.api=lambda *a,**k:(200,{"errors":[{"message":"INSUFFICIENT_SCOPES read:project"}]})
   with self.assertRaises(v.ScopeError): v.ler_central()
   fake.api=lambda *a,**k:(200,{"errors":[{"message":"boom"}]})
   with self.assertRaises(RuntimeError): v.ler_central()
   fake.api=lambda *a,**k:(500,{})
   with self.assertRaises(RuntimeError): v.ler_central()
 def test_main_erros(self):
  with mock.patch.object(v,"ler_central",side_effect=v.ScopeError("x")):
   out=io.StringIO()
   with redirect_stdout(out): self.assertEqual(v.main([]),3)
  with mock.patch.object(v,"ler_central",side_effect=ValueError("y")):
   out=io.StringIO()
   with redirect_stdout(out): self.assertEqual(v.main([]),1)

class TestChecar(unittest.TestCase):
 def run_main(self,argv,resp):
  c.api=lambda *a,**k: resp; out=io.StringIO()
  with mock.patch.object(sys,"argv",argv),redirect_stdout(out): rc=c.main()
  return rc,out.getvalue()
 def test_uso_invalido(self):
  rc,_=self.run_main(["x"],(200,{})); self.assertEqual(rc,1)
 def test_achou_e_nao_achou_e_erro(self):
  rc,out=self.run_main(["x","o/r","termo"],(200,{"total_count":2,"items":[{"number":1,"title":"a","state":"open","html_url":"u"},{"number":2,"title":"b","state":"open","html_url":"u2","pull_request":{}}]}))
  self.assertEqual(rc,0); self.assertEqual(json.loads(out)["itens"][1]["tipo"],"PR")
  rc,_=self.run_main(["x","o/r","termo"],(200,{"total_count":0,"items":[]})); self.assertEqual(rc,2)
  rc,_=self.run_main(["x","o/r","termo"],(500,{})); self.assertEqual(rc,1)
if __name__=="__main__": unittest.main()
