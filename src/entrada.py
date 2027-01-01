"""Leitura e conferência da base (seção 8 do CLAUDE.md). Só lê: nunca altera a planilha.

A planilha é a base INTERNA do aplicativo. Ela pode ser preenchida por qualquer meio (à mão ou por
uma importação automática, ainda a definir); esta conferência vale do mesmo jeito.

Três reações possíveis:
  para            -> ErroPlanilha: não dá para continuar sem corrigir
  em conferência  -> o instrumento fica sem conclusão até alguém confirmar o valor
  aviso           -> a linha sai da conta, ou é usada com ressalva, e isso aparece na tela
"""
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime

import pandas as pd

from src.configuracao import PADRAO_MAX_FRACAO_EMA, SUSPEITO_VEZES_EMA
from src.gerar_exemplo import ABAS

TIPOS_EVENTO = {"calibracao": "calibração", "ajuste": "ajuste", "reparo": "reparo", "troca": "troca", "queda": "queda"}
NOVO_TRECHO = ("ajuste", "reparo", "troca")       # só estes começam uma história nova


class ErroPlanilha(Exception):
    """Problema que impede a leitura. A mensagem diz o que corrigir."""


@dataclass
class Base:
    instrumentos: pd.DataFrame
    padroes: pd.DataFrame
    verificacoes: pd.DataFrame                     # só as linhas usadas
    suspeitos: pd.DataFrame                        # fora da conta até serem conferidos
    eventos: pd.DataFrame
    problemas: pd.DataFrame                        # tudo que foi achado: aba, linha, valor, motivo, efeito
    contagem: pd.DataFrame                         # por aba: lidas = usadas + fora da conta
    bloqueados: dict = field(default_factory=dict)  # instrumento -> motivos que impedem qualquer conclusão
    rr: pd.DataFrame = None                         # leituras usadas dos estudos de R&R
    linearidade: pd.DataFrame = None                # leituras usadas dos estudos de linearidade
    estudos_bloqueados: dict = field(default_factory=dict)   # (aba, estudo) -> motivos


# --- funções pequenas de apoio ---------------------------------------------
def vazio(valor):
    return valor is None or valor is pd.NaT or (isinstance(valor, float) and pd.isna(valor)) or (
        isinstance(valor, str) and not valor.strip())


def sem_acento(texto):
    partes = unicodedata.normalize("NFD", str(texto))
    return "".join(c for c in partes if unicodedata.category(c) != "Mn").strip().lower()


def chave(codigo):
    """'pq01', 'PQ-01 ' e 'PQ 01' viram a mesma chave: PQ01."""
    if isinstance(codigo, float) and codigo.is_integer():
        codigo = int(codigo)
    return re.sub(r"[^A-Z0-9]", "", sem_acento(codigo).upper())


def numero(valor):
    """Devolve o número, ou None se a célula não for um número de verdade."""
    if isinstance(valor, bool) or vazio(valor) or not isinstance(valor, (int, float)):
        return None
    return float(valor) if abs(float(valor)) != float("inf") else None


def ponto_ambiguo(valor):
    """Texto como '1.234' ou '1,234': mil duzentos e trinta e quatro, ou um vírgula dois?"""
    return isinstance(valor, str) and re.fullmatch(r"\s*-?\d{1,3}[.,]\d{3}\s*", valor) is not None


def para_data(valor):
    if vazio(valor) or not isinstance(valor, (date, datetime, pd.Timestamp)):
        return None
    return pd.Timestamp(valor).normalize()


# --- leitura ----------------------------------------------------------------
class Conferencia:
    """Guarda os problemas encontrados enquanto a planilha é lida."""

    def __init__(self):
        self.problemas, self.bloqueados, self.estudos_bloqueados = [], {}, {}

    def anotar(self, aba, linha, valor, motivo, efeito):
        self.problemas.append((aba, linha, "" if vazio(valor) else str(valor), motivo, efeito))

    def bloquear(self, codigo, motivo, aba=None):
        """Sem aba, bloqueia um instrumento; com aba, bloqueia um estudo."""
        motivos = (self.estudos_bloqueados.setdefault((aba, codigo), []) if aba
                   else self.bloqueados.setdefault(codigo, []))
        if motivo not in motivos:
            motivos.append(motivo)


def abrir_abas(arquivo):
    try:
        abas = pd.read_excel(arquivo, sheet_name=None, dtype=object)
    except Exception as erro:
        raise ErroPlanilha(f"Não consegui abrir o arquivo como planilha Excel (.xlsx): {erro}") from erro
    abas = {sem_acento(nome): tabela for nome, tabela in abas.items()}
    faltas = []
    for nome, (_, colunas) in ABAS.items():
        if nome not in abas:
            faltas.append(f"falta a aba '{nome}'")
            continue
        tabela = abas[nome]
        tabela.columns = [sem_acento(c) for c in tabela.columns]
        ausentes = [c[0] for c in colunas if c[0] not in tabela.columns]
        if ausentes:
            faltas.append(f"na aba '{nome}' falta a coluna: {', '.join(ausentes)}")
        elif not tabela.columns.is_unique:
            faltas.append(f"na aba '{nome}' há coluna com nome repetido")
        else:
            tabela = tabela[[c[0] for c in colunas]].copy()
            tabela["linha"] = range(2, len(tabela) + 2)          # número da linha como no Excel
            cheias = [not all(vazio(v) for v in linha[:-1]) for linha in tabela.itertuples(index=False, name=None)]
            abas[nome] = tabela[pd.Series(cheias, index=tabela.index, dtype=bool)].reset_index(drop=True)
    if faltas:
        raise ErroPlanilha("A planilha está incompleta: " + "; ".join(faltas) + ".")
    return abas


def parar_se_ambiguo(abas):
    numericas = {"instrumentos": ["resolucao", "faixa_min", "faixa_max", "ema", "intervalo_dias"],
                 "padroes": ["valor_referencia", "incerteza"], "verificacoes": ["valor"],
                 "estudo_rr": ["valor", "tolerancia"], "estudo_linearidade": ["valor"]}
    achados = [f"{aba}, linha {linha}, coluna {coluna}: '{valor}'"
               for aba, colunas in numericas.items() for coluna in colunas
               for linha, valor in zip(abas[aba]["linha"], abas[aba][coluna]) if ponto_ambiguo(valor)]
    if achados:
        resto = f" (e mais {len(achados) - 10})" if len(achados) > 10 else ""
        raise ErroPlanilha("Há número escrito como texto, e não dá para saber se o ponto ou a vírgula separa "
                           "milhar ou decimal. Corrija: " + "; ".join(achados[:10]) + resto + ".")


def conferir_cadastro(tabela, aba, conf):
    """Tira linhas sem código e para se houver código repetido. Índice da tabela devolvida = código."""
    linhas, vistos = [], {}
    for registro in tabela.to_dict("records"):
        if vazio(registro["codigo"]) or not chave(registro["codigo"]):
            conf.anotar(aba, registro["linha"], registro["codigo"], "sem código", "linha fora da conta")
            continue
        k = chave(registro["codigo"])
        if k in vistos:
            raise ErroPlanilha(f"Código repetido na aba '{aba}': '{registro['codigo']}' nas linhas "
                               f"{vistos[k]} e {registro['linha']}. Cada código só pode aparecer uma vez.")
        vistos[k] = registro["linha"]
        codigo = registro["codigo"]
        registro["codigo"] = str(int(codigo) if isinstance(codigo, float) and codigo.is_integer() else codigo).strip()
        linhas.append(registro)
    return pd.DataFrame(linhas, columns=tabela.columns).set_index("codigo", drop=False)


def conferir_instrumentos(tabela, conf):
    tabela = conferir_cadastro(tabela, "instrumentos", conf)
    limpas = []
    for reg in tabela.to_dict("records"):
        def invalido(coluna, motivo, efeito):
            conf.anotar("instrumentos", reg["linha"], reg[coluna], f"{reg['codigo']}: {motivo}", efeito)
        for coluna, motivo, efeito in [
                ("ema", "EMA (erro máximo permitido) vazio, zero ou inválido", "sem previsão e sem aprovação"),
                ("resolucao", "resolução vazia, zero ou inválida", "números mostrados com 3 casas"),
                ("intervalo_dias", "intervalo vazio, zero ou inválido", "sem aviso de verificação vencida")]:
            n = numero(reg[coluna])
            if n is None or n <= 0:
                invalido(coluna, motivo, efeito)
                n = float("nan")
            reg[coluna] = n
        minimo, maximo = numero(reg["faixa_min"]), numero(reg["faixa_max"])
        if minimo is None or maximo is None or minimo >= maximo:
            invalido("faixa_max", "faixa de medição vazia ou contraditória", "não confere leitura fora da faixa")
            minimo = maximo = float("nan")
        reg["faixa_min"], reg["faixa_max"] = minimo, maximo
        ativo = sem_acento(reg["ativo"])[:1] if not vazio(reg["ativo"]) else ""
        if ativo not in ("s", "n"):
            invalido("ativo", "não diz se está ativo (S ou N)", "tratado como ativo")
        reg["ativo"] = ativo != "n"
        for coluna in ("descricao", "unidade", "local", "grandeza"):
            reg[coluna] = "" if vazio(reg[coluna]) else str(reg[coluna]).strip()
        limpas.append(reg)
    return pd.DataFrame(limpas, columns=tabela.columns).set_index("codigo", drop=False)


def conferir_padroes(tabela, conf):
    tabela = conferir_cadastro(tabela, "padroes", conf)
    limpas = []
    for reg in tabela.to_dict("records"):
        reg["valor_referencia"] = numero(reg["valor_referencia"])
        if reg["valor_referencia"] is None:
            conf.anotar("padroes", reg["linha"], None, f"{reg['codigo']}: valor de referência vazio ou inválido",
                        "verificações com este padrão ficam fora da conta")
            continue
        incerteza = numero(reg["incerteza"])
        if incerteza is None or incerteza < 0:
            conf.anotar("padroes", reg["linha"], reg["incerteza"], f"{reg['codigo']}: incerteza vazia ou inválida",
                        "usa, mas não dá para saber se o padrão serve")
            incerteza = float("nan")
        reg["incerteza"] = incerteza
        original, reg["validade"] = reg["validade"], para_data(reg["validade"])
        if reg["validade"] is None:
            conf.anotar("padroes", reg["linha"], original, f"{reg['codigo']}: validade vazia ou ilegível",
                        "usa, mas não dá para saber se o certificado está vencido")
        reg["unidade"] = "" if vazio(reg["unidade"]) else str(reg["unidade"]).strip()
        limpas.append(reg)
    return pd.DataFrame(limpas, columns=tabela.columns).set_index("codigo", drop=False)


def achar_codigo(valor, cadastro, aba, linha, nome, conf):
    """Traduz o código digitado para o do cadastro. Devolve None se não existir."""
    codigo = None if vazio(valor) else cadastro.get(chave(valor))
    if codigo is None:
        conf.anotar(aba, linha, valor, f"{nome} vazio ou fora do cadastro", "linha fora da conta")
    elif str(valor) != codigo:
        conf.anotar(aba, linha, valor, f"{nome} com outra grafia", f"lido como {codigo}")
    return codigo


def conferir_data(valor, aba, linha, hoje, conf):
    dia = para_data(valor)
    if dia is None:
        conf.anotar(aba, linha, valor, "data vazia ou ilegível", "linha fora da conta")
    elif dia > hoje:
        conf.anotar(aba, linha, dia.strftime("%d/%m/%Y"), "data no futuro", "linha fora da conta")
        return None
    return dia


def conferir_verificacoes(tabela, instrumentos, padroes, hoje, conf):
    cod_i, cod_p = {chave(c): c for c in instrumentos.index}, {chave(c): c for c in padroes.index}
    boas = []
    for reg in tabela.to_dict("records"):
        linha = reg["linha"]
        reg["data"] = conferir_data(reg["data"], "verificacoes", linha, hoje, conf)
        reg["instrumento"] = achar_codigo(reg["instrumento"], cod_i, "verificacoes", linha, "instrumento", conf)
        reg["padrao"] = achar_codigo(reg["padrao"], cod_p, "verificacoes", linha, "padrão", conf)
        for coluna, nome in [("valor", "valor"), ("leitura", "número da leitura")]:
            original, reg[coluna] = reg[coluna], numero(reg[coluna])
            if reg[coluna] is None:
                conf.anotar("verificacoes", linha, original, f"{nome} vazio ou em texto", "linha fora da conta")
        if any(reg[c] is None for c in ("data", "instrumento", "padrao", "valor", "leitura")):
            continue
        reg["conferido"] = not vazio(reg["conferido"]) and sem_acento(reg["conferido"]) in ("s", "sim")
        inst, pad = instrumentos.loc[reg["instrumento"]], padroes.loc[reg["padrao"]]
        if not inst["unidade"] or inst["unidade"] != pad["unidade"]:
            motivo = f"unidade do instrumento ('{inst['unidade']}') diferente da do padrão {reg['padrao']} ('{pad['unidade']}')"
            conf.anotar("verificacoes", linha, reg["instrumento"], motivo, "linha fora da conta; instrumento em conferência")
            conf.bloquear(reg["instrumento"], motivo)
            continue
        boas.append(reg)

    # Mesma leitura repetida: mesmo dia, instrumento, padrão e número de leitura
    grupos, unicas = {}, []
    for reg in boas:
        grupos.setdefault((reg["data"], reg["instrumento"], reg["padrao"], reg["leitura"]), []).append(reg)
    for grupo in grupos.values():
        conferidas = [r for r in grupo if r["conferido"]]
        if len({r["valor"] for r in grupo}) > 1 and len({r["valor"] for r in conferidas}) != 1:
            for r in grupo:
                r["suspeito"] = "mesma leitura aparece com valores diferentes"
            unicas += grupo
            continue
        fica = (conferidas or grupo)[0]
        unicas.append(fica)
        for r in grupo:
            if r is not fica:
                conf.anotar("verificacoes", r["linha"], r["valor"], f"leitura repetida (igual à linha {fica['linha']})",
                            "linha fora da conta")

    # Valores suspeitos e ressalvas do padrão
    for reg in unicas:
        inst, pad = instrumentos.loc[reg["instrumento"]], padroes.loc[reg["padrao"]]
        erro = abs(reg["valor"] - pad["valor_referencia"])
        if "suspeito" not in reg and not reg["conferido"]:
            if erro > SUSPEITO_VEZES_EMA * inst["ema"]:
                reg["suspeito"] = f"erro maior que {SUSPEITO_VEZES_EMA} vezes o permitido: pode ser erro de digitação"
            elif reg["valor"] < inst["faixa_min"] or reg["valor"] > inst["faixa_max"]:
                reg["suspeito"] = "valor fora da faixa do instrumento"
        reg.setdefault("suspeito", None)
        if reg["suspeito"]:
            conf.anotar("verificacoes", reg["linha"], reg["valor"], reg["suspeito"],
                        f"{reg['instrumento']} em conferência até corrigir ou marcar conferido = S")
    avisar_padroes(unicas, instrumentos, padroes, conf)
    colunas = [*tabela.columns, "suspeito"]
    tudo = pd.DataFrame(unicas, columns=colunas).sort_values(["data", "linha"]).reset_index(drop=True)
    suspeito = tudo["suspeito"].notna()
    return tudo[~suspeito].reset_index(drop=True), tudo[suspeito].reset_index(drop=True)


def avisar_padroes(linhas, instrumentos, padroes, conf, aba="verificacoes"):
    """Um aviso por instrumento e padrão, e não um por linha."""
    vencidas, pares = {}, {}
    for reg in linhas:
        par = (reg["instrumento"], reg["padrao"])
        pares.setdefault(par, reg["linha"])
        validade = padroes.loc[reg["padrao"], "validade"]
        if not pd.isna(validade) and reg["data"] > validade:
            vencidas.setdefault(par, []).append(reg["linha"])
    for (inst, pad), onde in vencidas.items():
        conf.anotar(aba, onde[0], pad, f"{inst}: padrão vencido na data da medição ({len(onde)} linhas)",
                    "usa, com ressalva")
    for (inst, pad), linha in pares.items():
        if padroes.loc[pad, "incerteza"] > PADRAO_MAX_FRACAO_EMA * instrumentos.loc[inst, "ema"] * (1 + 1e-9):
            conf.anotar(aba, linha, pad, f"{inst}: incerteza do padrão maior que 1/3 do erro permitido",
                        "usa, com ressalva: o padrão pode não servir")


def conferir_eventos(tabela, instrumentos, verificacoes, hoje, conf):
    codigos = {chave(c): c for c in instrumentos.index}
    boas = []
    for reg in tabela.to_dict("records"):
        linha = reg["linha"]
        reg["instrumento"] = achar_codigo(reg["instrumento"], codigos, "eventos", linha, "instrumento", conf)
        tipo = None if vazio(reg["tipo"]) else TIPOS_EVENTO.get(sem_acento(reg["tipo"]))
        if tipo is None:
            conf.anotar("eventos", linha, reg["tipo"], "tipo de evento vazio ou desconhecido", "linha fora da conta")
        original, reg["data"] = reg["data"], conferir_data(reg["data"], "eventos", linha, hoje, conf)
        if reg["instrumento"] is None or tipo is None or reg["data"] is None:
            # Perder um ajuste faria a conta atravessar duas histórias: melhor não concluir nada
            if reg["instrumento"] and (tipo is None or (para_data(original) is None and tipo in NOVO_TRECHO)):
                conf.bloquear(reg["instrumento"], f"evento ilegível na linha {linha} da aba eventos (pode ser um ajuste)")
            continue
        reg["tipo"] = tipo
        reg["observacao"] = "" if vazio(reg["observacao"]) else str(reg["observacao"])
        mesmo_dia = (verificacoes["instrumento"] == reg["instrumento"]) & (verificacoes["data"] == reg["data"])
        if tipo in NOVO_TRECHO and mesmo_dia.any():
            conf.anotar("eventos", linha, reg["data"].strftime("%d/%m/%Y"),
                        f"{reg['instrumento']}: verificação no mesmo dia do {tipo}", "verificação conta como depois dele")
        boas.append(reg)
    return pd.DataFrame(boas, columns=tabela.columns).sort_values(["data", "linha"]).reset_index(drop=True)


def rotulo(valor):
    """Peça 1, 1.0 e '1 ' são a mesma peça."""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip().upper()


def conferir_estudo(tabela, aba, instrumentos, padroes, hoje, conf):
    """Confere as leituras de R&R ou de linearidade. Dado duvidoso bloqueia o estudo, e não o instrumento."""
    rr = aba == "estudo_rr"
    cod_i, cod_p = {chave(c): c for c in instrumentos.index}, {chave(c): c for c in padroes.index}
    textos = ["estudo", "peca", "operador"] if rr else ["estudo"]
    contador = "repeticao" if rr else "leitura"
    identidade = ["estudo", "peca", "operador", "repeticao"] if rr else ["estudo", "padrao", "leitura"]
    boas = []
    for reg in tabela.to_dict("records"):
        linha = reg["linha"]
        for coluna in textos:
            if vazio(reg[coluna]):
                conf.anotar(aba, linha, None, f"{coluna} vazio", "linha fora da conta")
                reg[coluna] = None
            else:
                reg[coluna] = rotulo(reg[coluna])
        reg["data"] = conferir_data(reg["data"], aba, linha, hoje, conf)
        reg["instrumento"] = achar_codigo(reg["instrumento"], cod_i, aba, linha, "instrumento", conf)
        if not rr:
            reg["padrao"] = achar_codigo(reg["padrao"], cod_p, aba, linha, "padrão", conf)
        for coluna in ("valor", contador):
            original, reg[coluna] = reg[coluna], numero(reg[coluna])
            if reg[coluna] is None:
                conf.anotar(aba, linha, original, f"{coluna} vazio ou em texto", "linha fora da conta")
        if any(reg[c] is None for c in {*identidade, "data", "instrumento", "valor"}):
            continue
        inst = instrumentos.loc[reg["instrumento"]]
        motivo = None
        if not rr:
            pad = padroes.loc[reg["padrao"]]
            if not inst["unidade"] or inst["unidade"] != pad["unidade"]:
                motivo = f"unidade do instrumento ('{inst['unidade']}') diferente da do padrão ('{pad['unidade']}')"
            elif abs(reg["valor"] - pad["valor_referencia"]) > SUSPEITO_VEZES_EMA * inst["ema"]:
                motivo = f"erro maior que {SUSPEITO_VEZES_EMA} vezes o permitido: pode ser erro de digitação"
        if motivo is None and (reg["valor"] < inst["faixa_min"] or reg["valor"] > inst["faixa_max"]):
            motivo = "valor fora da faixa do instrumento"
        if motivo:
            conf.anotar(aba, linha, reg["valor"], motivo, f"estudo {reg['estudo']} sem resultado até corrigir")
            conf.bloquear(reg["estudo"], f"linha {linha}: {motivo}", aba)
            continue
        boas.append(reg)

    vistas, unicas = {}, []
    for reg in boas:
        anterior = vistas.setdefault(tuple(reg[c] for c in identidade), reg)
        if anterior is reg:
            unicas.append(reg)
        elif anterior["valor"] == reg["valor"] and anterior["instrumento"] == reg["instrumento"]:
            conf.anotar(aba, reg["linha"], reg["valor"], f"leitura repetida (igual à linha {anterior['linha']})",
                        "linha fora da conta")
        else:
            motivo = f"a mesma leitura aparece com dados diferentes nas linhas {anterior['linha']} e {reg['linha']}"
            conf.anotar(aba, reg["linha"], reg["valor"], motivo, f"estudo {reg['estudo']} sem resultado até corrigir")
            conf.bloquear(reg["estudo"], motivo, aba)
    donos = {}
    for reg in unicas:
        if donos.setdefault(reg["estudo"], reg["instrumento"]) != reg["instrumento"]:
            conf.bloquear(reg["estudo"], "o estudo mistura mais de um instrumento", aba)
    for (onde, estudo), motivos in conf.estudos_bloqueados.items():
        if onde == aba and "o estudo mistura mais de um instrumento" in motivos:
            conf.anotar(aba, None, estudo, "o estudo mistura mais de um instrumento", "estudo sem resultado até corrigir")
    if rr:
        conferir_tolerancia(unicas, conf)
    else:
        avisar_padroes(unicas, instrumentos, padroes, conf, aba)
    return pd.DataFrame(unicas, columns=tabela.columns)


def conferir_tolerancia(linhas, conf):
    """A tolerância vale para o estudo inteiro: se vier inválida ou contraditória, não é usada."""
    por_estudo = {}
    for reg in linhas:
        por_estudo.setdefault(reg["estudo"], []).append(reg)
    for estudo, grupo in por_estudo.items():
        valores = {numero(r["tolerancia"]) if not vazio(r["tolerancia"]) else "vazia" for r in grupo}
        usada = None
        if valores != {"vazia"}:
            validas = {v for v in valores if v not in (None, "vazia") and v > 0}
            if len(validas) == 1 and len(valores) == 1:
                usada = validas.pop()
            else:
                conf.anotar("estudo_rr", grupo[0]["linha"], ", ".join(map(str, valores)),
                            f"{estudo}: tolerância inválida ou diferente entre as linhas", "% da tolerância não calculada")
        for r in grupo:
            r["tolerancia"] = usada


def ler_planilha(arquivo, hoje=None):
    """Lê a planilha (caminho ou arquivo aberto) e devolve uma Base já conferida."""
    hoje = pd.Timestamp(hoje or date.today()).normalize()
    abas, conf = abrir_abas(arquivo), Conferencia()
    parar_se_ambiguo(abas)
    instrumentos = conferir_instrumentos(abas["instrumentos"], conf)
    padroes = conferir_padroes(abas["padroes"], conf)
    verificacoes, suspeitos = conferir_verificacoes(abas["verificacoes"], instrumentos, padroes, hoje, conf)
    eventos = conferir_eventos(abas["eventos"], instrumentos, verificacoes, hoje, conf)
    rr, linearidade = (conferir_estudo(abas[aba], aba, instrumentos, padroes, hoje, conf)
                       for aba in ("estudo_rr", "estudo_linearidade"))
    contagem = pd.DataFrame([(nome, len(abas[nome]), len(usada), len(abas[nome]) - len(usada)) for nome, usada in
                             [("instrumentos", instrumentos), ("padroes", padroes),
                              ("verificacoes", verificacoes), ("eventos", eventos),
                              ("estudo_rr", rr), ("estudo_linearidade", linearidade)]],
                            columns=["aba", "lidas", "usadas", "fora da conta"])
    problemas = pd.DataFrame(conf.problemas, columns=["aba", "linha", "valor", "motivo", "efeito"])
    return Base(instrumentos, padroes, verificacoes, suspeitos, eventos, problemas, contagem, conf.bloqueados,
                rr, linearidade, conf.estudos_bloqueados)
