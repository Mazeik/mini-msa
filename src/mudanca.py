"""Início provável da mudança e previsão. Método do anexo A do CLAUDE.md: compara dois desenhos.

  deriva: o erro era estável e passou a subir ou descer aos poucos (uma reta que quebra)
  salto:  o erro mudou de uma vez (um degrau)

x = dias desde a primeira verificação; y = erro médio de cada verificação.
A "virada" é a última verificação antes da mudança.
"""
import numpy as np
from scipy import stats

HORIZONTE = 10 * 365      # além de 10 anos, não há data


def ajustar(x, y, viradas, forma):
    """Ajusta a reta quebrada ou o degrau em cada virada possível; guarda o tamanho do erro de cada ajuste."""
    lista = []
    for v in viradas:
        coluna = np.maximum(0, x - v) if forma == "deriva" else (x > v).astype(float)
        X = np.c_[np.ones(len(x)), coluna]
        b, *_ = np.linalg.lstsq(X, y, rcond=None)
        lista.append((float(((y - X @ b) ** 2).sum()), v, b, X))
    return lista


def analisar(x, y, limite):
    """limite = EMA (positivo). Devolve tipo, virada, faixa do início e janela em que o erro chega ao limite."""
    x, y, n = np.asarray(x, float), np.asarray(y, float), len(x)
    viradas = x[1:n - 3]                       # deixa 2 pontos antes e 3 depois
    deriva = ajustar(x, y, viradas, "deriva")
    salto = ajustar(x, y, viradas, "salto")
    sq_d, sq_s = min(a[0] for a in deriva), min(a[0] for a in salto)
    vantagem = n * np.log(sq_s / sq_d)         # > 0 favorece deriva; < 0 favorece salto
    tipo = "deriva" if vantagem > 2 else "salto" if vantagem < -2 else "indefinido"
    lista = salto if tipo == "salto" else deriva
    melhor = min(lista, key=lambda a: a[0])
    # Viradas quase tão boas quanto a melhor formam a "faixa provável" do início
    corte = melhor[0] * (1 + stats.f.ppf(0.95, 1, n - 3) / (n - 3))
    possiveis = [a for a in lista if a[0] <= corte]
    r = dict(tipo=tipo, virada=melhor[1], inicio=(min(a[1] for a in possiveis), max(a[1] for a in possiveis)))
    if tipo != "deriva":
        return r                               # salto ou indefinido: NÃO prevê
    r["reta"] = (float(melhor[2][0]), float(melhor[2][1]))    # nível antigo e ritmo por dia, para o gráfico
    sinal = 1 if melhor[2][1] > 0 else -1      # deriva para baixo: espelha
    futuro = np.arange(x[-1], x[-1] + HORIZONTE)
    t = stats.t.ppf(0.975, n - 3)

    def primeira(curva):
        return float(futuro[np.argmax(curva >= limite)]) if (curva >= limite).any() else None
    cedo, tarde = [], []
    r["centro"] = None
    for sq, v, b, X in possiveis:              # junta a incerteza da reta com a da virada
        Z = np.c_[np.ones(len(futuro)), futuro - v]
        meia = t * np.sqrt(np.einsum("ij,jk,ik->i", Z, np.linalg.inv(X.T @ X) * sq / (n - 3), Z))
        cedo.append(primeira(sinal * (Z @ b) + meia))
        tarde.append(primeira(sinal * (Z @ b) - meia))
        if v == melhor[1]:
            r["centro"] = primeira(sinal * (Z @ b))
    r["janela"] = (min((c for c in cedo if c is not None), default=None), None if None in tarde else max(tarde))
    return r
