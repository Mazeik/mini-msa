"""Gráficos do Histórico (seção 7.2). Recebem o resultado pronto e só desenham."""
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.textos import casas_exatas, data_br, num
from src.uso import ATENCAO, NAO_USE, PODE

TEXTO, DADOS, ALERTA, FORA, LINHA, FUNDO = "#15212b", "#1f4e6b", "#a96a00", "#b3261e", "#c9d0d3", "#f2f3f0"
CINZA = "#55636d"
COR_USO = {NAO_USE: FORA, ATENCAO: ALERTA, PODE: DADOS}
FONTE = "IBM Plex Sans, Segoe UI, sans-serif"


MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def marcas_de_mes(inicio, fim):
    """Marcas do eixo em português (jan/26), no máximo umas 8 para não amontoar."""
    meses = pd.date_range(inicio, fim, freq="MS")
    meses = meses[::max(1, math.ceil(len(meses) / 8))]
    return list(meses), [f"{MESES[m.month - 1]}/{m:%y}" for m in meses]


def figura(altura, titulo_y, x_fim, x_inicio):
    fig = go.Figure()
    fig.update_layout(height=altura, margin=dict(l=10, r=95, t=34, b=50), paper_bgcolor=FUNDO, plot_bgcolor=FUNDO,
                      font=dict(family=FONTE, color=TEXTO, size=13), showlegend=False, hovermode="closest",
                      separators=",.", hoverlabel=dict(bgcolor="white", font=dict(family=FONTE, color=TEXTO)))
    fig.update_xaxes(range=[x_inicio, x_fim], showgrid=False, linecolor=LINHA, ticks="outside", tickcolor=LINHA,
                     hoverformat="%d/%m/%Y", title="dia da verificação")
    marcas, nomes = marcas_de_mes(x_inicio, x_fim)
    if len(marcas) > 1:                            # histórico curto demais: o Plotly escolhe as marcas
        fig.update_xaxes(tickvals=marcas, ticktext=nomes)
    else:
        fig.update_xaxes(tickformat="%d/%m/%Y")
    fig.update_yaxes(title=titulo_y, gridcolor="#e1e5e3", zeroline=False, automargin=True)
    return fig


def limites_x(av, p):
    """Do primeiro ao último dia, com espaço para a janela da previsão (no máximo 1 ano à frente)."""
    inicio, fim = p.trechos[0].pontos["data"].iloc[0], p.trechos[-1].pontos["data"].iloc[-1]
    folga = max((fim - inicio) * 0.03, pd.Timedelta(days=5))
    if p.previsao and p.previsao["cedo"] is not None and av.situacao != "Em conferência":
        alvo = p.previsao["tarde"] or p.previsao["cedo"] + pd.Timedelta(days=60)
        fim = max(fim, min(alvo, fim + pd.Timedelta(days=365)))
    return inicio - folga, fim + folga


def linha_h(fig, x0, x1, y, texto, cor, tracejado, largura, lado="direita"):
    fig.add_shape(type="line", x0=x0, x1=x1, y0=y, y1=y, line=dict(color=cor, dash=tracejado, width=largura), layer="below")
    if texto:
        direita = lado == "direita"
        fig.add_annotation(x=1 if direita else 0, xref="paper", y=y, text=texto, showarrow=False,
                           xanchor="left", yanchor="middle" if direita else "bottom",
                           xshift=6, font=dict(size=12, color=cor))


def marcar_eventos(fig, eventos, x0, x1, com_nome=True):
    for e in eventos.itertuples():
        if x0 <= e.data <= x1:
            fig.add_vline(x=e.data, line=dict(color=CINZA, width=1, dash="dot"))
            if com_nome:
                fig.add_annotation(x=e.data, y=1, yref="paper", text=e.tipo, showarrow=False, yanchor="bottom",
                                   font=dict(size=12, color=CINZA))


def carta_medias(av, p, unidade, casas):
    x0, x1 = limites_x(av, p)
    conclui = av.situacao != "Em conferência"        # sem conclusão: só os pontos e o permitido
    fig = figura(430, f"erro médio ({unidade})", x1, x0)
    for trecho in p.trechos:
        pts, carta = trecho.pontos, trecho.carta
        a, b = pts["data"].iloc[0], pts["data"].iloc[-1]
        ultimo = trecho is p.trechos[-1]
        if carta.centro is not None and conclui:
            fim = x1 if ultimo else b
            for y, nome, traco in [(carta.centro, "", "solid"), (carta.lsc, "normal: máx.", "dash"), (carta.lic, "normal: mín.", "dash")]:
                linha_h(fig, a, fim, y, nome if ultimo else "", CINZA, traco, 1)
        # As regras violadas aparecem no balão e no formato do ponto, não só na cor
        regras = np.where(carta.fora, "fora do normal dele",
                          np.where(carta.sequencia, "9 ou mais seguidas do mesmo lado do centro", ""))
        if not conclui:
            regras = np.full(len(pts), "")
        balao = [f"Dia {data_br(d)}<br>erro médio {num(e, casas + 1, True)} {unidade}" + (f"<br>alerta: {r}" if r else "")
                 for d, e, r in zip(pts["data"], pts["erro"], regras)]
        marcado = regras != ""
        fig.add_trace(go.Scatter(
            x=pts["data"], y=pts["erro"], mode="lines+markers", text=balao, hovertemplate="%{text}<extra></extra>",
            line=dict(color=DADOS, width=1.5),
            marker=dict(size=np.where(marcado, 10, 7), color=np.where(marcado, ALERTA, DADOS),
                        symbol=np.where(marcado, "diamond", "circle"), line=dict(color=FUNDO, width=1))))
    if av.ema:
        for y, nome in [(av.ema, f"erro permitido: +{num(av.ema, casas_exatas(av.ema, casas))}"), (-av.ema, f"erro permitido: −{num(av.ema, casas_exatas(av.ema, casas))}")]:
            linha_h(fig, x0, x1, y, nome, FORA, "solid", 2.5, "esquerda")
    if conclui and p.atual is not None:
        # Uma linha só no começo provável. A dúvida sobre a data fica escrita embaixo da resposta.
        # No tipo indefinido não se marca nada: a data ainda não significa muita coisa.
        if p.tipo in ("deriva", "salto") and av.situacao != "Repetindo pior":
            antes = p.inicio if p.tipo == "deriva" else p.faixa_inicio[0] + (p.faixa_inicio[1] - p.faixa_inicio[0]) / 2
            texto = f"começou por volta de {data_br(p.inicio)}" if p.tipo == "deriva" else "mudou aqui"
            fig.add_vline(x=antes, line=dict(color=ALERTA, width=1.5))
            fig.add_annotation(x=antes, y=0.02, yref="paper", text=texto, showarrow=False, xanchor="right", xshift=-6,
                               yanchor="bottom", font=dict(size=13, color=ALERTA))
        if p.previsao and p.previsao["cedo"] is not None:
            desenhar_previsao(fig, p, av.ema, x1, av.data)
    marcar_eventos(fig, av.eventos, x0, x1)
    # Folga acima e abaixo, para os rótulos do EMA e da previsão não encostarem nos dados
    alturas = [e for trecho in p.trechos for e in trecho.pontos["erro"]] + ([av.ema, -av.ema] if av.ema else [])
    for trecho in p.trechos:
        alturas += [v for v in (trecho.carta.lsc, trecho.carta.lic) if v is not None]
    folga = 0.12 * (max(alturas) - min(alturas)) or 1
    fig.update_yaxes(range=[min(alturas) - folga, max(alturas) + folga])
    return fig


def desenhar_previsao(fig, p, ema, x1, hoje):
    """Reta projetada e a janela em que ela pode chegar ao permitido."""
    prev = p.previsao
    lado = ema if prev["ritmo"] > 0 else -ema
    chegada = min(prev["centro"] or x1, x1)
    dias = (chegada - prev["virada"]).days
    fig.add_trace(go.Scatter(x=[prev["virada"], chegada], y=[prev["nivel"], prev["nivel"] + prev["ritmo"] * dias],
                             mode="lines", line=dict(color=ALERTA, width=2, dash="dash"), hoverinfo="skip"))
    tarde = min(prev["tarde"] or x1, x1)
    fig.add_trace(go.Scatter(x=[prev["cedo"], tarde], y=[lado, lado], mode="lines", line=dict(color=ALERTA, width=9),
                             opacity=0.55, hoverinfo="skip"))
    fig.add_annotation(x=prev["cedo"], y=lado, text=f"{'pode ter passado' if prev['cedo'] <= hoje else 'pode passar'} a partir de {data_br(prev['cedo'])}", showarrow=True, ax=0,
                       ay=-20 if lado > 0 else 20, arrowcolor=ALERTA, arrowwidth=1, arrowhead=0, xanchor="center",
                       font=dict(size=12, color=ALERTA))


def carta_amplitude(av, p, unidade, casas):
    x0, x1 = limites_x(av, p)
    fig = figura(250, f"maior − menor ({unidade})", x1, x0)
    for trecho in p.trechos:
        pts, carta = trecho.pontos, trecho.carta
        ultimo = trecho is p.trechos[-1]
        if carta.lsc_amplitude is not None and av.situacao != "Em conferência":
            linha_h(fig, pts["data"].iloc[0], x1 if ultimo else pts["data"].iloc[-1], carta.lsc_amplitude,
                    "normal: máx." if ultimo else "", CINZA, "dash", 1)
        marcado = carta.repete_pior & (av.situacao != "Em conferência")
        balao = [f"Dia {data_br(d)}<br>leituras: {' | '.join(num(v, casas) for v in vs)}<br>"
                 f"maior − menor: {num(a, casas)} {unidade}" + ("<br>alerta: acima do normal" if m else "")
                 for d, vs, a, m in zip(pts["data"], pts["valores"], pts["amplitude"], marcado)]
        fig.add_trace(go.Scatter(
            x=pts["data"], y=pts["amplitude"], mode="markers", text=balao, hovertemplate="%{text}<extra></extra>",
            # Uma haste por dia, sem ligar os pontos: cada dia é uma conta separada
            error_y=dict(type="data", array=np.zeros(len(pts)), arrayminus=pts["amplitude"], symmetric=False,
                         color="#7f9bab", thickness=1.5, width=0),
            marker=dict(size=np.where(marcado, 10, 6), color=np.where(marcado, ALERTA, DADOS),
                        symbol=np.where(marcado, "diamond", "circle"), line=dict(color=FUNDO, width=1))))
    marcar_eventos(fig, av.eventos, x0, x1, com_nome=False)
    fig.update_yaxes(rangemode="tozero")
    return fig


# --- R&R (seção 7.3) --------------------------------------------------------
# Cor e símbolo fixos por operador, na ordem do estudo: nunca só a cor
CORES_OPERADOR = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SIMBOLOS = ["circle", "square", "diamond", "triangle-up", "x", "star", "triangle-down", "cross"]


def figura_simples(altura, titulo_x, titulo_y, legenda=False):
    fig = go.Figure()
    fig.update_layout(height=altura, margin=dict(l=10, r=95, t=34, b=10), paper_bgcolor=FUNDO, plot_bgcolor=FUNDO,
                      font=dict(family=FONTE, color=TEXTO, size=13), separators=",.", showlegend=legenda,
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
                      hoverlabel=dict(bgcolor="white", font=dict(family=FONTE, color=TEXTO)))
    fig.update_xaxes(title=titulo_x, showgrid=False, linecolor=LINHA, zeroline=False, automargin=True)
    fig.update_yaxes(title=titulo_y, gridcolor="#e1e5e3", zeroline=False, automargin=True)
    return fig


def estilo_operador(i):
    """Depois do 8º operador as cores acabam: cinza, e o balão diz quem é."""
    return dict(color=CORES_OPERADOR[i] if i < 8 else CINZA, symbol=SIMBOLOS[i % 8], size=9, line=dict(color=FUNDO, width=1))


def faixa_rr(e):
    """Uma barra só, contra as faixas bom, depende e ruim."""
    valor = e.principal.variacao_do_estudo(e.principal.rr)
    fim = max(50, valor * 1.15)
    fig = figura_simples(170, "erro de medir, em % da variação do estudo", None)
    for a, b, nome, cor in [(0, 10, "bom", "#dfe6e4"), (10, 30, "depende do uso", "#efe3cc"), (30, fim, "ruim", "#efd6d3")]:
        fig.add_vrect(x0=a, x1=b, fillcolor=cor, line_width=0, layer="below")
        fig.add_annotation(x=(a + b) / 2, y=1, yref="paper", text=nome, showarrow=False, yanchor="bottom", font=dict(size=13, color=TEXTO))
    fig.add_trace(go.Bar(x=[valor], y=[""], orientation="h", width=0.45, marker=dict(color=DADOS), text=[num(valor, 1) + "%"],
                         textposition="outside", cliponaxis=False, hovertemplate="erro de medir: %{text}<extra></extra>"))
    fig.update_xaxes(range=[0, fim], tickvals=[0, 10, 30, 50, 100], ticksuffix="%")
    fig.update_yaxes(showgrid=False)
    fig.update_layout(margin=dict(r=20))
    return fig


def barras_rr(e):
    c = e.principal
    partes = [("Peça (diferença real)", c.peca), ("R&R (erro de medir)", c.rr),
              ("  do operador", c.reprodutibilidade), ("  do instrumento", c.repetitividade)][::-1]
    valores = [c.variacao_do_estudo(v) for _, v in partes]
    fig = figura_simples(250, "% da variação do estudo", None)
    fig.add_trace(go.Bar(x=valores, y=[n for n, _ in partes], orientation="h", width=0.55,
                         marker=dict(color=[DADOS if "R&R" in n or "Peça" in n else "#7f9bab" for n, _ in partes]),
                         text=[num(v, 1) + "%" for v in valores], textposition="outside", cliponaxis=False,
                         hovertemplate="%{y}: %{text}<extra></extra>"))
    for x, nome in [(10, "10%"), (30, "30%")]:
        fig.add_vline(x=x, line=dict(color=CINZA, width=1, dash="dash"), layer="below")
        fig.add_annotation(x=x, y=1, yref="paper", text=nome, showarrow=False, yanchor="bottom", font=dict(size=12, color=CINZA))
    fig.update_xaxes(range=[0, 108])
    fig.update_yaxes(showgrid=False, tickfont=dict(size=13))
    return fig


def _pontos(fig, x, y, operador, i, unidade, casas, pecas, legenda=True):
    balao = [f"{operador}, peça {p}<br>{num(v, casas)} {unidade}" for p, v in zip(pecas, y)]
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", name=operador, marker=estilo_operador(i), text=balao,
                             showlegend=legenda, hovertemplate="%{text}<extra></extra>"))


def valores_por_peca(e, ordem_pecas, operadores, unidade, casas):
    fig = figura_simples(340, "peça", f"valor medido ({unidade})", legenda=True)
    n = len(operadores)
    for i, o in enumerate(operadores):              # pequeno afastamento, para os pontos não se cobrirem
        parte = e.dados[e.dados["operador"] == o]
        x = [ordem_pecas.index(p) + (i - (n - 1) / 2) * min(0.2, 0.7 / n) for p in parte["peca"]]
        _pontos(fig, x, parte["valor"], o, i, unidade, casas, parte["peca"])
    fig.update_xaxes(tickvals=list(range(len(ordem_pecas))), ticktext=ordem_pecas)
    return fig


def diferencas_por_operador(e, operadores, unidade, casas):
    """Cada leitura menos a média da sua peça: mostra quem mede mais alto ou mais baixo."""
    fig = figura_simples(340, "operador", f"diferença para a média da peça ({unidade})")
    valores = e.dados["valor"].astype(float)
    diferenca = valores - valores.groupby(e.dados["peca"]).transform("mean")
    fig.add_hline(y=0, line=dict(color=CINZA, width=1))
    for i, o in enumerate(operadores):
        quais = e.dados["operador"] == o
        parte = diferenca[quais]
        espalhar = np.linspace(-0.18, 0.18, len(parte))
        _pontos(fig, i + espalhar, parte, o, i, unidade, casas + 1, e.dados.loc[quais, "peca"])
        fig.add_shape(type="line", x0=i - 0.3, x1=i + 0.3, y0=parte.mean(), y1=parte.mean(), line=dict(color=TEXTO, width=2))
        fig.add_annotation(x=i + 0.32, y=parte.mean(), text=num(parte.mean(), casas + 1, True), showarrow=False,
                           xanchor="left", font=dict(size=12, color=TEXTO))
    fig.update_xaxes(tickvals=list(range(len(operadores))), ticktext=operadores, range=[-0.5, len(operadores) - 0.3])
    return fig


def amplitudes_por_operador(e, ordem_pecas, operadores, unidade, casas):
    fig = figura_simples(300, "peça", f"amplitude ({unidade})", legenda=True)
    grupos = e.dados.assign(valor=e.dados["valor"].astype(float)).groupby(["operador", "peca"])["valor"]
    amplitude = grupos.max() - grupos.min()
    for i, o in enumerate(operadores):
        y = [amplitude[o, p] for p in ordem_pecas]
        _pontos(fig, list(range(len(ordem_pecas))), y, o, i, unidade, casas, ordem_pecas)
        fig.data[-1].update(mode="lines+markers", line=dict(color=estilo_operador(i)["color"], width=1.5))
    if e.lsc_amplitude:
        fig.add_hline(y=e.lsc_amplitude, line=dict(color=CINZA, width=1, dash="dash"))
        fig.add_annotation(x=1, xref="paper", xshift=6, y=e.lsc_amplitude, text="normal: máx.", showarrow=False, xanchor="left",
                           font=dict(size=12, color=CINZA))
    fig.update_xaxes(tickvals=list(range(len(ordem_pecas))), ticktext=ordem_pecas)
    fig.update_yaxes(rangemode="tozero")
    return fig


# --- tendência e linearidade (seção 7.4) ------------------------------------
def grafico_linearidade(e, unidade, casas, completo=True):
    """completo=False: só o erro médio de cada padrão, a reta e o permitido, sem as margens nem cada leitura."""
    fig = figura_simples(430, f"valor de referência ({unidade})", f"erro ({unidade})")
    x = e.dados["referencia"]
    folga = (x.max() - x.min()) * 0.05 or 1
    x0, x1 = x.min() - folga, x.max() + folga
    fig.add_hline(y=0, line=dict(color=CINZA, width=1))
    if e.reta is not None:
        r = e.reta
        if completo:
            fig.add_trace(go.Scatter(x=[*r["referencia"], *r["referencia"][::-1]], y=[*r["alto"], *r["baixo"][::-1]], fill="toself",
                                     fillcolor="rgba(31,78,107,0.14)", line=dict(width=0), hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=r["referencia"], y=r["erro"], mode="lines", line=dict(color=DADOS, width=2), hoverinfo="skip"))
    if completo:
        fig.add_trace(go.Scatter(x=x, y=e.dados["erro"], mode="markers", marker=dict(color=CINZA, size=6, opacity=0.45),
                                 text=[num(v, casas, True) for v in e.dados["erro"]],
                                 hovertemplate=f"leitura: erro %{{text}} {unidade}<extra></extra>"))
    t = e.tendencias
    meia = (t["alto"] - t["erro"]).fillna(0)
    balao = [f"{l.padrao}<br>erro médio {num(l.erro, casas + 1, True)} {unidade}"
             + (f"<br>entre {num(l.baixo, casas + 1, True)} e {num(l.alto, casas + 1, True)}" if completo else "") for l in t.itertuples()]
    fig.add_trace(go.Scatter(x=t["referencia"], y=t["erro"], mode="markers", text=balao, hovertemplate="%{text}<extra></extra>",
                             error_y=dict(array=meia, color=DADOS, thickness=1.5, width=5, visible=completo),
                             marker=dict(color=DADOS, size=11, symbol="diamond", line=dict(color=FUNDO, width=1))))
    if e.ema:
        for y, nome in [(e.ema, f"erro permitido: +{num(e.ema, casas_exatas(e.ema, casas))}"), (-e.ema, f"erro permitido: −{num(e.ema, casas_exatas(e.ema, casas))}")]:
            linha_h(fig, x0, x1, y, nome, FORA, "solid", 2.5, "esquerda")
    limite = max(e.dados["erro"].abs().max(), e.ema or 0) * 1.2 or 1
    fig.update_yaxes(range=[-limite, limite])
    fig.update_xaxes(range=[x0, x1])
    return fig


# --- Resumo -----------------------------------------------------------------
def barras_erro_usado(tabela):
    """Uma barra por instrumento. Em 100%, chegou ao erro permitido."""
    maior = max(tabela["percentual"].max(), 100)
    fig = figura_simples(60 + 30 * len(tabela) + 30, "% do erro permitido", None)
    fig.add_trace(go.Bar(x=tabela["percentual"], y=tabela["codigo"], orientation="h", width=0.6, marker=dict(color=[COR_USO[u] for u in tabela["uso"]]),
                         text=[f"{num(v, 0)}%" for v in tabela["percentual"]], textposition="outside", cliponaxis=False,
                         customdata=tabela["medida"],
                         hovertemplate="%{y}: errou %{customdata}<br>%{text} do permitido<extra></extra>"))
    # Ao lado de cada barra, a conta que dá a porcentagem
    for codigo, medida in zip(tabela["codigo"], tabela["medida"]):
        fig.add_annotation(x=1, xref="paper", xshift=8, y=codigo, text=medida, showarrow=False, xanchor="left", font=dict(size=12, color=CINZA))
    fig.add_annotation(x=1, xref="paper", xshift=8, y=1, yref="paper", text="<b>errou de quanto pode</b>", showarrow=False, xanchor="left",
                       yanchor="bottom", font=dict(size=12, color=CINZA))
    fig.add_vline(x=100, line=dict(color=FORA, width=2.5), layer="below")
    fig.add_annotation(x=100, y=1, yref="paper", text="permitido", showarrow=False, yanchor="bottom", font=dict(size=12, color=FORA))
    fig.update_xaxes(range=[0, maior * 1.12])
    fig.update_yaxes(showgrid=False, type="category")
    fig.update_layout(margin=dict(r=150))
    return fig
