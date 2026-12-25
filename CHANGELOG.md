# Histórico de alterações

## Não publicado

- `--ficha`: ficha em linguagem simples de uma Região de Saúde; `--dados-hospitais` junta o arquivo do territorio-sus.
- Cache versão 4: soma também os campos da ficha, sem registro individual (caches antigos são refeitos).
- Esperança de vida ao mesmo tempo instável e implausível passa a ficar vazia (`suprimido_por="implausivel"`).

## 0.17.0

- `--tendencia` (e `--serie`): tendência anual da esperança de vida e das taxas, com IC 95%.
- `--prematura`: probabilidade de morrer entre 30 e 70 anos (método OMS, ODS 3.4.1).
- `--persistencia`: municípios persistentemente abaixo da esperança de vida do estado.
- `--causa` com `--reducao`: redução parcial da causa, de 0 a 100%.
- O relatório de território ganhou três seções; o nome do território é aceito sem acentos.
- Nenhum indicador existente muda de valor.

### Correções de integridade

- Códigos de idade do SIM inválidos (unidades inexistentes ou fora dos limites) deixaram de contar como menores de 1 ano.
- DBF, DBC e ZIP truncados ou incoerentes são recusados.
- Cache com SHA-256 (versão 3); novas opções `atualizar=True` e `--atualizar`.
- Pesos e população não finitos são recusados; taxa sem denominador fica vazia.
- Tábua em que ninguém chega aos 15 anos deixou de quebrar; sem intervalo quando mais de 2,5% das simulações falham.
- `instavel` passa a marcar intervalos de e0 mais largos que 5 anos, ou ausentes.
- Listas do pacote conferidas por SHA-256; `morte_prematura` valida as simulações; `__version__` corrigida.

## 0.16.0

- `--evitaveis`: mortes evitáveis pela Lista Brasileira (0-4 e 5-74 anos).
- `--apvp`: anos potenciais de vida perdidos por grupo de causa.
- `--relatorio --territorio`: relatório em Markdown de um território.
- O cache é gravado de forma atômica; arquivo corrompido é baixado de novo uma vez; o tamanho do download por FTP é conferido; duas execuções no mesmo cache não se atrapalham.
- Na linha de comando, erros previsíveis saem como uma frase em português, sem traceback, e o progresso dos downloads vai para o erro padrão.
- Testes com internet são pulados com aviso sem acesso; CI também em Windows e Python 3.13.
- Nenhum indicador existente muda de valor.

## 0.15.0 (comparação entre períodos e territórios)

Nenhum número das saídas anteriores muda.

- Novo comando `python -m mosaico_sus.comparar`: diferença entre dois períodos, ou entre cada território e um de referência, com intervalo de 95% (MOVER, Zou e Donner, 2008), em CSV. Vale para `e0`, taxas e qualquer coluna com `_ic_inf` e `_ic_sup`.

## 0.14.0 (nomes e Brasil inteiro)

Nenhum número muda.

- Os resultados por município e por UF ganharam a coluna `nome` (nome do município, do CADMUN, ou sigla da UF), logo depois de `codigo` (quem lê o CSV pela posição das colunas precisa ajustar; pelo nome da coluna, nada muda).
- Na linha de comando, `--uf BR` pede as 27 UFs.

## 0.13.0 (Regiões de Saúde)

Os resultados dos níveis que já existiam não mudam. As fórmulas da tábua de vida e da decomposição de Arriaga não mudaram.

- Novo nível `regiao_saude` na biblioteca e na linha de comando (`--nivel regiao_saude`): tábua de vida, taxas, qualidade do registro, urbanização, PIB per capita, estrutura etária e decomposição por causa. A análise espacial continua só por microrregião e recusa outros níveis com erro.
- Novo módulo `regioes.py` e arquivo de dados `dados/regioes_saude.csv` (5.572 municípios, 439 regiões), copiado do territorio-sus. A lista coincide com a base territorial do DATASUS de junho de 2026 (`06-base_territorial_jun26.zip`); todos os anos são agregados por essa divisão.
- Aviso quando há dados de municípios fora da lista (como "município ignorado").
- `procedencia` registra a origem da lista quando o nível é `regiao_saude`.
- `--decomposicao` com `--nivel brasil` ou `porte` agora recusa na linha de comando com mensagem clara.

## 0.12.2 (município ignorado)

- Correção de documentação: `decompor_por_causa` utiliza a decomposição padrão de Arriaga por idade e causa (Arriaga, 1989; Preston, Heuveline e Guillot, 2001). A descrição anterior que negava essa correspondência, registrada na versão 0.11.0, foi corrigida na documentação pela issue #15 e pelo commit `37cd68f`; as fórmulas e os resultados do método não foram alterados. A interpretação permanece descritiva, não causal.
- O código "município ignorado" de cada UF no CADMUN (terminado em `0000`, como `350000`) aparecia como se fosse um município, sem população, nas saídas por município, e como uma microrregião inexistente (como `35000`). Agora não gera linha nesses dois níveis. Os óbitos continuam contados nos totais da UF e do Brasil.
- `taxas`, nível `porte`: os óbitos de município ignorado entravam na menor classe de porte sem população correspondente, o que inflava a taxa dessa classe. Agora ficam fora das classes. Quem usou `porte` deve recalcular.

## 0.12.1 (correções da auditoria e marcação de plausibilidade)

Correções de defeitos da 0.12.0, cada um com teste de regressão. Quem usou `indices_desigualdade` com erros-padrão informados ou a análise espacial com valores constantes deve usar esta versão. A esperança de vida, as taxas, a decomposição de Arriaga e as demais saídas não mudam.

- `desigualdade.indices_desigualdade`: com erros-padrão informados e 20 simulações ou mais, o `dp_corrigido` (nunca negativo) era sobrescrito por `2·dp − média simulada`, que chegou a −4,23 num caso reproduzido. O campo analítico agora é preservado. Os demais índices e intervalos não mudam.
- `espacial.moran_global` com valores constantes devolvia I = NaN com p = 1/(permutações+1), isto é, parecia altamente significante; agora I e p são NaN. `espacial.lisa` com valores constantes levantava `ZeroDivisionError`; agora devolve NaN, quadrante "indefinido" e classe 0.
- `espacial.vizinhos_da_malha` com arco inexistente: "torre" aceitava em silêncio e "rainha" lançava `IndexError`; agora `ValueError` com o arco e o total de arcos.
- Documentação de `moran_global` e `lisa` restaurada. Refatoração sem mudança de comportamento em `territorio.agregar`.
- Bateria de testes ampliada (de 292 para 558 mais os da plausibilidade; cobertura de linhas e ramificações de 91,6% para 98,5%), com decodificador PKWARE independente, ambiente SIM sintético e integração ponta a ponta. Relatório em `docs/RELATORIO_AUDITORIA_TESTES_EXPVIDA.md`, que também declara o que os testes não provam: a validação científica e com dados reais não foi feita.
- Novo módulo `plausibilidade.py`: marca territórios com e0 implausível (acima de limites configuráveis ou com diferença entre sexos fora do razoável), o sinal típico de sub-registro de óbitos. Novo `--excluir` nos comandos de `desigualdade` para repetir a análise sem eles como teste de robustez.

## 0.12.0 (novas fontes de dados e causas violentas)

Nenhum resultado das versões anteriores muda. As novidades servem para estudos de violência por território: grupos de causa separados, qualidade do registro e covariáveis do IBGE.

- Documentação (#15): `decompor_por_causa` passa a ser descrita como a decomposição de Arriaga por idade e causa (Arriaga, 1989; Preston, Heuveline e Guillot, 2001), que é o que o código já fazia; a ressalva de que o resultado é descritivo e não causal continua. Referências acrescentadas ao `paper.bib`. As fórmulas não mudaram.
- Novos grupos de causa para a causa eliminada (`causa=` e `--causa`): `transporte` (V01-V99), `suicidios` (X60-X84), `agressoes` (X85-Y09) e `homicidios` (X85-Y09, Y22-Y24 e Y35, grupo composto por mais de um intervalo). Os grupos e intervalos que já existiam dão os mesmos resultados.
- Novo módulo `decomposicao_territorial.py` e opção `--decomposicao`: diferença de e0 de cada território em relação à referência, decomposta por idade e por dez grupos de causa (Arriaga), com fechamento exato; igual a `decompor_por_causa` quando os grupos coincidem.
- Novo módulo `desigualdade.py`: índices de desigualdade entre territórios (desvio-padrão, também corrigido do ruído, CV, Theil, quintis extremos, p90-p10) com intervalos por simulação; persistência e convergência entre períodos (Spearman, matriz de quintis, beta com correção da regressão à média, sigma); e parcela de cada causa na variância territorial de e0. Conferido contra SciPy e statsmodels e por simulação com resposta conhecida; testes em `test_desigualdade.py` e `test_decomposicao_territorial.py`.
- Novo módulo `espacial.py`: índice de Moran global e LISA por microrregião, com vizinhança (rainha ou torre) tirada da malha de microrregiões do IBGE e inferência por permutação; também pela linha de comando (`python -m mosaico_sus.espacial`). Resultados conferidos contra o PySAL (esda); testes em `test_espacial.py`, incluindo teste de rede com a malha real.
- Novo módulo `taxas.py` e opção `--taxa`: taxa bruta e taxa padronizada por idade (método direto, padrão Brasil 2010) de qualquer causa, por 100 mil, com intervalos de 95% de Garwood e de Dobson; novo nível `porte`, que agrupa os municípios por tamanho da população. Limites de Poisson conferidos contra o SciPy; testes em `test_taxas.py`.
- Nova fonte de dados, o PIB dos Municípios do IBGE: módulo `covariaveis.py` e opções `--pib` e `--estrutura-etaria`, com PIB per capita por território e período (2002 em diante, também relativo ao Brasil) e proporção da população e dos homens de 15 a 29 anos (POPSVS). Testes em `test_covariaveis.py`, incluindo teste de rede que confere o PIB de Rio Claro (SP) em 2010 e 2021 com o IBGE.
- Nova fonte de dados, os Censos Demográficos do IBGE: módulo `censo.py` e opção `--urbanizacao`, com população total, urbana e rural e proporção urbana de 2000, 2010 e 2022 (SIDRA, tabelas 202 e 9923) por município, microrregião, UF ou Brasil. Testes em `test_censo.py`, incluindo um teste de rede que confere Rio Claro (SP) com os valores publicados pelo IBGE.
- Novo módulo `qualidade.py` e opção `--qualidade`: proporção de óbitos com causa mal definida (R00-R99) e de intenção indeterminada (Y10-Y34, e de arma de fogo Y22-Y24) entre as causas externas, por território, período e sexo, com intervalo de 95% de Wilson (conferido contra o statsmodels). Nenhum resultado existente muda; testes em `test_qualidade.py`.
- Cache agregado: do SIM e do POPSVS, o cache passa a guardar só as contagens somadas (subpasta `agregado`, JSON comprimido) e apaga o arquivo bruto baixado depois de lido; arquivos brutos que já estavam no cache são mantidos e usados. O Brasil inteiro em muitos anos cabe em poucos megabytes e cada arquivo é baixado uma única vez para qualquer causa. Resultados idênticos aos de antes (176 combinações de causa, sexo e nível comparadas com a versão anterior; testes em `test_cache_agregado.py`).
- Novo teste `test_arriaga_por_causa_referencia.py`: compara a decomposição por causa com a decomposição contínua de Horiuchi, Wilmoth e Pletcher (2008), calculada de forma independente sobre a mesma tábua de vida.

## 0.11.0 (correções da auditoria científica)

**Mudança de comportamento:** períodos incompletos deixam de ser calculados por padrão.

- Períodos: um período de `PERIODOS` só é calculado quando todos os seus anos estão presentes. Antes, bastava um ano (por exemplo, `--anos 2019` saía com `periodo` = `2015-2019`). Os períodos descartados geram `UserWarning`. A opção explícita `periodos_incompletos="incluir"` (`agregar`, `expectativa_de_vida`, `procedencia`) ou `--incluir-periodos-incompletos` reproduz o comportamento anterior, com os mesmos números. Linhas com dados anuais ganham `anos_periodo` e `periodo_completo`.
- Anos repetidos (`anos=[2015, 2015]`) são rejeitados com `ValueError` antes de qualquer download.
- `tabua_de_vida` valida a entrada: NaN, infinito, valores não numéricos, óbitos negativos e população negativa levantam `ValueError` com a faixa problemática. População zero continua devolvendo `None`. As fórmulas não mudaram.
- Registros descartados: `expectativa_de_vida(..., retornar_metadados=True)` devolve `(linhas, metadados)` com os registros do SIM lidos e descartados por sexo, idade, município inválido e município fora das UFs pedidas (total e por arquivo), além dos períodos incompletos. Na linha de comando, `--metadados arquivo.json`. O padrão continua devolvendo só as linhas.
- Número de simulações configurável: `simulacoes=` em `agregar`, `expectativa_de_vida` e `procedencia`, e `--simulacoes` na linha de comando (mínimo 20). O padrão continua 200, com a mesma semente e os mesmos resultados.
- Documentação: intervalos condicionais à população observada, com denominadores fixos; a decomposição por causa é descritiva, não corresponde à decomposição clássica de Arriaga por causa e não deve receber interpretação causal. `procedencia` traz a descrição dos intervalos.

## 0.10.2

- Adiciona em `artigos/recuperacao-e0` os arquivos nacionais (`mosaico_br_ANO.csv`) que sustentam a Tabela 1. A biblioteca não mudou.

## 0.10.1

- Adiciona a pasta `artigos/recuperacao-e0` com o material de reprodução de um artigo (roteiro e tabelas). A biblioteca não mudou.

## 0.10.0
- `tabua_de_vida(..., faixa_final=90)` usa 20 faixas (0, 1-4, ..., 85-89, 90 e mais), com o mesmo método da ampliação do EXPVIDA; a população por faixa precisa ser informada, porque o POPSVS só traz o 80 e mais. O padrão continua com 18 faixas.
- Ambos os sexos: `sexo="0"` na tábua (com `somar_sexos`), em `agregar(..., ambos_sexos=True)`, em `expectativa_de_vida` e em `--sexo 0` na linha de comando; o nax das faixas 0 e 1-4 usa a média dos coeficientes de homens e mulheres.
- Filtro de causa por prefixo de até 4 caracteres do CID (por exemplo `B342`), com `tamanho_causa` em `contar_obitos`; os filtros por grupo e por intervalo de 3 caracteres não mudaram.

## 0.9.0

- Adiciona API `decompor_por_causa` para alocação proporcional descritiva das contribuições de Arriaga por cinco grupos de causas.
- Inclui resíduo de alocação quando a diferença das taxas totais por idade é nula ou quase nula.
- Mantém inalterada a função clássica `decompor`.

## 0.8.1
- Correção: com `causa`, o filtro dividia os óbitos da causa pela população inteira e inflava o e0 (em dado sintético, de 76,1 para 122,2 anos). Agora o cálculo usa a tábua com a causa eliminada: `e0` continua sendo o total e as linhas ganham `e0_sem_causa`, `ganho_e0`, `obitos_causa` e intervalos de 95% por simulação de Poisson.
- `procedencia()` informa o método da causa eliminada.
- Sem `causa`, os resultados não mudam.

## 0.8.0
- Filtro opcional por grupo de causa de morte (capítulos da CID-10 a partir de CAUSABAS), com `preservar_causa` em `contar_obitos` e o argumento `causa` em `expectativa_de_vida`.
- Opções opcionais na linha de comando: `--cache`, `--ano-inicial`/`--ano-final` e `--causa`.
- Exportação opcional para JSON (`--json`), sem alterar o CSV.
- Avisos de cobertura (anos sem dados ou poucos municípios), que nunca interrompem o cálculo.
- Função `procedencia` com fontes, parâmetros, limites de supressão, simulações e semente.
- `decompor` (Arriaga) exportada no pacote; `__version__` alinhada ao pyproject.toml.

## 0.7.2
- Validação com dados reais que roda sem internet e no CI: a tábua de vida reproduz os indicadores publicados pelo EXPVIDA para as 27 UFs e o Brasil, 6 períodos (2000-2024), homens e mulheres (2.016 comparações, diferença máxima igual ao arredondamento do arquivo).
- Incluídos em tests/ os agregados do EXPVIDA usados nessa validação (óbitos e pessoas-ano por idade; nenhum registro individual).

## 0.7.1
- Download do DATASUS com até quatro tentativas, novas conexões FTP e espera progressiva em falhas de rede; erro 550 continua indicando arquivo ausente sem repetição.
- Testes offline para sucesso após falhas, esgotamento das tentativas e arquivo inexistente.
- Renomeada a fixture territorial para evitar coleta indevida pelo pytest.

## 0.7.0
- Documentação completa de instalação, dados, método e limites de interpretação.
- Implementação da fórmula clássica de decomposição de Arriaga (1984), com efeitos diretos e indiretos mais interação.
- Metadados de citação em CITATION.cff.
- Rascunho de artigo no formato JOSS e referências bibliográficas.
- Correções nos fixtures DBF dos testes e remoção de código de inventário não utilizado do módulo DBC.

## 0.6.0
- Interface de alto nível para baixar e processar dados do SIM e POPSVS.
- Comando de linha de comando e exemplo para o Acre.
- Validação externa do Acre 2015-2019 marcada para execução com rede.

## 0.5.0
- Supressão de indicadores de territórios abaixo dos limites de óbitos ou população.
- Registro explícito do motivo da supressão.

## 0.4.0
- Componentes l, L e T disponíveis nas tábuas de vida.
- Decomposição exata da diferença de e0 por faixa etária.

## 0.3.0
- Agregação por município, microrregião, UF e Brasil.
- Soma de óbitos e pessoas-ano em períodos históricos.
- Marcação de unidades com menos de 100 óbitos por sexo e período.

## 0.2.0
- Leitura de arquivos DBC e DBF do SIM.
- Leitura de população do POPSVS e cadastro municipal.
- Contagem agregada de óbitos sem persistir registros individuais.

## 0.1.0
- Estrutura inicial do pacote.
- Faixas etárias, tábua de vida abreviada e intervalo de confiança por simulação.
