"""Compara a tábua de vida do pacote com os resultados de Castro et al. (2021).

Os insumos (óbitos do SIM e pessoas-ano do Brasil por sexo e faixa etária) vêm
do repositório público do artigo, licença CC BY 4.0:
https://github.com/mcastrolab/Brazil-Covid19-e0-change (pasta data).

Castro MC et al. Reduction in life expectancy in Brazil after COVID-19.
Nature Medicine 27, 1629-1635 (2021). Valores publicados: queda de e0 de
2019 para 2020 de 1,57 ano (homens) e 0,95 (mulheres); a tábua deste pacote
dá uma queda um pouco maior com os mesmos insumos (método e faixa final 80+
diferentes). O teste registra esse resultado; não ajusta nada ao artigo.
Roda sem rede.
"""

import csv
from pathlib import Path

import pytest

from mosaico_sus.tabua import tabua_de_vida

ARQUIVO = Path(__file__).with_name("dados_castro2021_brasil.csv")
PUBLICADO = {"Male": 1.57, "Female": 0.95}
CODIGO = {"Male": "1", "Female": "2"}


def _colunas(sexo):
    with open(ARQUIVO, encoding="utf-8") as f:
        linhas = [r for r in csv.DictReader(f) if r["sexo"] == sexo]

    def serie(campo):
        v = [float(r[campo]) for r in linhas]
        return v[:17] + [sum(v[17:])]      # 80-84, 85-89 e 90+ viram 80+

    return {c: serie(c) for c in (
        "obitos_2019", "obitos_2020", "obitos_covid_2020",
        "pessoas_ano_2019", "pessoas_ano_2020")}


def _e0(obitos, pessoas, sexo):
    return tabua_de_vida(obitos, pessoas, CODIGO[sexo])["e0"]


@pytest.mark.parametrize("sexo, queda, ganho", [
    ("Male", 1.7228, 2.1229),
    ("Female", 1.0973, 2.0599),
])
def test_resultado_com_insumos_do_artigo(sexo, queda, ganho):
    c = _colunas(sexo)
    e19 = _e0(c["obitos_2019"], c["pessoas_ano_2019"], sexo)
    e20 = _e0(c["obitos_2020"], c["pessoas_ano_2020"], sexo)
    sem = [a - b for a, b in zip(c["obitos_2020"], c["obitos_covid_2020"])]
    e20_sem = _e0(sem, c["pessoas_ano_2020"], sexo)
    assert e19 - e20 == pytest.approx(queda, abs=0.005)
    assert e20_sem - e20 == pytest.approx(ganho, abs=0.005)
    # diferença para o valor publicado fica abaixo de 0,25 ano
    assert abs((e19 - e20) - PUBLICADO[sexo]) < 0.25
