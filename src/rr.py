"""R&R cruzado (seção 6.6 do CLAUDE.md): quanto da variação medida vem do instrumento e do operador.

  repetitividade:    o mesmo operador mede a mesma peça e o valor muda -> instrumento
  reprodutibilidade: operadores diferentes acham valores diferentes     -> operador
  R&R:               as duas juntas
"""
import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats

from src import configuracao as cfg
from src.estabilidade import D4

# Constantes do método média-amplitude, por nº de repetições, operadores e peças
K1 = {2: 0.8862, 3: 0.5908}
K2 = {2: 0.7071, 3: 0.5231}
K3 = {2: 0.7071, 3: 0.5231, 4: 0.4467, 5: 0.4030, 6: 0.3742, 7: 0.3534, 8: 0.3375, 9: 0.3249, 10: 0.3146}


@dataclass
class Componentes:
    """Desvios-padrão de cada fonte de variação."""
    repetitividade: float
    reprodutibilidade: float
    peca: float

    @property
    def rr(self):
        return math.hypot(self.repetitividade, self.reprodutibilidade)

    @property
    def total(self):
        return math.hypot(self.rr, self.peca)

    def variacao_do_estudo(self, desvio):          # % da variação do estudo: compara desvios
        return 100 * desvio / self.total

    def contribuicao(self, desvio):                # % de contribuição: compara variâncias. NÃO é "% de R&R"
        return 100 * desvio ** 2 / self.total ** 2

    @property
    def ndc(self):
        """Quantos grupos de peças o sistema consegue separar. None = sem erro de medição visível."""
        return None if self.rr == 0 else int(1.41 * self.peca / self.rr)


@dataclass
class EstudoRR:
    estudo: str
    instrumento: str
    data: pd.Timestamp
    dados: pd.DataFrame
    motivos: list = field(default_factory=list)    # por que não foi calculado
    avisos: list = field(default_factory=list)
    anova: pd.DataFrame | None = None
    p_interacao: float | None = None
    com_interacao: bool = False
    principal: Componentes | None = None           # ANOVA
    media_amplitude: Componentes | None = None     # só comparação
    tolerancia: float | None = None
    lsc_amplitude: float | None = None

    @property
    def percentual(self):
        return self.principal.variacao_do_estudo(self.principal.rr)

    @property
    def percentual_tolerancia(self):
        return 100 * 6 * self.principal.rr / self.tolerancia if self.tolerancia else None

    @property
    def veredito(self):
        if self.principal is None:
            return "Sem resultado"
        if self.percentual < cfg.RR_BOM:
            return "Aceitável"
        return "Depende do uso" if self.percentual <= cfg.RR_LIMITE else "Não aceitável"


def ordem_natural(rotulos):
    """1, 2, 10 em vez de 1, 10, 2."""
    return sorted(set(rotulos), key=lambda r: (0, float(r), "") if r.replace(".", "", 1).isdigit() else (1, 0.0, r))


def montar_cubo(dados):
    """Organiza em peça x operador x repetição. Devolve o cubo e a lista do que falta."""
    pecas, operadores = ordem_natural(dados["peca"]), ordem_natural(dados["operador"])
    grupos = {k: g["valor"].to_numpy(float) for k, g in dados.sort_values("repeticao").groupby(["peca", "operador"])}
    repeticoes = sorted(set(dados["repeticao"]))
    existentes = set(zip(dados["peca"], dados["operador"], dados["repeticao"]))
    faltam = [f"peça {p}, {o}, repetição {r:g}" for p in pecas for o in operadores for r in repeticoes
              if (p, o, r) not in existentes]
    if faltam:
        return None, faltam, pecas, operadores
    return np.array([[grupos[p, o] for o in operadores] for p in pecas]), [], pecas, operadores


def calcular_anova(cubo):
    """Tabela ANOVA com interação: soma de quadrados, graus de liberdade, quadrado médio, F e p."""
    p, o, r = cubo.shape
    geral, media_p, media_o, celula = cubo.mean(), cubo.mean((1, 2)), cubo.mean((0, 2)), cubo.mean(2)
    sq = {"peça": o * r * ((media_p - geral) ** 2).sum(), "operador": p * r * ((media_o - geral) ** 2).sum(),
          "peça × operador": r * ((celula - media_p[:, None] - media_o[None, :] + geral) ** 2).sum(),
          "repetitividade": ((cubo - celula[:, :, None]) ** 2).sum()}
    gl = {"peça": p - 1, "operador": o - 1, "peça × operador": (p - 1) * (o - 1), "repetitividade": p * o * (r - 1)}
    return montar_tabela(sq, gl, {"peça": "peça × operador", "operador": "peça × operador",
                                  "peça × operador": "repetitividade"})


def montar_tabela(sq, gl, divisor):
    """divisor diz contra qual quadrado médio cada fonte é comparada no teste F."""
    tabela = pd.DataFrame({"SQ": sq, "GL": gl}, dtype=float)
    tabela["QM"] = tabela["SQ"] / tabela["GL"]
    tabela["F"] = tabela["p"] = np.nan
    for fonte, base in divisor.items():
        qm, qm_base = tabela.loc[fonte, "QM"], tabela.loc[base, "QM"]
        if qm_base > 0:
            f = qm / qm_base
            tabela.loc[fonte, ["F", "p"]] = f, stats.f.sf(f, gl[fonte], gl[base])
        else:                                       # nenhuma variação para comparar
            tabela.loc[fonte, "p"] = 0.0 if qm > 0 else 1.0
    return tabela


def juntar_interacao(anova):
    """Interação sem importância: soma ao erro e refaz os testes."""
    sq, gl = anova["SQ"].to_dict(), anova["GL"].to_dict()
    nome = "peça × operador"
    sq["repetitividade"] += sq.pop(nome)
    gl["repetitividade"] += gl.pop(nome)
    return montar_tabela(sq, gl, {"peça": "repetitividade", "operador": "repetitividade"})


def componentes_anova(anova, formato, com_interacao):
    """Dos quadrados médios para os desvios. Variância negativa vira zero, com nota."""
    p, o, r = formato
    qm = anova["QM"]
    base = qm["peça × operador"] if com_interacao else qm["repetitividade"]
    variancias = {"operador": (qm["operador"] - base) / (p * r), "peça": (qm["peça"] - base) / (o * r),
                  "interação": (base - qm["repetitividade"]) / r if com_interacao else 0.0}
    negativas = [nome for nome, v in variancias.items() if v < 0]
    v = {nome: max(0.0, valor) for nome, valor in variancias.items()}
    return Componentes(math.sqrt(qm["repetitividade"]), math.sqrt(v["operador"] + v["interação"]),
                       math.sqrt(v["peça"])), negativas


def calcular_media_amplitude(cubo):
    p, o, r = cubo.shape
    if r not in K1 or o not in K2 or p not in K3:
        return None
    repetitividade = np.ptp(cubo, axis=2).mean() * K1[r]
    entre_operadores = np.ptp(cubo.mean((0, 2))) * K2[o]
    reprodutibilidade = math.sqrt(max(0.0, entre_operadores ** 2 - repetitividade ** 2 / (p * r)))
    return Componentes(repetitividade, reprodutibilidade, np.ptp(cubo.mean((1, 2))) * K3[p])


def analisar_rr(dados, motivos=()):
    """Um estudo inteiro. Se algo impede a conta, devolve os motivos e nenhum número."""
    primeiro = dados.iloc[0]
    est = EstudoRR(primeiro["estudo"], primeiro["instrumento"], dados["data"].max(), dados, list(motivos))
    est.tolerancia = None if pd.isna(primeiro["tolerancia"]) else float(primeiro["tolerancia"])
    cubo, faltam, pecas, operadores = montar_cubo(dados)
    if faltam:
        resto = f" e mais {len(faltam) - 8}" if len(faltam) > 8 else ""
        est.motivos.append(f"faltam {len(faltam)} leituras: " + "; ".join(faltam[:8]) + resto)
    if est.motivos:
        return est
    p, o, r = cubo.shape
    if min(p, o, r) < 2:
        est.motivos.append(f"o estudo tem {p} peça(s), {o} operador(es) e {r} repetição(ões); são precisos pelo menos 2 de cada")
        return est
    if np.ptp(cubo) == 0:
        est.motivos.append("todas as leituras são iguais: a resolução pode ser insuficiente")
        return est
    if p < 10:
        est.avisos.append(f"O estudo tem {p} peças; o recomendado são 10 ou mais.")

    completa = calcular_anova(cubo)
    est.p_interacao = float(completa.loc["peça × operador", "p"])
    est.com_interacao = est.p_interacao <= cfg.ALFA_INTERACAO
    est.anova = completa if est.com_interacao else juntar_interacao(completa)
    est.principal, negativas = componentes_anova(est.anova, cubo.shape, est.com_interacao)
    if est.principal.total == 0:
        est.principal = None
        est.motivos.append("não há variação para analisar")
        return est
    est.media_amplitude = calcular_media_amplitude(cubo)
    if r in D4:
        est.lsc_amplitude = D4[r] * np.ptp(cubo, axis=2).mean()
    if est.com_interacao:
        est.avisos.append("Os operadores medem certas peças de modo diferente (interação entre peça e operador).")
    if negativas:
        est.avisos.append(f"A variação calculada para {' e '.join(negativas)} deu negativa e foi tratada como zero: "
                          "ela é pequena demais para aparecer neste estudo.")
    if est.principal.ndc is not None and est.principal.ndc < cfg.NDC_MINIMO:
        est.avisos.append(f"O sistema separa só {est.principal.ndc} grupos de peças (ndc); o recomendado são "
                          f"{cfg.NDC_MINIMO} ou mais. As peças do estudo podem ser parecidas demais, ou o erro é grande.")
    return est


def analisar_todos_rr(base):
    return {nome: analisar_rr(dados, base.estudos_bloqueados.get(("estudo_rr", nome), []))
            for nome, dados in base.rr.groupby("estudo")}
