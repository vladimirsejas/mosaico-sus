# Mosaico SUS

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24705670.svg)](https://doi.org/10.5281/zenodo.24705670) [![testes](https://github.com/vladimirsejas/mosaico-sus/actions/workflows/testes.yml/badge.svg)](https://github.com/vladimirsejas/mosaico-sus/actions/workflows/testes.yml)

Biblioteca Python de código aberto para transformar dados públicos do Sistema de Informações sobre Mortalidade (SIM) e estimativas populacionais do IBGE/POPSVS, disponibilizados pelo DATASUS, em indicadores territoriais de expectativa de vida.

O pacote calcula tábuas de vida abreviadas por sexo e por município, microrregião, unidade da Federação e Brasil. Os resultados incluem expectativa de vida ao nascer e em idades selecionadas, probabilidades de morte, intervalos de confiança por simulação de Poisson e supressão de unidades pequenas.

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

## Exemplo de uso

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

Os níveis aceitos são `municipio`, `microrregiao`, `uf` e `brasil`. O sexo `1` representa homens e `2` representa mulheres. Quando omitido, os dois sexos são calculados.

## Dados de origem

- **Óbitos:** Sistema de Informações sobre Mortalidade (SIM), arquivos DBC disponibilizados pelo DATASUS.
- **População:** arquivos POPSVS do IBGE/Ministério da Saúde, distribuídos pelo DATASUS.
- **Cadastro territorial:** arquivo CADMUN do DATASUS, usado para relacionar municípios, microrregiões e UFs.

O pacote agrega os registros durante a leitura e mantém contagens por município, sexo e grupo etário. Não grava registros individuais de óbito. O cache padrão é criado no diretório temporário do sistema; nenhum arquivo de dados baixado deve ser adicionado ao controle de versão.

## Método

As faixas etárias e as fórmulas da tábua de vida abreviada foram portadas do projeto [EXPVIDA](https://github.com/vladimirsejas/EXPVIDA), que é a origem metodológica deste pacote. A incerteza dos indicadores é estimada por simulação de Poisson sobre as contagens de óbitos. A decomposição por faixa etária utiliza os anos-pessoa vividos em cada intervalo.

Unidades territoriais abaixo dos limites configurados de óbitos ou população têm seus indicadores suprimidos. Unidades com menos de 100 óbitos por sexo e período são marcadas como instáveis.

## Interpretação e limites

Os resultados descrevem **territórios e grupos populacionais**, não indivíduos. Não devem ser interpretados como previsão da vida de uma pessoa. Comparações territoriais são ecológicas e, por si só, não demonstram relações causais.

A qualidade dos indicadores depende da cobertura e da qualidade dos registros de óbitos e das estimativas populacionais. Os intervalos de confiança implementados representam a variação de contagens de óbitos no modelo de Poisson; não incorporam toda a incerteza de cobertura, sub-registro ou estimativa populacional.

A supressão reduz a exposição de resultados instáveis em áreas pequenas, mas não substitui uma avaliação completa de risco de divulgação para cada contexto de publicação.

## Licença

MIT. Consulte o arquivo [LICENSE](LICENSE).
