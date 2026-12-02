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

## O que o código faz por dentro

### Download e cache

Os arquivos são baixados do FTP `ftp.datasus.gov.br` pela função `baixar` (`datasus.py`). Se a conexão falhar, ela tenta de novo até 4 vezes, abrindo uma conexão nova a cada tentativa e esperando um pouco mais entre elas (5 s, 10 s, 15 s). Se o arquivo não existir no servidor (erro 550), devolve `None` na hora, sem repetir. Depois das 4 falhas, levanta um erro.

Em `expectativa.py`, cada arquivo baixado é gravado no cache, por padrão a pasta `mosaico_sus_cache` dentro do diretório temporário do sistema. Você pode escolher outra pasta com o argumento `pasta_cache`. Se o arquivo já está lá, ele é lido do disco e não é baixado de novo.

### Leitura de DBC e DBF sem dependências

Os arquivos do DATASUS vêm em DBC, que é um DBF comprimido. O módulo `dbc.py` descomprime esse formato com código próprio (`dbc_para_dbf`) e lê a estrutura do DBF (`ler_dbf`). Só usa a biblioteca padrão do Python.

### Fontes e campos usados (`datasus.py`)

| Fonte | Campos lidos |
|---|---|
| SIM (óbitos) | `SEXO`, `IDADE`, `CODMUNRES` |
| POPSVS (população, em ZIP) | `COD_MUN`, `SEXO`, `IDADE`, `POP` |
| CADMUN (cadastro) | `MUNCOD`, `UFCOD`, `MICROCOD` |

No SIM, são ignorados os óbitos com sexo diferente de 1 ou 2, com idade ignorada ou inválida e com município de residência inválido. Esses casos são contados à parte, e nenhum registro individual é guardado.

### Indicadores da tábua de vida (`tabua.py`)

A função `tabua_de_vida(obitos, pessoas_ano, sexo)` recebe listas com 18 grupos etários e devolve:

- `e0`: expectativa de vida ao nascer;
- `e0_80`: expectativa de vida ao nascer limitada aos 80 anos;
- `e15`, `e40`, `e60`: expectativa de vida aos 15, 40 e 60 anos;
- `q0`: probabilidade de morrer antes de 1 ano;
- `q1_4`: probabilidade de morrer entre 1 e 4 anos;
- `q15_60`: probabilidade de morrer entre 15 e 60 anos.

Também devolve as colunas `l`, `L` e `T` da tábua. Se algum grupo tiver população zero, o resultado é `None`.

### Períodos prontos (`territorio.py`)

Quando as tabelas têm ano, os resultados são calculados para estes períodos, desde que haja dados de algum ano deles:

`2000-2004`, `2005-2009`, `2010-2014`, `2015-2019`, `2020-2021 pandemia` e `2022-2024`.

A função `agregar()` também aceita tabelas **sem ano**: nesse caso, tudo é somado em um único período chamado `periodo_total`.

### Incerteza

Em `incerteza.py`, o intervalo de 95% de `e0` vem de uma simulação: os óbitos de cada faixa são sorteados de uma distribuição de Poisson e a tábua é recalculada. O padrão é 200 simulações com semente fixa (`20261124`), então o mesmo dado sempre dá o mesmo intervalo. É o que `agregar()` usa. O intervalo é guardado em `e0_ic_inf` e `e0_ic_sup`.

### Supressão de áreas pequenas (`privacidade.py`)

A função `suprimir` troca os indicadores por `None` quando a área tem menos de 100 óbitos (`minimo_obitos`) ou menos de 1000 pessoas-ano (`minimo_populacao`). O campo `suprimido_por` diz o motivo: `obitos`, `populacao` ou `obitos+populacao`. Fica vazio quando nada foi suprimido. A função `expectativa_de_vida` aplica essa supressão com os limites padrão.

### Decomposição de Arriaga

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

## Recursos opcionais

Todos os recursos abaixo são opcionais. Sem eles, o resultado é o mesmo de antes.

### Causa de morte: quanto se ganharia sem ela

O pacote guarda a causa básica do óbito (campo `CAUSABAS` do SIM, os três primeiros caracteres do código da CID-10) e calcula a tábua de vida **com a causa eliminada**. Em cada faixa etária, a taxa de mortalidade sem a causa é a taxa total menos a taxa da causa, e nunca fica abaixo de zero. Os grupos prontos são `neoplasias` (C00 a D48), `circulatorias` (I00 a I99), `respiratorias` (J00 a J99) e `externas` (V01 a Y98). Também vale um intervalo escrito por você, como `I20-I25`.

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

A supressão de áreas pequenas é a mesma de antes, baseada nos óbitos totais e nas pessoas-ano, e também oculta os campos novos. O ganho é uma conta hipotética, que supõe que a causa some e as outras causas não mudem.

### Opções da linha de comando

```bash
python -m mosaico_sus --uf AC --nivel uf --ano-inicial 2015 --ano-final 2019 --cache D:\cache_sus --causa circulatorias --saida acre.csv
```

`--cache` escolhe a pasta de cache, `--ano-inicial` e `--ano-final` são uma alternativa a `--anos` (use um jeito ou o outro) e `--causa` aceita os mesmos valores do filtro acima. Os comandos antigos continuam iguais.

### Exportar para JSON

```bash
python -m mosaico_sus --uf AC --anos 2015-2019 --nivel uf --saida acre.csv --json acre.json
```

O CSV é gravado do mesmo jeito de sempre, e o JSON é um arquivo a mais. No Python, use `mosaico_sus.exportacao.exportar_json(linhas, "acre.json")`.

### Avisos de cobertura

Ao baixar os dados, `expectativa_de_vida` emite um aviso (`UserWarning`, que não interrompe o programa) quando um ano não tem óbitos ou população, ou quando menos da metade dos municípios esperados tem dados. Os resultados não mudam por causa disso.

```python
import warnings
with warnings.catch_warnings(record=True) as avisos:
    warnings.simplefilter("always")
    linhas = expectativa_de_vida("AC", "2015-2019", "uf")
for aviso in avisos:
    print(aviso.message)
```

### Procedência dos dados

`procedencia` devolve um dicionário com as fontes (SIM, POPSVS e CADMUN), os anos, as UFs, o nível territorial, a causa e o método usado nela (`metodo_causa`, com a explicação da causa eliminada), os limites de supressão, o número de simulações e a semente. Não baixa nada.

```python
from mosaico_sus.expectativa import procedencia

print(procedencia("AC", "2015-2019", "uf"))
```

## Interpretação e limites

Os resultados descrevem **territórios e grupos populacionais**, não indivíduos. Não devem ser interpretados como previsão da vida de uma pessoa. Comparações territoriais são ecológicas e, por si só, não demonstram relações causais.

A qualidade dos indicadores depende da cobertura e da qualidade dos registros de óbitos e das estimativas populacionais. Os intervalos de confiança implementados representam a variação de contagens de óbitos no modelo de Poisson; não incorporam toda a incerteza de cobertura, sub-registro ou estimativa populacional.

A supressão reduz a exposição de resultados instáveis em áreas pequenas, mas não substitui uma avaliação completa de risco de divulgação para cada contexto de publicação.

## Licença

MIT. Consulte o arquivo [LICENSE](LICENSE).

<!--
Lembrete interno (apagar quando não for mais necessário):
Repositório criado em 30/11/2026. Destino: submissão ao JOSS (Journal of Open Source Software) a partir de junho de 2027, depois de 6 meses de histórico público.
Antes disso: usar a biblioteca no artigo de pesquisa (dez/2026 a jan/2027), só melhorias pequenas e seguras, e preencher autor e afiliação em paper/paper.md.
-->


## Decomposi??o por causa de morte

A fun??o `decompor_por_causa` distribui as contribui??es por idade
obtidas com `decompor` entre cinco grupos: neoplasias, circulat?rias,
respirat?rias, externas e outras. As taxas devem ser fornecidas para
os dois territ?rios e para cada uma das 18 faixas et?rias.

A aloca??o ? proporcional ? diferen?a das taxas espec?ficas de cada
causa em rela??o ? diferen?a da taxa total na mesma faixa. Quando a
diferen?a da taxa total ? nula ou quase nula, a contribui??o ? registrada
separadamente em `residuo_alocacao`.

Trata-se de uma aloca??o proporcional descritiva, n?o de uma decomposi??o
cl?ssica de Arriaga por causa e n?o demonstra causalidade. Causas que
variam em sentidos opostos podem apresentar parcelas negativas ou
superiores a 100%.

A API recebe as contribui??es por idade e as taxas de mortalidade
espec?ficas e totais dos dois territ?rios. O resultado pode ser exportado
com `exportar_json`.
