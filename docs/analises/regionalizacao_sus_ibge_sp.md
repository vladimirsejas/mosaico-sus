# Regionalização do SUS e recortes do IBGE — São Paulo

Esta análise compara a partição municipal das Regiões de Saúde do SUS com microrregiões da divisão IBGE de 1989, Regiões Geográficas Imediatas de 2017 e Regiões Geográficas Intermediárias de 2017.

## Estado da preparação

A tabela municipal recebida foi conferida estruturalmente: 645 municípios paulistas, 645 códigos municipais de seis dígitos distintos, 63 microrregiões antigas, 53 Regiões Geográficas Imediatas e 11 Regiões Geográficas Intermediárias. Não foram encontrados valores ausentes nas nove colunas.

A relação DATASUS município–Região de Saúde foi validada anteriormente contra o vetor territorial do SAD-REG: 645/645 correspondências, zero divergências. Essa validação confirma a extração das Regiões de Saúde; não substitui o cruzamento analítico entre as partições.

## Execução

Obtenha a relação município–Região de Saúde do DATASUS (rl_municip_regsaud.csv) e execute:

```bash
python scripts/analises/avaliar_regionalizacao_sus_ibge.py municipios_SP_recortes_IBGE.csv rl_municip_regsaud.csv --saida resultados_regionalizacao
```

O script gera o cruzamento municipal completo, relatório de cobertura, ARI, NMI, matrizes de contingência, dominância territorial por Região de Saúde e concordância de coagrupamento ponderada por população, caso a coluna populacao_2022 esteja presente.

## Interpretação e limites

ARI e NMI medem semelhança entre partições; não medem qualidade administrativa, acesso, oferta, tempo de deslocamento, desempenho assistencial ou adequação do planejamento regional. Uma partição mais semelhante à antiga geografia do IBGE não é automaticamente melhor. Diferenças podem refletir finalidades institucionais distintas.

A análise é descritiva e territorial. Não permite inferência causal sobre resultados de saúde. Para avaliar a regionalização do SUS, os resultados demográficos devem ser interpretados junto de redes assistenciais, fluxos de referência, acessibilidade e governança regional.

## Dependências

```bash
pip install pandas scikit-learn
```
