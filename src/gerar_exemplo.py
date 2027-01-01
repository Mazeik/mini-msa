"""Fase 0: cria a planilha modelo (vazia), a planilha de exemplo e o gabarito.

Os dados são inventados por sorteio, mas com uma "verdade" conhecida: sabemos em que dia
cada instrumento mudou. Nas próximas fases, o aplicativo lê só a planilha, e o gabarito
serve para conferir se ele descobriu a verdade.

Como rodar, na pasta do projeto:  .venv\\Scripts\\python -m src.gerar_exemplo
"""
import json
import math
from datetime import date, timedelta

import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from src.configuracao import DADOS

SEMENTE = 42
LEITURAS = 3                       # leituras por verificação
ULTIMA_DATA = date(2026, 12, 29)   # fixa: se usasse "hoje", os dados mudariam a cada dia
OPERADORES = ["OP-01", "OP-02", "OP-03"]

# ---------------------------------------------------------------------------
# 1. Explicação de cada coluna: (nome, obrigatória?, o que é, exemplo).
#    Serve para montar os cabeçalhos e também a aba "Como preencher".
# ---------------------------------------------------------------------------
ABAS = {
    "instrumentos": ("Cadastro: uma linha por instrumento.", [
        ("codigo", "sim", "Código único do instrumento. Não pode repetir.", "PQ-01"),
        ("descricao", "sim", "Nome do instrumento.", "Paquímetro digital 150 mm"),
        ("grandeza", "sim", "O que ele mede.", "comprimento"),
        ("unidade", "sim", "Unidade das medições. Deve ser igual à do padrão usado.", "mm"),
        ("resolucao", "sim", "Menor diferença que o instrumento mostra.", 0.01),
        ("faixa_min", "sim", "Menor valor que ele mede.", 0),
        ("faixa_max", "sim", "Maior valor que ele mede.", 150),
        ("ema", "para previsão", "Erro máximo admissível: quanto ele pode errar, para mais ou para menos, "
         "na unidade dele. Vem do processo ou da norma. Sem ele não há previsão.", 0.05),
        ("intervalo_dias", "sim", "De quantos em quantos dias deve ser verificado.", 7),
        ("local", "não", "Onde o instrumento fica.", "Laboratório"),
        ("ativo", "sim", "S se está em uso, N se não está.", "S"),
    ]),
    "padroes": ("Cadastro: uma linha por padrão (a peça ou massa de valor conhecido).", [
        ("codigo", "sim", "Código único do padrão. Não pode repetir.", "BP-50"),
        ("descricao", "sim", "Nome do padrão.", "Bloco-padrão 50 mm"),
        ("valor_referencia", "sim", "Valor verdadeiro do padrão, tirado do certificado.", 50),
        ("unidade", "sim", "Unidade do valor de referência.", "mm"),
        ("incerteza", "sim", "Dúvida sobre o valor do padrão, tirada do certificado.", 0.0005),
        ("validade", "sim", "Data em que o certificado vence.", date(2027, 12, 31)),
    ]),
    "verificacoes": ("A aba principal: cada linha é UMA leitura de um padrão. Três leituras no mesmo dia "
                     "são três linhas. Daqui saem o histórico, o início do problema e a previsão.", [
        ("data", "sim", "Dia da verificação.", date(2026, 7, 6)),
        ("instrumento", "sim", "Código cadastrado na aba instrumentos.", "PQ-01"),
        ("padrao", "sim", "Código cadastrado na aba padroes.", "BP-50"),
        ("leitura", "sim", "Número da leitura no dia: 1, 2, 3...", 1),
        ("valor", "sim", "O que o instrumento mostrou.", 50.01),
        ("operador", "não", "Código de quem mediu. Nunca o nome da pessoa.", "OP-01"),
        ("conferido", "não", "Deixe vazio. Escreva S só quando o aplicativo marcar o valor como suspeito "
         "e você confirmar que ele é real.", "S"),
    ]),
    "eventos": ("O que aconteceu com o instrumento: uma linha por acontecimento.", [
        ("data", "sim", "Dia do acontecimento.", date(2026, 5, 20)),
        ("instrumento", "sim", "Código cadastrado na aba instrumentos.", "PQ-01"),
        ("tipo", "sim", "calibração, ajuste, reparo, troca ou queda. Ajuste, reparo e troca começam uma "
         "história nova. Calibração sem ajuste não muda o instrumento.", "ajuste"),
        ("observacao", "não", "Comentário livre.", "Zero ajustado"),
    ]),
    "estudo_rr": ("Estudo de R&R: vários operadores medem as mesmas peças, mais de uma vez. "
                  "Cada linha é uma medição.", [
        ("estudo", "sim", "Código do estudo.", "RR-01"),
        ("data", "sim", "Dia do estudo.", date(2026, 11, 10)),
        ("instrumento", "sim", "Código cadastrado na aba instrumentos.", "PQ-02"),
        ("peca", "sim", "Número ou código da peça.", 1),
        ("operador", "sim", "Código de quem mediu. Nunca o nome da pessoa.", "OP-01"),
        ("repeticao", "sim", "Número da repetição: 1, 2, 3...", 1),
        ("valor", "sim", "O que o instrumento mostrou.", 25.03),
        ("tolerancia", "não", "Largura total da tolerância da peça (máximo menos mínimo). "
         "Repita o mesmo valor em todas as linhas do estudo.", 0.6),
    ]),
    "estudo_linearidade": ("Estudo de tendência e linearidade: o instrumento mede vários padrões, do começo "
                           "ao fim da faixa. Cada linha é uma leitura.", [
        ("estudo", "sim", "Código do estudo.", "LIN-01"),
        ("data", "sim", "Dia do estudo.", date(2026, 11, 17)),
        ("instrumento", "sim", "Código cadastrado na aba instrumentos.", "PQ-02"),
        ("padrao", "sim", "Código cadastrado na aba padroes. Use pelo menos 5 padrões.", "BP-50"),
        ("leitura", "sim", "Número da leitura: 1, 2, 3...", 1),
        ("valor", "sim", "O que o instrumento mostrou.", 50.01),
    ]),
}

# ---------------------------------------------------------------------------
# 2. Cadastros fictícios
# ---------------------------------------------------------------------------
# codigo, descricao, grandeza, unidade, resolucao, faixa_min, faixa_max, ema, intervalo_dias, local, ativo
INSTRUMENTOS = [
    ("PQ-01", "Paquímetro digital 150 mm", "comprimento", "mm", 0.01, 0, 150, 0.05, 7, "Oficina", "S"),
    ("PQ-02", "Paquímetro digital 150 mm", "comprimento", "mm", 0.01, 0, 150, 0.05, 7, "Laboratório", "S"),
    ("PQ-03", "Paquímetro digital 200 mm", "comprimento", "mm", 0.01, 0, 200, 0.05, 7, "Recebimento", "S"),
    ("MC-01", "Micrômetro externo 0-25 mm", "comprimento", "mm", 0.001, 0, 25, 0.008, 7, "Laboratório", "S"),
    ("MC-02", "Micrômetro externo 25-50 mm", "comprimento", "mm", 0.001, 25, 50, 0.008, 7, "Oficina", "S"),
    ("RC-01", "Relógio comparador digital", "comprimento", "mm", 0.001, 0, 10, 0.02, 7, "Oficina", "S"),
    ("BL-01", "Balança semianalítica", "massa", "g", 0.01, 0, 500, 0.05, 7, "Laboratório", "S"),
    ("BL-02", "Balança semianalítica", "massa", "g", 0.01, 0, 500, 0.05, 7, "Produção", "S"),
    ("TM-01", "Termômetro digital", "temperatura", "°C", 0.1, 0, 100, 1.0, 7, "Laboratório", "S"),
    ("TM-02", "Termômetro digital", "temperatura", "°C", 0.1, 0, 100, 1.0, 7, "Produção", "S"),
    ("MN-01", "Manômetro digital 0-10 bar", "pressão", "bar", 0.01, 0, 10, 0.1, 14, "Manutenção", "S"),
    ("TQ-01", "Torquímetro 10-100 N·m", "torque", "N·m", 0.1, 10, 100, 2.0, 7, "Manutenção", "S"),
]

VALIDADE = date(2027, 12, 31)
# codigo, descricao, valor_referencia, unidade, incerteza, validade
PADROES = [
    ("BP-05", "Bloco-padrão 5 mm", 5, "mm", 0.0005, VALIDADE),
    ("BP-10", "Bloco-padrão 10 mm", 10, "mm", 0.0005, VALIDADE),
    ("BP-40", "Bloco-padrão 40 mm", 40, "mm", 0.0005, VALIDADE),
    ("BP-50", "Bloco-padrão 50 mm", 50, "mm", 0.0005, VALIDADE),
    ("BP-75", "Bloco-padrão 75 mm", 75, "mm", 0.0005, VALIDADE),
    ("BP-100", "Bloco-padrão 100 mm", 100, "mm", 0.0005, VALIDADE),
    ("BP-140", "Bloco-padrão 140 mm", 140, "mm", 0.0005, VALIDADE),
    ("MP-200", "Massa-padrão 200 g", 200, "g", 0.001, VALIDADE),
    ("BT-50", "Banho térmico a 50 °C", 50, "°C", 0.1, VALIDADE),
    ("PP-06", "Pressão-padrão 6 bar", 6, "bar", 0.01, VALIDADE),
    ("TP-50", "Torque-padrão 50 N·m", 50, "N·m", 0.2, VALIDADE),
]

# ---------------------------------------------------------------------------
# 3. A verdade de cada instrumento
#    desvio_leitura: quanto uma leitura varia da outra, na unidade do instrumento
#    n: quantas verificações existem     virada: nº da última verificação ANTES da mudança
#    ritmo: deriva, em "desvios do erro médio" por intervalo de verificação
#    salto: tamanho do degrau, também em desvios do erro médio
# ---------------------------------------------------------------------------
VERDADE = {
    "PQ-01": dict(caso="deriva média", padrao="BP-50", desvio_leitura=0.012, n=52, virada=33, ritmo=0.2),
    "PQ-02": dict(caso="estável", padrao="BP-50", desvio_leitura=0.012, n=52),
    "PQ-03": dict(caso="poucos dados", padrao="BP-50", desvio_leitura=0.012, n=8),
    "MC-01": dict(caso="estável", padrao="BP-10", desvio_leitura=0.0018, n=52),
    "MC-02": dict(caso="deriva lenta", padrao="BP-40", desvio_leitura=0.0018, n=60, virada=30, ritmo=-0.1),
    "RC-01": dict(caso="deriva rápida", padrao="BP-05", desvio_leitura=0.0045, n=52, virada=35, ritmo=0.5),
    "BL-01": dict(caso="estável", padrao="MP-200", desvio_leitura=0.012, n=52),
    "BL-02": dict(caso="salto", padrao="MP-200", desvio_leitura=0.012, n=52, virada=38, salto=4),
    "TM-01": dict(caso="estável", padrao="BT-50", desvio_leitura=0.23, n=52),
    "TM-02": dict(caso="ajustado no meio", padrao="BT-50", desvio_leitura=0.23, n=65,
                  virada=27, ritmo=0.4, ajuste_apos=38),
    "MN-01": dict(caso="salto", padrao="PP-06", desvio_leitura=0.022, n=45, virada=35, salto=-6),
    "TQ-01": dict(caso="repete pior", padrao="TP-50", desvio_leitura=0.45, n=52, virada=38, piora=2.5),
}


def arredondar(valor, resolucao):
    """Arredonda para o que o visor do instrumento consegue mostrar."""
    casas = max(0, -math.floor(math.log10(resolucao)))
    return round(round(valor / resolucao) * resolucao, casas)


def sortear_datas(n, intervalo, sorteio):
    """n datas que terminam em ULTIMA_DATA, com até 1 dia de folga, como na vida real."""
    folgas = sorteio.integers(-1, 2, size=n)
    return [ULTIMA_DATA - timedelta(days=int(intervalo * (n - 1 - i))) + timedelta(days=int(folgas[i]))
            for i in range(n)]


def gerar_instrumento(cadastro, verdade, referencia, sorteio):
    """Devolve as linhas de verificação, os eventos e o gabarito de um instrumento."""
    codigo, resolucao, ema, intervalo = cadastro[0], cadastro[4], cadastro[7], cadastro[8]
    desvio = verdade["desvio_leitura"]
    desvio_medio = desvio / math.sqrt(LEITURAS)      # a média de 3 leituras varia menos que uma leitura
    datas = sortear_datas(verdade["n"], intervalo, sorteio)
    virada, ajuste = verdade.get("virada"), verdade.get("ajuste_apos")
    data_virada = datas[virada - 1] if virada else None

    linhas, eventos = [], []
    for i, dia in enumerate(datas, start=1):
        # Mudou só se já passou da virada e ainda não foi ajustado
        mudou = bool(virada) and i > virada and not (ajuste and i > ajuste)
        erro, espalhamento = 0.0, desvio
        if mudou:
            intervalos = (dia - data_virada).days / intervalo     # a deriva corre pelo calendário
            erro = (verdade.get("ritmo", 0) * intervalos + verdade.get("salto", 0)) * desvio_medio
            espalhamento = desvio * verdade.get("piora", 1)
        operador = OPERADORES[int(sorteio.integers(0, 3))]
        for leitura in range(1, LEITURAS + 1):
            valor = referencia + erro + sorteio.normal(0, espalhamento)
            linhas.append((dia, codigo, verdade["padrao"], leitura, arredondar(valor, resolucao), operador, None))

    gabarito = {"codigo": codigo, "caso": verdade["caso"], "padrao": verdade["padrao"], "ema": ema,
                "verificacoes": verdade["n"], "desvio_da_leitura": desvio,
                "ultima_verificacao_antes_da_mudanca": None, "data_dessa_verificacao": None,
                "primeira_verificacao_mudada": None, "tamanho_do_salto": None, "deriva_por_dia": None,
                "data_em_que_passa_do_ema": None, "data_do_ajuste": None}
    if virada:
        gabarito.update(ultima_verificacao_antes_da_mudanca=virada, data_dessa_verificacao=data_virada.isoformat(),
                        primeira_verificacao_mudada=datas[virada].isoformat())
    if "salto" in verdade:
        gabarito["tamanho_do_salto"] = round(verdade["salto"] * desvio_medio, 6)
    if "ritmo" in verdade:
        por_dia = verdade["ritmo"] * desvio_medio / intervalo
        gabarito["deriva_por_dia"] = round(por_dia, 8)
        if not ajuste:       # com ajuste, a deriva foi interrompida antes de chegar ao EMA
            gabarito["data_em_que_passa_do_ema"] = (
                data_virada + timedelta(days=math.ceil(ema / abs(por_dia)))).isoformat()
    if ajuste:
        dia_ajuste = datas[ajuste - 1] + timedelta(days=3)
        gabarito["data_do_ajuste"] = dia_ajuste.isoformat()
        eventos.append((dia_ajuste, codigo, "ajuste", "Ajustado depois de mostrar erro crescente"))
    return linhas, eventos, gabarito


def gerar_rr(sorteio):
    """R&R do PQ-02: 10 peças, 3 operadores, 3 repetições."""
    desvio_peca, desvio_repeticao = 0.10, 0.012
    efeito_operador = [0.0, 0.010, -0.008]           # cada operador puxa um pouco para um lado
    pecas = 25 + sorteio.normal(0, desvio_peca, 10)
    linhas = []
    for o, operador in enumerate(OPERADORES):
        for repeticao in range(1, 4):
            for p, real in enumerate(pecas, start=1):
                valor = real + efeito_operador[o] + sorteio.normal(0, desvio_repeticao)
                linhas.append(("RR-01", date(2026, 11, 10), "PQ-02", p, operador, repeticao,
                               arredondar(valor, 0.01), 0.6))
    return linhas, {"estudo": "RR-01", "instrumento": "PQ-02", "desvio_repetitividade": desvio_repeticao,
                    "efeito_de_cada_operador": dict(zip(OPERADORES, efeito_operador)),
                    "desvio_entre_pecas_no_sorteio": desvio_peca, "ha_interacao": False}


def gerar_linearidade(sorteio):
    """Linearidade do PQ-02: 5 padrões, 12 leituras. O erro cresce com o tamanho medido."""
    intercepto, inclinacao = -0.010, 0.0002          # erro zero em 50 mm, igual às verificações do PQ-02
    referencias = {p[0]: p[2] for p in PADROES}
    linhas = []
    for padrao in ["BP-10", "BP-40", "BP-75", "BP-100", "BP-140"]:
        ref = referencias[padrao]
        for leitura in range(1, 13):
            valor = ref + intercepto + inclinacao * ref + sorteio.normal(0, 0.012)
            linhas.append(("LIN-01", date(2026, 11, 17), "PQ-02", padrao, leitura, arredondar(valor, 0.01)))
    return linhas, {"estudo": "LIN-01", "instrumento": "PQ-02", "intercepto": intercepto, "inclinacao": inclinacao}


def gerar_dados():
    """Junta tudo: devolve as linhas de cada aba e o gabarito."""
    referencias = {p[0]: p[2] for p in PADROES}
    verificacoes, gabaritos = [], []
    eventos = [(date(2026, 6, 16), "BL-01", "calibração", "Calibração anual, sem ajuste"),
               # MN-01 caiu e alguém anotou. BL-02 também mudou de uma vez, mas ninguém registrou nada.
               ]
    for posicao, cadastro in enumerate(INSTRUMENTOS):
        # Um sorteio próprio por instrumento: mexer em um não altera os outros
        sorteio = np.random.default_rng([SEMENTE, posicao])
        verdade = VERDADE[cadastro[0]]
        linhas, novos, gabarito = gerar_instrumento(cadastro, verdade, referencias[verdade["padrao"]], sorteio)
        verificacoes += linhas
        eventos += novos
        gabaritos.append(gabarito)
        if cadastro[0] == "MN-01":
            dia = date.fromisoformat(gabarito["primeira_verificacao_mudada"]) - timedelta(days=5)
            eventos.append((dia, "MN-01", "queda", "Caiu da bancada"))
    verificacoes.sort(key=lambda linha: linha[0])    # ordem de data, como quem preenche no dia a dia
    eventos.sort(key=lambda linha: linha[0])
    rr, gabarito_rr = gerar_rr(np.random.default_rng([SEMENTE, 100]))
    linearidade, gabarito_lin = gerar_linearidade(np.random.default_rng([SEMENTE, 101]))
    dados = {"instrumentos": INSTRUMENTOS, "padroes": PADROES, "verificacoes": verificacoes,
             "eventos": eventos, "estudo_rr": rr, "estudo_linearidade": linearidade}
    gabarito = {"aviso": "Dados fictícios. O aplicativo nunca lê este arquivo; só os testes.",
                "semente": SEMENTE, "instrumentos": gabaritos, "rr": gabarito_rr, "linearidade": gabarito_lin}
    return dados, gabarito


# ---------------------------------------------------------------------------
# 4. Gravação em Excel
# ---------------------------------------------------------------------------
def formatar_cabecalho(aba):
    for celula in aba[1]:
        celula.font = Font(bold=True, color="FFFFFF")
        celula.fill = PatternFill("solid", fgColor="1F4E6B")
    aba.freeze_panes = "A2"


def gravar_planilha(caminho, dados):
    """Grava as 6 abas e a aba 'Como preencher'. dados vazio = planilha modelo."""
    livro = Workbook()
    ajuda = livro.active
    ajuda.title = "Como preencher"
    ajuda.append(["aba", "coluna", "obrigatória?", "o que colocar", "exemplo"])
    for nome, (resumo, colunas) in ABAS.items():
        ajuda.append([nome, None, None, resumo, None])
        for celula in ajuda[ajuda.max_row]:
            celula.font = Font(bold=True)
            celula.fill = PatternFill("solid", fgColor="E6E9E7")
        for coluna, obrigatoria, explicacao, exemplo in colunas:
            ajuda.append([nome, coluna, obrigatoria, explicacao, exemplo])
            if isinstance(exemplo, date):
                ajuda.cell(ajuda.max_row, 5).number_format = "dd/mm/yyyy"
    for letra, largura in zip("ABCDE", [20, 18, 15, 90, 28]):
        ajuda.column_dimensions[letra].width = largura
    for linha in ajuda.iter_rows(min_row=2):
        for celula in linha:
            celula.alignment = Alignment(wrap_text=True, vertical="top", horizontal="left")
    formatar_cabecalho(ajuda)

    resolucoes = {i[0]: i[4] for i in INSTRUMENTOS}
    for nome, (_, colunas) in ABAS.items():
        aba = livro.create_sheet(nome)
        titulos = [c[0] for c in colunas]
        aba.append(titulos)
        for linha in dados.get(nome, []):
            aba.append(linha)
        for posicao, titulo in enumerate(titulos, start=1):
            letra = get_column_letter(posicao)
            aba.column_dimensions[letra].width = 30 if titulo in ("descricao", "observacao") else 16
            if titulo in ("data", "validade"):
                # Formata também linhas vazias, para a data digitada aparecer como dd/mm/aaaa
                for numero in range(2, max(aba.max_row, 500) + 1):
                    aba.cell(numero, posicao).number_format = "dd/mm/yyyy"
            listas = {"tipo": '"calibração,ajuste,reparo,troca,queda"', "ativo": '"S,N"', "conferido": '"S"'}
            if titulo in listas:
                regra = DataValidation(type="list", formula1=listas[titulo], allow_blank=True)
                aba.add_data_validation(regra)
                regra.add(f"{letra}2:{letra}5000")
        # Mostra o valor com as casas do visor (50,10 em vez de 50,1)
        if "valor" in titulos and dados:
            col_valor, col_instr = titulos.index("valor") + 1, titulos.index("instrumento") + 1
            for numero in range(2, len(dados[nome]) + 2):
                casas = -math.floor(math.log10(resolucoes[aba.cell(numero, col_instr).value]))
                aba.cell(numero, col_valor).number_format = "0." + "0" * casas
        formatar_cabecalho(aba)
    livro.save(caminho)


def gerar_tudo(pasta=DADOS):
    pasta.mkdir(parents=True, exist_ok=True)
    dados, gabarito = gerar_dados()
    gravar_planilha(pasta / "modelo_msa.xlsx", {})
    gravar_planilha(pasta / "exemplo_msa.xlsx", dados)
    (pasta / "gabarito.json").write_text(json.dumps(gabarito, ensure_ascii=False, indent=2), encoding="utf-8")
    return dados


if __name__ == "__main__":
    for nome, linhas in gerar_tudo().items():
        print(f"{nome}: {len(linhas)} linhas")
    print(f"Arquivos gravados em {DADOS}")
