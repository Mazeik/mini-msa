"""Fase 1: um teste para cada linha da tabela da seção 8 do CLAUDE.md."""
import hashlib
from datetime import date
from pathlib import Path

import pytest

from src.entrada import ErroPlanilha, ler_planilha
from src.estabilidade import avaliar
from src.gerar_exemplo import ABAS
from tests.apoio import HOJE, dados_limpos, ler, motivos

EXEMPLO = Path(__file__).resolve().parents[1] / "dados" / "exemplo_msa.xlsx"
DATA, INST, PADRAO, LEITURA, VALOR, CONFERIDO = 0, 1, 2, 3, 4, 6     # posições na aba verificacoes


def situacao(base):
    return avaliar(base, "PQ-01", HOJE).situacao


def test_planilha_limpa_nao_tem_problema():
    base = ler(dados_limpos())
    assert base.problemas.empty and len(base.verificacoes) == 45


@pytest.mark.parametrize("aba", ABAS)
def test_falta_aba(aba):
    with pytest.raises(ErroPlanilha, match=f"falta a aba '{aba}'"):
        ler(dados_limpos(), sem_aba=aba)


@pytest.mark.parametrize("aba,coluna", [(a, c[0]) for a, (_, cs) in ABAS.items() for c in cs])
def test_falta_coluna(aba, coluna):
    with pytest.raises(ErroPlanilha, match=f"'{aba}' falta a coluna: {coluna}"):
        ler(dados_limpos(), sem_coluna=(aba, coluna))


@pytest.mark.parametrize("escrito", ["pq01", "PQ-01 ", "pq 01"])
def test_outra_grafia(escrito):
    d = dados_limpos()
    d["verificacoes"][0][INST] = escrito
    base = ler(d)
    assert len(base.verificacoes) == 45 and "outra grafia -> lido como PQ-01" in motivos(base)


@pytest.mark.parametrize("coluna,valor", [(INST, "XX-99"), (INST, None), (PADRAO, "XX-99"), (PADRAO, None), (PADRAO, 0)])
def test_fora_do_cadastro(coluna, valor):
    d = dados_limpos()
    d["verificacoes"][0][coluna] = valor
    base = ler(d)
    assert len(base.verificacoes) == 44 and "fora do cadastro" in motivos(base)


@pytest.mark.parametrize("aba", ["instrumentos", "padroes"])
def test_codigo_repetido_no_cadastro(aba):
    d = dados_limpos()
    repetida = list(d[aba][0])
    repetida[0] = repetida[0].lower()               # repetido mesmo com outra grafia
    d[aba].append(repetida)
    with pytest.raises(ErroPlanilha, match="Código repetido"):
        ler(d)


@pytest.mark.parametrize("valor", [None, "semana passada", "06/07/2026", 0, date(2027, 3, 1)])
def test_data_ruim(valor):
    d = dados_limpos()
    d["verificacoes"][0][DATA] = valor
    base = ler(d)
    assert len(base.verificacoes) == 44 and "data" in motivos(base)


@pytest.mark.parametrize("valor", ["1.234", "1,234", "50.010"])
def test_ponto_ou_virgula_para_e_mostra_a_linha(valor):
    d = dados_limpos()
    d["verificacoes"][3][VALOR] = valor
    with pytest.raises(ErroPlanilha, match="verificacoes, linha 5"):
        ler(d)


@pytest.mark.parametrize("coluna,valor", [(VALOR, None), (VALOR, "ok"), (VALOR, "50,01"), (LEITURA, None), (LEITURA, "um")])
def test_valor_vazio_ou_texto(coluna, valor):
    d = dados_limpos()
    d["verificacoes"][0][coluna] = valor
    base = ler(d)
    assert len(base.verificacoes) == 44 and "vazio ou em texto -> linha fora da conta" in motivos(base)


@pytest.mark.parametrize("valor", [500.1, 0, 50.6, 200])
def test_valor_suspeito_ate_conferir(valor):
    """500,1 em vez de 50,01; zero; erro acima de 10 x EMA; fora da faixa do instrumento."""
    d = dados_limpos()
    d["verificacoes"][-1][VALOR] = valor
    base = ler(d)
    assert len(base.suspeitos) == 1 and situacao(base) == "Em conferência"
    d["verificacoes"][-1][CONFERIDO] = " s"
    base = ler(d)
    assert base.suspeitos.empty and len(base.verificacoes) == 45 and situacao(base) != "Em conferência"


def test_leitura_fora_da_faixa_mesmo_com_erro_pequeno():
    d = dados_limpos()
    d["instrumentos"][0][6] = 50                     # faixa até 50: as leituras de 50,01 passam dela
    base = ler(d)
    assert "fora da faixa" in motivos(base) and situacao(base) == "Em conferência"


def test_leitura_repetida_igual_usa_uma():
    d = dados_limpos()
    d["verificacoes"].append(list(d["verificacoes"][0]))
    base = ler(d)
    assert len(base.verificacoes) == 45 and "leitura repetida" in motivos(base) and situacao(base) != "Em conferência"


def test_leitura_repetida_diferente_fica_em_conferencia():
    d = dados_limpos()
    d["verificacoes"].append([*d["verificacoes"][0][:VALOR], 50.03, "OP-01", None])
    assert situacao(ler(d)) == "Em conferência"
    d["verificacoes"][-1][CONFERIDO] = "S"           # o usuário escolheu qual vale
    base = ler(d)
    assert situacao(base) != "Em conferência" and len(base.verificacoes) == 45


@pytest.mark.parametrize("ema", [None, 0, -1, "não sei"])
def test_ema_vazio_ou_zero(ema):
    d = dados_limpos()
    d["instrumentos"][0][7] = ema
    base = ler(d)
    av = avaliar(base, "PQ-01", HOJE)
    assert "sem previsão e sem aprovação" in motivos(base) and av.ema is None and "Sem EMA" in av.avisos[0]


@pytest.mark.parametrize("unidade", ["cm", None])
def test_unidade_diferente(unidade):
    d = dados_limpos()
    d["padroes"][0][3] = unidade
    base = ler(d)
    assert base.verificacoes.empty and "unidade do instrumento" in motivos(base) and situacao(base) == "Em conferência"


def test_padrao_vencido():
    d = dados_limpos()
    d["padroes"][0][5] = date(2026, 2, 1)
    base = ler(d)
    assert len(base.verificacoes) == 45 and "padrão vencido" in motivos(base)


def test_incerteza_grande():
    d = dados_limpos()
    d["padroes"][0][4] = 0.02
    base = ler(d)
    assert len(base.verificacoes) == 45 and "maior que 1/3" in motivos(base)


def test_mudanca_sem_evento_vira_alerta():
    base = ler(dados_limpos(erros=[0.01 * ((i % 3) - 1) for i in range(25)] + [0.04] * 4))
    av = avaliar(base, "PQ-01", HOJE)
    assert av.eventos.empty and av.situacao.startswith("Mud")


def test_verificacao_no_dia_do_ajuste_conta_como_depois():
    d = dados_limpos()
    d["eventos"].append([d["verificacoes"][30][DATA], "PQ-01", "Ajuste", None])
    base = ler(d)
    assert "mesmo dia" in motivos(base)
    assert [len(t.pontos) for t in avaliar(base, "PQ-01", HOJE).principal.trechos] == [10, 5]


def test_leituras_todas_iguais():
    d = dados_limpos()
    for linha in d["verificacoes"]:
        linha[VALOR] = 50.0
    av = avaliar(ler(d), "PQ-01", HOJE)
    assert av.principal.atual.carta.centro is None and "resolução" in av.avisos[0] and av.situacao != "Estável"


@pytest.mark.parametrize("posicao,valor", [(2, None), (2, "sei lá"), (0, None), (0, "maio")])
def test_evento_ilegivel_impede_conclusao(posicao, valor):
    """Se o ajuste se perdesse em silêncio, a conta atravessaria duas histórias."""
    d = dados_limpos()
    evento = [date(2026, 2, 20), "PQ-01", "ajuste", None]
    evento[posicao] = valor
    d["eventos"].append(evento)
    assert situacao(ler(d)) == "Em conferência"


def test_planilha_original_nao_muda():
    antes = hashlib.sha256(EXEMPLO.read_bytes()).hexdigest()
    base = ler_planilha(EXEMPLO, HOJE)
    for codigo in base.instrumentos.index:
        avaliar(base, codigo, HOJE)
    assert hashlib.sha256(EXEMPLO.read_bytes()).hexdigest() == antes
