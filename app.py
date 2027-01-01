"""Mini-MSA: telas. Todo cálculo fica em src/; aqui só se escolhe o que mostrar."""
import io
from datetime import date

import pandas as pd
import streamlit as st

from src import graficos, resumo
from src.configuracao import DADOS
from src.entrada import ErroPlanilha, ler_planilha
from src.estabilidade import avaliar
from src.rr import analisar_todos_rr, ordem_natural
from src.tendencia import analisar_todas_linearidades
from src.textos import (AJUDA, NOME_TELA, VEREDITO_RR, casas_de, casas_do_par, certeza, data_br, erro_e_permitido, fazer_linearidade, fazer_rr, frase_completa,
                        frase_linearidade, frase_rr, nome_situacao, num, o_que_fazer, pct, texto_inicio)
from src.uso import PODE, erro_usado, ja_pode_ter_passado, pode_usar, por_urgencia

EXEMPLO = DADOS / "exemplo_msa.xlsx"
DATA_EXEMPLO = date(2026, 12, 31)              # os dados fictícios terminam nesta semana
TELAS = ["Resumo", "Instrumentos", "Histórico", "R&R", "Tendência e linearidade", "Conferência dos dados"]

st.set_page_config(page_title="Mini-MSA", layout="wide")
st.markdown("""<style>
.block-container {padding-top: 2.5rem; max-width: 1400px;}
.resposta {font-size: 1.35rem; line-height: 1.45; border-top: 1px solid #c9d0d3; border-bottom: 1px solid #c9d0d3;
           padding: .9rem 0; margin-bottom: .8rem;}
.chave {display: flex; flex-wrap: wrap; gap: .2rem 1.4rem; font-size: .9rem; color: #55636d; margin-bottom: 1.4rem;}
/* O Streamlit não deixa traduzir o botão de enviar arquivo: troca só o texto que aparece */
[data-testid="stFileUploaderDropzone"] button [data-testid="stMarkdownContainer"] p {font-size: 0;}
[data-testid="stFileUploaderDropzone"] button [data-testid="stMarkdownContainer"] p::after {content: "Escolher arquivo"; font-size: .9rem;}
[data-testid="stFileUploaderDropzoneInstructions"] {display: none;}
</style>""", unsafe_allow_html=True)


@st.cache_data(show_spinner="Lendo a planilha...")
def carregar(conteudo, hoje):
    return ler_planilha(io.BytesIO(conteudo), hoje)


@st.cache_data(show_spinner="Avaliando os instrumentos...")
def avaliar_todos(conteudo, hoje):
    base = carregar(conteudo, hoje)
    return {c: avaliar(base, c, hoje) for c in base.instrumentos.index[base.instrumentos["ativo"]]}


@st.cache_data(show_spinner="Calculando os estudos...")
def analisar_estudos(conteudo, hoje):
    base = carregar(conteudo, hoje)
    return analisar_todos_rr(base), analisar_todas_linearidades(base)


def grafico(fig):
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False}, theme=None)


# --- telas ------------------------------------------------------------------
def abrir_tela(tela, **estado):
    """Usada pelos botões: troca de tela já com o instrumento ou o estudo escolhido."""
    st.session_state.tela = tela
    for nome, valor in estado.items():
        st.session_state[nome] = valor


def titulo(tela):
    """Nome da tela e, ao lado, a ajuda que abre com um clique."""
    nome, ajuda = st.columns([4, 1.3], vertical_alignment="bottom")
    nome.title(NOME_TELA.get(tela, tela))
    with ajuda.popover("Como ler esta tela", width="stretch"):
        st.markdown(AJUDA[tela])


def linha_resumo(chave, titulo, subtitulo, texto, fazer, tela, **estado):
    nome, meio, botao = st.columns([1.3, 4.2, 0.9], vertical_alignment="center")
    nome.markdown(f"**{titulo}**  \n{subtitulo}")
    meio.markdown(texto + (f"  \n**O que fazer:** {fazer}" if fazer else ""))
    botao.button("Ver detalhe", key=f"abrir_{chave}", on_click=abrir_tela, args=(tela,), kwargs=estado, width="stretch")


def tela_resumo(base, avaliacoes, estudos, hoje):
    titulo("Resumo")
    grupos = resumo.agrupar(avaliacoes)
    vencidas = sum(a.vencida for a in avaliacoes.values())
    st.markdown(f"<div class='resposta'>{resumo.frase_resumo(grupos, vencidas)}</div>", unsafe_allow_html=True)

    esquerda, direita = st.columns([3, 2], gap="large")
    with esquerda:
        st.subheader("Tamanho do último erro")
        st.caption("Quanto o instrumento errou na última verificação, comparado com o máximo que ele pode errar.")
        tabela, sem_numero = resumo.tabela_erro_usado(avaliacoes)
        if len(tabela):
            tabela["medida"] = [erro_e_permitido(avaliacoes[c], base.instrumentos.loc[c]) for c in tabela["codigo"]]
            exemplo = tabela.iloc[-1]                # a barra de cima
            grafico(graficos.barras_erro_usado(tabela))
            legenda(*[f"<b style='color:{cor}'>■</b> {uso}" for uso, cor in graficos.COR_USO.items()])
            st.caption(f"Como ler: o {exemplo['codigo']} errou {exemplo['medida'].replace(' de ', ' e pode errar até ')}. "
                       f"Isso dá {num(exemplo['percentual'], 0)}% do permitido. É o tamanho do erro, e não quantas vezes ele errou.")
        if sem_numero:
            st.caption("Sem número para comparar: " + ", ".join(sem_numero) + ".")
    with direita:
        st.subheader("Agenda")
        datas = resumo.agenda(avaliacoes, hoje)
        if len(datas):
            st.table(datas.set_index("Quando"))          # quebra a linha em vez de cortar a lista
        st.caption("Verificações dos próximos 30 dias e calibrações a programar. As datas de calibração são estimativas.")

    for nome, codigos in grupos.items():
        if not codigos:
            continue
        st.subheader(f"{nome} ({len(codigos)})")
        recolher = nome == PODE and len(codigos) > 5       # com muitos instrumentos, não alonga a página
        with st.expander("Mostrar a lista") if recolher else st.container():
            for codigo in codigos:
                av, inst = avaliacoes[codigo], base.instrumentos.loc[codigo]
                situacao = f"**{nome_situacao(av.situacao)}.** {frase_completa(av, inst)}"
                linha_resumo(codigo, codigo, inst["descricao"], situacao, o_que_fazer(av) if nome != PODE else "",
                             "Histórico", codigo=codigo)

    rr, linearidade = estudos
    if rr or linearidade:
        st.subheader("Estudos")
    for e in rr.values():
        linha_resumo(f"rr_{e.estudo}", NOME_TELA["R&R"], f"{e.estudo}, {data_br(e.data)}",
                     f"**{VEREDITO_RR.get(e.veredito, e.veredito)}.** {frase_rr(e, base.instrumentos.loc[e.instrumento, 'descricao'])}", fazer_rr(e),
                     "R&R", estudo_rr=e.estudo)
    for e in linearidade.values():
        inst = base.instrumentos.loc[e.instrumento]
        linha_resumo(f"lin_{e.estudo}", NOME_TELA["Tendência e linearidade"], f"{e.estudo}, {data_br(e.data)}",
                     f"**{e.veredito}.** {frase_linearidade(e, inst['descricao'], inst['unidade'], casas_de(inst['resolucao']))}",
                     fazer_linearidade(e), "Tendência e linearidade", estudo_lin=e.estudo)

    st.subheader("Dados")
    c, n = base.contagem[["lidas", "fora da conta"]].sum(), len(base.problemas)
    texto = f"{c['lidas']} linhas lidas, {c['fora da conta']} fora da conta. "
    texto += f"{n} ponto(s) para conferir." if n else "Nenhum problema encontrado."
    linha_resumo("dados", "Conferência", "", texto, "", "Conferência dos dados")


def tela_instrumentos(base, avaliacoes):
    titulo("Instrumentos")
    vencidas = sum(a.vencida for a in avaliacoes.values())
    st.markdown(f"<div class='resposta'>{resumo.frase_resumo(resumo.agrupar(avaliacoes), vencidas)}</div>", unsafe_allow_html=True)
    linhas = []
    for codigo in por_urgencia(avaliacoes):
        a = avaliacoes[codigo]
        p = a.principal if a.situacao != "Em conferência" else None
        usado = erro_usado(a)
        linhas.append({
            "Código": codigo, "Descrição": base.instrumentos.loc[codigo, "descricao"], "Posso usar?": pode_usar(a),
            "Situação": nome_situacao(a.situacao), "% do permitido": None if usado is None else round(usado),
            "Pode passar em": p.previsao["cedo"] if p and p.previsao else None,
            "Verificar até": a.data if ja_pode_ter_passado(a) else a.proxima, "Atraso": "atrasada" if a.vencida else ""})
    tabela = pd.DataFrame(linhas)
    for coluna in ["Pode passar em", "Verificar até"]:
        tabela[coluna] = pd.to_datetime(tabela[coluna])
    tabela["% do permitido"] = tabela["% do permitido"].astype("Float64")

    def abrir():                                # clicar em qualquer célula abre o Histórico
        celulas = st.session_state.tabela.selection.cells
        if celulas:
            st.session_state.codigo = tabela["Código"][celulas[0][0]]
            st.session_state.tela = "Histórico"
    if not vencidas:
        tabela = tabela.drop(columns="Atraso")
    estilo = tabela.style.map(lambda u: f"color: {graficos.COR_USO[u]}; font-weight: 600", subset=["Posso usar?"])
    datas = {c: st.column_config.DateColumn(format="DD/MM/YYYY") for c in ["Pode passar em", "Verificar até"]}
    st.dataframe(estilo, hide_index=True, width="stretch", height=35 * (len(tabela) + 1) + 3, key="tabela", placeholder="—",
                 on_select=abrir, selection_mode="single-cell",
                 column_config={**datas, "% do permitido": st.column_config.NumberColumn(format="%d%%")})
    st.caption("Clique em um instrumento para abrir o histórico. % do permitido: tamanho do último erro dividido pelo máximo que ele pode errar. "
               "Pode passar em: a partir de quando pode passar do erro permitido. As datas são estimativas.")
    inativos = int((~base.instrumentos["ativo"]).sum())
    if inativos:
        st.caption(f"{inativos} instrumento(s) inativo(s) não aparecem aqui.")


def tela_historico(base, avaliacoes, hoje):
    titulo("Histórico")
    codigos = list(avaliacoes)
    atual = st.session_state.get("codigo")
    esquerda, direita = st.columns([2, 3])
    codigo = esquerda.selectbox("Instrumento", codigos, index=codigos.index(atual) if atual in codigos else 0,
                                format_func=lambda c: f"{c}  {base.instrumentos.loc[c, 'descricao']}")
    st.session_state.codigo = codigo
    inst, av = base.instrumentos.loc[codigo], avaliacoes[codigo]

    datas = sorted({d.date() for p in av.padroes for t in p.trechos for d in t.pontos["data"]})
    if len(datas) > 1 and direita.toggle("Voltar no tempo", key=f"voltar_{codigo}",
                                         help="Mostra o que o aplicativo diria naquele dia, só com os dados até ali."):
        dia = direita.select_slider("Mostrar como estava em", datas, value=datas[-1],
                                    format_func=data_br, key=f"dia_{codigo}")
        av = avaliar(base, codigo, dia)
        st.info(f"Você está vendo o que o aplicativo diria em {data_br(dia)}. Nada depois dessa data foi usado.")

    uso = pode_usar(av)
    st.markdown(f"<div class='resposta'><b style='color:{graficos.COR_USO[uso]}'>{uso}.</b> {frase_completa(av, inst)}</div>",
                unsafe_allow_html=True)
    st.markdown(f"**Situação:** {nome_situacao(av.situacao)}  \n**O que fazer:** {o_que_fazer(av)}")
    if certeza(av):
        st.caption(certeza(av))
    for aviso in av.avisos:
        st.warning(aviso)
    if not av.padroes:
        return
    p = av.principal
    if len(av.padroes) > 1:
        nomes = [x.padrao for x in av.padroes]
        escolhido = st.radio("Padrão", nomes, index=nomes.index(p.padrao), horizontal=True, key=f"padrao_{codigo}")
        p = av.padroes[nomes.index(escolhido)]
    unidade, casas = inst["unidade"], casas_de(inst["resolucao"])
    atual = p.trechos[-1]

    if atual.carta.provisoria:
        st.caption("Limites provisórios: há menos de 25 verificações.")
    desenhos = [grafico_erro, grafico_repeticao]
    if av.situacao == "Repetindo pior":          # primeiro o gráfico que mostra o problema
        desenhos.reverse()
    for desenho in desenhos:
        desenho(av, p, atual, unidade, casas)
    with st.expander("Números e premissas"):
        numeros_e_premissas(av, p, atual, unidade, casas)


def legenda(*itens):
    st.markdown("<div class='chave'>" + "".join(f"<span>{i}</span>" for i in itens) + "</div>", unsafe_allow_html=True)


def grafico_erro(av, p, atual, unidade, casas):
    st.subheader("Quanto ele errou em cada verificação")
    grafico(graficos.carta_medias(av, p, unidade, casas))
    itens = ["Cada ponto é um dia de verificação", "<b style='color:#a96a00'>◆</b> alerta: saiu do normal, ou são 9 ou mais seguidos do mesmo lado"]
    if atual.carta.centro is not None:
        itens.append("Entre as linhas tracejadas: o normal dele")
    if av.ema:
        itens.append("Linha vermelha: o máximo que ele pode errar (EMA)")
    if p.previsao and p.previsao["cedo"] is not None:
        itens.append("Tracejado laranja: para onde vai, se continuar assim")
    legenda(*itens)


def grafico_repeticao(av, p, atual, unidade, casas):
    if atual.pontos["leituras"].max() < 2:
        return
    n = int(atual.pontos["leituras"].max())
    st.subheader(f"Em cada dia, as {n} leituras bateram entre si?")
    grafico(graficos.carta_amplitude(av, p, unidade, casas))
    legenda("Cada haste é um dia: a maior leitura menos a menor", "Quanto mais baixa, melhor", *(["<b style='color:#a96a00'>◆</b> alerta", "Linha tracejada: até onde é normal"] if atual.carta.lsc_amplitude else []))


def numeros_e_premissas(av, p, trecho, unidade, casas):
    c, u, erro = trecho.carta, f" {unidade}", trecho.pontos["erro"].iloc[-1]
    casas_par = casas_do_par(erro, av.ema, casas) if av.ema else casas + 1
    limites = av.situacao != "Em conferência"
    itens = [("Padrão", f"{p.padrao} ({num(p.referencia, casas)}{u})"),
             ("Verificações nesta fase", str(len(trecho.pontos))),
             ("Último erro médio", num(erro, casas_par, True) + u),
             ("EMA (erro máximo permitido)", "±" + num(av.ema, casas_par) + u if av.ema else "não cadastrado")]
    if c.centro is not None and limites:
        itens += [("Carta usada", c.tipo), ("Linha central", num(c.centro, casas + 2, True) + u),
                  ("LSC (limite superior de controle)", num(c.lsc, casas + 2, True) + u), ("LIC (limite inferior de controle)", num(c.lic, casas + 2, True) + u)]
        if c.lsc_amplitude is not None:
            itens.append(("LSC da amplitude", num(c.lsc_amplitude, casas + 2) + u))
    if p.tipo and limites:
        itens.append(("Início", texto_inicio(p)))
    if p.previsao and limites:
        itens += [("Passa do EMA: mais cedo", data_br(p.previsao["cedo"])),
                  ("Passa do EMA: central", data_br(p.previsao["centro"])),
                  ("Passa do EMA: mais tarde", data_br(p.previsao["tarde"]))]
    st.dataframe(pd.DataFrame(itens, columns=["Item", "Valor"]), hide_index=True, width="stretch")
    st.markdown(
        "- A previsão supõe que o ritmo atual continua.\n"
        "- Início e previsão só aparecem com 3 verificações depois do alerta. Antes disso, uma queda parece desgaste.\n"
        "- Um alerta pede nova verificação. Com uma por semana, um instrumento perfeito tem cerca de 51% de chance de "
        "gerar um alarme falso em 1 ano.\n"
        "- Ajuste, reparo e troca começam uma fase nova, com limites novos.\n"
        "- O aplicativo não substitui a calibração.")


def tela_conferencia(base):
    titulo("Conferência dos dados")
    n = len(base.problemas)
    texto = "Nenhum problema encontrado na planilha." if n == 0 else f"{n} ponto(s) para conferir na planilha."
    st.markdown(f"<div class='resposta'>{texto}</div>", unsafe_allow_html=True)
    if n:
        st.dataframe(base.problemas.rename(columns=str.capitalize), hide_index=True, width="stretch")
    st.subheader("Linhas lidas")
    st.dataframe(base.contagem.rename(columns=str.capitalize), hide_index=True)
    st.caption("Lidas = usadas + fora da conta. O aplicativo só lê a planilha, nunca altera.")


def escolher_estudo(estudos, chave, base):
    nomes = list(estudos)
    return estudos[st.selectbox("Estudo", nomes, key=chave, format_func=lambda n: f"{n}  {estudos[n].instrumento} "
                                f"{base.instrumentos.loc[estudos[n].instrumento, 'descricao']}, {data_br(estudos[n].data)}")]


def cabecalho_estudo(veredito, texto, fazer, avisos):
    st.markdown(f"<div class='resposta'><b>{veredito}.</b> {texto}</div>", unsafe_allow_html=True)
    st.markdown(f"**O que fazer:** {fazer}")
    for aviso in avisos:
        st.warning(aviso)


def tela_rr(base, estudos):
    titulo("R&R")
    st.caption("Estudo de R&R (repetitividade e reprodutibilidade): várias pessoas medem as mesmas peças mais de uma vez.")
    if not estudos:
        st.info("A planilha não tem nenhum estudo de R&R.")
        return
    e = escolher_estudo(estudos, "estudo_rr", base)
    inst = base.instrumentos.loc[e.instrumento]
    cabecalho_estudo(VEREDITO_RR.get(e.veredito, e.veredito), frase_rr(e, inst["descricao"]), fazer_rr(e), e.avisos)
    if e.principal is None:
        return
    unidade, casas = inst["unidade"], casas_de(inst["resolucao"])
    pecas, operadores = ordem_natural(e.dados["peca"]), ordem_natural(e.dados["operador"])
    st.subheader("Tamanho do erro de medir")
    grafico(graficos.faixa_rr(e))
    with st.expander("Ver todos os gráficos e números"):
        detalhes_rr(e, pecas, operadores, unidade, casas)


def detalhes_rr(e, pecas, operadores, unidade, casas):
    st.subheader("De onde vem a variação")
    grafico(graficos.barras_rr(e))
    st.caption("R&R abaixo de 10%: aceitável. De 10% a 30%: depende do uso. Acima de 30%: não aceitável. "
               "As porcentagens não somam 100%, porque comparam desvios, e não variâncias.")
    st.subheader("Valores por peça")
    grafico(graficos.valores_por_peca(e, pecas, operadores, unidade, casas))
    st.caption("Bom sinal: pontos da mesma peça juntos, e peças diferentes bem separadas.")
    st.subheader("Diferença entre operadores")
    grafico(graficos.diferencas_por_operador(e, operadores, unidade, casas))
    st.caption("Traço: média de cada operador. Longe de zero, ele mede mais alto ou mais baixo que os outros.")
    st.subheader("Repetição de cada operador")
    grafico(graficos.amplitudes_por_operador(e, pecas, operadores, unidade, casas))
    st.caption("Maior leitura menos a menor, em cada peça. Acima da linha tracejada, a repetição fugiu do normal.")
    st.subheader("Números completos")
    numeros_rr(e, unidade, casas)


def numeros_rr(e, unidade, casas):
    c, m = e.principal, e.media_amplitude
    linhas = []
    for nome, campo in [("Repetitividade (instrumento)", "repetitividade"), ("Reprodutibilidade (operador)", "reprodutibilidade"),
                        ("R&R total", "rr"), ("Peça", "peca"), ("Total", "total")]:
        d = getattr(c, campo)
        linhas.append({"Fonte": nome, f"Desvio-padrão ({unidade})": num(d, casas + 3), "% da variação do estudo": pct(c.variacao_do_estudo(d)),
                       "% de contribuição": pct(c.contribuicao(d)),
                       "% da tolerância": pct(100 * 6 * d / e.tolerancia) if e.tolerancia else "—",
                       "Média-amplitude: % da variação": pct(m.variacao_do_estudo(getattr(m, campo))) if m else "—"})
    st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
    ndc = "sem limite visível" if c.ndc is None else c.ndc
    st.markdown(f"Categorias distintas (ndc): **{ndc}**. O recomendado são 5 ou mais. O resultado principal é o da ANOVA; "
                "média-amplitude é só comparação.")
    st.markdown("**Tabela ANOVA**")
    a = e.anova
    st.dataframe(pd.DataFrame({"Fonte": a.index, "Soma de quadrados": [num(v, 6) for v in a["SQ"]],
                               "Graus de liberdade": [num(v, 0) for v in a["GL"]], "Quadrado médio": [num(v, 7) for v in a["QM"]],
                               "F": [num(v, 2) for v in a["F"]], "p": [num(v, 3) for v in a["p"]]}), hide_index=True, width="stretch")
    destino = "mantida na conta" if e.com_interacao else "juntada à repetitividade"
    st.caption(f"Interação peça × operador: p = {num(e.p_interacao, 3)}, {destino}.")


def tela_linearidade(base, estudos):
    titulo("Tendência e linearidade")
    st.caption("Estudo de tendência e linearidade: o mesmo instrumento mede vários padrões, do menor ao maior.")
    if not estudos:
        st.info("A planilha não tem nenhum estudo de linearidade.")
        return
    e = escolher_estudo(estudos, "estudo_lin", base)
    inst = base.instrumentos.loc[e.instrumento]
    unidade, casas = inst["unidade"], casas_de(inst["resolucao"])
    cabecalho_estudo(e.veredito, frase_linearidade(e, inst["descricao"], unidade, casas), fazer_linearidade(e), e.avisos)
    if e.motivos:
        return
    st.subheader("Quanto ele erra em cada valor")
    grafico(graficos.grafico_linearidade(e, unidade, casas, completo=False))
    legenda("Cada losango é o erro médio em um padrão", "Perto de zero é melhor",
            *(["Linha vermelha: o máximo que ele pode errar"] if e.ema else []))
    with st.expander("Ver todos os gráficos e números"):
        detalhes_linearidade(e, unidade, casas)


def detalhes_linearidade(e, unidade, casas):
    st.subheader("Erro com a margem de dúvida")
    grafico(graficos.grafico_linearidade(e, unidade, casas))
    st.caption("Losango: erro médio do padrão, com a margem de 95%. Pontos claros: cada leitura. "
               "Reta e faixa: como o erro muda ao longo da faixa. EMA: erro máximo permitido.")
    t = e.tendencias
    st.dataframe(pd.DataFrame({
        "Padrão": t["padrao"], f"Referência ({unidade})": [num(v, casas) for v in t["referencia"]], "Leituras": t["leituras"],
        f"Erro médio ({unidade})": [num(v, casas + 2, True) for v in t["erro"]],
        "Margem de 95%": [f"{num(b, casas + 2, True)} a {num(a, casas + 2, True)}" for b, a in zip(t["baixo"], t["alto"])],
        "% do EMA": [pct(100 * abs(v) / e.ema) if e.ema else "—" for v in t["erro"]],
        "Diferente de zero?": ["—" if pd.isna(p) else "sim" if p < 0.05 else "não" for p in t["p"]]}), hide_index=True, width="stretch")
    st.caption("Um erro pode ser diferente de zero e, mesmo assim, pequeno demais para importar: compare com o EMA.")
    if e.reta is not None:
        st.markdown("**Números da reta**")
        st.dataframe(pd.DataFrame([("Inclinação", num(e.inclinacao, 6, True)), ("Intercepto", num(e.intercepto, casas + 3, True)),
                                   ("R²", num(e.r2, 3)), ("Desvio dos resíduos", num(e.desvio_residuos, casas + 3)),
                                   ("p da inclinação", num(e.p_inclinacao, 4))], columns=["Item", "Valor"]),
                     hide_index=True, width="stretch")


# --- página -----------------------------------------------------------------
with st.sidebar:
    st.markdown("### Mini-MSA")
    lugar_menu = st.container()
    st.divider()
    enviado = st.file_uploader("Planilha de dados (Excel)", type="xlsx", help="Sem escolher nada, abre o exemplo fictício.")
    hoje = st.date_input("Mostrar a situação em", date.today() if enviado else DATA_EXEMPLO, format="DD/MM/YYYY",
                         key="hoje_real" if enviado else "hoje_exemplo",
                         help="Normalmente é hoje. Os prazos e os atrasos são contados a partir deste dia.")

if not enviado:
    st.warning("**Dados de exemplo, inventados.** Nenhum instrumento daqui é real. Para ver os seus, escolha a planilha no menu ao lado.")

try:
    conteudo = enviado.getvalue() if enviado else EXEMPLO.read_bytes()
    base, avaliacoes = carregar(conteudo, hoje), avaliar_todos(conteudo, hoje)
except FileNotFoundError:
    st.error("Planilha de exemplo não encontrada. Rode: python -m src.gerar_exemplo")
    st.stop()
except ErroPlanilha as erro:
    st.error(str(erro))
    st.stop()

nomes = {**NOME_TELA, "Conferência dos dados": f"Conferência dos dados ({len(base.problemas)})"}
tela = lugar_menu.radio("Tela", TELAS, key="tela", format_func=lambda t: nomes.get(t, t), label_visibility="collapsed",
                          captions=[t if t in NOME_TELA else "" for t in TELAS])
if tela == "Conferência dos dados":
    tela_conferencia(base)
elif tela == "R&R":
    tela_rr(base, analisar_estudos(conteudo, hoje)[0])
elif tela == "Tendência e linearidade":
    tela_linearidade(base, analisar_estudos(conteudo, hoje)[1])
elif not avaliacoes:
    st.info("Não há instrumento ativo cadastrado.")
elif tela == "Resumo":
    tela_resumo(base, avaliacoes, analisar_estudos(conteudo, hoje), hoje)
elif tela == "Instrumentos":
    tela_instrumentos(base, avaliacoes)
else:
    tela_historico(base, avaliacoes, hoje)
