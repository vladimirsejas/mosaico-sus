"""Validação com dados reais, sem internet.

Os dois arquivos CSV desta pasta são resultados agregados publicados pelo projeto
EXPVIDA (github.com/vladimirsejas/EXPVIDA, commit 3c753c0), calculados a partir do SIM e
da população IBGE/POPSVS do DATASUS, 2000 a 2024:

- expvida_obitos_por_idade_uf_brasil.csv: óbitos e pessoas-ano por grupo de idade,
  para as 27 UFs e o Brasil, por período e sexo (só agregados, nenhum registro individual);
- expvida_indicadores_uf_brasil.csv: os indicadores que o EXPVIDA publicou para os
  mesmos territórios.

O teste recalcula cada tábua de vida com o mosaico-sus e exige o mesmo resultado
publicado, a menos do arredondamento de 4 casas decimais do arquivo (5e-5).
"""
import csv
from collections import defaultdict
from pathlib import Path

from mosaico_sus.idades import INICIO, NG
from mosaico_sus.tabua import tabua_de_vida

PASTA = Path(__file__).parent
INDICADORES = ("e0", "e0_80", "e15", "e60", "q0", "q15_60")
TOLERANCIA = 5.1e-5


def _dados_por_idade():
    obitos = defaultdict(lambda: [0.0] * NG)
    pessoas = defaultdict(lambda: [0.0] * NG)
    with open(PASTA / "expvida_obitos_por_idade_uf_brasil.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter=";"):
            chave = (r["codigo"], r["periodo"], r["sexo"])
            i = INICIO.index(int(r["idade_inicio"]))
            obitos[chave][i] = float(r["obitos"])
            pessoas[chave][i] = float(r["pessoas_ano"])
    return obitos, pessoas


def test_tabua_reproduz_expvida_nas_27_ufs_e_no_brasil():
    obitos, pessoas = _dados_por_idade()
    comparados = 0
    with open(PASTA / "expvida_indicadores_uf_brasil.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter=";"):
            codigo = r["nome"] if r["nivel"] == "uf" else r["codigo"]
            chave = (codigo, r["periodo"], r["sexo"])
            tabua = tabua_de_vida(obitos[chave], pessoas[chave], r["sexo"])
            assert tabua is not None, chave
            for nome in INDICADORES:
                assert abs(tabua[nome] - float(r[nome])) <= TOLERANCIA, (chave, nome)
                comparados += 1
    # 27 UFs + Brasil, 6 períodos, 2 sexos, 6 indicadores
    assert comparados == 28 * 6 * 2 * 6
