"""Valores ajustáveis do aplicativo (seção 6.5 do CLAUDE.md) e caminhos das pastas.

São propostas, ainda a confirmar pelo John (seção 12). Mude aqui, e não no meio do código.
"""
from pathlib import Path

# Pastas
RAIZ = Path(__file__).resolve().parents[1]
DADOS = RAIZ / "dados"
SAIDAS = RAIZ / "saidas"

# Cartas de controle e alertas
VERIFICACOES_REFERENCIA = 25   # primeiras verificações do trecho, de onde saem os limites
MINIMO_PARA_LIMITES = 12       # com menos que isso, não há limites
PONTOS_SEGUIDOS = 9            # pontos do mesmo lado da linha central que geram alerta
VERIFICACOES_APOS_ALERTA = 3   # espera antes de dizer tipo, início e previsão
RAZAO_TROCA_CARTA = 1.5        # acima disso, troca X-barra por individuais

# Conferência dos dados
SUSPEITO_VEZES_EMA = 10        # erro maior que 10 x EMA é suspeito de digitação
PADRAO_MAX_FRACAO_EMA = 1 / 3  # incerteza máxima do padrão, em fração do EMA

# R&R
ALFA_INTERACAO = 0.05
RR_BOM = 10                    # % da variação do estudo
RR_LIMITE = 30
NDC_MINIMO = 5
