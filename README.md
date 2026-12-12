# Fundos × CDI: quantos fundos de investimento realmente batem o CDI?

**Um estudo de 10 anos com dados abertos da CVM e do Banco Central, feito do ponto de vista de um analista de dados:** da pergunta de negócio aos dados brutos, passando pela limpeza, pela validação e pela comunicação do resultado.

📊 **Versão visual, com dashboard interativo:** [gabrielleo.com.br/projetos/fundos.html](https://gabrielleo.com.br/projetos/fundos.html)

![Resumo: 36% dos fundos bateram o CDI em 10 anos](imagens/fundos-capa.png)

---

## A pergunta

Todo investidor brasileiro já ouviu que "fundo bom é o que bate o CDI". Então:

1. **Quantos fundos realmente bateram o CDI em 10 anos**, contando também os que fecharam no caminho?
2. **Olhar só os fundos que sobreviveram muda a resposta?** Esse é o viés de sobrevivência, um problema clássico de análise de dados.
3. **Quem foi bem num período continua bem no seguinte?** Em outras palavras: ranking passado ajuda a escolher fundo?

## A resposta curta

| | Resultado |
|---|---|
| Fundos acompanhados (dez/2016 a nov/2026) | **1.290** |
| Bateram o CDI em 10 anos | **36%** |
| O fundo típico (mediana) rendeu | **95% do CDI** |
| Fecharam no caminho | **24%** |
| Dos 25% melhores (2017–2020), seguiram no topo (2020–2023) | **18%** |
| Dos 25% melhores, caíram para os 25% piores | **44%** |

No período, o CDI acumulou 141,6%. Os números são brutos de imposto de renda, tanto para o fundo quanto para o CDI.

> Estudo educacional. Não é recomendação de investimento. Nenhum fundo é citado pelo nome: todos os resultados são agregados por classe.

---

## O que eu descobri

### 1. Só 1 em cada 3 fundos bateu o CDI em 10 anos

![Fundos que bateram o CDI por classe](imagens/fundos-classes.png)

| Classe | Fundos | Bateram o CDI | Mediana (% do CDI) | Fecharam |
|---|---:|---:|---:|---:|
| Renda Fixa | 654 | 24% | 93% | 19% |
| Multimercado | 396 | 41% | 95% | 36% |
| Ações | 240 | 62% | 118% | 18% |
| **Todas** | **1.290** | **36%** | **95%** | **24%** |

O resultado depende muito da janela escolhida. Por isso, olhei três:

| Janela | Fundos | Bateram o CDI |
|---|---:|---:|
| dez/2016 a dez/2021 | 1.292 | 52% |
| dez/2019 a dez/2024 | 2.120 | 26% |
| dez/2016 a nov/2026 | 1.290 | 36% |

Fundos de ações foram muito bem entre 2016 e 2021 (92% bateram o CDI) e muito mal entre 2019 e 2024 (13%), janela que inclui a alta da Selic a partir de 2021. A classe de renda fixa foi a mais estável, e também a que menos bateu o CDI.

### 2. O viés de sobrevivência foi menor do que eu esperava

A hipótese inicial era que os rankings de hoje parecem melhores porque escondem os fundos que fecharam. Nos dados, a diferença entre "só sobreviventes" e "todos os fundos" ficou em torno de **1 ponto percentual**.

O que ajuda a explicar: o estudo só considera fundos com 100 ou mais cotistas e R$ 10 milhões ou mais de patrimônio, e fundos grandes fecham menos. Mesmo assim, há sinal do efeito nos multimercados: **27% dos piores fecharam no período seguinte, contra 8% dos melhores**.

![Fundos que continuaram abertos](imagens/fundos-sobrevivencia.png)

### 3. Ranking passado quase não diz nada sobre o futuro

![O que aconteceu com os 25% melhores](imagens/fundos-persistencia.png)

Dividi os fundos de cada classe em quartis pelo retorno acima do CDI entre 2017 e 2020 e olhei onde cada um estava entre 2020 e 2023:

| Classe | Fundos no top 25% | Seguiram no top 25% | Caíram para os 25% piores |
|---|---:|---:|---:|
| Renda Fixa | 161 | 12% | 58% |
| Multimercado | 116 | 23% | 35% |
| Ações | 67 | 22% | 28% |
| **Todas** | **344** | **18%** | **44%** |

A correlação entre a posição de um fundo num período e no período seguinte foi praticamente zero (Spearman de −0,03).

A reversão é mais forte na renda fixa. **Minha hipótese** (ainda não testada) é a virada do ciclo de juros: os fundos que ganharam com a Selic caindo, até 2020, foram os que mais perderam quando ela subiu, a partir de 2021.

---

## Dados

| Dado | Fonte | Volume |
|---|---|---|
| Cotas diárias de todos os fundos | CVM, Informe Diário de Fundos (`inf_diario_fi`) | ~1,3 GB compactados, ~48 mil CNPJs, 2014 a 2026 |
| Cadastro de fundos (classe, exclusivo, situação) | CVM, `cad_fi.csv` e `registro_fundo_classe.zip` (RCVM 175) | ~90 mil fundos e ~37 mil classes |
| CDI diário | Banco Central, SGS série 12 | 3.248 dias úteis |

Todos são dados públicos e abertos. O pipeline baixa tudo direto das fontes oficiais.

## Como eu fiz

```
coleta.py  →  limpeza.py  →  analise.py  →  graficos.py  →  exportar.py
 (baixa)      (painel limpo)  (responde)     (gráficos)     (site e post)
```

1. **Coleta.** Baixa os informes diários (anos antigos vêm num zip anual, os recentes num zip mensal), os dois cadastros e o CDI, um ano por vez. Os arquivos já baixados são pulados, então dá para retomar de onde parou.
2. **Painel mensal.** Para cada fundo, guarda só a última cota de cada mês. O retorno acumulado de uma janela só depende da cota do início e do fim, então isso reduz o volume em cerca de 20 vezes sem mudar o resultado.
3. **Universo definido no início de cada janela.** Entram fundos com 100 ou mais cotistas e R$ 10 milhões ou mais de patrimônio, abertos ao público (não exclusivos), das classes renda fixa, multimercado e ações. Definir o universo no início, e não no fim, é o que permite medir o viés de sobrevivência.
4. **Retorno e comparação.** O retorno do fundo é a variação da cota, que já vem líquida das taxas de administração e performance. O CDI é acumulado entre as mesmas duas datas. Fundos que fecharam entram com o retorno até o último mês em que reportaram cota.
5. **Persistência.** Quartis de retorno acima do CDI, ao ano, calculados dentro de cada classe, em dois períodos seguidos de 3 anos.

## Qualidade dos dados: os problemas que encontrei

Como analista, o trabalho que mais pesa num projeto assim está em desconfiar dos dados. Estes foram os problemas que, se não tratados, mudariam a conclusão:

| # | Problema | Efeito se ignorado | Como tratei |
|---|---|---|---|
| 1 | O cadastro novo da CVM (RCVM 175) escreve o CNPJ sem pontuação (`12345678000190`); os informes usam com pontuação (`12.345.678/0001-90`) | Só 51% dos fundos encontravam cadastro | Padronizei o CNPJ (só letras e números). A cobertura subiu para 90% |
| 2 | O cadastro antigo (`cad_fi.csv`) hoje só traz fundos que não migraram para a RCVM 175, quase todos **cancelados** | Na primeira versão, o estudo só enxergava fundos mortos: "100% fecharam" | Juntei os dois cadastros, com prioridade para o novo |
| 3 | Desde 2024, alguns fundos passaram a reportar por **subclasse** de cota | Um fundo que só mudou de formato pareceria ter fechado | Índice de cota encadeado por CNPJ: uma série por mês e retornos encadeados |
| 4 | No mês da troca de formato, coexistem linhas antigas e novas | Patrimônio contado em dobro | Só ficam as séries da última data do mês |
| 5 | Colunas renomeadas ao longo do tempo (`CNPJ_FUNDO` → `CNPJ_FUNDO_CLASSE`, `TP_FUNDO` → `TP_FUNDO_CLASSE`) | Erro de leitura ou fundos perdidos | Mapeamento de nomes alternativos por coluna |
| 6 | Cotas com saltos absurdos (erro de digitação) | Retornos de +5.000% distorcendo a análise | Variação mensal acima de ~+200% ou abaixo de ~-67% marca o fundo; ele sai das janelas afetadas |
| 7 | Fundos "master" que só recebem dinheiro de outros fundos | O mesmo dinheiro contado duas vezes | O filtro de 100 ou mais cotistas exclui a maioria |
| 8 | A API do Banco Central recusa pedidos grandes (erro 503) e às vezes devolve página de erro no lugar de JSON | Coleta interrompida | Pedidos de um ano por vez, com novas tentativas e espera crescente |
| 9 | "Referenciado DI" aparece como classe própria no cadastro antigo | Fundos DI fora da renda fixa | Agrupados em renda fixa |

## Validação

- **CDI acumulado:** conferi o CDI de cada ano calculado pelo código contra os valores anuais publicados (por exemplo, 12,4% em 2022, 13,0% em 2023 e 10,9% em 2024). A diferença ficou abaixo de 0,1 ponto percentual, explicada pelas datas de corte.
- **Pipeline:** `testes/gerar_dados_simulados.py` gera dados falsos no formato exato da CVM, com erros propositais (salto de cota, troca para subclasse, fundos master), para testar o pipeline inteiro sem internet.
- **Sanidade:** o número de fundos reportando por mês (de ~12,7 mil em 2014 a ~25,5 mil em 2026) e a taxa de fechamento por classe foram conferidos antes de qualquer conclusão.

## Limitações

- **Antes do imposto de renda e do come-cotas.** O investidor final recebe menos, tanto no fundo quanto num CDB que rende o CDI.
- **Fundos de ações comparados ao CDI.** O CDI é o custo de oportunidade de quem investe no Brasil, mas comparar com o Ibovespa é uma boa extensão.
- **Taxa de administração ficou de fora.** Ela só existe no cadastro antigo, que hoje cobre quase só fundos cancelados; usar esse dado enviesaria o resultado.
- **"Fechou" inclui incorporação** a outro fundo, que é o jeito mais comum de um fundo sair do mercado.
- **Filtro de tamanho.** Os resultados valem para fundos com 100 ou mais cotistas e R$ 10 milhões ou mais. Fundos menores podem se comportar de outro jeito.
- **A explicação da reversão na renda fixa é hipótese.** Testá-la exigiria o tipo de estratégia de cada fundo (prefixado, inflação, crédito), que não está nos dados usados.

## Como rodar

Requisitos: Python 3.11 ou mais novo e cerca de 3 GB livres.

**Windows:** dê dois cliques em `rodar_tudo.bat`. Ele cria o ambiente, instala as bibliotecas e roda todas as etapas.

**Mac/Linux:**

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/coleta.py      # baixa CVM e Banco Central (~1,3 GB; pode levar de minutos a horas)
python src/limpeza.py     # painel mensal limpo
python src/analise.py     # tabelas em resultados/
python src/graficos.py    # gráficos em resultados/
python src/exportar.py    # números agregados e imagens em publicacao/
```

Para testar sem internet: `python testes/gerar_dados_simulados.py` e depois as etapas a partir da limpeza. Os números simulados são falsos.

Parâmetros (período, janelas, filtros) ficam em `src/config.py`.

## Estrutura

```
├── src/
│   ├── config.py        parâmetros do estudo
│   ├── coleta.py        download das fontes oficiais
│   ├── limpeza.py       painel mensal, CNPJ padronizado, cadastros unidos
│   ├── analise.py       janelas, viés de sobrevivência, persistência
│   ├── graficos.py      gráficos de conferência
│   └── exportar.py      números agregados e imagens para site e post
├── testes/
│   └── gerar_dados_simulados.py
├── resultados_publicos/ tabelas agregadas (sem identificação de fundos)
├── imagens/             gráficos deste README
└── rodar_tudo.bat       roda tudo no Windows
```

## Próximos passos

- Testar a hipótese do ciclo de juros com a classificação ANBIMA dos fundos de renda fixa
- Comparar fundos de ações com o Ibovespa
- Simular o retorno líquido de IR e come-cotas

---

**Gabriel Leonardelli** · Analista de Dados · [Portfólio](https://gabrielleo.com.br) · [LinkedIn](https://www.linkedin.com/in/gabriel-leonardelli)
