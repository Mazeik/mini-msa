"""Resumo e "posso usar hoje?": cada situação cai na resposta certa, ninguém se perde, e os botões levam ao detalhe."""
from datetime import date

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src import resumo
from src.estabilidade import SITUACOES
from src.textos import NOME_TELA, casas_do_par, erro_e_permitido, frase_completa, num, o_que_fazer
from src.uso import ATENCAO, NAO_USE, PODE, erro_usado, pode_usar, por_urgencia
from tests.test_telas import APP, CASOS, INST, RAMPA, caso


def em_dia(av):
    """Os casos terminam antes de 31/12: faz de conta que a avaliação é no dia da última verificação."""
    if av.principal:
        av.data = av.principal.trechos[-1].pontos["data"].iloc[-1]
    av.vencida = False
    return av


@pytest.fixture
def avaliacoes():
    return {s: em_dia(caso(**CASOS[s])) for s in SITUACOES}


def vencer_previsao(av):
    av.data = av.principal.previsao["cedo"]
    return av


@pytest.mark.parametrize("situacao", SITUACOES)
def test_resposta_de_cada_situacao(avaliacoes, situacao):
    av = avaliacoes[situacao]
    if situacao == "Mudando aos poucos":             # antes da data mais cedo
        av.data = av.principal.previsao["cedo"] - pd.Timedelta(days=1)
    esperado = {"Em conferência": NAO_USE, "Fora do permitido": NAO_USE, "Estável": PODE}.get(situacao, ATENCAO)
    assert pode_usar(av) == esperado


def test_previsao_que_ja_chegou_nao_deixa_usar():
    av = vencer_previsao(caso(RAMPA))
    assert pode_usar(av) == NAO_USE and "já ter passado" in frase_completa(av, INST)


def test_alerta_de_repeticao_nao_esconde_previsao_vencida():
    av = vencer_previsao(caso(RAMPA))
    repetindo = caso(**CASOS["Repetindo pior"])
    repetindo.data, repetindo.principal.previsao = av.data, av.principal.previsao
    assert repetindo.situacao == "Repetindo pior" and pode_usar(repetindo) == NAO_USE
    assert "já ter passado" in frase_completa(repetindo, INST) and "Verificar agora" in o_que_fazer(repetindo)


def test_estavel_so_e_aprovado_com_tudo_em_dia():
    atrasado = caso(**CASOS["Estável"])               # última verificação em julho; hoje é 31/12
    assert atrasado.vencida and pode_usar(atrasado) == ATENCAO
    assert "atrasada" in frase_completa(atrasado, INST) and "atrasada" in o_que_fazer(atrasado)
    sem_ema = em_dia(caso(CASOS["Estável"]["erros"], ema=None))
    assert pode_usar(sem_ema) == ATENCAO and "cadastrar o erro permitido" in frase_completa(sem_ema, INST)
    sem_intervalo = em_dia(caso(**CASOS["Estável"]))
    sem_intervalo.proxima = None
    assert pode_usar(sem_intervalo) == ATENCAO and "cadastrar de quantos" in frase_completa(sem_intervalo, INST)


def test_ninguem_se_perde(avaliacoes):
    grupos = resumo.agrupar(avaliacoes)
    assert [c for g in grupos.values() for c in g] == por_urgencia(avaliacoes)
    com_numero, sem_numero = resumo.tabela_erro_usado(avaliacoes)
    assert sorted([*com_numero["codigo"], *sem_numero]) == sorted(avaliacoes) and sem_numero == ["Em conferência"]


def test_frase_conta_certo():
    grupos = {NAO_USE: [], ATENCAO: [], PODE: ["A"]}
    assert resumo.frase_resumo(grupos, 0) == "1 instrumento: 1 pode ser usado. Nenhuma verificação atrasada."
    grupos[NAO_USE] = ["B", "C"]
    assert resumo.frase_resumo(grupos, 2) == ("3 instrumentos: 2 não devem ser usados até serem verificados e "
                                              "1 pode ser usado. Verificações atrasadas: 2.")


def test_agenda_mostra_atrasada():
    tabela = resumo.agenda({"PQ-01": caso(**CASOS["Estável"])}, date(2026, 12, 31))
    assert tabela.values.tolist() == [["Atrasada", "Verificar", "PQ-01"]]


def test_agenda_nao_se_contradiz():
    """Quem precisa ser verificado hoje aparece uma vez só, e não de novo com a data normal."""
    av = vencer_previsao(caso(RAMPA))
    tabela = resumo.agenda({"RC-01": av, "PQ-09": caso(**CASOS["Fora do permitido"])}, av.data)
    assert tabela[tabela["Instrumentos"] == "RC-01"].values.tolist() == [["Hoje", "Verificar e programar calibração", "RC-01"]]
    assert ["Hoje", "Separar do uso", "PQ-09"] in tabela.values.tolist()


def abrir():
    tela = AppTest.from_file(APP, default_timeout=60).run()
    assert not tela.exception and tela.title[0].value == "Resumo"
    return tela


def test_resumo_do_exemplo():
    tela = abrir()
    textos = " ".join(m.value for m in tela.markdown)
    assert ("12 instrumentos: 1 não deve ser usado até ser verificado, 8 pedem atenção e 3 podem ser usados") in textos
    assert all(f"**{c}**" in textos for c in ["RC-01", "PQ-01", "MC-02", "BL-01", "TQ-01", "BL-02", "MN-01", "TM-01",
                                            "PQ-03", "MC-01", "PQ-02", "TM-02"])
    assert "inventados" in tela.warning[0].value


def test_porcentagem_bate_com_a_conta_escrita_ao_lado():
    av = em_dia(caso(CASOS["Fora do permitido"]["erros"][:-1] + [0.04]))
    conta = erro_e_permitido(av, INST)
    errou, pode = (float(v.split()[0].replace(",", ".")) for v in conta.split(" de "))
    assert conta == "0,04 de 0,05 mm" and erro_usado(av) == pytest.approx(100 * errou / pode)


@pytest.mark.parametrize("erro,permitido,casas,esperado", [
    (0.08, 0.10, 2, "0,08 de 0,10"), (0.03, 0.05, 2, "0,03 de 0,05"), (0.017, 0.020, 3, "0,017 de 0,020"),
    (0.00433, 0.008, 3, "0,0043 de 0,0080"),         # 0,004 daria 50%, e não 54%
    (0.0502, 0.05, 2, "0,0502 de 0,0500"),           # passou do permitido: não pode parecer igual
    (0.0498, 0.05, 2, "0,0498 de 0,0500"), (0.05, 0.05, 2, "0,05 de 0,05"),
    (0.01, 0.025, 2, "0,010 de 0,025"), (0, 0.05, 2, "0,00 de 0,05")])
def test_mesmas_casas_sem_mudar_o_sentido(erro, permitido, casas, esperado):
    c = casas_do_par(erro, permitido, casas)
    assert f"{num(erro, c)} de {num(permitido, c)}" == esperado


def test_historico_responde_se_pode_usar():
    tela = abrir()
    tela.button(key="abrir_RC-01").click().run()
    assert f"{NAO_USE}.</b>" in " ".join(m.value for m in tela.markdown)


@pytest.mark.parametrize("botao,tela_certa", [("abrir_MN-01", "Histórico"), ("abrir_rr_RR-01", "R&R"),
                                              ("abrir_lin_LIN-01", "Tendência e linearidade"), ("abrir_dados", "Conferência dos dados")])
def test_botao_leva_ao_detalhe(botao, tela_certa):
    tela = abrir()
    tela.button(key=botao).click().run()
    assert not tela.exception and tela.title[0].value == NOME_TELA.get(tela_certa, tela_certa)
    if tela_certa == "Histórico":
        assert tela.selectbox[0].value == "MN-01"
