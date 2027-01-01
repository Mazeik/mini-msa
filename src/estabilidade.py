"""Cartas de controle, alertas e situação de cada instrumento (seções 6.1 a 6.4 do CLAUDE.md)."""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src import configuracao as cfg
from src.entrada import NOVO_TRECHO
from src.mudanca import analisar

# Constantes de tabela, por número de leituras em cada verificação
A2 = {2: 1.880, 3: 1.023, 4: 0.729, 5: 0.577}
D4 = {2: 3.267, 3: 2.574, 4: 2.282, 5: 2.114}
D2 = {2: 1.128, 3: 1.693, 4: 2.059, 5: 2.326}

# Da mais urgente para a menos urgente: vale a primeira que servir
SITUACOES = ["Em conferência", "Fora do permitido", "Repetindo pior", "Mudou, em confirmação", "Mudando aos poucos",
             "Mudou de uma vez", "Mudou, tipo indefinido", "Poucos dados", "Estável"]


@dataclass
class Carta:
    """Limites e alertas de um trecho. centro = None quando não há limites."""
    tipo: str = "sem limites"
    centro: float | None = None
    lsc: float | None = None
    lic: float | None = None
    amplitude_media: float | None = None
    lsc_amplitude: float | None = None             # carta R: diferença entre as leituras do mesmo dia
    lsc_movel: float | None = None                 # amplitude móvel: diferença entre verificações seguidas
    razao: float | None = None
    provisoria: bool = False
    n_referencia: int = 0
    fora: np.ndarray = None
    sequencia: np.ndarray = None
    repete_pior: np.ndarray = None
    avisos: list = field(default_factory=list)


def sequencias(erro, centro, tamanho):
    """Marca cada ponto que completa 'tamanho' pontos seguidos do mesmo lado da linha central."""
    marcas, conta, anterior = np.zeros(len(erro), bool), 0, 0
    for i, lado in enumerate(np.sign(erro - centro)):
        conta = conta + 1 if lado == anterior and lado != 0 else int(lado != 0)
        anterior = lado
        marcas[i] = conta >= tamanho
    return marcas


def calcular_carta(erro, amplitude, leituras):
    """erro, amplitude e leituras: um valor por verificação, em ordem de data, dentro de um só trecho."""
    erro, amplitude, leituras = (np.asarray(v, float) for v in (erro, amplitude, leituras))
    n = len(erro)
    nada = np.zeros(n, bool)
    carta = Carta(fora=nada, sequencia=nada.copy(), repete_pior=nada.copy())
    if n < cfg.MINIMO_PARA_LIMITES:
        return carta
    ref = slice(0, min(n, cfg.VERIFICACOES_REFERENCIA))       # os limites saem só do período de referência
    k = int(leituras[0]) if (leituras == leituras[0]).all() else None
    movel = np.abs(np.diff(erro[ref])).mean()
    constante = k in A2
    r_barra = amplitude[ref].mean() if constante else None
    if (constante and r_barra < 1e-12) or (not constante and movel < 1e-12):
        carta.avisos.append("As leituras saem todas iguais: a resolução pode ser insuficiente para mostrar a "
                            "variação. Por isso, não há limites.")
        return carta

    carta.centro = erro[ref].mean()
    carta.n_referencia, carta.provisoria = ref.stop, n < cfg.VERIFICACOES_REFERENCIA
    carta.lsc_movel = 3.267 * movel
    if constante:
        carta.amplitude_media, carta.lsc_amplitude = r_barra, D4[k] * r_barra
        carta.repete_pior = amplitude > carta.lsc_amplitude
        # A média varia, de um dia para o outro, mais do que as leituras do mesmo dia fariam esperar?
        carta.razao = (movel / 1.128) / (r_barra / D2[k] / np.sqrt(k))
    if constante and carta.razao <= cfg.RAZAO_TROCA_CARTA:
        carta.tipo, folga = "X-barra e R", A2[k] * r_barra
    else:
        carta.tipo, folga = ("individuais" if k == 1 else "individuais sobre as médias"), 2.66 * movel
        if constante:
            carta.avisos.append("As leituras do mesmo dia variam bem menos que as de dias diferentes. Os limites "
                                "foram calculados pela variação entre os dias.")
        elif k is None:
            carta.avisos.append("O número de leituras muda entre as verificações. Os limites foram calculados pelas "
                                "médias, e a repetição não foi avaliada.")
        elif k > 5:
            carta.avisos.append("Há mais de 5 leituras por verificação. Os limites foram calculados pelas médias, e a "
                                "repetição não foi avaliada.")
    carta.lsc, carta.lic = carta.centro + folga, carta.centro - folga
    carta.fora = (erro > carta.lsc) | (erro < carta.lic)
    carta.sequencia = sequencias(erro, carta.centro, cfg.PONTOS_SEGUIDOS)
    return carta


def alerta_ativo(marcas):
    """Posição do primeiro ponto do alerta que ainda vale, ou None.

    O alerta se encerra depois de 9 verificações seguidas sem violar as regras DELE. As médias e a
    repetição são contadas em separado: senão, um alerta antigo de repetição nunca se encerraria quando
    o instrumento muda de nível, e esconderia a mudança.
    """
    inicio, limpas = None, 0
    for i in range(len(marcas)):
        limpas = 0 if marcas[i] else limpas + 1
        if inicio is not None and limpas >= cfg.PONTOS_SEGUIDOS:
            inicio = None
        if inicio is None and marcas[i]:
            inicio = i
    return inicio


@dataclass
class Trecho:
    """Uma história entre dois ajustes."""
    pontos: pd.DataFrame                           # data, erro, amplitude, leituras
    carta: Carta
    alerta: int | None = None                      # posição do primeiro ponto do alerta que ainda vale
    alerta_repeticao: int | None = None


@dataclass
class AvaliacaoPadrao:
    """Resultado de um instrumento com um padrão."""
    padrao: str
    referencia: float
    trechos: list
    atual: Trecho | None                           # None se ainda não há verificação depois do último ajuste
    situacao: str = "Poucos dados"
    ultimo_erro: float | None = None
    tipo: str | None = None                        # deriva, salto ou indefinido
    inicio: pd.Timestamp | None = None
    faixa_inicio: tuple | None = None
    previsao: dict | None = None                   # cedo, centro, tarde, reta: só na deriva com EMA
    avaliar_desde: pd.Timestamp | None = None      # só quando está fora do permitido


@dataclass
class Avaliacao:
    codigo: str
    data: pd.Timestamp
    ema: float | None
    situacao: str
    padroes: list
    principal: AvaliacaoPadrao | None              # o padrão que decide a situação
    eventos: pd.DataFrame
    proxima: pd.Timestamp | None
    vencida: bool
    motivos: list                                  # por que está em conferência
    avisos: list


def resumir_verificacoes(linhas, referencia):
    """De uma linha por leitura para uma linha por verificação: erro médio e amplitude."""
    grupos = linhas.assign(valor=linhas["valor"].astype(float)).groupby("data")["valor"]
    resumo = grupos.agg(["mean", "max", "min", "count"]).reset_index()
    return pd.DataFrame({"data": resumo["data"], "erro": resumo["mean"] - referencia,
                         "amplitude": resumo["max"] - resumo["min"], "leituras": resumo["count"],
                         "valores": [tuple(g) for _, g in grupos]})      # para mostrar no balão do gráfico


def montar_trecho(pontos):
    pontos = pontos.reset_index(drop=True)
    carta = calcular_carta(pontos["erro"], pontos["amplitude"], pontos["leituras"])
    return Trecho(pontos, carta, alerta_ativo(carta.fora | carta.sequencia), alerta_ativo(carta.repete_pior))


def estudar_mudanca(av, ema):
    """Preenche tipo, início e previsão. Só é chamada com 3 verificações depois do alerta."""
    datas = av.atual.pontos["data"]
    dias = (datas - datas[0]).dt.days.to_numpy()
    r = analisar(dias, av.atual.pontos["erro"].to_numpy(), ema if ema else np.inf)

    def dia(x):
        return None if x is None else datas[0] + pd.Timedelta(days=int(x))

    def seguinte(x):                               # a verificação logo depois
        return datas[int(np.searchsorted(dias, x)) + 1]
    av.tipo = r["tipo"]
    if av.tipo == "salto":                         # o degrau aconteceu entre a virada e a verificação seguinte
        av.inicio, av.faixa_inicio = seguinte(r["virada"]), (dia(r["inicio"][0]), seguinte(r["inicio"][1]))
    else:
        av.inicio, av.faixa_inicio = dia(r["virada"]), (dia(r["inicio"][0]), dia(r["inicio"][1]))
    if av.tipo == "deriva" and ema:
        av.previsao = dict(cedo=dia(r["janela"][0]), centro=dia(r["centro"]), tarde=dia(r["janela"][1]),
                           virada=dia(r["virada"]), nivel=r["reta"][0], ritmo=r["reta"][1])


def avaliar_padrao(linhas, padrao, referencia, ajustes, ema):
    """Separa os trechos, calcula a carta de cada um e decide a situação pelo trecho atual."""
    pontos = resumir_verificacoes(linhas, referencia)
    # Nº do trecho = quantos ajustes aconteceram até aquele dia (o do mesmo dia já conta)
    numero = np.searchsorted(np.array(ajustes, dtype="datetime64[ns]"),
                             pontos["data"].to_numpy(dtype="datetime64[ns]"), side="right")
    trechos = [montar_trecho(pontos[numero == t]) for t in sorted(set(numero))]
    atual = trechos[-1] if numero[-1] == len(ajustes) else None
    av = AvaliacaoPadrao(padrao, referencia, trechos, atual)
    if atual is None:
        return av
    n = len(atual.pontos)
    av.ultimo_erro = float(atual.pontos["erro"].iloc[-1])
    if atual.alerta is not None and n - 1 - atual.alerta >= cfg.VERIFICACOES_APOS_ALERTA:
        estudar_mudanca(av, ema)

    if ema and abs(av.ultimo_erro) > ema + 1e-9:
        av.situacao = "Fora do permitido"
        av.avaliar_desde = av.inicio or ultima_boa(atual, ema)
    elif atual.alerta_repeticao is not None:
        av.situacao = "Repetindo pior"
    elif atual.alerta is not None:
        av.situacao = {None: "Mudou, em confirmação", "deriva": "Mudando aos poucos",
                       "salto": "Mudou de uma vez", "indefinido": "Mudou, tipo indefinido"}[av.tipo]
    elif atual.carta.centro is not None:
        av.situacao = "Estável"
    # Sem limites, mas com 12 ou mais verificações (leituras todas iguais): continua "Poucos dados",
    # porque não há como afirmar que está estável. O aviso da carta explica o motivo.
    return av


def ultima_boa(trecho, ema):
    """Última verificação sem alerta e dentro do permitido, antes do problema."""
    boas = trecho.pontos["erro"].abs() <= ema + 1e-9
    if trecho.alerta is not None:
        boas &= trecho.pontos.index < trecho.alerta
    return trecho.pontos["data"][boas].max() if boas.any() else trecho.pontos["data"][0]


def avaliar(base, codigo, ate):
    """O que o aplicativo diria sobre o instrumento no dia 'ate', sem usar nada posterior."""
    ate = pd.Timestamp(ate).normalize()
    inst = base.instrumentos.loc[codigo]
    ema = None if pd.isna(inst["ema"]) else float(inst["ema"])

    def do_instrumento(tabela):
        return tabela[(tabela["instrumento"] == codigo) & (tabela["data"] <= ate)]
    linhas, suspeitos, eventos = map(do_instrumento, (base.verificacoes, base.suspeitos, base.eventos))
    ajustes = sorted(set(eventos.loc[eventos["tipo"].isin(NOVO_TRECHO), "data"]))
    padroes = [avaliar_padrao(parte, padrao, base.padroes.loc[padrao, "valor_referencia"], ajustes, ema)
               for padrao, parte in linhas.groupby("padrao")]
    # A situação do instrumento é a pior entre os padrões
    principal = min(padroes, key=lambda p: SITUACOES.index(p.situacao), default=None)
    situacao = principal.situacao if principal else "Poucos dados"

    motivos = list(base.bloqueados.get(codigo, []))
    motivos += [f"linha {r.linha}: valor {r.valor:g}, {r.suspeito}" for r in suspeitos.itertuples()]
    if motivos:
        situacao = "Em conferência"

    avisos = []
    if ema is None:
        avisos.append("Sem EMA (erro máximo permitido) cadastrado: não há previsão nem comparação com o permitido.")
    for p in padroes:
        if p.atual is None:
            avisos.append(f"Ainda não há verificação com o padrão {p.padrao} depois do último ajuste.")
        else:
            avisos += p.atual.carta.avisos
    ultima = linhas["data"].max() if len(linhas) else None
    sem_intervalo = ultima is None or pd.isna(inst["intervalo_dias"])
    proxima = None if sem_intervalo else ultima + pd.Timedelta(days=int(inst["intervalo_dias"]))
    return Avaliacao(codigo, ate, ema, situacao, padroes, principal, eventos, proxima,
                     proxima is not None and proxima < ate, motivos, avisos)
