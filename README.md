# Mini-MSA

Aplicativo que lê uma planilha Excel com verificações de instrumentos de medição e responde, para cada um:

- Posso usar hoje?
- Ele mudou? Desde quando?
- Quando pode passar do erro permitido?
- O método de medir é confiável (R&R)? Erra igual em toda a faixa (linearidade)?

Roda no próprio computador, no navegador. Nenhum dado sai da máquina, e a planilha nunca é alterada.

![Tela Resumo, com dados fictícios](docs/tela_resumo_4.jpg)

## Instalar e abrir no Windows

1. Instale o **Python 3.12 ou 3.13** (python.org).
2. Baixe este repositório: botão **Code > Download ZIP** (e extraia a pasta), ou `git clone`.
3. Dê dois cliques em **`abrir.bat`**.

Na primeira vez ele baixa as bibliotecas, então precisa de internet e leva alguns minutos. Depois abre direto e funciona sem internet. Para encerrar, feche a janela preta.

Não copie a pasta `.venv` de um computador para outro: ela é criada em cada máquina.

## Usar com os seus dados

O aplicativo abre com um exemplo fictício. Para usar os seus, preencha uma cópia de `dados/modelo_msa.xlsx` (a aba "Como preencher" explica cada coluna) e escolha o arquivo no menu lateral.

**Guarde planilhas reais fora desta pasta.** O `.gitignore` já impede que outras planilhas subam para o GitHub.

### Adaptar com o Claude

Se os seus dados estão em outro formato, abra esta pasta no Claude Code e peça, por exemplo:

> Leia o CLAUDE.md. Tenho estas planilhas de verificação em outro formato. Monte uma cópia de `dados/modelo_msa.xlsx` preenchida com elas, sem alterar os originais e sem mudar os cálculos. Mostre o que não deu para aproveitar e pergunte o que estiver ambíguo.

Antes de mostrar dados da empresa a uma ferramenta de IA, confirme com a empresa se isso é permitido.

## Limites

- Um alerta pede nova verificação, e não é diagnóstico. Com uma verificação por semana, um instrumento perfeito tem cerca de 51% de chance de gerar um alarme falso em 1 ano.
- As datas são estimativas e supõem que o ritmo continua.
- A regra do "posso usar hoje?" é uma proposta, não uma norma: quem responde pela qualidade precisa validar.
- Não substitui a calibração.

## Conferência dos cálculos

O R&R foi conferido com o exemplo clássico de 10 peças, 3 operadores e 3 repetições do manual de MSA da AIAG: 27,86% da variação do estudo, o mesmo valor que o Minitab publica. A tabela ANOVA também bate com a biblioteca `statsmodels`.

Para rodar os testes:

```
.venv\Scripts\python -m pytest
```

O escopo, os métodos e as decisões estão em `CLAUDE.md`.
