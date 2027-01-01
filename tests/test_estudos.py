"""Fases 4 e 5: números de referência, conferência com o statsmodels e casos difíceis."""
import json
from datetime import date
from pathlib import Path

import numpy as np
import pytest
import statsmodels.api as sm
from statsmodels.formula.api import ols

from src.entrada import ler_planilha
from src.rr import analisar_rr, analisar_todos_rr, calcular_anova, componentes_anova, montar_cubo
from src.tendencia import analisar_linearidade, analisar_todas_linearidades
from tests.apoio import HOJE, dados_limpos, ler, motivos
from tests.referencia import estudos

DADOS = Path(__file__).resolve().parents[1] / "dados"


def conferir(c, esperado, pct, contribuicao, ndc):
    assert [c.repetitividade, c.reprodutibilidade, c.rr, c.peca, c.total] == pytest.approx(esperado, abs=1e-4)
    assert c.variacao_do_estudo(c.rr) == pytest.approx(pct, abs=0.005)
    assert c.contribuicao(c.rr) == pytest.approx(contribuicao, abs=0.005)
    assert c.ndc == ndc


def test_b2_anova_resultado_principal():
    e = analisar_rr(estudos.rr())
    conferir(e.principal, [0.19993, 0.22684, 0.30237, 1.04233, 1.08530], 27.86, 7.76, 4)
    assert not e.com_interacao and e.p_interacao == pytest.approx(0.974, abs=5e-4)
    assert e.percentual_tolerancia == pytest.approx(22.68, abs=0.005) and e.veredito == "Depende do uso"
    assert any("4 grupos" in a for a in e.avisos)


def test_b2_anova_com_interacao():
    cubo = montar_cubo(estudos.rr())[0]
    tabela = calcular_anova(cubo)
    assert tabela.loc["peça × operador", "F"] == pytest.approx(0.434, abs=5e-4)
    # A referência com interação mantém a variância negativa da interação como zero
    conferir(componentes_anova(tabela, cubo.shape, True)[0], [0.21443, 0.22830, 0.31322, 1.04339, 1.08939], 28.75, 8.27, 4)


def test_b2_media_amplitude():
    conferir(analisar_rr(estudos.rr()).media_amplitude, [0.20186, 0.22967, 0.30577, 1.10460, 1.14613], 26.68, 7.12, 5)


def com_interacao_forte():
    d, sorteio = estudos.rr(), np.random.default_rng(7)
    extra = {(p, o): sorteio.normal(0, 1) for p in set(d["peca"]) for o in "ABC"}
    return d.assign(valor=[v + extra[p, o] for v, p, o in zip(d["valor"], d["peca"], d["operador"])])


@pytest.mark.parametrize("dados,formula", [(estudos.rr(), "valor ~ C(peca) + C(operador)"),
                                           (com_interacao_forte(), "valor ~ C(peca) * C(operador)")])
def test_tabela_anova_bate_com_o_statsmodels(dados, formula):
    nossa = analisar_rr(dados).anova
    deles = sm.stats.anova_lm(ols(formula, dados).fit())
    nomes = {"peça": "C(peca)", "operador": "C(operador)", "peça × operador": "C(peca):C(operador)", "repetitividade": "Residual"}
    assert [nomes[n] for n in nossa.index] == [n for n in deles.index]
    for fonte in nossa.index:
        assert nossa.loc[fonte, "SQ"] == pytest.approx(deles.loc[nomes[fonte], "sum_sq"])
        assert nossa.loc[fonte, "GL"] == deles.loc[nomes[fonte], "df"]
    ultima = nossa.index[-2]                        # mesma comparação (contra a repetitividade) nos dois
    assert nossa.loc[ultima, "p"] == pytest.approx(deles.loc[nomes[ultima], "PR(>F)"])


def test_interacao_forte_e_mantida_com_aviso():
    e = analisar_rr(com_interacao_forte())
    assert e.com_interacao and "peça × operador" in e.anova.index and "modo diferente" in " ".join(e.avisos)


def test_componente_negativo_vira_zero_com_nota():
    d, sorteio = estudos.rr(), np.random.default_rng(1)
    real = d["peca"].astype(float)
    d = d.assign(valor=real + sorteio.normal(0, 0.5, len(d)))
    d["valor"] -= d.groupby("operador")["valor"].transform("mean")      # operadores idênticos
    e = analisar_rr(d)
    assert e.principal.reprodutibilidade == 0 and "negativa" in " ".join(e.avisos)


def test_estudo_desbalanceado_diz_o_que_falta():
    d = estudos.rr()
    e = analisar_rr(d[~((d["peca"] == "3") & (d["operador"] == "B") & (d["repeticao"] == 2))])
    assert e.principal is None and "peça 3, B, repetição 2" in e.motivos[0] and e.veredito == "Sem resultado"


@pytest.mark.parametrize("filtro", ["operador == 'A'", "repeticao == 1", "peca == '1'"])
def test_menos_de_dois_nao_calcula(filtro):
    e = analisar_rr(estudos.rr().query(filtro))
    assert e.principal is None and "pelo menos 2" in e.motivos[0]


def test_menos_de_dez_pecas_avisa():
    e = analisar_rr(estudos.rr().query("peca in ['1', '2', '3', '4', '5']"))
    assert e.principal is not None and "5 peças" in e.avisos[0]


def test_b3_linearidade():
    dados, referencias = estudos.linearidade()
    e = analisar_linearidade(dados, referencias, 1.0)
    assert [e.inclinacao, e.intercepto, e.r2, e.desvio_residuos] == pytest.approx(
        [-0.13167, 0.73667, 0.714, 0.23954], abs=5e-4)
    assert list(e.tendencias["erro"]) == pytest.approx([0.4917, 0.1250, 0.0250, -0.2917, -0.6167], abs=1e-4)
    assert e.muda_com_tamanho and e.veredito == "Dentro do permitido"
    # Outro caminho para a reta, a faixa de 95% e o teste t
    conta = sm.OLS(dados["valor"] - dados["padrao"].map(referencias), sm.add_constant(dados["padrao"].map(referencias))).fit()
    assert e.p_inclinacao == pytest.approx(conta.pvalues.iloc[1])
    faixa = conta.get_prediction([[1, 2], [1, 10]]).conf_int()
    assert e.reta[["baixo", "alto"]].iloc[[0, -1]].to_numpy() == pytest.approx(faixa)


@pytest.mark.parametrize("ema,esperado", [(0.5, "Fora do permitido"), (0.65, "Perto do limite"),
                                          (1.0, "Dentro do permitido"), (None, "Sem EMA para comparar")])
def test_vereditos_da_tendencia(ema, esperado):
    dados, referencias = estudos.linearidade()
    assert analisar_linearidade(dados, referencias, ema).veredito == esperado


def test_poucos_padroes_avisa_e_nao_forca_a_reta():
    dados, referencias = estudos.linearidade()
    quatro = analisar_linearidade(dados[dados["padrao"] != "P2"], referencias, 1.0)
    dois = analisar_linearidade(dados[dados["padrao"].isin(["P2", "P4"])], referencias, 1.0)
    assert "4 padrão" in quatro.avisos[0] and quatro.reta is not None
    assert "2 padrão" in dois.avisos[0] and dois.reta is None


def test_exemplo_contra_o_gabarito():
    base = ler_planilha(DADOS / "exemplo_msa.xlsx", HOJE)
    verdade = json.loads((DADOS / "gabarito.json").read_text(encoding="utf-8"))
    e = analisar_todos_rr(base)["RR-01"]
    assert e.principal.repetitividade == pytest.approx(verdade["rr"]["desvio_repetitividade"], rel=0.15)
    assert not e.com_interacao and e.veredito == "Depende do uso"
    lin = analisar_todas_linearidades(base)["LIN-01"]
    assert lin.inclinacao == pytest.approx(verdade["linearidade"]["inclinacao"], abs=8e-5) and lin.muda_com_tamanho


# --- conferência das duas abas ----------------------------------------------
def com_estudos():
    d = dados_limpos()
    d["padroes"] += [[f"BP-{r}", f"Bloco {r}", r, "mm", 0.0005, date(2027, 12, 31)] for r in (10, 30, 70, 90)]
    d["estudo_rr"] = [["RR-01", date(2026, 11, 10), "PQ-01", p, o, r, round(25 + p / 10 + 0.01 * ((p + r + i) % 3), 3), 0.6]
                      for p in range(1, 11) for i, o in enumerate(["OP-01", "OP-02"]) for r in (1, 2)]
    d["estudo_linearidade"] = [["LIN-01", date(2026, 11, 17), "PQ-01", f"BP-{x}", i, x + 0.01 * (i % 3)]
                               for x in (10, 30, 50, 70, 90) for i in range(1, 7)]
    return d


def test_estudos_limpos():
    base = ler(com_estudos())
    assert base.problemas.empty and analisar_todos_rr(base)["RR-01"].principal
    assert analisar_todas_linearidades(base)["LIN-01"].veredito == "Dentro do permitido"


def rr_de(d):
    base = ler(d)
    return base, analisar_todos_rr(base)["RR-01"]


@pytest.mark.parametrize("coluna,valor", [(1, None), (1, "ontem"), (2, None), (2, "XX"), (3, None), (4, None),
                                          (5, None), (5, "um"), (6, None), (6, "ok")])
def test_rr_linha_ruim_sai_e_o_estudo_diz_o_que_falta(coluna, valor):
    d = com_estudos()
    d["estudo_rr"][0][coluna] = valor
    base, e = rr_de(d)
    assert len(base.rr) == 39 and len(base.problemas) == 1 and "faltam 1 leituras" in e.motivos[0]


@pytest.mark.parametrize("coluna,valor", [(0, "rr-01 "), (2, "pq01"), (3, "1 "), (4, "op-01")])
def test_rr_outra_grafia(coluna, valor):
    d = com_estudos()
    d["estudo_rr"][0][coluna] = valor
    assert rr_de(d)[1].principal is not None


def test_rr_repetida_igual_e_diferente():
    d = com_estudos()
    d["estudo_rr"].append(list(d["estudo_rr"][0]))
    base, e = rr_de(d)
    assert e.principal and "leitura repetida" in motivos(base)
    d["estudo_rr"][-1][6] = 25.9
    base, e = rr_de(d)
    assert e.principal is None and "dados diferentes" in e.motivos[0]


def test_rr_valor_fora_da_faixa_ou_dois_instrumentos_bloqueiam():
    d = com_estudos()
    d["estudo_rr"][0][6] = 251
    assert "fora da faixa" in rr_de(d)[1].motivos[0]
    d = com_estudos()
    d["instrumentos"].append(["PQ-02", *d["instrumentos"][0][1:]])
    d["estudo_rr"][0][2] = "PQ-02"
    base, e = rr_de(d)
    assert "mais de um instrumento" in e.motivos[0] and "mais de um instrumento" in motivos(base)


@pytest.mark.parametrize("valores", [(0,), ("larga",), (0.6, 0.5), (0.6, None)])
def test_rr_tolerancia_ruim_nao_e_usada(valores):
    d = com_estudos()
    for i, linha in enumerate(d["estudo_rr"]):
        linha[7] = valores[i % len(valores)]
    base, e = rr_de(d)
    assert e.principal and e.percentual_tolerancia is None and "tolerância" in motivos(base)


def test_rr_sem_tolerancia_nao_e_problema():
    d = com_estudos()
    for linha in d["estudo_rr"]:
        linha[7] = None
    base, e = rr_de(d)
    assert base.problemas.empty and e.percentual_tolerancia is None


@pytest.mark.parametrize("coluna,valor", [(1, None), (3, "XX"), (4, None), (5, "ok"), (5, None)])
def test_linearidade_linha_ruim_sai(coluna, valor):
    d = com_estudos()
    d["estudo_linearidade"][0][coluna] = valor
    base = ler(d)
    assert len(base.linearidade) == 29 and len(base.problemas) == 1


def test_linearidade_suspeito_e_unidade_bloqueiam():
    d = com_estudos()
    d["estudo_linearidade"][0][5] = 100.1            # 10,01 digitado errado
    assert analisar_todas_linearidades(ler(d))["LIN-01"].veredito == "Sem resultado"
    d = com_estudos()
    d["padroes"][1][3] = "cm"
    assert "unidade" in analisar_todas_linearidades(ler(d))["LIN-01"].motivos[0]


def test_linearidade_padrao_vencido_avisa():
    d = com_estudos()
    d["padroes"][1][5] = date(2026, 1, 1)
    assert "padrão vencido" in motivos(ler(d))
