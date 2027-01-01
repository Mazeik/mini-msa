"""Responde "posso usar hoje?". Regra proposta pelo Claude e aprovada pelo John em 01/01/2027 (seção 6.8 do CLAUDE.md).

Não calcula nada novo: só traduz a situação. Não é norma; no uso real, a qualidade da empresa precisa validar.
"""
NAO_USE, ATENCAO, PODE = "Não use até verificar", "Use com atenção", "Pode usar"
RESPOSTAS = [NAO_USE, ATENCAO, PODE]


def ja_pode_ter_passado(av):
    """A previsão diz que o erro já pode ter chegado ao permitido. Olha todos os padrões, e não só o que
    decide a situação: um alerta de repetição, por exemplo, esconderia um desgaste já no limite."""
    return any(p.previsao and p.previsao["cedo"] is not None and p.previsao["cedo"] <= av.data for p in av.padroes)


def pode_usar(av):
    if av.situacao in ("Em conferência", "Fora do permitido") or ja_pode_ter_passado(av):
        return NAO_USE
    # Sem erro permitido ou sem intervalo cadastrado não há como aprovar: falta com o que comparar
    if av.situacao != "Estável" or av.vencida or not av.ema or av.proxima is None:
        return ATENCAO
    return PODE


def erro_usado(av):
    """Último erro em % do permitido, ou None se não há número confiável para comparar."""
    p = av.principal
    if av.situacao == "Em conferência" or p is None or p.ultimo_erro is None or not av.ema:
        return None
    return 100 * abs(p.ultimo_erro) / av.ema


def por_urgencia(avaliacoes):
    """Códigos na mesma ordem em todas as telas: a resposta e, dentro dela, quem mais usou do erro permitido.
    Quem não tem número vem antes, porque ninguém sabe quanto usou."""
    def chave(codigo):
        usado = erro_usado(avaliacoes[codigo])
        return RESPOSTAS.index(pode_usar(avaliacoes[codigo])), float("-inf") if usado is None else -usado, codigo
    return sorted(avaliacoes, key=chave)
