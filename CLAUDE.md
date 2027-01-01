# Mini-MSA: aplicativo de análise de instrumentos de medição

> Este arquivo é lido pelo Claude Code no início de cada sessão. Ele define o projeto, as regras de trabalho e as fases.
> Dono do projeto: John (Engenheiro de Produção). Repositório pessoal de portfólio.
> Versão 1.1 do escopo, de 31/12/2026. Mudou da 1.0: espera de 3 verificações depois do alerta (D10) e taxas de alarme falso corrigidas. Os números de referência foram calculados e testados antes de entrar aqui (anexos A e B).

---

## 1. Objetivo

Um aplicativo simples, que roda no computador do usuário e lê uma planilha Excel, para responder sobre cada instrumento de medição:

1. **Posso confiar nele hoje?**
2. **Como ele se comportou até aqui?** (histórico)
3. **Se mudou, desde quando?** (início provável, com faixa)
4. **Quando vai passar do erro permitido?** (previsão, com faixa, ou "ainda não dá para dizer")
5. **O método de medição presta?** (R&R, tendência e linearidade)

**Para quem:** quem controla instrumentos no Excel e não tem Minitab. A tela precisa ser entendida por quem nunca estudou estatística.

**Princípio:** primeiro a resposta em uma frase, depois o gráfico, depois os números. O aplicativo **nunca mostra certeza que os dados não dão**.

### O que ele faz e o que fica fora

| Minitab | Mini-MSA | Fase |
|---|---|---|
| Cartas de controle (estabilidade) | Sim, com início provável e previsão | 2 e 3 |
| R&R cruzado (ANOVA e média-amplitude) | Sim | 4 |
| Tendência e linearidade | Sim | 5 |
| Relatório | Excel | 6 |
| R&R por atributos (passa/não passa) | Não na versão 1 | — |
| R&R aninhado (ensaio que destrói a amostra) | Não na versão 1 | — |
| Capabilidade, DOE, regressão geral | Não | — |

Também ficam fora: login, servidor, banco de dados, acesso pela internet, sensores, machine learning, cálculo de incerteza de medição e emissão de certificado. O aplicativo **não substitui a calibração** nem decide o intervalo dela: ele mostra evidência para quem decide.

**Não usar** o nome, o logotipo, os textos ou as telas do Minitab. O nome só pode aparecer no README, como fonte de um número de conferência.

---

## 2. Conceitos que não podem ser confundidos

São os erros mais prováveis deste projeto. Leia antes de cada fase.

1. **Limite de controle não é erro permitido.** O limite de controle (LSC/LIC) sai do próprio histórico e diz se o instrumento **mudou**. O **EMA** (erro máximo admissível) vem do processo ou da norma e diz se ele **ainda serve**. A previsão é sempre contra o EMA. Sem EMA cadastrado, não há previsão.
2. **Estabilidade não é R&R.** R&R é uma foto: separa o erro do instrumento e o do operador num dia. Ele **não** diz quando o problema começou. Só as verificações repetidas contra um padrão, ao longo do tempo, dizem.
3. **Alerta não é diagnóstico.** Um alerta pede nova verificação, não calibração imediata. Com uma verificação por semana, um instrumento perfeito tem cerca de 51% de chance de gerar um alerta falso em 1 ano (simulação com as três regras da seção 6.2). Com uma por mês, cerca de 17%.
4. **No momento do alerta quase nunca dá para prever a data.** Na simulação com deriva média, só 31% dos casos já podiam ser chamados de deriva 3 verificações depois do alerta; 8 depois, 65%. O aplicativo precisa dizer "ainda não dá para saber" sem constrangimento.
5. **Ajuste zera a história.** Depois de ajuste, reparo ou troca, começa um novo trecho. Nunca calcule limites, início ou previsão atravessando um ajuste.

---

## 3. Regras de trabalho para o Claude Code

1. **Uma fase por vez.** Só comece a próxima quando os critérios de aceite passarem e o John confirmar.
2. **Explique antes de escrever**: 2 a 4 linhas por arquivo novo. Depois, explique os trechos menos óbvios.
3. **Código simples, em português e comentado.** Funções curtas, sem truques.
4. **Não invente estatística.** Use os métodos deste arquivo. Se um número de referência não bater, **pare e mostre a diferença**; não mude a referência, a tolerância nem o teste para passar.
5. **Não decida regra de negócio sozinho.** Duas leituras possíveis: pergunte. Toda decisão vai para a seção 12.
6. **A planilha do usuário é intocável.** O aplicativo só lê. Tudo que ele gera vai para `saidas/`.
7. **Nada some em silêncio.** Linha ignorada, valor estranho ou cálculo não feito aparece na tela, com a quantidade e o motivo.
8. **Confirme antes de apagar, sobrescrever ou renomear** arquivos.
9. **Ideia fora do escopo**: anote em `docs/ideias.md` e siga. Não execute.
10. **Cálculo separado da tela.** Nada em `src/` importa `streamlit`. A tela só chama funções e mostra o resultado.
11. **Commits pequenos**, em português. Caminhos com `pathlib`, arquivos em UTF-8, compatível com Windows.
12. **Nunca** coloque dados, nomes ou códigos de empresa real no repositório.

---

## 4. Estrutura e bibliotecas

```
mini-msa/
├── CLAUDE.md
├── README.md                 # escrito na fase 6
├── requirements.txt
├── abrir.bat                 # dois cliques para abrir no Windows (fase 6)
├── app.py                    # telas
├── .streamlit/config.toml    # cores e fonte
├── dados/
│   ├── modelo_msa.xlsx       # planilha vazia, para o usuário preencher
│   └── exemplo_msa.xlsx      # dados fictícios, com o gabarito à parte
├── saidas/
├── docs/                     # ideias.md, revisoes.md
├── src/
│   ├── configuracao.py       # limites e regras ajustáveis (seção 6.5)
│   ├── gerar_exemplo.py      # fase 0
│   ├── entrada.py            # fase 1: leitura e conferência
│   ├── estabilidade.py       # fase 2: cartas, alertas e situação
│   ├── mudanca.py            # fase 2: início e previsão (anexo A)
│   ├── graficos.py           # fase 3
│   ├── rr.py                 # fase 4
│   ├── tendencia.py          # fase 5
│   └── relatorio.py          # fase 6
└── tests/
    └── referencia/           # dados do anexo B
```

`requirements.txt` (combinação testada em Python 3.13 no Linux; falta confirmar no Windows):

```
pandas==3.1.2
numpy==2.5.5
scipy==1.18.1
openpyxl==3.1.5
streamlit==1.69.0
plotly==7.3.0
pytest==9.2.0
statsmodels==0.15.0   # só nos testes, para conferir a ANOVA por outro caminho
```

Nada além disso sem perguntar. Desligue o envio de estatísticas de uso do Streamlit (`gatherUsageStats = false`) e faça o aplicativo responder só no próprio computador (`address = "localhost"`).

---

## 5. Entrada: uma planilha Excel com 6 abas

Uma linha por leitura, sem células mescladas. A planilha modelo traz uma aba "Como preencher".

**instrumentos**: `codigo, descricao, grandeza, unidade, resolucao, faixa_min, faixa_max, ema, intervalo_dias, local, ativo`
- `ema`: quanto o instrumento pode errar, na unidade dele (ex.: 0,05 = ±0,05 mm).
- `intervalo_dias`: de quantos em quantos dias deve ser verificado.

**padroes**: `codigo, descricao, valor_referencia, unidade, incerteza, validade`

**verificacoes**: `data, instrumento, padrao, leitura, valor, operador, conferido`
- É a aba que alimenta histórico, início e previsão. Ex.: 3 leituras do mesmo bloco-padrão, toda semana.
- `conferido = S`: o usuário confirma que um valor marcado como suspeito é real.

**eventos**: `data, instrumento, tipo, observacao`
- `tipo`: calibração, ajuste, reparo, troca ou queda. Só ajuste, reparo e troca começam um novo trecho.

**estudo_rr**: `estudo, data, instrumento, peca, operador, repeticao, valor, tolerancia`

**estudo_linearidade**: `estudo, data, instrumento, padrao, leitura, valor`

Operador é sempre um código (OP-01), nunca o nome da pessoa.

---

## 6. Método

### 6.1 Cartas de controle

- Ponto da carta = **erro médio** da verificação (média das leituras − valor de referência do padrão). Assim o EMA vira ±EMA em torno de zero.
- Cada instrumento + padrão + trecho (entre ajustes) tem a sua carta. Nunca misture padrões. Com mais de um padrão, a situação do instrumento é a pior entre as cartas.
- Eixo horizontal = **data real**, e não número da verificação: os intervalos variam.
- **Período de referência**: as 25 primeiras verificações do trecho. Os limites saem só dele e não se mexem depois.
- **2 a 5 leituras por verificação:** X-barra e R. Constantes: A2 = 1,880 / 1,023 / 0,729 / 0,577; D4 = 3,267 / 2,574 / 2,282 / 2,114; D3 = 0.
- **1 leitura por verificação:** individuais e amplitude móvel (2,66 e 3,267).
- **Troca automática:** leituras feitas em seguida variam pouco, e o limite do X-barra pode ficar apertado demais. Se o desvio entre as médias (amplitude móvel ÷ 1,128) passar de 1,5 vez o esperado (R-barra ÷ d2 ÷ √n), use individuais sobre as médias e avise na tela. d2 = 1,128 / 1,693 / 2,059 / 2,326.
- Número de leituras variando entre verificações: use individuais sobre as médias e avise.

| Verificações no trecho | O que mostrar |
|---|---|
| menos de 12 | gráfico e comparação com o EMA; sem limites, início ou previsão |
| 12 a 24 | tudo, com o selo "limites provisórios" |
| 25 ou mais | tudo |

### 6.2 Alertas

- **Fora do limite:** 1 ponto além do LSC ou do LIC.
- **Sequência:** 9 pontos seguidos do mesmo lado da linha central. O estudo original usava 7; na simulação com as três regras juntas e verificação semanal, 7 dá cerca de 67% de alarme falso por ano, e 9 dá 51%. Só na carta das médias, são 54% e 32%.
- **Repetindo pior:** 1 ponto acima do limite na carta R.
- Não acrescente outras regras: cada regra a mais aumenta o alarme falso.

### 6.3 Início provável e previsão

Só rodam quando existem **3 verificações depois do primeiro alerta** na carta das médias, e usam todas as verificações do trecho até ali. Antes disso a situação é "Mudou, em confirmação", sem tipo, início ou previsão.

**Por que esperar:** logo após uma queda há um ponto só no nível novo, e ele parece uma rampa. Na simulação, com a análise feita na hora do alerta, saltos de 2,5, 4 e 6 desvios foram chamados de deriva em 47%, 76% e 95% dos casos, com uma data de previsão falsa. Com 3 verificações a mais, em 6%, 6% e 1%. As 3 podem ser feitas em dias seguidos, e isso ainda evita a data falsa (11% a 13% dos saltos), mas o resultado sai "indefinido" em cerca de 60% dos casos; no intervalo normal, o tipo fica claro mais vezes. Se for indefinido, continue verificando.

Use o código do anexo A, já testado. Ele compara dois desenhos:

- **Deriva:** o erro era estável e passou a subir ou descer aos poucos (desgaste).
- **Salto:** o erro mudou de uma vez (queda, troca de peça).

Se nenhum for claramente melhor, o tipo é **indefinido**.

| Resultado | Início provável | Previsão |
|---|---|---|
| Deriva | data e faixa | data mais cedo, central e mais tarde em que passa do EMA |
| Salto | data e faixa | **nenhuma**: um salto não tem tendência |
| Indefinido | data e faixa | **nenhuma**: "faltam verificações para saber se é gradual" |

- A faixa do início acertou a data verdadeira em 69% a 96% das simulações, conforme o caso. Na tela, chame de **"faixa provável"**, nunca de "95% de confiança".
- A janela da previsão acertou em 93% a 97% das simulações. Ela supõe que o ritmo continua; escreva isso ao lado.
- **Destaque a data mais cedo**: é ela que diz até quando agir. A central fica em segundo plano.
- Se a data mais tarde não existir ou passar de 1 ano, mostre só: "pode acontecer a partir de DD/MM/AAAA; ainda não dá para dar uma data final".
- Se a data mais cedo já passou ou é hoje: "pode já ter passado do erro permitido. Verificar agora."

### 6.4 Situação do instrumento

Uma só por instrumento, a primeira que valer, nesta ordem:

| Situação | Quando | O que a tela manda fazer |
|---|---|---|
| Em conferência | há valor suspeito não confirmado | conferir o dado; nenhuma conclusão até lá |
| Fora do permitido | o último erro médio passa do EMA | separar o instrumento e avaliar as medições feitas desde o início provável ou, sem ele, desde a última verificação sem alerta |
| Repetindo pior | alerta na carta R | verificar fixação, limpeza, folga e operador |
| Mudou, em confirmação | alerta nas médias com menos de 3 verificações depois dele | repetir a verificação logo, para confirmar a mudança, e completar 3 depois do alerta |
| Mudando aos poucos | alerta + deriva | programar a calibração antes da data mais cedo |
| Mudou de uma vez | alerta + salto | procurar o que houve na data provável |
| Mudou, tipo indefinido | alerta + indefinido | repetir a verificação em intervalo menor |
| Poucos dados | menos de 12 verificações | continuar verificando |
| Estável | nenhum dos anteriores | seguir o plano |

"Verificação vencida" é um aviso à parte, que se soma a qualquer situação. Um alerta vale até o próximo ajuste, ou até 9 verificações seguidas sem nenhuma regra violada.

### 6.5 Valores ajustáveis (`src/configuracao.py`)

`VERIFICACOES_REFERENCIA = 25`, `MINIMO_PARA_LIMITES = 12`, `PONTOS_SEGUIDOS = 9`, `VERIFICACOES_APOS_ALERTA = 3`, `RAZAO_TROCA_CARTA = 1.5`, `SUSPEITO_VEZES_EMA = 10`, `PADRAO_MAX_FRACAO_EMA = 1/3`, `ALFA_INTERACAO = 0.05`, `RR_BOM = 10`, `RR_LIMITE = 30`, `NDC_MINIMO = 5`.

### 6.6 R&R cruzado

- **ANOVA é o resultado principal**; média-amplitude aparece como comparação.
- Interação peça × operador com p > 0,05: junte ao erro e recalcule. Com p ≤ 0,05: mantenha, e avise que os operadores medem certas peças de modo diferente.
- Componente de variância negativo vira zero, com nota.
- Mostre: repetitividade, reprodutibilidade, R&R total, peça, total, % da variação do estudo (6 desvios), % de contribuição, % da tolerância (se informada) e número de categorias distintas (ndc, **cortado** para inteiro).
- **Nunca chame % de contribuição de % de R&R**: no mesmo estudo, um é 7,76% e o outro 27,86%.
- Veredito pela % da variação do estudo: abaixo de 10%, aceitável; de 10% a 30%, depende do uso; acima de 30%, não aceitável. Com ndc abaixo de 5, avise.
- Estudo desbalanceado (falta leitura): não calcule; diga quais leituras faltam.
- Avise se houver menos de 10 peças, 2 operadores ou 2 repetições.

### 6.7 Tendência e linearidade

- **Tendência:** erro médio, intervalo de 95% e teste t contra zero. Mostre também se o erro é **relevante** (perto do EMA), e não só se é estatisticamente diferente de zero.
- **Linearidade:** reta do erro contra o valor de referência, com faixa de 95%. Mínimo de 5 padrões ao longo da faixa de uso; com menos, avise.

### 6.8 Posso usar hoje?

Traduz a situação em uma resposta (`src/uso.py`). Proposta do Claude aprovada pelo John em 01/01/2027. Não é norma: no uso real, quem responde pela qualidade na empresa precisa validar.

| Resposta | Quando |
|---|---|
| Não use até verificar | em conferência, fora do permitido, ou a data mais cedo da previsão já chegou (em qualquer padrão do instrumento) |
| Use com atenção | qualquer outro alerta, poucos dados, verificação atrasada, ou falta o EMA ou o intervalo no cadastro |
| Pode usar | estável e com a verificação em dia |

Dentro de cada resposta, vem primeiro quem mais usou do erro permitido. Essa ordem é a mesma no Resumo e em Instrumentos.

---

## 7. Telas

Menu lateral: **Resumo, Instrumentos, Histórico, R&R, Tendência e linearidade, Conferência dos dados**. No topo: escolher a planilha e a data da leitura.

### 7.0 Resumo (abre aqui)
Pedido do John em 01/01/2027. Frase com a contagem, quanto do erro permitido cada instrumento já usou, agenda, e os instrumentos agrupados pela resposta "posso usar hoje?" (seção 6.8), cada um com a frase, a ação e um botão para o detalhe. No fim, os estudos e a conferência dos dados. Não calcula nada novo.

### 7.1 Instrumentos
Tabela ordenada por urgência: código, descrição, situação, último erro em % do EMA, início provável, data mais cedo para passar do EMA e próxima verificação. Uma linha por instrumento; clicar abre o Histórico.

### 7.2 Histórico (a tela principal)
Nesta ordem:

1. **Frase de resposta**, montada por regras a partir dos resultados. Exemplos:
   - "O paquímetro PQ-01 está mudando aos poucos, provavelmente desde 06/07/2026 (entre 01/06 e 27/07). Pode passar do erro permitido a partir de 26/10/2026."
   - "O paquímetro PQ-01 mudou, mas ainda não dá para saber se foi aos poucos ou de uma vez. Repita a verificação em intervalo menor."
2. **Carta das médias:** pontos ligados, período de referência sombreado, linha central, limites de controle (tracejado fino), **±EMA (linha mais forte, outra cor)**, eventos como linhas verticais com nome, ponto do alerta marcado, faixa do início sombreada e, se houver, reta projetada com a janela da previsão.
3. **Carta R**, menor, no mesmo eixo de datas.
4. **O que fazer** (seção 6.4).
5. Números e premissas, recolhidos.

Botão **"Voltar no tempo"**: escolhe uma data e mostra o que o aplicativo diria naquele dia, usando só os dados até ali. Serve para conferir se a previsão teria funcionado.

### 7.3 R&R
Frase de veredito, barras dos componentes, valores por peça e por operador, amplitude por operador e tabela completa.

### 7.4 Tendência e linearidade
Frase de veredito, gráfico do erro por valor de referência e tabela.

### 7.5 Conferência dos dados
Cada problema com aba, linha, valor, motivo e efeito no resultado. O número de problemas aparece no menu.

### 7.6 Visual
Referência: o "Estudo de estabilidade do paquímetro", anterior a este projeto. Cara de folha de laboratório, e não de painel pronto.

- Fonte IBM Plex Sans; números em IBM Plex Mono, alinhados à direita. Inclua os arquivos da fonte no projeto, porque a máquina pode não ter internet.
- Fundo `#f2f3f0`, texto `#15212b`, dados `#1f4e6b`, alerta `#a96a00`, fora do permitido `#b3261e`, linhas `#c9d0d3`.
- Seções separadas por linha fina. **Sem** cartões com sombra, degradê, emoji, ícone decorativo, cantos muito arredondados ou medidor de ponteiro.
- Cor só para situação, sempre com texto junto.
- Datas DD/MM/AAAA, vírgula decimal e casas de acordo com a resolução do instrumento.
- Termo técnico sempre com a explicação ao lado na primeira vez: "EMA (erro máximo permitido)".

---

## 8. Conferência de entrada

No mini-PCM, cada revisão achava um erro novo porque as conferências nasceram caso a caso. Aqui a matriz vem **antes** do cálculo: cada coluna usada é testada com **vazio, zero, repetido, outra grafia, texto no lugar de número e contradição**.

| Caso | Reação |
|---|---|
| Falta aba ou coluna | para, dizendo qual |
| Código com outra grafia (`pq01`, `PQ-01 `) | padroniza e registra |
| Instrumento ou padrão fora do cadastro | linha fora da conta, com aviso |
| Código repetido no cadastro | para |
| Data ilegível, vazia ou no futuro | linha fora da conta, com aviso |
| `1.234` (ponto ou vírgula?) | se a célula for texto, para e mostra a linha; nunca adivinha |
| Valor vazio ou texto | linha fora da conta, com aviso |
| Erro maior que 10 × EMA (ex.: 500,1 em vez de 50,01) | instrumento fica "Em conferência" até `conferido = S` ou correção |
| Leitura fora da faixa do instrumento | mesmo tratamento |
| Mesma leitura repetida (data, instrumento, padrão e nº iguais) | valores iguais: usa uma e avisa; diferentes: "Em conferência" |
| EMA vazio ou zero | sem previsão e sem aprovação; aviso |
| Unidade do instrumento diferente da do padrão | para aquele instrumento, com aviso |
| Padrão vencido na data da verificação | usa, com aviso ao lado do resultado |
| Incerteza do padrão maior que 1/3 do EMA | usa, com aviso: o padrão pode não servir |
| Mudança de nível sem evento registrado | é o próprio alerta; pergunte na tela se houve ajuste |
| Verificação no mesmo dia do ajuste | conta como **depois** do ajuste, com aviso |
| Todas as leituras iguais (amplitude zero) | não calcula limites; avisa que a resolução pode ser insuficiente |

Ao final, sempre: linhas lidas = usadas + fora da conta.

---

## 9. Fases e critérios de aceite

### Fase 0: esqueleto e dados de exemplo
`gerar_exemplo.py`, com semente 42, cria 12 instrumentos fictícios e `gabarito.json` com a verdade de cada um: 4 estáveis, 3 com deriva (lenta, média e rápida), 2 com salto, 1 que passa a repetir pior, 1 com poucos dados e 1 ajustado no meio. Inclui um R&R e um estudo de linearidade.
- [ ] Rodar duas vezes gera os mesmos valores.
- [ ] A planilha modelo abre no Excel e o John entende cada coluna.

### Fase 1: entrada e conferência
- [ ] Um teste para **cada linha** da tabela da seção 8.
- [ ] Linhas lidas = usadas + fora da conta, em todos os testes.
- [ ] A planilha original não muda (comparar o arquivo antes e depois).

### Fase 2: cálculo da estabilidade
- [ ] Bate com o anexo B.1 (limites, alertas, início e previsão).
- [ ] Deriva para baixo dá o mesmo resultado que para cima, espelhado.
- [ ] Ajuste no meio: nenhum cálculo usa pontos dos dois trechos.
- [ ] Simulação com semente fixa, 600 séries por caso, 3 leituras por verificação, mudança após a 35ª e análise na 3ª verificação depois do alerta ("desvio" = desvio-padrão do erro médio): com deriva de 0,1 e 0,2 desvio por verificação e EMA de 8 desvios, a janela cobre a data verdadeira em pelo menos 85% das previsões; saltos de 2,5, 4 e 6 desvios são chamados de deriva em no máximo 15%.
- [ ] Alarme falso em 52 verificações depois das 25 de referência, com as três regras e 5.000 séries: entre 45% e 57% (medido: 51%).
- [ ] Nos 12 instrumentos do exemplo, toda diferença contra o gabarito é explicada.

### Fase 3: telas Instrumentos, Histórico e Conferência → **primeira versão utilizável**
- [ ] Cada situação da seção 6.4 aparece em pelo menos um instrumento de exemplo ou de teste.
- [ ] Nenhuma tela mostra data de previsão para salto, indefinido, sem EMA, menos de 12 verificações ou menos de 3 depois do alerta.
- [ ] "Voltar no tempo" não usa nenhum dado posterior à data escolhida (teste automático).
- [ ] O John abre, olha um instrumento e explica com as próprias palavras o que a tela diz, sem ajuda.

**Pare aqui e use por alguns dias antes de seguir.**

### Fase 4: R&R
- [ ] Bate com o anexo B.2 nos dois métodos.
- [ ] A tabela ANOVA bate com o `statsmodels`.
- [ ] Testes com interação forte, componente negativo e estudo desbalanceado.

### Fase 5: tendência e linearidade
- [ ] Bate com o anexo B.3.

### Fase 6: relatório e entrega
Excel por instrumento (frase, gráfico, números, dados usados e avisos) e um resumo geral. `abrir.bat` e README.
- [ ] Os números do Excel são os mesmos da tela.
- [ ] Outra pessoa, num computador sem Python, consegue instalar e abrir seguindo só o README.

---

## 10. Revisão: quando parar

- Cada fase tem **uma** revisão, em sessão nova, que só relata. Ela confere os critérios da fase e a matriz da seção 8, e não procura melhorias.
- **Erro grave:** número errado sem aviso, dado perdido ou conclusão errada sobre o instrumento. Bloqueia a fase.
- **Erro comum:** aparece para o usuário ou tem contorno. Vai para a lista, e o John escolhe.
- Corrigiu um grave: acrescente o teste e confira **só** a correção e o que depende dela.
- **Zero grave = fase encerrada.** Não abra outra revisão "para garantir".
- Dois graves na mesma área: refaça a área, em vez de remendar.

Registre em `docs/revisoes.md`: data, versão, área, graves, comuns e veredito.

---

## 11. Uso com dados reais

Só depois da fase 3 aprovada, e com autorização da empresa para os dados e para instalar o Python. Use uma cópia separada, fora do repositório. Perguntas a responder antes:

1. Quais instrumentos? De manutenção (manômetro, torquímetro, paquímetro) ou de laboratório (viscosímetro, densímetro, balança)?
2. Existe **verificação periódica contra padrão**, ou só o certificado anual? Só com o certificado são necessários 12 anos para ter limites: o primeiro ganho será criar a rotina de verificação.
3. O EMA de cada instrumento está definido? Por quem?
4. A empresa aceita Python? Se não, `src/` continua valendo, mas a entrega terá de mudar.
5. O ensaio consome a amostra? Então o R&R cruzado só vale se as amostras do mesmo lote forem homogêneas.

---

## 12. Registro de decisões

Propostas pelo Claude em 31/12/2026, **a confirmar pelo John** antes da fase indicada. Não trate como confirmadas.

| Nº | Proposta | Motivo | Fase |
|---|---|---|---|
| D1 | Streamlit no próprio computador, lendo Excel | O John já usa Python, e o usuário continua no Excel | 0 |
| D2 | Estabilidade antes de R&R | É o que responde "quando começou" e "quando vai dar problema" | 0 |
| D3 | Previsão contra o EMA, e não contra o LSC | Sair do limite de controle não quer dizer fora do permitido | 2 |
| D4 | Alerta com 9 pontos seguidos, e não 7 | Menos alarme falso (51% contra 67% ao ano) | 2 |
| D5 | 25 verificações para limites firmes; de 12 a 24, provisórios | 25 é o período do estudo original; 12 é escolha prática, sem norma por trás | 2 |
| D6 | Ajuste, reparo e troca começam novo trecho; calibração sem ajuste, não | Só os três primeiros mudam o instrumento | 2 |
| D7 | Suspeito = erro acima de 10 × EMA | Pega a vírgula errada; a ajustar com dados reais | 1 |
| D8 | Padrão com incerteza acima de 1/3 do EMA gera aviso | Regra prática; a confirmar com a metrologia | 1 |
| D9 | O alerta se encerra após 9 verificações seguidas sem regra violada, ou no próximo ajuste | Sem isso, um alarme falso ficaria aceso para sempre | 2 |
| D10 | Tipo, início e previsão só com 3 verificações depois do alerta | Na hora do alerta, uma queda é confundida com desgaste em até 95% dos casos | 2 |

Leitura adotada pelo Claude em 01/01/2027, **a confirmar**: em D9, cada tipo de alerta (médias e repetição) se encerra contando só as próprias regras. Contando todas juntas, um alerta antigo de repetição escondia o salto do MN-01.

| Data | Decisão confirmada | Motivo |
|---|---|---|
| 01/01/2027 | Histórico em linguagem simples: frases e legendas curtas, sem a faixa amarela do início (uma linha marca a data provável, e a dúvida vai por escrito) e sem o sombreado do período de referência. "Repetindo pior" aparece como "Leituras não se repetem"; "em confirmação" e "tipo indefinido", como "Pode ter mudado". Vale sobre a seção 7.2 | A primeira versão estava difícil para quem não conhece o assunto. O John aprovou a nova no mesmo dia |
| 01/01/2027 | Critério da fase 3 cumprido: o John explicou o PQ-01 com as próprias palavras (está saindo do normal e, se continuar assim, estoura o limite) | Seção 9, fase 3 |
| 01/01/2027 | Nova tela Resumo, a primeira ao abrir, antes do relatório em Excel | Pedido do John: um resumo detalhado, com o detalhe a um clique |
| 01/01/2027 | Telas revistas para quem não conhece estatística: "posso usar hoje?" em cada instrumento, uma só ordem de urgência, aviso de dados fictícios no topo, "Como ler esta tela", "normal: máx./mín." no lugar de LSC e LIC, R&R e linearidade com a resposta e um gráfico, e o resto recolhido. Vale sobre as seções 7.1 a 7.4 | O John pediu um olhar de leigo e aprovou a lista ("sim, pode fazer as melhorias") |
| 01/01/2027 | O John aprovou o Resumo e a tela de R&R. No gráfico do Resumo, a % vem com a conta ao lado ("0,017 de 0,020 mm"), com as mesmas casas nos dois valores; só ganha casas se arredondar mudasse a % em mais de 1 ponto ou fizesse o erro parecer igual ao permitido | Sozinha, a % podia ser lida como quantidade de erros, e não como tamanho do erro |
| 01/01/2027 | O relatório em Excel (fase 6) fica para depois | O John decidiu que o aplicativo já basta por enquanto |
| 01/01/2027 | A base não será preenchida à mão: virá de uma pasta com o histórico. Como os dados entram fica para depois | Ele quer primeiro o resultado pronto, parecido com o Minitab |

---

## Anexo A: código testado do início e da previsão

Copie para `src/mudanca.py`. Pode melhorar nomes e comentários, mas os resultados do anexo B.1 não podem mudar. `x` = dias desde a primeira verificação do trecho; `y` = erro médio; a "virada" é o último ponto antes da mudança.

```python
"""Ponto de mudança e previsão. x = dias (ou semanas) em ordem; y = erro médio de cada verificação."""
import numpy as np
from scipy import stats

def ajustar(x, y, viradas, forma):
    """Ajusta uma reta quebrada ('deriva') ou um degrau ('salto') para cada virada possível."""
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
    corte = melhor[0] * (1 + stats.f.ppf(0.95, 1, n - 3) / (n - 3))
    possiveis = [a for a in lista if a[0] <= corte]
    r = dict(tipo=tipo, virada=melhor[1], inicio=(min(a[1] for a in possiveis), max(a[1] for a in possiveis)))
    if tipo != "deriva":
        return r                               # salto ou indefinido: NÃO prevê
    sinal = 1 if melhor[2][1] > 0 else -1      # deriva para baixo: espelha
    futuro = np.arange(x[-1], x[-1] + 10 * 365)
    t = stats.t.ppf(0.975, n - 3)
    def primeira(curva):
        return float(futuro[np.argmax(curva >= limite)]) if (curva >= limite).any() else None
    cedo, tarde = [], []
    for sq, v, b, X in possiveis:              # junta a incerteza da reta com a da virada
        Z = np.c_[np.ones(len(futuro)), futuro - v]
        meia = t * np.sqrt(np.einsum("ij,jk,ik->i", Z, np.linalg.inv(X.T @ X) * sq / (n - 3), Z))
        cedo.append(primeira(sinal * (Z @ b) + meia)); tarde.append(primeira(sinal * (Z @ b) - meia))
        if v == melhor[1]: r["centro"] = primeira(sinal * (Z @ b))
    r["janela"] = (min((c for c in cedo if c is not None), default=None), None if None in tarde else max(tarde))
    return r
```

Se a data de chegada passar de 10 anos, a função devolve `None`: mostre "sem data", nunca um número enorme.

---

## Anexo B: números de referência

### B.1 Estabilidade: paquímetro com bloco-padrão de 50,00 mm (dados simulados)

40 semanas, 3 leituras por semana. Cada linha é uma leitura, da semana 1 à 40:

```
L1: 49.99 50.00 50.01 50.01 50.01 50.02 50.01 49.99 49.99 49.98 50.00 49.99 49.99 50.02 50.00 49.99 49.99 49.99 50.00 50.00 50.00 49.99 50.00 49.99 50.01 50.01 50.01 50.00 50.02 50.01 50.02 50.00 50.00 50.01 50.02 50.00 50.02 50.01 50.01 50.04
L2: 50.01 49.99 49.99 49.99 50.02 50.00 50.01 50.01 49.99 49.99 49.99 50.01 50.01 50.00 50.01 50.02 50.02 49.99 50.01 50.00 49.99 50.00 50.00 50.01 49.97 49.99 49.98 50.02 49.99 50.00 50.01 50.01 50.00 50.03 50.03 50.01 50.01 50.02 50.03 50.06
L3: 50.02 50.00 49.98 49.98 50.01 49.99 49.99 50.00 50.02 50.01 49.99 49.99 49.99 50.01 50.00 49.98 50.01 50.00 50.01 49.98 50.01 50.03 49.99 50.00 50.02 49.99 49.99 50.01 50.00 50.00 50.01 50.01 50.01 50.01 50.01 50.01 50.04 50.02 50.03 50.02
```

Referência = semanas 1 a 25:

| Carta | Centro | LSC | LIC | LSC da amplitude |
|---|---:|---:|---:|---:|
| X-barra e R | 50,00013 | 50,02346 | 49,97681 | 0,05869 |
| Individuais sobre as médias | 50,00013 | 50,01787 | 49,98240 | 0,02178 |

Tolerância: ±0,00002. Razão para a troca de carta: 0,76, portanto **fica** o X-barra. O primeiro alerta sai na **semana 36** (9 pontos seguidos; com a regra antiga de 7, seria na 34). Só a semana 40 passa do LSC. O maior erro médio é 0,040, na semana 40: o instrumento mudou, mas **nunca passou do EMA** de ±0,05 (valor suposto para este exemplo).

Com `x` = número da semana, `y` = média − 50 e EMA = 0,05 (tolerância de ±1 semana). As linhas das semanas 34, 36 e 37 testam só a função. No aplicativo, a semana 34 não tem alerta, as semanas 36 a 38 aparecem como "Mudou, em confirmação" e a primeira análise sai na 39:

| Dados até a semana | Tipo | Virada (faixa) | Passa do EMA: cedo / centro / tarde |
|---:|---|---|---|
| 34 | indefinido | 27 (18 a 30) | sem previsão |
| 36 (1º alerta) | indefinido | 26 (19 a 30) | sem previsão |
| 37 | deriva | 27 (22 a 30) | 43 / 55 / 108 |
| 39 (1ª análise na tela) | deriva | 27 (23 a 30) | 46 / 55 / 84 |
| 40 | deriva | 27 (25 a 32) | 43 / 52 / 64 |

Este quadro **corrige o estudo original**, que na semana 34 previa a semana 40. Aquela conta usava só os 8 últimos pontos, mirava o limite de controle e não mostrava a incerteza. Na semana 34, os dados ainda não separam deriva de salto.

Com `limite = 0,02346` (o LSC), só para testar a função: semana 37 → 37 / 40 / 62; semana 40 → 40 / 40 / 44.

### B.2 R&R cruzado: 10 peças, 3 operadores, 3 repetições

Exemplo clássico do manual de MSA da AIAG. Linhas = operador e repetição; colunas = peças 1 a 10:

```
A1: 0.29 -0.56 1.34 0.47 -0.80 0.02 0.59 -0.31 2.26 -1.36
A2: 0.41 -0.68 1.17 0.50 -0.92 -0.11 0.75 -0.20 1.99 -1.25
A3: 0.64 -0.58 1.27 0.64 -0.84 -0.21 0.66 -0.17 2.01 -1.31
B1: 0.08 -0.47 1.19 0.01 -0.56 -0.20 0.47 -0.63 1.80 -1.68
B2: 0.25 -1.22 0.94 1.03 -1.20 0.22 0.55 0.08 2.12 -1.62
B3: 0.07 -0.68 1.34 0.20 -1.28 0.06 0.83 -0.34 2.19 -1.50
C1: 0.04 -1.38 0.88 0.14 -1.46 -0.29 0.02 -0.46 1.77 -1.49
C2: -0.11 -1.13 1.09 0.20 -1.07 -0.67 0.01 -0.56 1.45 -1.77
C3: -0.15 -0.96 0.67 0.11 -1.45 -0.49 0.21 -0.49 1.87 -2.16
```

| Método | Repetitividade | Reprodutibilidade | R&R | Peça | Total | % variação do estudo | % contribuição | ndc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ANOVA sem interação (**resultado principal**) | 0,19993 | 0,22684 | 0,30237 | 1,04233 | 1,08530 | 27,86% | 7,76% | 4 |
| ANOVA com interação (só conferência) | 0,21443 | 0,22830 | 0,31322 | 1,04339 | 1,08939 | 28,75% | 8,27% | 4 |
| Média-amplitude (K1 0,5908; K2 0,5231; K3 0,3146) | 0,20186 | 0,22967 | 0,30577 | 1,10460 | 1,14613 | 26,68% | 7,12% | 5 |

Desvios-padrão, tolerância de ±0,0001. Interação: F = 0,434 e p = 0,974, portanto é juntada ao erro. Com tolerância 8, a % da tolerância é 22,68%. O exemplo publicado pelo Minitab para um estudo de 10 peças, 3 operadores e 3 repetições também dá 27,86%:
https://support.minitab.com/minitab/help-and-how-to/quality-and-process-improvement/measurement-system-analysis/how-to/gage-study/crossed-gage-r-r-study/before-you-start/example

### B.3 Linearidade: 5 padrões, 12 leituras

```
2: 2.7 2.5 2.4 2.5 2.7 2.3 2.5 2.5 2.4 2.4 2.6 2.4
4: 5.1 3.9 4.2 5.0 3.8 3.9 3.9 3.9 3.9 4.0 4.1 3.8
6: 5.8 5.7 5.9 5.9 6.0 6.1 6.0 6.1 6.4 6.3 6.0 6.1
8: 7.6 7.7 7.8 7.7 7.8 7.8 7.8 7.7 7.8 7.5 7.6 7.7
10: 9.1 9.3 9.5 9.3 9.4 9.5 9.5 9.5 9.6 9.2 9.3 9.4
```

Reta do erro: inclinação −0,13167; intercepto 0,73667; R² 0,714; desvio dos resíduos 0,23954. Erro médio por padrão: +0,4917; +0,1250; +0,0250; −0,2917; −0,6167. Calculado aqui a partir dos dados; não comparado com fonte publicada.

---

## Anexo C: primeira mensagem para o Claude Code

Crie a pasta `mini-msa`, ponha este arquivo dentro com o nome `CLAUDE.md`, abra o Claude Code nela e mande:

> Leia o CLAUDE.md inteiro. Antes de escrever código: (1) liste o que estiver ambíguo ou contraditório; (2) peça minha confirmação de D1 e D2; (3) diga em até 10 linhas o que vai fazer na Fase 0. Depois do meu ok, faça só a Fase 0, mostre os critérios de aceite um a um, com a prova de cada, e pare.

Nas próximas fases, em sessão nova:

> Leia o CLAUDE.md. Peça minha confirmação das decisões marcadas para a Fase N, faça só essa fase, mostre os critérios de aceite com a prova e pare. Se um número do anexo B não bater, pare e me mostre a diferença.

Para revisar, em outra sessão nova:

> Revise só a Fase N, pelas seções 8, 9 e 10 do CLAUDE.md. Não corrija nada. Relate os erros graves e os comuns, com a entrada usada, o esperado e o obtido.
