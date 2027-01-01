"""Frases da tela, montadas por regras a partir dos resultados. Nada aqui calcula."""
import math

import pandas as pd

from src.uso import ja_pode_ter_passado

# Nome mostrado na tela, quando o do escopo não é claro para quem não conhece o assunto
NOMES = {"Repetindo pior": "Leituras não se repetem", "Mudou, em confirmação": "Pode ter mudado",
         "Mudou, tipo indefinido": "Pode ter mudado"}


def nome_situacao(situacao):
    return NOMES.get(situacao, situacao)


O_QUE_FAZER = {
    "Em conferência": "Conferir o dado apontado na tela Conferência. Até lá, nenhuma conclusão vale.",
    "Fora do permitido": "Separar o instrumento e avaliar as medições feitas com ele desde {desde}.",
    "Repetindo pior": "Repetir a verificação. Se acontecer de novo, olhar fixação, limpeza, folga e operador.",
    "Mudou, em confirmação": "Repetir a verificação logo. Com 3 depois do alerta, dá para dizer o que houve.",
    "Mudando aos poucos": "Programar a calibração antes de {cedo}.",
    "Mudou de uma vez": "Ver se houve queda, troca de peça ou ajuste {quando}. Repetir a verificação.",
    "Mudou, tipo indefinido": "Repetir a verificação em intervalo menor.",
    "Poucos dados": "Continuar verificando.",
    "Estável": "Seguir o plano de verificação.",
}


def data_br(dia):
    return "—" if dia is None or pd.isna(dia) else pd.Timestamp(dia).strftime("%d/%m/%Y")


def casas_de(resolucao):
    return 3 if pd.isna(resolucao) else max(0, -math.floor(math.log10(resolucao) + 1e-9))


def num(valor, casas, sinal=False):
    """Número com vírgula decimal: 0,05."""
    if valor is None or pd.isna(valor):
        return "—"
    texto = f"{valor:{'+' if sinal else ''}.{casas}f}"
    if float(texto) == 0:
        texto = texto.lstrip("+-")
    return texto.replace(".", ",")


def texto_inicio(p):
    """'provavelmente desde 10/08/2026 (entre ...)'. No salto, a mudança ocorreu entre duas verificações."""
    cedo, tarde = map(data_br, p.faixa_inicio)
    if p.tipo == "salto":
        return f"provavelmente entre {cedo} e {tarde}"
    return f"provavelmente desde {data_br(p.inicio)} (entre {cedo} e {tarde})"


def texto_previsao(p, hoje):
    """Destaca a data mais cedo: é ela que diz até quando agir."""
    cedo = p.previsao["cedo"]
    if cedo is None:
        return "Nesse ritmo, não chega ao erro permitido em 10 anos."
    if cedo <= hoje:
        return "Na última verificação ainda estava dentro do permitido, mas, nesse ritmo, pode já ter passado."
    return f"Nesse ritmo, pode passar do erro permitido a partir de {data_br(cedo)}."


def medida(valor, inst, extra=1):
    return f"{num(valor, casas_de(inst['resolucao']) + extra)} {inst['unidade']}"


def casas_exatas(valor, casas):
    """Casas para escrever o erro permitido sem arredondar: 0,025 não pode virar 0,03."""
    while casas < 8 and abs(round(valor, casas) - valor) > 1e-9:
        casas += 1
    return casas


def casas_do_par(erro, permitido, casas):
    """O menor número de casas que serve para os dois valores, sem enganar quem compara um com o outro.

    Ganha casas enquanto o arredondamento mudar a porcentagem em mais de 1 ponto, ou fizer um erro
    abaixo (ou acima) do permitido parecer igual a ele.
    """
    erro, casas = abs(erro), casas_exatas(permitido, casas)

    def engana(c):
        escrito = round(erro, c)
        igual_na_tela, igual = abs(escrito - permitido) < 1e-9, abs(erro - permitido) < 1e-9
        return 100 * abs(escrito - erro) / permitido > 1 or (igual_na_tela and not igual)
    while casas < 8 and engana(casas):
        casas += 1
    return casas


def erro_e_permitido(av, inst):
    """'0,08 de 0,10 bar': quanto errou na última verificação e quanto pode errar, com as mesmas casas."""
    erro = abs(av.principal.ultimo_erro)
    casas = casas_do_par(erro, av.ema, casas_de(inst["resolucao"]))
    return f"{num(erro, casas)} de {num(av.ema, casas)} {inst['unidade']}"


def frase(av, inst):
    """A resposta em uma ou duas frases curtas, sem termo técnico."""
    p, s = av.principal, av.situacao
    if s == "Em conferência":
        return "Há dado para conferir, então ainda não há conclusão. " + "; ".join(av.motivos) + "."
    if p is None:
        return "Ainda não há nenhuma verificação."
    if p.atual is None:
        return "Foi ajustado e ainda não foi verificado depois disso."
    pontos = p.atual.pontos
    if s == "Fora do permitido":
        errou, permitido = erro_e_permitido(av, inst).split(" de ", 1)
        return f"Na última verificação errou {errou} {inst['unidade']}. O permitido é {permitido}."
    if s == "Repetindo pior":
        dias = pontos[p.atual.carta.repete_pior & (pontos.index >= p.atual.alerta_repeticao)]
        pior = dias.loc[dias["amplitude"].idxmax()]
        limite = p.atual.carta.lsc_amplitude
        # Uma casa a mais se, arredondados, os dois valores ficassem iguais
        extra = int(medida(pior["amplitude"], inst, 0) == medida(limite, inst, 0))
        texto = (f"Em {data_br(pior['data'])}, as leituras do mesmo padrão deram até {medida(pior['amplitude'], inst, extra)} de "
                 f"diferença entre si. O normal dele é até {medida(limite, inst, extra)}. ")
        return texto + ("Aconteceu em um dia só: pode ser alarme falso." if len(dias) == 1
                        else f"Aconteceu em {len(dias)} dias desde {data_br(dias['data'].iloc[0])}.")
    if s == "Mudou, em confirmação":
        return f"Deu sinal de mudança em {data_br(pontos['data'][p.atual.alerta])}. Falta confirmar."
    if s == "Mudando aos poucos":
        lado = "alto" if sentido(p) > 0 else "baixo"
        final = texto_previsao(p, av.data) if p.previsao else "Sem erro permitido cadastrado, não há previsão."
        return f"Vem medindo cada vez mais {lado} desde cerca de {data_br(p.inicio)}. {final}"
    if s == "Mudou de uma vez":
        lado = "alto" if sentido(p) > 0 else "baixo"
        cedo, tarde = map(data_br, p.faixa_inicio)
        return f"Passou a medir mais {lado} de repente, entre {cedo} e {tarde}."
    if s == "Mudou, tipo indefinido":
        return f"Deu sinal de mudança em {data_br(pontos['data'][p.atual.alerta])}, mas pode ser alarme falso."
    if s == "Poucos dados":
        if len(pontos) >= 12:
            return f"Há {len(pontos)} verificações, mas não foi possível calcular o que é normal para ele."
        return f"Só {len(pontos)} verificações até agora. Com 12 já dá para dizer o que é normal para ele."
    return "Continua medindo como sempre mediu."


def frase_completa(av, inst):
    """A frase da situação, mais o que também pesa na resposta "posso usar?" e a frase não diz."""
    texto = frase(av, inst)
    if ja_pode_ter_passado(av) and av.situacao not in ("Mudando aos poucos", "Fora do permitido", "Em conferência"):
        texto += " Além disso, o erro vem crescendo e pode já ter passado do permitido."
    if av.vencida:
        texto += f" A verificação está atrasada desde {data_br(av.proxima)}."
    if av.situacao == "Estável":
        if not av.ema:
            texto += " Falta cadastrar o erro permitido, então não dá para dizer se ele serve."
        if av.proxima is None:
            texto += " Falta cadastrar de quantos em quantos dias ele deve ser verificado."
    return texto


def sentido(p):
    """+1 se passou a medir mais alto, -1 se mais baixo: depois do início, contra antes."""
    pts = p.atual.pontos
    depois = pts["data"] >= p.inicio if p.tipo == "salto" else pts["data"] > p.inicio
    return 1 if pts["erro"][depois].mean() > pts["erro"][~depois].mean() else -1


def certeza(av):
    """Uma linha menor, embaixo da resposta: o que ainda é dúvida. Vazio se não houver."""
    p = av.principal
    if p is None or p.atual is None or av.situacao == "Em conferência":
        return ""
    if av.situacao == "Fora do permitido" and p.tipo in ("deriva", "salto"):
        return f"A mudança começou {texto_inicio(p)}."
    if av.situacao == "Repetindo pior" and p.atual.alerta is not None:
        return "O erro médio também deu alerta."
    if av.situacao == "Mudando aos poucos":
        cedo, tarde = map(data_br, p.faixa_inicio)
        texto = f"As datas são estimativas. O começo pode ter sido entre {cedo} e {tarde}."
        if p.previsao and p.previsao["cedo"] and p.previsao["cedo"] > av.data:
            fim = p.previsao["tarde"]
            texto += (" Ainda não dá para dar uma data final." if fim is None or (fim - av.data).days > 365
                      else f" O limite pode ser atingido até {data_br(fim)}.")
        return texto
    if av.situacao == "Mudou de uma vez":
        return "Mudança de uma vez não tem ritmo, então não há previsão. Se nada aconteceu nessa data, pode ser alarme falso."
    return ""


def o_que_fazer(av):
    p, texto = av.principal, O_QUE_FAZER[av.situacao]
    if ja_pode_ter_passado(av) and av.situacao not in ("Em conferência", "Fora do permitido"):
        return "Verificar agora e programar a calibração."
    if av.vencida and av.situacao in ("Estável", "Poucos dados"):
        return "Fazer a verificação, que está atrasada."
    if av.situacao == "Estável" and (not av.ema or av.proxima is None):
        return "Completar o cadastro do instrumento."
    if av.situacao == "Fora do permitido":
        return texto.format(desde=data_br(p.avaliar_desde))
    if av.situacao == "Repetindo pior" and p.atual.carta.repete_pior[p.atual.alerta_repeticao:].sum() > 1:
        return "Olhar fixação, limpeza, folga e operador."
    if av.situacao == "Mudou de uma vez":
        return texto.format(quando="nessa data")
    if av.situacao == "Mudando aos poucos":
        cedo = p.previsao and p.previsao["cedo"]
        if not cedo:
            return "Acompanhar de perto e programar a calibração."
        return texto.format(cedo=data_br(cedo))
    if av.situacao == "Poucos dados" and p is not None and p.atual is None:
        return "Fazer a primeira verificação depois do ajuste."
    return texto


# --- R&R --------------------------------------------------------------------
def pct(valor):
    return num(valor, 1) + "%"


VEREDITO_RR = {"Aceitável": "Sim, é confiável", "Depende do uso": "Em parte", "Não aceitável": "Não é confiável"}


def frase_rr(e, descricao):
    nome = f"{descricao} {e.instrumento}"
    if e.principal is None:
        return f"O estudo {e.estudo} ({nome}) não pôde ser calculado: " + "; ".join(e.motivos) + "."
    c = e.principal
    texto = f"Medindo com {nome}, o erro de medir equivale a {pct(e.percentual)} da variação do estudo. "
    texto += {"Aceitável": "Até 10% é bom.", "Depende do uso": "Até 10% seria bom; acima de 30%, ruim."}.get(
        e.veredito, "Acima de 30% é ruim.")
    if c.repetitividade == c.reprodutibilidade:
        return texto
    if c.repetitividade > c.reprodutibilidade:
        return texto + " A maior parte vem do instrumento: medir a mesma peça de novo dá outro valor."
    return texto + " A maior parte vem das pessoas: cada uma encontra um valor diferente na mesma peça."


def fazer_rr(e):
    if e.principal is None:
        return "Corrigir ou completar os dados do estudo."
    if e.veredito == "Aceitável":
        return "Nada a corrigir. O sistema de medição serve."
    causa = ("Verificar fixação, limpeza, folga e resolução do instrumento."
             if e.principal.repetitividade >= e.principal.reprodutibilidade
             else "Padronizar o modo de medir e treinar os operadores.")
    return causa + (" Antes disso, não usar para aprovar ou reprovar peças." if e.veredito == "Não aceitável"
                    else " Quem responde pela qualidade decide se serve para esse uso.")


# --- tendência e linearidade ------------------------------------------------
def frase_linearidade(e, descricao, unidade, casas):
    nome = f"{descricao} {e.instrumento}"
    if e.motivos:
        return f"O estudo {e.estudo} ({nome}) não pôde ser calculado: " + "; ".join(e.motivos) + "."
    if e.p_inclinacao is None:
        igual = "Faltam padrões para saber se ele erra igual em toda a faixa."
    elif e.muda_com_tamanho:
        igual = f"Mas não erra igual em toda a faixa: o erro {'sobe' if e.inclinacao > 0 else 'desce'} conforme o valor medido aumenta."
        if e.veredito != "Dentro do permitido":
            igual = "Não" + igual[len("Mas não"):]
    else:
        igual = "Não há sinal de que o erro mude ao longo da faixa."
    pior = e.tendencias.loc[e.tendencias["erro"].abs().idxmax()]
    texto = (f"{igual} O maior erro médio do {nome} é {num(pior['erro'], casas + 1, True)} {unidade}, ao medir "
             f"{num(pior['referencia'], casas if pior['referencia'] % 1 else 0)} {unidade}")
    return texto + (f" ({pct(100 * abs(pior['erro']) / e.ema)} do permitido)." if e.ema else ".")


def fazer_linearidade(e):
    return {
        "Sem resultado": "Corrigir os dados do estudo.",
        "Fora do permitido": "Não usar na faixa em que o erro passa do permitido; ajustar e repetir o estudo.",
        "Perto do limite": "Repetir com mais leituras: a margem de dúvida chega ao erro permitido.",
        "Dentro do permitido": "Nada a corrigir agora." + (" Lembrar que o erro muda conforme o valor medido."
                                                           if e.muda_com_tamanho else ""),
        "Poucas leituras para concluir": "Repetir com mais leituras em cada padrão.",
        "Sem EMA para comparar": "Definir o erro máximo permitido do instrumento.",
    }[e.veredito]


# --- nomes das telas e ajuda -------------------------------------------------
NOME_TELA = {"R&R": "O método de medir é confiável?", "Tendência e linearidade": "Erra igual em toda a faixa?"}

PALAVRAS = """
**Palavras usadas aqui**
- **Padrão:** uma peça ou equipamento de valor conhecido, usado para conferir o instrumento.
- **Verificação:** medir o padrão e ver quanto o instrumento errou.
- **Calibração:** conferência completa, com certificado. Se o erro for grande, o instrumento é ajustado.
- **Erro permitido (EMA):** o máximo que o instrumento pode errar e ainda servir.
"""
RESPOSTAS_USO = """
- **Não use até verificar:** passou do erro permitido, pode já ter passado ou tem dado suspeito.
- **Use com atenção:** tem algum alerta, poucos dados, verificação atrasada ou cadastro incompleto.
- **Pode usar:** medindo como sempre e com a verificação em dia.

A resposta ajuda a decidir, mas não substitui a calibração.
"""
AJUDA = {
    "Resumo": "Comece pela frase do topo. Depois veja os instrumentos, do mais urgente para o menos urgente.\n"
              + RESPOSTAS_USO + "\nNo gráfico, a barra compara o tamanho do último erro com o máximo que o instrumento pode errar. Se ele pode errar 0,020 mm e errou 0,017 mm, dá 85%. Em 100%, chegou ao limite.\n" + PALAVRAS,
    "Instrumentos": "A lista completa, para procurar e comparar. A ordem é a mesma do Resumo.\n" + RESPOSTAS_USO + PALAVRAS,
    "Histórico": "**Primeiro gráfico:** quanto o instrumento errou em cada dia. Perto de zero é bom.\n"
                 "- Entre as linhas tracejadas fica o normal dele. Sair dali quer dizer que ele mudou.\n"
                 "- As linhas vermelhas são o erro permitido. Passar delas quer dizer que ele não serve.\n"
                 "- O losango laranja é um alerta: o ponto saiu do normal ou completou 9 seguidos do mesmo lado do centro. "
                 "Nesse segundo caso ele pode estar entre as linhas.\n\n"
                 "**Segundo gráfico:** se as leituras feitas no mesmo dia deram valores parecidos. Quanto mais baixo, melhor.\n"
                 + RESPOSTAS_USO + PALAVRAS,
    "R&R": "Várias pessoas medem as mesmas peças mais de uma vez. Se os valores não batem, o erro está em medir, e não nas peças.\n\n"
           "O gráfico mostra o tamanho desse erro. Quanto mais curta a barra, melhor.\n\n"
           "Este estudo avalia o modo de medir em um dia. Ele não diz quando um problema começou: isso está no Histórico.",
    "Tendência e linearidade": "O mesmo instrumento mede vários padrões, do menor ao maior. Assim dá para ver se ele erra mais nos "
                               "valores grandes ou nos pequenos.\n\n"
                               "Cada losango é o erro médio em um padrão. Perto de zero é bom; passar da linha vermelha é ruim.\n" + PALAVRAS,
    "Conferência dos dados": "Aqui aparece tudo que o aplicativo estranhou na planilha: a linha, o motivo e o efeito no resultado.\n\n"
                             "**Fora da conta** quer dizer que a linha foi lida, mas não entrou em nenhum cálculo.",
}
