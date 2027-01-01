"""Tendência e linearidade (seção 6.7 do CLAUDE.md).

  tendência:   em média, quanto o instrumento erra em cada padrão
  linearidade: o erro muda conforme o tamanho do que se mede?
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats

MINIMO_PADROES = 5
CONFIANCA = 0.95


@dataclass
class EstudoLinearidade:
    estudo: str
    instrumento: str
    data: pd.Timestamp
    dados: pd.DataFrame                            # referencia e erro de cada leitura
    ema: float | None
    tendencias: pd.DataFrame                       # um padrão por linha
    motivos: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    inclinacao: float | None = None
    intercepto: float | None = None
    r2: float | None = None
    desvio_residuos: float | None = None
    p_inclinacao: float | None = None
    reta: pd.DataFrame | None = None               # referencia, erro, baixo, alto

    @property
    def muda_com_tamanho(self):
        return self.p_inclinacao is not None and self.p_inclinacao < 1 - CONFIANCA

    @property
    def veredito(self):
        """Compara o erro médio de cada padrão, com a sua incerteza, ao erro permitido."""
        if self.motivos:
            return "Sem resultado"
        if self.ema is None:
            return "Sem EMA para comparar"
        t = self.tendencias
        if (t["erro"].abs() > self.ema).any():
            return "Fora do permitido"
        if t["baixo"].isna().any():
            return "Poucas leituras para concluir"
        alcance = t[["baixo", "alto"]].abs().max(axis=1)
        return "Perto do limite" if (alcance > self.ema).any() else "Dentro do permitido"


def calcular_tendencia(erros):
    """Erro médio, intervalo de 95% e teste t contra zero."""
    erros = np.asarray(erros, float)
    n, media = len(erros), erros.mean()
    linha = dict(leituras=n, erro=media, baixo=np.nan, alto=np.nan, p=np.nan)
    if n >= 2:
        erro_padrao = erros.std(ddof=1) / np.sqrt(n)
        meia = stats.t.ppf((1 + CONFIANCA) / 2, n - 1) * erro_padrao
        linha.update(baixo=media - meia, alto=media + meia)
        if erro_padrao > 1e-12:
            linha["p"] = 2 * stats.t.sf(abs(media) / erro_padrao, n - 1)
        else:                                       # todas iguais: ou é zero, ou com certeza não é
            linha["p"] = 1.0 if abs(media) < 1e-12 else 0.0
    return linha


def ajustar_reta(est):
    x, y = est.dados["referencia"].to_numpy(float), est.dados["erro"].to_numpy(float)
    n, sxx = len(x), ((x - x.mean()) ** 2).sum()
    est.inclinacao = float(((x - x.mean()) * (y - y.mean())).sum() / sxx)
    est.intercepto = float(y.mean() - est.inclinacao * x.mean())
    sq_residuos = float(((y - est.intercepto - est.inclinacao * x) ** 2).sum())
    sq_total = float(((y - y.mean()) ** 2).sum())
    est.r2 = 1 - sq_residuos / sq_total if sq_total > 1e-20 else None
    est.desvio_residuos = float(np.sqrt(sq_residuos / (n - 2)))
    erro_inclinacao = est.desvio_residuos / np.sqrt(sxx)
    if erro_inclinacao > 1e-15:
        est.p_inclinacao = float(2 * stats.t.sf(abs(est.inclinacao) / erro_inclinacao, n - 2))
    else:
        est.p_inclinacao = 1.0 if abs(est.inclinacao) < 1e-15 else 0.0
    pontos = np.linspace(x.min(), x.max(), 60)
    centro = est.intercepto + est.inclinacao * pontos
    meia = stats.t.ppf((1 + CONFIANCA) / 2, n - 2) * est.desvio_residuos * np.sqrt(1 / n + (pontos - x.mean()) ** 2 / sxx)
    est.reta = pd.DataFrame({"referencia": pontos, "erro": centro, "baixo": centro - meia, "alto": centro + meia})


def analisar_linearidade(dados, referencias, ema, motivos=()):
    """referencias: valor de referência por código de padrão."""
    primeiro = dados.iloc[0]
    dados = dados.assign(referencia=dados["padrao"].map(referencias).astype(float))
    dados["erro"] = dados["valor"].astype(float) - dados["referencia"]
    linhas = [dict(padrao=p, referencia=g["referencia"].iloc[0], **calcular_tendencia(g["erro"]))
              for p, g in dados.groupby("padrao")]
    tendencias = pd.DataFrame(linhas).sort_values("referencia").reset_index(drop=True)
    est = EstudoLinearidade(primeiro["estudo"], primeiro["instrumento"], dados["data"].max(), dados, ema, tendencias,
                            list(motivos))
    if est.motivos:
        return est
    n = tendencias["referencia"].nunique()
    if n < MINIMO_PADROES:
        est.avisos.append(f"O estudo tem {n} padrão(ões); são precisos {MINIMO_PADROES} ou mais, do começo ao fim da faixa, "
                          "para avaliar bem a linearidade.")
    if n >= 3 and len(dados) > 3:                  # com 2 padrões a reta passa por eles de qualquer jeito
        ajustar_reta(est)
    if ema is None:
        est.avisos.append("Sem EMA (erro máximo permitido) cadastrado: não dá para dizer se o erro é relevante.")
    return est


def analisar_todas_linearidades(base):
    resultado = {}
    for nome, dados in base.linearidade.groupby("estudo"):
        ema = base.instrumentos.loc[dados["instrumento"].iloc[0], "ema"]
        resultado[nome] = analisar_linearidade(dados, base.padroes["valor_referencia"], None if pd.isna(ema) else float(ema),
                                               base.estudos_bloqueados.get(("estudo_linearidade", nome), []))
    return resultado
