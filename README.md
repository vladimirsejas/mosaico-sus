# Mosaico SUS

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24705669.svg)](https://doi.org/10.5281/zenodo.24705669) [![testes](https://github.com/vladimirsejas/mosaico-sus/actions/workflows/testes.yml/badge.svg)](https://github.com/vladimirsejas/mosaico-sus/actions/workflows/testes.yml)

Biblioteca Python de código aberto para transformar dados públicos do Sistema de Informações sobre Mortalidade (SIM) e estimativas populacionais do IBGE/POPSVS, disponibilizados pelo DATASUS, em indicadores territoriais de expectativa de vida.

O pacote calcula tábuas de vida abreviadas por sexo e por município, microrregião, região de saúde, unidade da Federação e Brasil. Os resultados incluem expectativa de vida ao nascer e em idades selecionadas, probabilidades de morte, intervalos de confiança por simulação de Poisson e supressão de unidades pequenas.

## Instalação

Requer Python 3.9 ou superior. O pacote não possui dependências de execução: utiliza apenas a biblioteca padrão do Python.

```bash
python -m pip install .
```

Para instalar as ferramentas de teste:

```bash
python -m pip install -e ".[test]"
python -m pytest -q
```

## A ficha da região

Um comando gera uma página em linguagem simples sobre qualquer Região de Saúde do Brasil, comparada com o estado. Cada item traz o número, quanto dá para confiar e uma pergunta a investigar. A ficha descreve o que está registrado: não mostra causa e não avalia hospital nem prefeitura.

```bash
python -m mosaico_sus --uf SP --anos 2022-2024 --nivel regiao_saude --ficha --territorio "Rio Claro" --saida rio_claro.md
```

Para incluir os hospitais, gere antes o arquivo com o [territorio-sus](https://github.com/vladimirsejas/territorio-sus) e junte `--dados-hospitais`:

```bash
python -m territorio_sus hospitais SP 2024
python -m mosaico_sus --uf SP --anos 2022-2024 --nivel regiao_saude --ficha --territorio "Rio Claro" --dados-hospitais hospitais_SP_2024.csv --saida rio_claro.md
```

### O que chama atenção

No topo, até 5 frases comparam a região com o estado, só com números que a própria ficha mostra. A regra é fixa:

1. expectativa de vida (ambos os sexos), se os intervalos de 95% da região e do estado não se cruzam e a estimativa não é instável;
2. causas mal definidas, se passar do critério abaixo;
3. os demais percentuais, da maior diferença para a menor (empate na ordem da ficha): mortes evitáveis (0-4 e 5-74 anos), mortes em hospital, em casa, com assistência médica e fora da região de moradia, internações, quimioterapia e radioterapia na própria região.

Um percentual passa no critério com diferença de 5 pontos ou mais, ou quando um valor é o dobro do outro ou mais e a diferença é de ao menos 2 pontos. Os limites são convenção do pacote, não são teste estatístico, e a frase não diz a causa nem se a diferença é boa ou ruim.

### Dá para confiar no registro?

Causas mal definidas, causas externas de intenção indeterminada e o quanto cada campo da declaração de óbito vem preenchido.

### Quanto se vive aqui?

Expectativa de vida por sexo, com intervalo de 95%.

### De que se morre, e o que dava para reduzir?

Diferença para o estado por grupo de causa, mortes evitáveis (lista brasileira) e circunstância das causas externas.

### Onde se morre, e houve assistência?

Local da morte, mortes fora da região de moradia e assistência médica.

### Quem morre?

Sempre dentro da mesma faixa de idade, nunca por idade média. Óbitos por 100 mil por cor ou raça usam o Censo 2022 (SIDRA, tabela 9606) e só os anos de 2022 e 2023; a cor é anotada por outra pessoa no óbito e declarada pela própria no Censo. Escolaridade sai só como proporção, com o percentual não informado. Há um recorte de 15 a 29 anos por causa, cor e escolaridade.

### Há mortes no trabalho, na gravidez ou no puerpério?

Só contagens.

### Onde as pessoas se internam e se tratam?

Internações dentro e fora da região, leitos, permanência, UTI e óbito na internação por grupo de doença, quimioterapia e radioterapia. Vêm do territorio-sus e contam só hospitais do próprio estado.

### Regras para mostrar um número

São convenções do pacote, não padrões validados:

- um campo só aparece num território com ao menos 80% preenchido (ignorado e vazio contam como não preenchido);
- contagens de 1 a 4 saem como "menos de 5", e não há proporção com menos de 20 óbitos na base;
- não há taxa por cor ou raça com menos de 20 óbitos;
- a expectativa de vida instável e implausível fica vazia.

A lista de regiões é a de junho de 2026, aplicada também a anos anteriores.

## Análises avançadas

Tabelas em CSV e funções para quem quer ir além da ficha.

### Exemplo de uso

A função de alto nível baixa os arquivos necessários do FTP público do DATASUS. Os arquivos baixados ficam no diretório temporário do sistema, fora do repositório.

```python
from mosaico_sus.expectativa import expectativa_de_vida

linhas = expectativa_de_vida(
    ufs="AC",
    anos="2015-2019",
    nivel="municipio",
    sexo="1",
)

for linha in linhas:
    print(linha["codigo"], linha.get("e0"), linha.get("e0_ic_inf"), linha.get("e0_ic_sup"))
```

Também é possível executar pela linha de comando:

```bash
python -m mosaico_sus --uf AC --anos 2015-2019 --nivel municipio --saida acre.csv
```

Nos níveis `municipio` e `uf`, a coluna `nome` traz o nome do município ou a sigla da UF. Para o país inteiro, use `--uf BR` (baixa as 27 UFs; o primeiro cálculo demora).

Para saber quanto mudou, e se a mudança vai além do acaso, compare dois períodos ou cada território com um de referência:

```bash
python -m mosaico_sus --uf AC --anos 2015-2024 --nivel regiao_saude --saida e0.csv
python -m mosaico_sus.comparar --entrada e0.csv --inicial 2015-2019 --final 2022-2024 --saida mudanca.csv
python -m mosaico_sus.comparar --entrada e0.csv --referencia "Baixo Acre e Purus - AC" --saida contra.csv
```

Cada linha traz `diferenca` (final menos inicial, ou território menos referência), `diferenca_ic_inf`, `diferenca_ic_sup` e `distinguivel`, que é `True` quando o intervalo não contém zero. O intervalo combina os dois de origem (método MOVER) e, como eles, mede só o acaso, não o sub-registro. `--campo taxa_padronizada` compara taxas.

Os níveis aceitos são `municipio`, `microrregiao`, `regiao_saude`, `uf` e `brasil`. O sexo `1` representa homens e `2` representa mulheres. Quando omitido, os dois sexos são calculados.

#### Regiões de Saúde (`nivel="regiao_saude"`)

```bash
python -m mosaico_sus --uf AC --anos 2022-2024 --nivel regiao_saude --saida acre_regioes.csv
```

Os óbitos e a população dos municípios de cada Região de Saúde são somados antes da tábua de vida. A coluna `codigo` traz o nome da região, como `Alto Acre - AC`. O nível funciona em `expectativa_de_vida`, `taxa_por_causa`, `qualidade_do_registro`, `urbanizacao`, `pib_per_capita`, `estrutura_etaria`, `decomposicao_territorial` e `agregar`. A análise espacial (`espacial.py`) continua só por microrregião.

A lista (`mosaico_sus/dados/regioes_saude.csv`, 5.572 municípios, 439 regiões) é a mesma do [territorio-sus](https://github.com/vladimirsejas/territorio-sus). Ela coincide, nos nomes e no agrupamento, com a base territorial do DATASUS de **junho de 2026** (`06-base_territorial_jun26.zip`, tabelas `rl_municip_regsaud` e `tb_regsaud`). As regiões mudam com o tempo: **todos os anos pedidos são agregados pelas regiões de junho de 2026**.

Municípios com dados que não estão na lista (como "município ignorado", código terminado em `0000`) geram um `UserWarning`. Esses óbitos ficam fora das regiões e continuam nos totais de UF e Brasil; por isso a soma das regiões pode ser um pouco menor que o total do estado.

### Mortes evitáveis, anos de vida perdidos e relatório

```bash
python -m mosaico_sus --uf AC --anos 2022-2024 --nivel regiao_saude --evitaveis --saida evitaveis.csv
python -m mosaico_sus --uf AC --anos 2022-2024 --nivel regiao_saude --apvp --saida apvp.csv
python -m mosaico_sus --uf AC --anos 2022-2024 --nivel regiao_saude --relatorio --territorio "Alto Acre" --saida alto_acre.md
```

- `--evitaveis`: Lista Brasileira de Mortes Evitáveis, menores de 5 anos e 5 a 74 anos, por grupo, com taxa bruta e padronizada por 100 mil pessoas-ano da faixa (não são coeficientes por nascidos vivos). Códigos em `src/mosaico_sus/dados/causas_evitaveis.csv`, transcritos em 25/12/2026 das notas técnicas do DATASUS ([0 a 4](http://tabnet.datasus.gov.br/cgi/sim/Obitos_Evitaveis_0_a_4_anos.pdf), [5 a 74](http://tabnet.datasus.gov.br/cgi/sim/Obitos_Evitaveis_5_a_74_anos.pdf)). Conferido com o TabNet em 25/12/2026 (Acre, 2024, subgrupos por sexo, 0-4 e 5-74): contagens iguais, exceto um óbito de sexo ignorado, que o TabNet conta e o pacote descarta.
- **"Evitável" não significa que aquela morte, individualmente, teria sido evitada**: é uma classificação de causas que o sistema de saúde poderia reduzir. Cada grupo da lista sai com contagem e taxa (`taxa_<grupo>`).
- `--apvp`: anos potenciais de vida perdidos antes dos 70 anos (`--limite-apvp` muda o limite), por grupo de causa, contando o ponto médio de cada faixa etária e incluindo menores de um ano.
- `--relatorio`: um arquivo Markdown de um território, comparado com o estado (e com o conjunto, se pedir várias UFs): esperança de vida, diferença por causa, mortes evitáveis, APVP e qualidade do registro. Usa o último período completo dos anos pedidos.

#### Para quem não é programador

Os comandos mostram no terminal o que está sendo baixado (UF e ano) e, quando algo dá errado, uma frase dizendo o que fazer: sem internet, sigla de UF errada, ano sem dados, arquivo de saída aberto no Excel. Se uma execução for interrompida, rode o mesmo comando de novo. Para ver o erro completo (suporte), defina a variável de ambiente `MOSAICO_DEBUG=1`.

Os testes que dependem de internet (marcados `rede`) são pulados com aviso quando o servidor não responde.

### Tendências, morte prematura, desvantagem persistente e cenários

```bash
python -m mosaico_sus --uf AC --anos 2000-2024 --nivel uf --tendencia --serie serie.csv --saida tendencia.csv
python -m mosaico_sus --uf AC --anos 2000-2024 --nivel uf --prematura --saida prematura.csv
python -m mosaico_sus --uf AC --anos 2000-2024 --nivel municipio --persistencia --saida persistencia.csv
python -m mosaico_sus --uf AC --anos 2022-2024 --nivel uf --causa circulatorias --reducao 20 --saida cenario.csv
```

- `--tendencia`: anos de esperança de vida ganhos por ano (reta) e variação percentual anual da taxa padronizada (log-linear), com IC 95% e classificação (subindo, caindo, sem tendência distinguível). Exige 5 anos ou mais, todos com valor: se um ano é suprimido ou a taxa é zero, a linha diz por que não estimou. É uma única reta, **não é joinpoint**. O intervalo supõe anos independentes; 2020-2021 (pandemia) e municípios pequenos distorcem a leitura. No Acre, em 2000-2024, 19 dos 22 municípios ficaram sem estimativa.
- `--prematura`: probabilidade de morrer entre 30 e 70 anos, todas as causas e as quatro doenças crônicas do ODS 3.4.1 (I00-I99, C00-C97, E10-E14, J30-J98), pelo método do documento da OMS [NCD Global Monitoring Framework](https://www.who.int/publications/m/item/noncommunicable-diseases-global-monitoring-framework-indicator-definitions-and-specifications) (2014, p. 6), citado nos [metadados do ODS 3.4.1](https://unstats.un.org/sdgs/metadata/files/Metadata-03-04-01.pdf). Sem redistribuição de causas mal definidas nem correção de sub-registro, portanto não é a estimativa da OMS.
- `--persistencia`: municípios com esperança de vida abaixo da do estado, com o intervalo da diferença sem incluir zero, em todos os períodos completos (mínimo 3). Descritivo. Um registro de óbitos melhor (por exemplo, na capital) pode fazer um município parecer pior que o resto do estado.
- `--causa ... --reducao 20`: cenário com 20% menos óbitos pela causa (colunas `e0_cenario` e `ganho_e0_cenario`). 0% é o observado e 100% é a causa eliminada. É um cenário matemático, **não uma previsão**.

O relatório do território (`--relatorio`) inclui a chance de morrer entre 30 e 70 anos, a tendência (se os anos pedidos somarem 5 ou mais) e, nos municípios com 3 períodos ou mais, a comparação persistente com o estado.

### Dados de origem

- **Óbitos:** Sistema de Informações sobre Mortalidade (SIM), arquivos DBC disponibilizados pelo DATASUS.
- **População:** arquivos POPSVS do IBGE/Ministério da Saúde, distribuídos pelo DATASUS.
- **Cadastro territorial:** arquivo CADMUN do DATASUS, usado para relacionar municípios, microrregiões e UFs.
- **Regiões de Saúde:** lista do pacote, da base territorial do DATASUS (junho de 2026).

O pacote agrega os registros durante a leitura e mantém contagens por município, sexo e grupo etário. Não grava registros individuais de óbito. O cache padrão é criado no diretório temporário do sistema; nenhum arquivo de dados baixado deve ser adicionado ao controle de versão.

### Método

As faixas etárias e as fórmulas da tábua de vida abreviada foram portadas do projeto [EXPVIDA](https://github.com/vladimirsejas/EXPVIDA), que é a origem metodológica deste pacote. A incerteza dos indicadores é estimada por simulação de Poisson sobre as contagens de óbitos. A decomposição por faixa etária utiliza os anos-pessoa vividos em cada intervalo.

Unidades territoriais abaixo dos limites configurados de óbitos ou população têm seus indicadores suprimidos. A coluna `instavel` marca estimativas imprecisas: menos de 100 óbitos, intervalo de `e0` mais largo que 5 anos ou sem intervalo (convenção do pacote; veja [Dados inválidos e limitações](#dados-inválidos-e-limitações-conhecidas)).

### O que o código faz por dentro

#### Taxas por causa, brutas e padronizadas por idade (`taxas.py`)

`taxa_por_causa(ufs, anos, nivel, causa, sexo=None, pasta_cache=None, periodos_incompletos="excluir", padrao=None)` calcula, por território, período e sexo, a taxa bruta e a taxa padronizada por idade pelo método direto, por 100 mil pessoas-ano, de qualquer causa aceita em `causa=` (por exemplo `homicidios`). A população padrão é, por padrão, a do Brasil em 2010 (POPSVS, ambos os sexos, as 18 faixas da tábua de vida); outra pode ser passada em `padrao=`. Os intervalos de 95% são exatos de Poisson (Garwood) para a taxa bruta e de Dobson et al. (1991) para a padronizada. Além dos níveis de sempre, aceita `nivel="porte"`, que agrupa os municípios pela população média no período (até 50 mil, de 50 mil a 100 mil e acima de 100 mil habitantes; outros limites em `limites_porte=`). É a medida e o recorte usados por Soares Filho et al. (2020) para estudar a interiorização do homicídio. Pela linha de comando, use `--taxa` com `--causa`:

```
python -m mosaico_sus --uf AC AM --anos 2015-2019 --nivel porte --sexo 0 --taxa --causa homicidios --saida taxas.csv
```

#### Decomposição por causa de cada território (`decomposicao_territorial.py`)

`decomposicao_territorial(ufs, anos, nivel, sexo="0")` compara a tábua de vida de cada município, microrregião ou UF com a da referência (a soma das UFs pedidas; com as 27, o Brasil) e reparte a diferença de esperança de vida ao nascer entre dez grupos de causa mutuamente exclusivos: covid (B34.2 e U07), infecciosas, neoplasias, circulatórias, respiratórias, mal definidas, transporte, homicídios, outras externas e outras. Usa a decomposição de Arriaga por idade e causa, com a mesma regra de alocação de `decompor_por_causa` (o teste confere que as duas dão o mesmo resultado com os mesmos grupos). Cada linha traz `e0`, `e0_referencia`, `diferenca_e0`, uma coluna `contrib_<grupo>` por grupo e `residuo`; a soma fecha exatamente na diferença. O resultado é descritivo, sem interpretação causal. Pela linha de comando, use `--decomposicao`.

#### Desigualdade, persistência e convergência (`desigualdade.py`)

Funções que recebem linhas do Mosaico por território. `indices_desigualdade(linhas, campo="e0")` mede, por período e sexo, a média, o desvio-padrão, o coeficiente de variação, o índice de Theil, a média dos territórios no quinto inferior e no superior da população (com diferença e razão) e a amplitude p90-p10. Quando as linhas trazem o intervalo do campo, também calcula o desvio-padrão corrigido (que desconta a variância do ruído de pequenos números) e intervalos de 95% por simulação paramétrica, com o viés do ruído descontado. A cobertura desses intervalos foi conferida por simulação. `persistencia(linhas, campo, periodo_inicial, periodo_final)` mede a correlação de postos de Spearman com intervalo, a matriz de transição entre quintis, a convergência beta (regressão da mudança sobre o valor inicial, com intervalo) e sua versão corrigida pela razão de confiabilidade, que desconta a convergência aparente criada pela regressão à média, além da convergência sigma. `contribuicao_para_desigualdade(linhas_da_decomposicao)` reparte a variância entre territórios da diferença de e0 entre os grupos de causa (as parcelas somam 1). Spearman, beta, desvio-padrão e Theil foram conferidos contra o SciPy e o statsmodels. Pela linha de comando:

```
python -m mosaico_sus.desigualdade indices --entrada e0_micro.csv --campo e0 --saida desigualdade.csv
python -m mosaico_sus.desigualdade persistencia --entrada e0_micro.csv --inicial 2000-2004 --final 2022-2024 --saida persistencia.json
python -m mosaico_sus.desigualdade contribuicao --entrada decomposicao.csv --saida contribuicao.csv
```

#### Territórios com esperança de vida implausível (`plausibilidade.py`)

Estimativas de e0 por microrregião podem sair altas demais por sub-registro de óbitos ou por população inflada, e o intervalo de confiança não mostra isso, porque mede só o acaso de números pequenos. `territorios_implausiveis(linhas)` lista os territórios que, em algum período, têm e0 de homens acima de 85 anos, de mulheres acima de 90 anos, ou diferença mulheres menos homens abaixo de 0 ou acima de 15 anos. Os limites podem ser trocados, e limites mais apertados servem de análise de sensibilidade. A função só aponta, não corrige nem remove nada, e pegar casos extremos não prova que o resto do registro esteja completo. Pela linha de comando:

```
python -m mosaico_sus.plausibilidade --entrada e0_micro.csv --saida marcados.csv
python -m mosaico_sus.desigualdade indices --entrada e0_micro.csv --excluir marcados.csv --saida desigualdade_plausiveis.csv
```

A opção `--excluir` existe nos três comandos de `desigualdade`, e a análise deve ser mostrada com e sem os territórios marcados.

#### Moran global e LISA por microrregião (`espacial.py`)

`moran_global(valores, vizinhos)` e `lisa(valores, vizinhos)` medem a autocorrelação espacial de qualquer indicador por microrregião, com pesos padronizados na linha e inferência por 999 permutações (permutação condicional no LISA), com semente fixa. A vizinhança vem da malha oficial de microrregiões do IBGE (API de malhas, TopoJSON), baixada uma vez e guardada no cache: `vizinhos_microrregioes(contiguidade="rainha")` considera vizinhas as microrregiões com fronteira ou vértice em comum (`"torre"` exige fronteira). O LISA classifica cada microrregião em 0 (não significante), 1 (alto-alto), 2 (baixo-baixo), 3 (alto-baixo) e 4 (baixo-alto). Unidades sem valor ou sem vizinhos, como Fernando de Noronha, ficam de fora e são listadas. O I de Moran global e os I locais foram conferidos contra o PySAL (esda), com diferença numérica zero. Sobre um CSV do Mosaico no nível microrregião, por período, sexo e causa:

```
python -m mosaico_sus.espacial --entrada taxas.csv --campo taxa_padronizada --saida lisa.csv
```

#### Qualidade do registro (`qualidade.py`)

`qualidade_do_registro(ufs, anos, nivel, sexo=None, pasta_cache=None, periodos_incompletos="excluir")` mede a qualidade da causa básica no SIM por território, período e sexo, usando as mesmas contagens da tábua de vida (óbitos com sexo, idade e município de residência válidos). Cada linha traz as contagens `obitos`, `mal_definidas` (R00-R99), `externas` (V01-Y98), `indeterminadas` (Y10-Y34) e `arma_indeterminada` (Y22-Y24), e três proporções com intervalo de 95% de Wilson (`_ic_inf` e `_ic_sup`): `prop_mal_definidas`, sobre todos os óbitos; `prop_indeterminadas_externas` e `prop_arma_indeterminada_externas`, sobre as causas externas. Unidades com menos de 100 óbitos no período ficam com as proporções vazias e `suprimido_por="obitos"`. Essas medidas servem para checar se diferenças em indicadores de violência entre territórios ou períodos podem vir de mudanças na qualidade do registro. Pela linha de comando, use `--qualidade`:

```
python -m mosaico_sus --uf AC --anos 2015-2019 --nivel microrregiao --sexo 0 --qualidade --saida qualidade.csv
```

#### Urbanização pelos Censos (`censo.py`)

`urbanizacao(ufs, nivel, anos_censo=(2000, 2010, 2022), pasta_cache=None)` baixa do SIDRA, a API pública do IBGE, a população residente por situação do domicílio de todos os municípios nos Censos de 2000 e 2010 (tabela 202) e 2022 (tabela 9923), e agrega por município, microrregião, UF ou Brasil com o mesmo cadastro de municípios da tábua de vida. Cada linha traz `ano_censo`, `municipios`, `populacao`, `populacao_urbana`, `populacao_rural` e `prop_urbana`. O cache guarda só os totais por município (poucas centenas de kilobytes). Serve como covariável territorial, por exemplo para testar se a perda de esperança de vida por homicídio acompanha o grau de urbanização. Pela linha de comando:

```
python -m mosaico_sus --uf SP --nivel microrregiao --urbanizacao --saida urbanizacao.csv
```

#### PIB per capita e estrutura etária (`covariaveis.py`)

`pib_per_capita(ufs, anos, nivel, pasta_cache=None, periodos_incompletos="excluir")` usa o PIB dos Municípios do IBGE (SIDRA, tabela 5938, PIB a preços correntes, anual desde 2002) e a população do POPSVS. Em cada período, divide a soma do PIB pela soma das pessoas-ano, contando só municípios-ano com os dois dados. Cada linha traz `pib_mil_reais`, `pessoas_ano`, `pib_per_capita`, `pib_per_capita_brasil` e `pib_per_capita_relativo_brasil`. Como os valores são correntes, para comparar períodos use o relativo ao Brasil, que não depende da inflação. `estrutura_etaria(...)`, com os mesmos argumentos, devolve `prop_15_29` e `prop_homens_15_29`, a parcela da população (em pessoas-ano) de 15 a 29 anos, faixa que concentra os homicídios. Pela linha de comando, use `--pib` ou `--estrutura-etaria`:

```
python -m mosaico_sus --uf SP --anos 2010-2014 --nivel microrregiao --pib --saida pib.csv
```

#### Download e cache

Os arquivos são baixados do FTP `ftp.datasus.gov.br` pela função `baixar` (`datasus.py`). Se a conexão falhar, ela tenta de novo até 4 vezes, abrindo uma conexão nova a cada tentativa e esperando um pouco mais entre elas (5 s, 10 s, 15 s). Se o arquivo não existir no servidor (erro 550), devolve `None` na hora, sem repetir. Depois das 4 falhas, levanta um erro.

Em `expectativa.py`, cada arquivo baixado é gravado no cache, por padrão a pasta `mosaico_sus_cache` dentro do diretório temporário do sistema. Você pode escolher outra pasta com o argumento `pasta_cache`. Se o arquivo já está lá, ele é lido do disco e não é baixado de novo. Do SIM e do POPSVS, o cache guarda só as contagens já somadas por município, sexo, grupo etário e causa (quatro caracteres da CID-10), comprimidas na subpasta `agregado`. O arquivo bruto baixado é apagado logo depois de lido, e um arquivo bruto que já estava na pasta é mantido. Assim, o Brasil inteiro em vários anos ocupa poucos megabytes em vez de gigabytes, e cada arquivo é baixado uma única vez, sirva o cálculo para qualquer causa. Os resultados são idênticos aos calculados a partir do arquivo bruto.

#### Leitura de DBC e DBF sem dependências

Os arquivos do DATASUS vêm em DBC, que é um DBF comprimido. O módulo `dbc.py` descomprime esse formato com código próprio (`dbc_para_dbf`) e lê a estrutura do DBF (`ler_dbf`). Só usa a biblioteca padrão do Python.

#### Fontes e campos usados (`datasus.py`)

| Fonte | Campos lidos |
|---|---|
| SIM (óbitos) | `SEXO`, `IDADE`, `CODMUNRES` |
| POPSVS (população, em ZIP) | `COD_MUN`, `SEXO`, `IDADE`, `POP` |
| CADMUN (cadastro) | `MUNCOD`, `UFCOD`, `MICROCOD` |

No SIM, são ignorados os óbitos com sexo diferente de 1 ou 2, com idade ignorada ou inválida e com município de residência inválido. Esses casos são contados à parte, e nenhum registro individual é guardado. Também ficam de fora os óbitos cujo município de residência não pertence às UFs pedidas no cadastro CADMUN. Veja como consultar essas contagens em [Registros descartados](#registros-descartados).

#### Indicadores da tábua de vida (`tabua.py`)

A função `tabua_de_vida(obitos, pessoas_ano, sexo)` recebe listas com 18 grupos etários e devolve:

- `e0`: expectativa de vida ao nascer;
- `e0_80`: expectativa de vida ao nascer limitada aos 80 anos;
- `e15`, `e40`, `e60`: expectativa de vida aos 15, 40 e 60 anos;
- `q0`: probabilidade de morrer antes de 1 ano;
- `q1_4`: probabilidade de morrer entre 1 e 4 anos;
- `q15_60`: probabilidade de morrer entre 15 e 60 anos.

Também devolve as colunas `l`, `L` e `T` da tábua. Se algum grupo tiver população zero, o resultado é `None` (a tábua não é calculável).

A entrada é validada antes do cálculo. Óbitos ou pessoas-ano com `NaN`, infinito, valor não numérico ou negativo levantam `ValueError` com o nome do vetor e a faixa problemática, por exemplo `obitos[5] = -1: óbitos não podem ser negativos`. As fórmulas não mudaram.

#### Períodos prontos (`territorio.py`)

Quando as tabelas têm ano, os resultados são calculados para estes períodos:

`2000-2004`, `2005-2009`, `2010-2014`, `2015-2019`, `2020-2021 pandemia` e `2022-2024`.

**Um período só é calculado quando todos os seus anos estão presentes.** Pedir `anos="2015-2017"` ou só `2019` não produz um resultado rotulado `2015-2019`: o período é descartado e um `UserWarning` diz quais anos faltam. Cada linha com dados anuais traz `anos_periodo` (os anos somados, por exemplo `2015,2016,2017,2018,2019`) e `periodo_completo`.

Até a versão 0.10.x, bastava haver dados de **um** ano para o período aparecer, com o nome completo, somando só os anos disponíveis. Para reproduzir esse comportamento, use a opção explícita `periodos_incompletos="incluir"` (em `agregar()` e em `expectativa_de_vida()`) ou `--incluir-periodos-incompletos` na linha de comando. Nesse modo, os números são os mesmos de antes e as linhas parciais saem com `periodo_completo = False`; o rótulo do período continua sendo o nome completo, então confira `anos_periodo` antes de interpretar o resultado. É o modo necessário para calcular um único ano (por exemplo, `--anos 2019`).

A função `agregar()` também aceita tabelas **sem ano**: nesse caso, tudo é somado em um único período chamado `periodo_total`, sem as colunas acima.

Anos repetidos, como `anos=[2015, 2015]`, são rejeitados com `ValueError` antes de qualquer download. A rejeição (em vez de remover a repetição em silêncio) evita que um erro na lista de anos passe despercebido.

#### Incerteza

Em `incerteza.py`, o intervalo de 95% de `e0` vem de uma simulação: os óbitos de cada faixa são sorteados de uma distribuição de Poisson e a tábua é recalculada. O padrão é 200 simulações com semente fixa (`20261124`), então o mesmo dado sempre dá o mesmo intervalo. É o que `agregar()` usa. O intervalo é guardado em `e0_ic_inf` e `e0_ic_sup`.

O número de simulações pode ser mudado com `simulacoes=` em `agregar()` e em `expectativa_de_vida()`, ou com `--simulacoes` na linha de comando (mínimo 20, porque com menos o percentil não é calculado). Sem a opção, continua 200 e os resultados são idênticos aos de antes. Mudar o número muda só os limites dos intervalos, nunca `e0` e os demais indicadores pontuais. `procedencia()` registra o valor usado.

**Os intervalos são condicionais à população observada.** Só os óbitos são sorteados; os denominadores (pessoas-ano por faixa) ficam fixos em todas as simulações. Os intervalos representam, portanto, a variação aleatória das contagens de óbitos dada a população estimada, e não incluem o erro das estimativas populacionais, o sub-registro de óbitos, a má classificação de idade ou de município, nem a incerteza do modelo da tábua.

#### Supressão de áreas pequenas (`privacidade.py`)

A função `suprimir` troca os indicadores por `None` quando a área tem menos de 100 óbitos (`minimo_obitos`) ou menos de 1000 pessoas-ano (`minimo_populacao`). O campo `suprimido_por` diz o motivo: `obitos`, `populacao` ou `obitos+populacao`. Fica vazio quando nada foi suprimido. A função `expectativa_de_vida` aplica essa supressão com os limites padrão.

#### Decomposição de Arriaga

`decompor(tabua_a, tabua_b)` (`arriaga.py`) divide a diferença de `e0` entre duas tábuas em contribuições de cada faixa etária. A tábua A é a referência e a B é a comparação. A soma das contribuições é igual a `e0(B) - e0(A)`.

```python
from mosaico_sus import tabua_de_vida, decompor

# 18 grupos etários: óbitos e pessoas-ano (dados de exemplo)
pessoas_ano = [100000.0 * (0.9 ** i) for i in range(18)]
obitos_a = [p * (0.001 + i * 0.001) for i, p in enumerate(pessoas_ano)]
obitos_b = [d * 1.15 for d in obitos_a]

a = tabua_de_vida(obitos_a, pessoas_ano, "1")
b = tabua_de_vida(obitos_b, pessoas_ano, "1")

for parte in decompor(a, b):
    print(parte["faixa"], round(parte["contribuicao"], 4))
```

Cada item traz `faixa`, `direta`, `indireta_interacao` e `contribuicao`.

### Recursos opcionais

Todos os recursos abaixo são opcionais. Sem eles, o resultado é o mesmo de antes.

#### Causa de morte: quanto se ganharia sem ela

O pacote guarda a causa básica do óbito (campo `CAUSABAS` do SIM, os três primeiros caracteres do código da CID-10) e calcula a tábua de vida **com a causa eliminada**. Em cada faixa etária, a taxa de mortalidade sem a causa é a taxa total menos a taxa da causa, e nunca fica abaixo de zero. Os grupos prontos são `neoplasias` (C00 a D48), `circulatorias` (I00 a I99), `respiratorias` (J00 a J99) e `externas` (V01 a Y98). Dentro das causas externas, há três subgrupos: `transporte` (acidentes de transporte, V01 a V99), `suicidios` (lesões autoprovocadas intencionalmente, X60 a X84) e `agressoes` (X85 a Y09). O grupo `homicidios` junta agressões (X85 a Y09), eventos de intenção indeterminada por arma de fogo (Y22 a Y24) e intervenções legais (Y35), a definição usada em estudos brasileiros de homicídio, como Soares Filho et al. (Ciência & Saúde Coletiva, 2020). Também vale um intervalo escrito por você, como `I20-I25`.

```python
from mosaico_sus.expectativa import expectativa_de_vida

linhas = expectativa_de_vida("AC", "2015-2019", "uf", causa="circulatorias")
print(linhas[0]["e0"], linhas[0]["e0_sem_causa"], linhas[0]["ganho_e0"])
```

Com `causa`, o resultado traz:

- `e0` e os demais indicadores: continuam sendo os do total, iguais aos de uma execução sem causa;
- `e0_sem_causa`: expectativa de vida ao nascer se a causa deixasse de existir;
- `ganho_e0`: `e0_sem_causa` menos `e0`, em anos;
- `obitos_causa`: óbitos do grupo de causa (o campo `obitos` continua sendo o total);
- intervalos de 95% por simulação de Poisson (`e0_sem_causa_ic_inf`, `e0_sem_causa_ic_sup`, `ganho_e0_ic_inf`, `ganho_e0_ic_sup`), sorteando separadamente os óbitos da causa e das outras causas;
- `causa`: o grupo pedido.

A supressão de áreas pequenas é a mesma de antes, baseada nos óbitos totais e nas pessoas-ano, e também oculta os campos novos. O ganho é uma conta hipotética, que supõe que a causa some, que as outras causas não mudem (independência entre causas) e que a população fique a mesma. Os intervalos sorteiam só os óbitos, com os denominadores fixos, como em [Incerteza](#incerteza). O ganho não é uma estimativa causal do efeito de intervir sobre a causa.

#### Opções da linha de comando

```bash
python -m mosaico_sus --uf AC --nivel uf --ano-inicial 2015 --ano-final 2019 --cache D:\cache_sus --causa circulatorias --saida acre.csv
```

`--cache` escolhe a pasta de cache, `--ano-inicial` e `--ano-final` são uma alternativa a `--anos` (use um jeito ou o outro) e `--causa` aceita os mesmos valores do filtro acima. `--simulacoes N` muda o número de simulações dos intervalos, `--incluir-periodos-incompletos` calcula também períodos com parte dos anos e `--metadados arquivo.json` grava registros descartados e parâmetros. Os comandos com períodos completos continuam iguais; um comando com um único ano ou com período parcial agora precisa de `--incluir-periodos-incompletos` (veja [Períodos prontos](#períodos-prontos-territoriopy)).

#### Exportar para JSON

```bash
python -m mosaico_sus --uf AC --anos 2015-2019 --nivel uf --saida acre.csv --json acre.json
```

O CSV é gravado do mesmo jeito de sempre, e o JSON é um arquivo a mais. No Python, use `mosaico_sus.exportacao.exportar_json(linhas, "acre.json")`.

#### Avisos de cobertura

Ao baixar os dados, `expectativa_de_vida` emite um aviso (`UserWarning`, que não interrompe o programa) quando um ano não tem óbitos ou população, ou quando menos da metade dos municípios esperados tem dados. Os resultados não mudam por causa disso.

```python
import warnings
with warnings.catch_warnings(record=True) as avisos:
    warnings.simplefilter("always")
    linhas = expectativa_de_vida("AC", "2015-2019", "uf")
for aviso in avisos:
    print(aviso.message)
```

#### Registros descartados

Com `retornar_metadados=True`, `expectativa_de_vida` devolve `(linhas, metadados)` em vez de só as linhas. Os cálculos são os mesmos. `metadados["registros_descartados"]` traz, no total e por arquivo do SIM (`por_arquivo`, com `uf` e `ano`):

- `lidos`: registros lidos;
- `sexo`, `idade`, `municipio`: descartados por sexo ignorado, idade ignorada ou inválida e município de residência inválido;
- `municipio_fora_das_ufs`: óbitos com município válido, mas fora das UFs pedidas no CADMUN;
- `descartados`: soma dos quatro motivos.

Os óbitos usados no cálculo são `lidos - descartados` (antes do filtro de sexo, quando há um). `metadados` também traz `periodos_incompletos` (período, anos presentes, anos faltantes e se foi calculado), `simulacoes` e `semente`.

```python
linhas, meta = expectativa_de_vida("AC", "2015-2019", "uf", retornar_metadados=True)
print(meta["registros_descartados"]["descartados"], "de", meta["registros_descartados"]["lidos"])
```

Na linha de comando, `--metadados meta.json` grava esse dicionário em JSON. O CSV não muda. A leitura da população (POPSVS) continua ignorando linhas com sexo ou município inválido sem contá-las.

#### Procedência dos dados

`procedencia` devolve um dicionário com as fontes (SIM, POPSVS e CADMUN), os anos, as UFs, o nível territorial, a causa e o método usado nela (`metodo_causa`, com a explicação da causa eliminada), os limites de supressão, a regra de períodos (`periodos_incompletos`), a descrição dos intervalos (`intervalos`), o número de simulações e a semente. Não baixa nada. Aceita `periodos_incompletos=` e `simulacoes=` como `expectativa_de_vida`.

```python
from mosaico_sus.expectativa import procedencia

print(procedencia("AC", "2015-2019", "uf"))
```

## Dados inválidos e limitações conhecidas

**Arquivos e cache**

- DBF, DBC e ZIP cortados ou com cabeçalho incoerente são recusados com erro, sem leitura parcial.
- O cache guarda o SHA-256 das contagens e de cada arquivo baixado. Arquivo alterado ou cortado é refeito. Isso protege contra dano acidental, não contra quem edita a pasta de propósito: use uma pasta de cache que só você possa alterar (no Linux, o padrão fica em `/tmp`).
- O DATASUS republica arquivos (sobretudo os preliminares) e o pacote não percebe sozinho. Use `--atualizar` (em Python, `atualizar=True` em `expectativa_de_vida` ou o bloco `with atualizando():`).
- Os downloads são por FTP sem criptografia e o DATASUS não publica somas de verificação: só o tamanho é conferido contra o servidor, quando ele informa.
- Caches de versões anteriores são refeitos, o que exige novo download.

**Dados e cálculos**

- Código de idade do SIM ignorado ou fora dos limites do layout é descartado e contado em `registros_descartados`. O layout publicado numera as unidades menores que 1 ano de forma diferente da observada nos arquivos; o pacote aceita as unidades 0 a 3.
- Pesos ou população não finitos são recusados. Faixa etária com peso e sem população deixa a taxa padronizada vazia, nunca zero.
- Vazio significa ausência de informação, denominador inválido ou supressão; zero significa nenhum óbito observado em população existente.
- Municípios pequenos: a tábua pode dar valores implausíveis. Uma estimativa instável e fora dos limites de `plausibilidade.py` (e0 acima de 85 anos em homens, 90 em mulheres, ou diferença entre os sexos abaixo de 0 ou acima de 15) fica vazia, com `suprimido_por="implausivel"`. No Acre, em 2000-2024, 49 das 113 estimativas publicadas saem como instáveis.
- `sexo="0"` soma óbitos e pessoas-ano dos dois sexos; os coeficientes das faixas 0 e 1-4 são a média dos de homens e mulheres. É uma convenção do pacote, não vem do EXPVIDA.
- A simulação de Poisson sorteia só os óbitos. Uma faixa sem óbitos observados sorteia sempre zero, sem incerteza. Se mais de 2,5% das simulações não permitem montar a tábua, o intervalo fica vazio.
- O SIM tem sub-registro e causas mal definidas, desiguais entre municípios; o pacote não corrige nenhum dos dois.

## Interpretação e limites

Os resultados descrevem **territórios e grupos populacionais**, não indivíduos. Não devem ser interpretados como previsão da vida de uma pessoa. Comparações territoriais são ecológicas e, por si só, não demonstram relações causais.

A qualidade dos indicadores depende da cobertura e da qualidade dos registros de óbitos e das estimativas populacionais. Os intervalos de confiança implementados são **condicionais à população observada**: representam a variação de contagens de óbitos no modelo de Poisson com os **denominadores (pessoas-ano) fixos**. Não incorporam a incerteza das estimativas populacionais, da cobertura ou do sub-registro, e por isso tendem a ser mais estreitos que a incerteza total, sobretudo em áreas pequenas e em anos distantes do censo.

A decomposição por causa (`decompor_por_causa`) segue o método padrão de Arriaga por idade e causa, mas o resultado é **descritivo** e **não** deve receber interpretação causal. O mesmo vale para `ganho_e0` da causa eliminada.

A supressão reduz a exposição de resultados instáveis em áreas pequenas, mas não substitui uma avaliação completa de risco de divulgação para cada contexto de publicação.

## Licença

MIT. Consulte o arquivo [LICENSE](LICENSE).

<!--
Lembrete interno (apagar quando não for mais necessário):
Repositório criado em 30/11/2026. Destino: submissão ao JOSS (Journal of Open Source Software) a partir de junho de 2027, depois de 6 meses de histórico público.
Antes disso: usar a biblioteca no artigo de pesquisa (dez/2026 a jan/2027), só melhorias pequenas e seguras, e preencher autor e afiliação em paper/paper.md.
-->

## Decomposição por causa de morte

A função `decompor_por_causa` distribui as contribuições por idade
obtidas com `decompor` entre cinco grupos: neoplasias, circulatórias,
respiratórias, externas e outras. As taxas devem ser fornecidas para
os dois territórios e para cada uma das 18 faixas etárias.

A alocação é proporcional à diferença das taxas específicas de cada
causa em relação à diferença da taxa total na mesma faixa. Quando a
diferença da taxa total é nula ou quase nula, a contribuição é registrada
separadamente em `residuo_alocacao`.

Esta é a decomposição de Arriaga por idade e causa, na forma padrão da
literatura (Arriaga, 1989; Preston, Heuveline e Guillot, 2001). Dois
detalhes de implementação: as taxas de "outras" causas são obtidas por
diferença (total menos as quatro causas; uma diferença negativa além da
tolerância numérica é erro), e as faixas sem diferença na taxa total, em
que a fórmula não se aplica, vão para `residuo_alocacao`. O teste
`tests/test_arriaga_por_causa_referencia.py` compara o resultado com a
decomposição contínua de Horiuchi, Wilmoth e Pletcher (2008), um método
independente, calculada sobre a mesma tábua de vida: para uma diferença de
cerca de 2 anos em e0, as parcelas por causa dos dois métodos ficam a menos
de 0,05 ano uma da outra.

O resultado é **descritivo** e **não deve receber interpretação causal**:
uma parcela grande de uma causa não significa que mudar aquela causa
produziria aquela diferença de e0. Causas que variam em sentidos opostos
podem apresentar parcelas negativas ou superiores a 100%.

A API recebe as contribuições por idade e as taxas de mortalidade
específicas e totais dos dois territórios. O resultado pode ser exportado
com `exportar_json`.
