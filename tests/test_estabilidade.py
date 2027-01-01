"""Fase 2: números de referência (anexo B.1), espelho, ajuste no meio e gabarito do exemplo."""
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from src.entrada import ler_planilha
from src.estabilidade import avaliar, calcular_carta
from src.mudanca import analisar
from tests.apoio import HOJE, INICIO, dados_limpos, ler
from tests.referencia.paquimetro import LEITURAS

DADOS = Path(__file__).resolve().parents[1] / "dados"
SEMANA = np.arange(1, 41)
MEDIA = LEITURAS.mean(axis=0)
AMPLITUDE = np.ptp(LEITURAS, axis=0)


def test_b1_limites_e_alertas():
    c = calcular_carta(MEDIA, AMPLITUDE, np.full(40, 3))
    assert c.tipo == "X-barra e R" and c.razao == pytest.approx(0.76, abs=0.005)
    assert [c.centro, c.lsc, c.lic, c.lsc_amplitude] == pytest.approx([50.00013, 50.02346, 49.97681, 0.05869], abs=2e-5)
    assert list(SEMANA[c.fora]) == [40]
    assert SEMANA[c.fora | c.sequencia][0] == 36


def test_b1_individuais_sobre_as_medias():
    c = calcular_carta(MEDIA, np.zeros(40), np.ones(40))
    assert [c.centro, c.lsc, c.lic, c.lsc_movel] == pytest.approx([50.00013, 50.01787, 49.98240, 0.02178], abs=2e-5)


@pytest.mark.parametrize("ate,tipo,virada,faixa,datas", [
    (34, "indefinido", 27, (18, 30), None), (36, "indefinido", 26, (19, 30), None),
    (37, "deriva", 27, (22, 30), (43, 55, 108)), (39, "deriva", 27, (23, 30), (46, 55, 84)),
    (40, "deriva", 27, (25, 32), (43, 52, 64))])
def test_b1_inicio_e_previsao(ate, tipo, virada, faixa, datas):
    for sinal in (1, -1):                            # para baixo dá o mesmo, espelhado
        r = analisar(SEMANA[:ate], sinal * (MEDIA[:ate] - 50), 0.05)
        assert r["tipo"] == tipo
        assert [r["virada"], *r["inicio"]] == pytest.approx([virada, *faixa], abs=1)
        if datas is None:
            assert "janela" not in r
        else:
            assert [r["janela"][0], r["centro"], r["janela"][1]] == pytest.approx(datas, abs=1)


@pytest.mark.parametrize("ate,datas", [(37, (37, 40, 62)), (40, (40, 40, 44))])
def test_b1_contra_o_lsc(ate, datas):
    r = analisar(SEMANA[:ate], MEDIA[:ate] - 50, 0.02346)
    assert [r["janela"][0], r["centro"], r["janela"][1]] == pytest.approx(datas, abs=1)


def base_b1(ate=40, sinal=1):
    d = dados_limpos()
    d["verificacoes"] = [[INICIO + timedelta(days=7 * i), "PQ-01", "BP-50", j + 1,
                          round(50 + sinal * (float(LEITURAS[j, i]) - 50), 2), "OP-01", None]
                         for i in range(ate) for j in range(3)]
    return ler(d)


@pytest.mark.parametrize("ate,esperada", [(34, "Estável"), (36, "Mudou, em confirmação"), (38, "Mudou, em confirmação"),
                                          (39, "Mudando aos poucos"), (40, "Mudando aos poucos")])
def test_b1_situacao_no_aplicativo(ate, esperada):
    av = avaliar(base_b1(ate), "PQ-01", HOJE)
    assert av.situacao == esperada and (av.principal.previsao is not None) == (esperada == "Mudando aos poucos")


def test_deriva_para_baixo_e_o_espelho():
    a, b = (avaliar(base_b1(sinal=s), "PQ-01", HOJE).principal for s in (1, -1))
    assert (a.inicio, a.faixa_inicio) == (b.inicio, b.faixa_inicio)
    assert all(a.previsao[k] == b.previsao[k] for k in ("cedo", "centro", "tarde"))
    assert a.ultimo_erro == pytest.approx(-b.ultimo_erro)


def test_ajuste_no_meio_nao_mistura_trechos():
    """Estragar tudo que veio antes do ajuste não pode mudar nada do trecho de depois."""
    def depois(erro_antes):
        d = dados_limpos(erros=[erro_antes + 0.01 * ((i % 3) - 1) for i in range(30)]
                         + [0.01 * ((i % 3) - 1) for i in range(14)])
        d["eventos"].append([INICIO + timedelta(days=7 * 29 + 3), "PQ-01", "ajuste", None])
        return avaliar(ler(d), "PQ-01", HOJE).principal
    a, b = depois(0.0), depois(0.3)
    assert len(a.atual.pontos) == len(b.atual.pontos) == 14
    assert (a.atual.carta.centro, a.atual.carta.lsc, a.situacao) == (b.atual.carta.centro, b.atual.carta.lsc, b.situacao)
    assert b.trechos[0].carta.centro == pytest.approx(0.3, abs=0.001)


@pytest.mark.parametrize("tipo,trechos", [("ajuste", 2), ("reparo", 2), ("troca", 2), ("calibração", 1), ("queda", 1)])
def test_so_ajuste_reparo_e_troca_comecam_trecho(tipo, trechos):
    d = dados_limpos()
    d["eventos"].append([date(2026, 2, 20), "PQ-01", tipo, None])
    assert len(avaliar(ler(d), "PQ-01", HOJE).principal.trechos) == trechos


def test_ajustado_e_ainda_sem_verificacao():
    d = dados_limpos(erros=[0.2] * 15)
    d["eventos"].append([date(2026, 12, 1), "PQ-01", "ajuste", None])
    av = avaliar(ler(d), "PQ-01", HOJE)
    assert av.situacao == "Poucos dados" and "depois do último ajuste" in av.avisos[0]


def test_alerta_se_encerra_depois_de_9_limpas():
    onda = [0.01 * ((i % 3) - 1) for i in range(60)]
    onda[30] = 0.045
    assert avaliar(ler(dados_limpos(erros=onda[:39])), "PQ-01", HOJE).principal.atual.alerta == 30
    assert avaliar(ler(dados_limpos(erros=onda[:40])), "PQ-01", HOJE).situacao == "Estável"


def test_numero_de_leituras_variando_usa_individuais():
    d = dados_limpos()
    d["verificacoes"].pop()
    av = avaliar(ler(d), "PQ-01", HOJE)
    assert av.principal.atual.carta.tipo == "individuais sobre as médias" and "número de leituras" in av.avisos[0]


def test_medias_que_variam_mais_que_as_leituras_trocam_a_carta():
    av = avaliar(ler(dados_limpos(erros=[0.03 * ((i % 3) - 1) for i in range(25)])), "PQ-01", HOJE)
    assert av.principal.atual.carta.tipo == "individuais sobre as médias"


def test_voltar_no_tempo_nao_usa_dado_posterior():
    """Avaliar num dia antigo = avaliar uma base que termina naquele dia."""
    inteira = ler_planilha(DADOS / "exemplo_msa.xlsx", HOJE)
    for dia in [date(2026, 5, 1), date(2026, 9, 15), date(2026, 11, 20)]:
        cortada = ler_planilha(DADOS / "exemplo_msa.xlsx", dia)     # datas depois de 'dia' ficam fora
        for codigo in inteira.instrumentos.index:
            a, b = avaliar(inteira, codigo, dia), avaliar(cortada, codigo, dia)
            assert (a.situacao, a.proxima, a.vencida, a.avisos) == (b.situacao, b.proxima, b.vencida, b.avisos)
            assert len(a.eventos) == len(b.eventos)
            for p, q in zip(a.padroes, b.padroes, strict=True):
                assert (p.ultimo_erro, p.tipo, p.inicio, p.faixa_inicio, p.previsao) == (
                    q.ultimo_erro, q.tipo, q.inicio, q.faixa_inicio, q.previsao)
                assert p.trechos[-1].pontos.equals(q.trechos[-1].pontos)


def test_exemplo_contra_o_gabarito():
    """As diferenças conhecidas estão explicadas em docs/exemplo_x_gabarito.md."""
    base = ler_planilha(DADOS / "exemplo_msa.xlsx", HOJE)
    obtido = {c: avaliar(base, c, HOJE) for c in base.instrumentos.index}
    assert {c: a.situacao for c, a in obtido.items()} == {
        "PQ-01": "Mudando aos poucos", "MC-02": "Mudando aos poucos", "RC-01": "Mudando aos poucos",
        "BL-02": "Mudou de uma vez", "MN-01": "Mudou de uma vez", "TQ-01": "Repetindo pior",
        "PQ-02": "Estável", "MC-01": "Estável", "TM-02": "Estável", "PQ-03": "Poucos dados",
        "BL-01": "Repetindo pior",                   # alarme falso
        "TM-01": "Mudou, tipo indefinido"}           # alarme falso
    verdade = {i["codigo"]: i for i in json.loads((DADOS / "gabarito.json").read_text(encoding="utf-8"))["instrumentos"]}
    for codigo in ["PQ-01", "MC-02", "BL-02", "MN-01"]:
        campo = "data_dessa_verificacao" if codigo in ("PQ-01", "MC-02") else "primeira_verificacao_mudada"
        cedo, tarde = obtido[codigo].principal.faixa_inicio
        assert cedo.date() <= date.fromisoformat(verdade[codigo][campo]) <= tarde.date()
    for codigo in ["PQ-01", "MC-02"]:
        p = obtido[codigo].principal.previsao
        assert p["cedo"].date() <= date.fromisoformat(verdade[codigo]["data_em_que_passa_do_ema"]) <= p["tarde"].date()
