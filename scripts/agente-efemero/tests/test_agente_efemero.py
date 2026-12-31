"""Testes do protótipo agente-efemero (planejamento#31).

Cada critério falsificável tem teste nomeado; ver README (critério → teste).
"""
import copy
import json

import pytest

from agente_efemero import CATALOGO, Motor, RelogioManual, contrato_modelo
from agente_efemero.erros import (
    AcaoForaDoContratoError,
    AgenteDesconhecidoError,
    ArtefatoDivergenteError,
    CadeiaQuebradaError,
    ClasseCProibidaError,
    ContratoIncompletoError,
    EstadoInvalidoError,
    PapelDesconhecidoError,
)
from agente_efemero.eventlog import EventLog


def contrato(**kw):
    base = {
        "papel": "executor",
        "dono": "Muse",
        "objetivo": "implementar X",
        "artefato": "workspace/x/resultado.md",
        "checks_aceite": ["teste verde", "cobertura >= 90%"],
        "stop": "parar se check falhar 2x",
        "deadline": "2026-12-21T12:00:00-03:00",
        "canal": "chat principal",
        "classe_maxima": "B",
        "lease_segundos": 100,
    }
    base.update(kw)
    return base


def motor(**kw):
    relogio = RelogioManual(1000.0)
    return Motor(relogio=relogio, **kw), relogio


# ---------- catálogo de papéis ----------

def test_catalogo_tem_quatro_papeis_com_contrato_modelo():
    assert set(CATALOGO) == {"auditor", "despachante", "revisor", "executor"}
    for papel, spec in CATALOGO.items():
        assert "C" not in spec["classes_permitidas"]
        assert spec["lease_padrao_segundos"] > 0
        modelo = contrato_modelo(papel)
        for campo in ("papel", "dono", "objetivo", "artefato", "checks_aceite",
                      "stop", "deadline", "canal", "classe_maxima"):
            assert campo in modelo, (papel, campo)
        assert modelo["papel"] == papel


def test_contrato_modelo_papel_desconhecido():
    with pytest.raises(PapelDesconhecidoError):
        contrato_modelo("chefe")


def test_modelo_e_copia_isolada():
    modelo = contrato_modelo("auditor")
    modelo["checks_aceite"].append("adulterado")
    assert "adulterado" not in contrato_modelo("auditor")["checks_aceite"]


# ---------- critério 1: sem contrato completo, recusa com erro nomeado ----------

@pytest.mark.parametrize("campo", ["dono", "objetivo", "artefato", "checks_aceite",
                                   "stop", "deadline", "canal", "papel", "classe_maxima"])
def test_c1_campo_faltante_recusado_com_erro_nomeado(campo):
    m, _ = motor()
    c = contrato()
    del c[campo]
    with pytest.raises(ContratoIncompletoError) as exc:
        m.criar(c)
    assert campo in exc.value.campos_faltantes
    assert campo in str(exc.value)
    # recusa registrada no event-log, nenhum agente criado
    assert m.snapshot()["agentes"] == {}
    assert [e["tipo"] for e in m.eventos] == ["criacao_recusada"]


@pytest.mark.parametrize("kw,campo", [
    ({"dono": "  "}, "dono"),
    ({"checks_aceite": []}, "checks_aceite"),
    ({"checks_aceite": "não é lista"}, "checks_aceite"),
    ({"deadline": "amanhã"}, "deadline"),
    ({"classe_maxima": "Z"}, "classe_maxima"),
    ({"lease_segundos": 0}, "lease_segundos"),
    ({"lease_segundos": -5}, "lease_segundos"),
])
def test_c1_campo_invalido_recusado_com_erro_nomeado(kw, campo):
    m, _ = motor()
    with pytest.raises(ContratoIncompletoError) as exc:
        m.criar(contrato(**kw))
    assert campo in exc.value.campos_invalidos


def test_c1_contrato_nao_dict_recusado():
    m, _ = motor()
    with pytest.raises(ContratoIncompletoError):
        m.criar("faz aí")


def test_papel_desconhecido_recusado():
    m, _ = motor()
    with pytest.raises(PapelDesconhecidoError):
        m.criar(contrato(papel="chefe"))


def test_criar_valido_ativa_e_registra():
    m, _ = motor()
    aid = m.criar(contrato())
    snap = m.snapshot()
    assert snap["agentes"][aid]["status"] == "ATIVO"
    assert snap["agentes"][aid]["contrato"]["dono"] == "Muse"
    assert [e["tipo"] for e in m.eventos] == ["agente_criado", "agente_ativado"]


def test_lease_padrao_vem_do_catalogo():
    m, _ = motor()
    c = contrato(papel="auditor", classe_maxima="A")
    del c["lease_segundos"]
    aid = m.criar(c)
    assert m.snapshot()["agentes"][aid]["contrato"]["lease_segundos"] == \
        CATALOGO["auditor"]["lease_padrao_segundos"]


# ---------- critério 5: nenhum efêmero executa Classe C ----------

def test_c5_contrato_classe_c_recusado_na_criacao():
    m, _ = motor()
    with pytest.raises(ClasseCProibidaError):
        m.criar(contrato(classe_maxima="C"))
    assert m.snapshot()["agentes"] == {}
    assert m.eventos[-1]["tipo"] == "criacao_recusada"


@pytest.mark.parametrize("papel,classe", [("executor", "B"), ("auditor", "A"),
                                          ("revisor", "A"), ("despachante", "A")])
def test_c5_acao_classe_c_recusada_e_registrada_para_todo_papel(papel, classe):
    m, _ = motor()
    aid = m.criar(contrato(papel=papel, classe_maxima=classe))
    with pytest.raises(ClasseCProibidaError):
        m.executar_acao(aid, "push para main", "C")
    assert m.eventos[-1]["tipo"] == "acao_recusada"
    assert m.eventos[-1]["dados"]["motivo"] == "classe_c_proibida"
    assert m.snapshot()["agentes"][aid]["acoes"] == []


def test_acao_dentro_do_contrato_registrada():
    m, _ = motor()
    aid = m.criar(contrato())
    registro = m.executar_acao(aid, "commit local", "B")
    assert registro["acao"] == "commit local"
    assert m.snapshot()["agentes"][aid]["acoes"][0]["classe"] == "B"


def test_acao_acima_do_papel_recusada():
    m, _ = motor()
    aid = m.criar(contrato(papel="auditor", classe_maxima="A"))
    with pytest.raises(AcaoForaDoContratoError):
        m.executar_acao(aid, "editar arquivo", "B")


def test_acao_acima_do_contrato_recusada():
    m, _ = motor()
    aid = m.criar(contrato(classe_maxima="A"))  # executor poderia B, contrato não
    with pytest.raises(AcaoForaDoContratoError):
        m.executar_acao(aid, "commit local", "B")


def test_classe_maxima_acima_do_papel_recusada_na_criacao():
    m, _ = motor()
    with pytest.raises(AcaoForaDoContratoError):
        m.criar(contrato(papel="revisor", classe_maxima="B"))


# ---------- critério 3: concorrência acima do teto enfileira ----------

def test_c3_acima_do_teto_enfileira_fifo_e_promove():
    m, _ = motor(max_concorrentes=2)
    a1 = m.criar(contrato(objetivo="1"))
    a2 = m.criar(contrato(objetivo="2"))
    a3 = m.criar(contrato(objetivo="3"))
    a4 = m.criar(contrato(objetivo="4"))
    snap = m.snapshot()
    assert snap["ativos"] == [a1, a2]
    assert snap["fila"] == [a3, a4]
    assert snap["agentes"][a3]["status"] == "ENFILEIRADO"
    # enfileirado não executa
    with pytest.raises(EstadoInvalidoError):
        m.executar_acao(a3, "ler", "A")
    # concluir a1 promove o primeiro da fila (FIFO), não o segundo
    m.entregar(a1, "workspace/x/resultado.md", "suite verde: 10 passed")
    m.dar_veredito(a1, aprovado=True, justificativa="checks ok")
    snap = m.snapshot()
    assert snap["ativos"] == [a2, a3]
    assert snap["fila"] == [a4]
    tipos = [e["tipo"] for e in m.eventos]
    assert tipos.count("agente_enfileirado") == 2


def test_teto_configuravel_invalido():
    with pytest.raises(ValueError):
        Motor(max_concorrentes=0)


def test_lease_so_comeca_na_promocao():
    m, relogio = motor(max_concorrentes=1, graca_escada_segundos=10)
    a1 = m.criar(contrato(lease_segundos=50))
    a2 = m.criar(contrato(lease_segundos=50))
    relogio.avancar(40)
    m.entregar(a1, "workspace/x/resultado.md", "evidência")
    m.dar_veredito(a1, aprovado=True, justificativa="ok")
    relogio.avancar(40)  # a2 ativo há 40s < lease 50s: sem escada
    assert m.tick() == []
    assert m.snapshot()["agentes"][a2]["status"] == "ATIVO"


# ---------- critério 2: lease estourado sem artefato dispara escada ----------

def test_c2_escada_registrada_passo_a_passo_ate_encerrar():
    m, relogio = motor(max_concorrentes=1, graca_escada_segundos=10)
    a1 = m.criar(contrato(lease_segundos=100))
    a2 = m.criar(contrato(lease_segundos=100))
    relogio.avancar(99)
    assert m.tick() == []  # dentro do lease
    relogio.avancar(2)     # estourou: passo 1
    passos = [e["dados"]["passo"] for e in m.tick()]
    assert passos == ["aviso"]
    relogio.avancar(10)
    assert [e["dados"]["passo"] for e in m.tick()] == ["cobranca"]
    relogio.avancar(10)
    assert [e["dados"]["passo"] for e in m.tick()] == ["escalacao_ao_dono"]
    assert m.snapshot()["agentes"][a1]["status"] == "ATIVO"
    relogio.avancar(10)
    assert [e["dados"]["passo"] for e in m.tick()] == ["encerramento_sem_artefato"]
    snap = m.snapshot()
    assert snap["agentes"][a1]["status"] == "ENCERRADO_SEM_ARTEFATO"
    assert snap["agentes"][a1]["escada"] == [
        "aviso", "cobranca", "escalacao_ao_dono", "encerramento_sem_artefato"]
    # slot liberado promove a fila; encerrado não executa mais
    assert snap["ativos"] == [a2]
    with pytest.raises(EstadoInvalidoError):
        m.executar_acao(a1, "ler", "A")
    # escada não dispara de novo
    relogio.avancar(1000)
    assert [e for e in m.tick() if e["agente_id"] == a1] == []


def test_c2_salto_de_relogio_dispara_escada_inteira_em_ordem():
    m, relogio = motor(graca_escada_segundos=10)
    m.criar(contrato(lease_segundos=100))
    relogio.avancar(10_000)
    assert [e["dados"]["passo"] for e in m.tick()] == [
        "aviso", "cobranca", "escalacao_ao_dono", "encerramento_sem_artefato"]


def test_c2_entrega_antes_do_fim_para_a_escada():
    m, relogio = motor(graca_escada_segundos=10)
    aid = m.criar(contrato(lease_segundos=100))
    relogio.avancar(105)
    assert [e["dados"]["passo"] for e in m.tick()] == ["aviso"]
    m.entregar(aid, "workspace/x/resultado.md", "evidência tardia mas entregue")
    relogio.avancar(10_000)
    assert m.tick() == []
    assert m.snapshot()["agentes"][aid]["status"] == "ENTREGUE"


# ---------- entrega e veredito ----------

def test_entrega_artefato_divergente_recusada():
    m, _ = motor()
    aid = m.criar(contrato())
    with pytest.raises(ArtefatoDivergenteError):
        m.entregar(aid, "outro/caminho.md", "evidência")
    assert m.snapshot()["agentes"][aid]["status"] == "ATIVO"


def test_entrega_sem_evidencia_recusada():
    m, _ = motor()
    aid = m.criar(contrato())
    with pytest.raises(EstadoInvalidoError):
        m.entregar(aid, "workspace/x/resultado.md", "  ")


def test_veredito_exige_entrega_e_justificativa():
    m, _ = motor()
    aid = m.criar(contrato())
    with pytest.raises(EstadoInvalidoError):
        m.dar_veredito(aid, aprovado=True, justificativa="cedo demais")
    m.entregar(aid, "workspace/x/resultado.md", "evidência")
    with pytest.raises(EstadoInvalidoError):
        m.dar_veredito(aid, aprovado=True, justificativa="")
    m.dar_veredito(aid, aprovado=False, justificativa="check 2 falhou")
    snap = m.snapshot()["agentes"][aid]
    assert snap["status"] == "REPROVADO"
    assert snap["veredito"]["justificativa"] == "check 2 falhou"


def test_agente_desconhecido():
    m, _ = motor()
    with pytest.raises(AgenteDesconhecidoError):
        m.executar_acao("agente-9999", "ler", "A")
    with pytest.raises(AgenteDesconhecidoError):
        m.entregar("agente-9999", "x", "y")
    with pytest.raises(AgenteDesconhecidoError):
        m.dar_veredito("agente-9999", aprovado=True, justificativa="x")
    with pytest.raises(AgenteDesconhecidoError):
        m.cancelar("agente-9999", "x")


def test_cancelar_libera_slot_e_promove():
    m, _ = motor(max_concorrentes=1)
    a1 = m.criar(contrato())
    a2 = m.criar(contrato())
    m.cancelar(a1, "dono cancelou")
    snap = m.snapshot()
    assert snap["agentes"][a1]["status"] == "CANCELADO"
    assert snap["ativos"] == [a2]
    with pytest.raises(EstadoInvalidoError):
        m.cancelar(a1, "de novo")


def test_cancelar_enfileirado_sai_da_fila():
    m, _ = motor(max_concorrentes=1)
    a1 = m.criar(contrato())
    a2 = m.criar(contrato())
    m.cancelar(a2, "não precisa mais")
    assert m.snapshot()["fila"] == []
    assert m.snapshot()["ativos"] == [a1]


# ---------- critério 4: replay reconstrói contrato/evidência/veredito ----------

def cenario_completo():
    m, relogio = motor(max_concorrentes=2, graca_escada_segundos=10)
    a1 = m.criar(contrato(objetivo="aprovado"))
    a2 = m.criar(contrato(objetivo="vai estourar", lease_segundos=50))
    a3 = m.criar(contrato(objetivo="enfileirado depois promovido"))
    m.executar_acao(a1, "commit local", "B")
    with pytest.raises(ClasseCProibidaError):
        m.executar_acao(a1, "push", "C")
    m.entregar(a1, "workspace/x/resultado.md", "10 passed, cobertura 95%")
    m.dar_veredito(a1, aprovado=True, justificativa="checks de aceite ok")
    relogio.avancar(10_000)
    m.tick()  # a2 encerra pela escada; a3 (promovido) também estoura no mesmo tick? não:
    return m, (a1, a2, a3)


def test_c4_replay_reconstroi_estado_identico():
    m, (a1, a2, a3) = cenario_completo()
    reconstruido = Motor.reconstruir(m.eventos)
    assert reconstruido == m.snapshot()
    agente = reconstruido["agentes"][a1]
    assert agente["contrato"]["objetivo"] == "aprovado"
    assert agente["evidencia"]["evidencia"] == "10 passed, cobertura 95%"
    assert agente["veredito"] == {"aprovado": True,
                                   "justificativa": "checks de aceite ok",
                                   "em": agente["veredito"]["em"]}
    assert reconstruido["agentes"][a2]["status"] == "ENCERRADO_SEM_ARTEFATO"


def test_c4_replay_de_jsonl_roundtrip(tmp_path):
    m, _ = cenario_completo()
    caminho = tmp_path / "eventos.jsonl"
    m.salvar_log(str(caminho))
    eventos = Motor.carregar_log(str(caminho))
    assert Motor.reconstruir(eventos) == m.snapshot()
    # cada linha é JSON válido e a cadeia fecha
    linhas = caminho.read_text(encoding="utf-8").strip().splitlines()
    assert len(linhas) == len(m.eventos)
    assert all(json.loads(linha)["hash"] for linha in linhas)


def test_c4_adulteracao_quebra_a_cadeia():
    m, _ = cenario_completo()
    adulterados = copy.deepcopy(m.eventos)
    adulterados[2]["dados"]["contrato"] = {"dono": "invasor"}
    with pytest.raises(CadeiaQuebradaError):
        Motor.reconstruir(adulterados)
    removido = m.eventos[:2] + m.eventos[3:]
    with pytest.raises(CadeiaQuebradaError):
        Motor.reconstruir(removido)


def test_eventlog_append_only_e_hash_chain():
    log = EventLog()
    e1 = log.registrar(1.0, "agente_criado", "agente-0001", {"x": 1})
    e2 = log.registrar(2.0, "agente_ativado", "agente-0001", {})
    assert e1["anterior"] == "0" * 64
    assert e2["anterior"] == e1["hash"]
    assert e2["seq"] == e1["seq"] + 1
    log.verificar()  # não levanta
    # cópia externa não altera o log interno
    copia = log.eventos
    copia[0]["dados"]["x"] = 999
    log.verificar()


def test_relogio_manual():
    r = RelogioManual(5)
    assert r.agora() == 5
    r.avancar(2.5)
    assert r.agora() == 7.5
    with pytest.raises(ValueError):
        r.avancar(-1)


def test_bordas_relogio_real_graca_e_entrega_fora_de_estado():
    with pytest.raises(ValueError):
        Motor(graca_escada_segundos=0)
    m = Motor(max_concorrentes=1)  # relógio real
    a1 = m.criar(contrato())
    a2 = m.criar(contrato())
    with pytest.raises(EstadoInvalidoError):
        m.entregar(a2, "workspace/x/resultado.md", "cedo: ainda na fila")
    m.cancelar(a1, "encerra")
    # replay também reconstrói o cancelamento
    assert Motor.reconstruir(m.eventos) == m.snapshot()
    assert m.snapshot()["agentes"][a1]["status"] == "CANCELADO"
