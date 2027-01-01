"""Tela Resumo: junta os instrumentos pela resposta "posso usar hoje?". Não calcula nada novo, só organiza."""
import pandas as pd

from src.textos import data_br
from src.uso import ATENCAO, NAO_USE, PODE, RESPOSTAS, erro_usado, ja_pode_ter_passado, pode_usar, por_urgencia

DIAS_DA_AGENDA = 30


def agrupar(avaliacoes):
    """{resposta: [códigos]}, do mais urgente para o menos urgente."""
    grupos = {r: [] for r in RESPOSTAS}
    for codigo in por_urgencia(avaliacoes):
        grupos[pode_usar(avaliacoes[codigo])].append(codigo)
    return grupos


def frase_resumo(grupos, vencidas):
    """Uma frase com a contagem de cada resposta que tem alguém."""
    total = sum(map(len, grupos.values()))
    rotulos = {NAO_USE: ("não deve ser usado até ser verificado", "não devem ser usados até serem verificados"),
               ATENCAO: ("pede atenção", "pedem atenção"), PODE: ("pode ser usado", "podem ser usados")}
    partes = [f"{len(c)} {rotulos[r][len(c) > 1]}" for r, c in grupos.items() if c]
    lista = partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " e " + partes[-1]
    atraso = f" Verificações atrasadas: {vencidas}." if vencidas else " Nenhuma verificação atrasada."
    return f"{total} instrumento{'s' if total != 1 else ''}: {lista}.{atraso}"


def tabela_erro_usado(avaliacoes):
    """Quanto do erro permitido cada um já usou, em %. Devolve também quem ficou de fora."""
    usado = {c: erro_usado(av) for c, av in avaliacoes.items()}
    linhas = [(c, v, pode_usar(avaliacoes[c])) for c, v in usado.items() if v is not None]
    tabela = pd.DataFrame(linhas, columns=["codigo", "percentual", "uso"])
    return tabela.sort_values("percentual", ignore_index=True), [c for c, v in usado.items() if v is None]


def tarefa_de_hoje(av):
    """O que não pode esperar, com as mesmas palavras da tela do instrumento."""
    if av.situacao == "Em conferência":
        return "Conferir os dados"
    if av.situacao == "Fora do permitido":
        return "Separar do uso"
    return "Verificar e programar calibração" if ja_pode_ter_passado(av) else None


def agenda(avaliacoes, hoje):
    """O que tem data: tarefas de hoje, verificações atrasadas e dos próximos 30 dias, e calibrações a programar."""
    hoje = pd.Timestamp(hoje)
    tarefas = {}                                   # (ordem, quando, o quê): [códigos]
    for codigo in por_urgencia(avaliacoes):
        av = avaliacoes[codigo]
        urgente = tarefa_de_hoje(av)
        if urgente:
            tarefas.setdefault((pd.Timestamp.min, "Hoje", urgente), []).append(codigo)
        elif av.situacao == "Mudando aos poucos" and av.principal.previsao and av.principal.previsao["cedo"] is not None:
            limite = av.principal.previsao["cedo"]
            tarefas.setdefault((limite, f"Antes de {data_br(limite)}", "Calibrar"), []).append(codigo)
        if urgente and "Verificar" in urgente:
            continue                               # já vai ser verificado hoje: não repete com outra data
        if av.proxima is not None and av.proxima <= hoje + pd.Timedelta(days=DIAS_DA_AGENDA):
            quando = "Atrasada" if av.vencida else data_br(av.proxima)
            tarefas.setdefault((hoje if av.vencida else av.proxima, quando, "Verificar"), []).append(codigo)
    ordem = sorted(tarefas, key=lambda t: (t[0], t[1] != "Atrasada", t[2]))
    return pd.DataFrame([(q, o, ", ".join(tarefas[t, q, o])) for t, q, o in ordem], columns=["Quando", "O que", "Instrumentos"])
