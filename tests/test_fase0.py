"""Critérios de aceite da fase 0."""
import json
from collections import Counter
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.gerar_exemplo import ABAS, gerar_tudo

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def duas_geracoes(tmp_path_factory):
    """Gera tudo duas vezes, em pastas temporárias."""
    pastas = [tmp_path_factory.mktemp("a"), tmp_path_factory.mktemp("b")]
    for pasta in pastas:
        gerar_tudo(pasta)
    return pastas


def ler(pasta, arquivo="exemplo_msa.xlsx"):
    return pd.read_excel(pasta / arquivo, sheet_name=None)


def test_rodar_duas_vezes_gera_os_mesmos_valores(duas_geracoes):
    a, b = duas_geracoes
    for arquivo in ["exemplo_msa.xlsx", "modelo_msa.xlsx"]:
        primeira, segunda = ler(a, arquivo), ler(b, arquivo)
        assert list(primeira) == list(segunda)
        for aba in primeira:
            pd.testing.assert_frame_equal(primeira[aba], segunda[aba])
    assert (a / "gabarito.json").read_bytes() == (b / "gabarito.json").read_bytes()


def test_arquivos_da_pasta_dados_sao_os_do_gerador(duas_geracoes):
    novo, gravado = ler(duas_geracoes[0]), ler(RAIZ / "dados")
    for aba in novo:
        pd.testing.assert_frame_equal(novo[aba], gravado[aba])


def test_modelo_tem_as_abas_e_colunas_e_esta_vazio(duas_geracoes):
    abas = ler(duas_geracoes[0], "modelo_msa.xlsx")
    assert list(abas) == ["Como preencher", *ABAS]
    for nome, (_, colunas) in ABAS.items():
        assert list(abas[nome].columns) == [c[0] for c in colunas]
        assert abas[nome].empty


def test_doze_instrumentos_com_os_casos_do_escopo(duas_geracoes):
    gabarito = json.loads((duas_geracoes[0] / "gabarito.json").read_text(encoding="utf-8"))
    assert Counter(i["caso"] for i in gabarito["instrumentos"]) == {
        "estável": 4, "deriva lenta": 1, "deriva média": 1, "deriva rápida": 1, "salto": 2,
        "repete pior": 1, "poucos dados": 1, "ajustado no meio": 1}


def test_planilha_de_exemplo_e_coerente(duas_geracoes):
    abas = ler(duas_geracoes[0])
    instrumentos, padroes = abas["instrumentos"], abas["padroes"]
    assert instrumentos["codigo"].is_unique and padroes["codigo"].is_unique and len(instrumentos) == 12
    for aba in ["verificacoes", "eventos", "estudo_rr", "estudo_linearidade"]:
        assert set(abas[aba]["instrumento"]) <= set(instrumentos["codigo"])
    v = abas["verificacoes"]
    assert not v.duplicated(["data", "instrumento", "padrao", "leitura"]).any()
    assert v.drop(columns="conferido").notna().all().all()
    assert v["data"].max() <= pd.Timestamp(2026, 12, 31)
    junto = v.merge(instrumentos, left_on="instrumento", right_on="codigo").merge(
        padroes, left_on="padrao", right_on="codigo", suffixes=("", "_padrao"))
    assert len(junto) == len(v)
    assert (junto["unidade"] == junto["unidade_padrao"]).all()
    assert junto["valor"].between(junto["faixa_min"], junto["faixa_max"]).all()
    assert (junto["incerteza"] <= junto["ema"] / 3).all()
    assert len(abas["estudo_rr"]) == 90 and len(abas["estudo_linearidade"]) == 60


def test_src_nao_usa_streamlit():
    for arquivo in (RAIZ / "src").glob("*.py"):
        assert "import streamlit" not in arquivo.read_text(encoding="utf-8")


def test_aplicativo_abre_sem_erro():
    tela = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=60).run()
    assert not tela.exception
    assert tela.title[0].value == "Resumo"
