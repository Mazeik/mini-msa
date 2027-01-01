"""Planilha pequena e limpa para os testes: cada teste estraga um ponto dela e confere a reação."""
import io
from datetime import date, timedelta

from openpyxl import Workbook

from src.entrada import ler_planilha
from src.gerar_exemplo import ABAS

HOJE = date(2026, 12, 31)
INICIO = date(2026, 1, 5)


def dados_limpos(n=15, erros=None):
    """Um paquímetro, um bloco de 50 mm, n verificações semanais de 3 leituras."""
    erros = erros if erros is not None else [0.01 * ((i % 3) - 1) for i in range(n)]
    verificacoes = [[INICIO + timedelta(days=7 * i), "PQ-01", "BP-50", j + 1, round(50 + e + d, 6), "OP-01", None]
                    for i, e in enumerate(erros) for j, d in enumerate([-0.01, 0, 0.01])]
    return {"instrumentos": [["PQ-01", "Paquímetro", "comprimento", "mm", 0.01, 0, 150, 0.05, 7, "Lab", "S"]],
            "padroes": [["BP-50", "Bloco 50", 50, "mm", 0.0005, date(2027, 12, 31)]],
            "verificacoes": verificacoes, "eventos": [], "estudo_rr": [], "estudo_linearidade": []}


def planilha(dados, sem_aba=None, sem_coluna=None):
    """Monta o Excel na memória. sem_coluna = (aba, coluna)."""
    livro = Workbook()
    livro.remove(livro.active)
    for nome, (_, colunas) in ABAS.items():
        if nome == sem_aba:
            continue
        aba, titulos = livro.create_sheet(nome), [c[0] for c in colunas]
        tirar = titulos.index(sem_coluna[1]) if sem_coluna and sem_coluna[0] == nome else None
        for linha in [titulos, *dados[nome]]:
            aba.append([v for i, v in enumerate(linha) if i != tirar])
    arquivo = io.BytesIO()
    livro.save(arquivo)
    arquivo.seek(0)
    return arquivo


def ler(dados, **opcoes):
    """Lê e confere, em todo teste, que lidas = usadas + fora da conta."""
    base = ler_planilha(planilha(dados, **opcoes), HOJE)
    c = base.contagem
    assert (c["lidas"] == c["usadas"] + c["fora da conta"]).all() and (c["fora da conta"] >= 0).all()
    return base


def motivos(base):
    return " | ".join(base.problemas["motivo"] + " -> " + base.problemas["efeito"])
