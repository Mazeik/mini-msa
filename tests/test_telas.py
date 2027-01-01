"""Fase 3: todas as situações aparecem, a previsão só aparece quando pode, e as telas abrem."""
from datetime import timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src import graficos
from src.estabilidade import SITUACOES, avaliar
from src.textos import certeza, frase, o_que_fazer
from tests.apoio import HOJE, INICIO, dados_limpos, ler, planilha
from tests.test_estudos import com_estudos

APP = str(Path(__file__).resolve().parents[1] / "app.py")
INST = {"resolucao": 0.01, "unidade": "mm"}
CALMO = [0.006 * ((i % 3) - 1) for i in range(30)]


def caso(erros, ema=0.05, mexer=None):
    d = dados_limpos(erros=erros)
    d["instrumentos"][0][7] = ema
    if mexer:
        mexer(d)
    return avaliar(ler(d), "PQ-01", HOJE)


def espalhar(d):
    for linha in d["verificacoes"][-3:]:             # só a última verificação repete mal
        linha[4] = round(50 + (linha[3] - 2) * 0.05, 3)


RAMPA = CALMO + [0.0025 * i for i in range(1, 15)]
DEGRAU = CALMO + [0.03 + e for e in CALMO[:8]]
CASOS = {
    "Em conferência": dict(erros=CALMO, mexer=lambda d: d["verificacoes"][-1].__setitem__(4, 500.1)),
    "Fora do permitido": dict(erros=CALMO + [0.07]),
    "Repetindo pior": dict(erros=CALMO, mexer=espalhar),
    "Mudou, em confirmação": dict(erros=CALMO + [0.03]),
    "Mudando aos poucos": dict(erros=RAMPA),
    "Mudou de uma vez": dict(erros=DEGRAU),
    "Mudou, tipo indefinido": dict(erros=CALMO + [0.008, 0.016, 0.024, 0.024, 0.024, 0.024, 0.024]),
    "Poucos dados": dict(erros=CALMO[:8]),
    "Estável": dict(erros=CALMO),
}


def desenhar(av):
    """Monta os gráficos como a tela faz e devolve todos os textos."""
    textos = [frase(av, INST), o_que_fazer(av), certeza(av)]
    for p in av.padroes:
        fig = graficos.carta_medias(av, p, "mm", 2)
        graficos.carta_amplitude(av, p, "mm", 2)
        textos += [a.text for a in fig.layout.annotations]
    return " ".join(textos)


def test_lista_de_casos_completa():
    assert list(CASOS) == SITUACOES


@pytest.mark.parametrize("situacao", SITUACOES)
def test_cada_situacao_aparece(situacao):
    av = caso(**CASOS[situacao])
    assert av.situacao == situacao
    textos = desenhar(av)
    assert ("a partir de" in textos) == (situacao == "Mudando aos poucos")
    assert "None" not in textos and "nan" not in textos and "NaT" not in textos


def test_sem_ema_nao_tem_previsao():
    av = caso(RAMPA, ema=None)
    assert av.situacao == "Mudando aos poucos" and av.principal.previsao is None
    assert "a partir de" not in desenhar(av)


@pytest.mark.parametrize("erros", [RAMPA[:n] for n in (5, 11)] + [CALMO + [0.03] * n for n in (1, 2, 3)])
def test_cedo_demais_para_prever(erros):
    """Menos de 12 verificações, ou menos de 3 depois do alerta."""
    av = caso(erros)
    assert av.principal.previsao is None and av.principal.tipo is None and "a partir de" not in desenhar(av)


def test_previsao_de_deriva_que_ja_pode_ter_passado():
    av = avaliar(ler(dados_limpos(erros=RAMPA)), "PQ-01", INICIO + timedelta(days=7 * 43))
    av.data = av.principal.previsao["cedo"]
    assert "já ter passado" in frase(av, INST) and "agora" in o_que_fazer(av)


@pytest.fixture(scope="module")
def app():
    return AppTest.from_file(APP, default_timeout=60)


def test_tela_instrumentos(app):
    app.run()
    app.radio(key="tela").set_value("Instrumentos").run()
    assert not app.exception and app.title[0].value == "Instrumentos"
    tabela = app.dataframe[0].value
    assert len(tabela) == 12
    assert list(tabela["Código"][:2]) == ["RC-01", "MN-01"] and tabela["Situação"].iloc[-1] == "Estável"


def test_historico_de_todos_os_instrumentos(app):
    app.run()
    app.radio(key="tela").set_value("Histórico").run()
    for codigo in list(app.selectbox[0].options):
        app.selectbox[0].set_value(codigo.split()[0]).run()
        assert not app.exception
        assert "O que fazer" in " ".join(m.value for m in app.markdown)


def test_voltar_no_tempo_na_tela(app):
    app.run()
    app.radio(key="tela").set_value("Histórico").run()
    app.selectbox[0].set_value("PQ-01").run()
    app.toggle(key="voltar_PQ-01").set_value(True).run()
    controle = app.select_slider(key="dia_PQ-01")
    for dia in controle.options[::10]:
        app.select_slider(key="dia_PQ-01").set_value(dia).run()
        assert not app.exception


def test_tela_conferencia(app):
    app.run()
    app.radio(key="tela").set_value("Conferência dos dados").run()
    assert not app.exception and "Nenhum problema" in " ".join(m.value for m in app.markdown)


def test_telas_com_planilha_com_problemas(tmp_path, monkeypatch):
    """Problemas aparecem na tela; erro que impede a leitura vira mensagem, e não uma falha."""
    monkeypatch.setattr("src.configuracao.DADOS", tmp_path)
    d = dados_limpos(erros=CALMO)
    d["verificacoes"][-1][4], d["verificacoes"][0][4], d["verificacoes"][1][0] = 500.1, "ok", None
    (tmp_path / "exemplo_msa.xlsx").write_bytes(planilha(d).getvalue())
    tela = AppTest.from_file(APP, default_timeout=60).run()
    for nome in ["Resumo", "Instrumentos", "Histórico", "R&R", "Tendência e linearidade", "Conferência dos dados"]:
        tela.radio(key="tela").set_value(nome).run()
        assert not tela.exception
    assert "3 ponto(s)" in " ".join(m.value for m in tela.markdown)
    (tmp_path / "exemplo_msa.xlsx").write_bytes(planilha(d, sem_aba="eventos").getvalue())
    tela = AppTest.from_file(APP, default_timeout=60).run()
    assert not tela.exception and "falta a aba 'eventos'" in tela.error[0].value


def abrir_estudos(tmp_path, monkeypatch, dados, nome):
    monkeypatch.setattr("src.configuracao.DADOS", tmp_path)
    (tmp_path / "exemplo_msa.xlsx").write_bytes(planilha(dados).getvalue())
    tela = AppTest.from_file(APP, default_timeout=60).run()
    tela.radio(key="tela").set_value(nome).run()
    assert not tela.exception
    return " ".join(m.value for m in tela.markdown)


@pytest.mark.parametrize("nome,esperado", [("R&R", "Em parte"), ("Tendência e linearidade", "Dentro do permitido")])
def test_telas_dos_estudos_no_exemplo(app, nome, esperado):
    app.run()
    app.radio(key="tela").set_value(nome).run()
    textos = " ".join(m.value for m in app.markdown)
    assert not app.exception and esperado in textos and "nan" not in textos and "None" not in textos


def test_telas_dos_estudos_com_problema(tmp_path, monkeypatch):
    d = com_estudos()
    d["estudo_rr"].pop()
    d["estudo_linearidade"][0][5] = 100.1
    assert "faltam 1 leituras" in abrir_estudos(tmp_path, monkeypatch, d, "R&R")
    assert "Sem resultado" in abrir_estudos(tmp_path, monkeypatch, d, "Tendência e linearidade")


def test_telas_dos_estudos_sem_ema_nem_tolerancia(tmp_path, monkeypatch):
    d = com_estudos()
    d["instrumentos"][0][7] = None
    for linha in d["estudo_rr"]:
        linha[7] = None
    abrir_estudos(tmp_path, monkeypatch, d, "R&R")
    assert "Sem EMA" in abrir_estudos(tmp_path, monkeypatch, d, "Tendência e linearidade")


def test_sentido_da_mudanca_em_palavras():
    assert "cada vez mais alto" in frase(caso(RAMPA), INST)
    assert "cada vez mais baixo" in frase(caso([-e for e in RAMPA]), INST)
    assert "mais alto de repente" in frase(caso(DEGRAU), INST)
    assert "mais baixo de repente" in frase(caso([-e for e in DEGRAU]), INST)


def test_repeticao_diz_quando_foi_um_dia_so():
    assert "um dia só" in frase(caso(**CASOS["Repetindo pior"]), INST)


def test_balao_mostra_as_leituras_do_dia():
    av = caso(CALMO)
    fig = graficos.carta_amplitude(av, av.principal, "mm", 2)
    assert fig.data[0].text[0] == "Dia 05/01/2026<br>leituras: 49,98 | 49,99 | 50,00<br>maior − menor: 0,02 mm"
    assert fig.layout.xaxis.ticktext[0] == "jan/26"
