"""Anexos B.2 (R&R) e B.3 (linearidade) do CLAUDE.md, no formato das abas da planilha."""
from datetime import date

import pandas as pd

RR = """
A1: 0.29 -0.56 1.34 0.47 -0.80 0.02 0.59 -0.31 2.26 -1.36
A2: 0.41 -0.68 1.17 0.50 -0.92 -0.11 0.75 -0.20 1.99 -1.25
A3: 0.64 -0.58 1.27 0.64 -0.84 -0.21 0.66 -0.17 2.01 -1.31
B1: 0.08 -0.47 1.19 0.01 -0.56 -0.20 0.47 -0.63 1.80 -1.68
B2: 0.25 -1.22 0.94 1.03 -1.20 0.22 0.55 0.08 2.12 -1.62
B3: 0.07 -0.68 1.34 0.20 -1.28 0.06 0.83 -0.34 2.19 -1.50
C1: 0.04 -1.38 0.88 0.14 -1.46 -0.29 0.02 -0.46 1.77 -1.49
C2: -0.11 -1.13 1.09 0.20 -1.07 -0.67 0.01 -0.56 1.45 -1.77
C3: -0.15 -0.96 0.67 0.11 -1.45 -0.49 0.21 -0.49 1.87 -2.16
"""
LINEARIDADE = """
2: 2.7 2.5 2.4 2.5 2.7 2.3 2.5 2.5 2.4 2.4 2.6 2.4
4: 5.1 3.9 4.2 5.0 3.8 3.9 3.9 3.9 3.9 4.0 4.1 3.8
6: 5.8 5.7 5.9 5.9 6.0 6.1 6.0 6.1 6.4 6.3 6.0 6.1
8: 7.6 7.7 7.8 7.7 7.8 7.8 7.8 7.7 7.8 7.5 7.6 7.7
10: 9.1 9.3 9.5 9.3 9.4 9.5 9.5 9.5 9.6 9.2 9.3 9.4
"""
DIA = pd.Timestamp(date(2026, 11, 10))


def blocos(texto):
    for linha in texto.strip().splitlines():
        nome, valores = linha.split(":")
        yield nome, [float(v) for v in valores.split()]


def rr(tolerancia=8.0):
    linhas = [("RR", DIA, "X", str(p), nome[0], float(nome[1]), v, tolerancia)
              for nome, valores in blocos(RR) for p, v in enumerate(valores, start=1)]
    return pd.DataFrame(linhas, columns=["estudo", "data", "instrumento", "peca", "operador", "repeticao", "valor", "tolerancia"])


def linearidade():
    linhas = [("LIN", DIA, "X", f"P{nome}", float(i), v) for nome, valores in blocos(LINEARIDADE)
              for i, v in enumerate(valores, start=1)]
    return (pd.DataFrame(linhas, columns=["estudo", "data", "instrumento", "padrao", "leitura", "valor"]),
            {f"P{nome}": float(nome) for nome, _ in blocos(LINEARIDADE)})
