# Recuperação da esperança de vida ao nascer após a COVID-19, microrregiões do Brasil, 2019-2024

Material de reprodução do artigo. Os arquivos `mosaico_br_ANO.csv` (Brasil, `--nivel brasil --sexo 0`) e `mosaico_micro_ANO*.csv` foram gerados com a biblioteca mosaico-sus versão 0.10.0 (`python -m mosaico_sus --nivel microrregiao --sexo 0|1|2`). O roteiro `calcular_recuperacao.py` calcula perda, recuperação, índice de recuperação e faixas a partir desses arquivos.

Uso: `python calcular_recuperacao.py PASTA_COM_OS_CSV`

Saídas: `resultado_recuperacao_microrregioes*.csv`, `faixas_recuperacao_*.csv` e `indice_por_quartil_populacao.csv`.
