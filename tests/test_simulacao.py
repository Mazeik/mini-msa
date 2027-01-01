"""Fase 2: simulações com semente fixa. Cada série tem 3 leituras por verificação e muda após a 35ª."""
import numpy as np
import pytest

from src.estabilidade import calcular_carta
from src.mudanca import analisar

SERIES, EMA = 600, 8.0        # EMA em desvios do erro médio


def simular(semente, ritmo=0.0, salto=0.0, n=120):
    """Devolve, para cada série, a análise feita na 3ª verificação depois do primeiro alerta."""
    sorteio, x, analises = np.random.default_rng(semente), np.arange(1, n + 1), []
    nivel = np.where(x > 35, ritmo * (x - 35) + salto, 0.0)
    for _ in range(SERIES):
        leituras = nivel[:, None] + sorteio.normal(0, np.sqrt(3), (n, 3))     # a média tem desvio 1
        erro = leituras.mean(axis=1)
        c = calcular_carta(erro, np.ptp(leituras, axis=1), np.full(n, 3))
        alertas = np.flatnonzero((c.fora | c.sequencia) & (x > 35))
        if len(alertas) and alertas[0] + 3 < n:
            fim = alertas[0] + 4
            analises.append(analisar(x[:fim], erro[:fim], EMA))
    return analises


@pytest.mark.parametrize("ritmo", [0.1, 0.2])
def test_janela_da_previsao_cobre_a_data_verdadeira(ritmo):
    verdade = 35 + EMA / ritmo
    previsoes = [r["janela"] for r in simular(1, ritmo=ritmo) if r["tipo"] == "deriva"]
    acertos = [(cedo is None or cedo <= verdade + 1) and (tarde is None or tarde >= verdade) and cedo is not None
               for cedo, tarde in previsoes]
    print(f"ritmo {ritmo}: {len(previsoes)} previsões, {np.mean(acertos):.1%} cobrem a data")
    assert len(previsoes) > 50 and np.mean(acertos) >= 0.85


@pytest.mark.parametrize("salto", [2.5, 4, 6])
def test_salto_quase_nunca_e_chamado_de_deriva(salto):
    tipos = [r["tipo"] for r in simular(2, salto=salto)]
    print(f"salto {salto}: {tipos.count('deriva') / len(tipos):.1%} chamados de deriva")
    assert len(tipos) > 500 and tipos.count("deriva") / len(tipos) <= 0.15


def test_alarme_falso_em_um_ano():
    sorteio, falsos, total = np.random.default_rng(3), 0, 5000
    for _ in range(total):
        leituras = sorteio.normal(0, np.sqrt(3), (77, 3))
        c = calcular_carta(leituras.mean(axis=1), np.ptp(leituras, axis=1), np.full(77, 3))
        falsos += bool((c.fora | c.sequencia | c.repete_pior)[25:].any())
    print(f"alarme falso: {falsos / total:.1%}")
    assert 0.45 <= falsos / total <= 0.57
