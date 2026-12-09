# Recuperação da esperança de vida ao nascer após a COVID-19, microrregiões do Brasil, 2019-2024

Material de reprodução do artigo. Os arquivos `mosaico_br_ANO.csv` (Brasil, `--nivel brasil --sexo 0`) e `mosaico_micro_ANO*.csv` foram gerados com a biblioteca mosaico-sus versão 0.10.0 (`python -m mosaico_sus --nivel microrregiao --sexo 0|1|2`). O roteiro `calcular_recuperacao.py` calcula perda, recuperação, índice de recuperação e faixas a partir desses arquivos.

Uso: `python calcular_recuperacao.py PASTA_COM_OS_CSV`

Nota sobre a coluna `periodo`: estes arquivos foram gerados ano a ano (`--anos ANO`) com a versão 0.10.0, em que um ano isolado saía com o nome do período que o contém (por exemplo, `mosaico_br_2019.csv` traz `periodo` = `2015-2019`, mas os dados são só de 2019; 2020 e 2021 saem como `2020-2021 pandemia`). O roteiro usa o ano do nome do arquivo, não essa coluna. Os arquivos não foram alterados. Para gerá-los de novo a partir da versão que só calcula períodos completos, acrescente `--incluir-periodos-incompletos` ao comando; os números são os mesmos e as linhas ganham `anos_periodo` e `periodo_completo`.

Saídas: `resultado_recuperacao_microrregioes*.csv`, `faixas_recuperacao_*.csv` e `indice_por_quartil_populacao.csv`.
