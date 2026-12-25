"""Build data/regions.csv: one row per health region and sex, 2022-2024.

Outcome and covariates come from mosaico_sus (this repository); the exposure
comes from the flow counts of get_flows.py and territorio_sus.avaliar_regioes.
"""

import sys
import warnings
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from territorio_sus import avaliar_regioes  # noqa: E402

import get_flows  # noqa: E402
from mosaico_sus.censo import urbanizacao  # noqa: E402
from mosaico_sus.covariaveis import pib_per_capita  # noqa: E402
from mosaico_sus.expectativa import COD_UF, expectativa_de_vida  # noqa: E402
from mosaico_sus.plausibilidade import territorios_implausiveis  # noqa: E402
from mosaico_sus.qualidade import qualidade_do_registro  # noqa: E402
from mosaico_sus.regioes import regioes_de_saude  # noqa: E402

UFS = sorted(COD_UF)
YEARS = "2022-2024"
LEVEL = "regiao_saude"
DATA = HERE / "data"


def outflow(flows, region_of):
    """Percentage of residents' admissions outside their own region."""
    result = avaliar_regioes(flows, region_of, coluna_contagem="n")
    table = result.regioes.set_index("regiao")
    return table["pct_evasao"], table["internacoes_residentes"], result.resumo


def main():
    cache = HERE / "cache" / "mosaico"
    region_map = pd.DataFrame(regioes_de_saude().items(), columns=["municipio", "regiao"])
    flows = get_flows.load()
    all_pct, admissions, summary = outflow(flows, region_map)
    no_obstetric, _, _ = outflow(flows[flows.obstetric == 0], region_map)

    print("life expectancy...", flush=True)
    e0 = pd.DataFrame(expectativa_de_vida(UFS, YEARS, LEVEL, pasta_cache=cache))
    implausible = territorios_implausiveis(e0.to_dict("records"))
    implausible = {item["codigo"] if isinstance(item, dict) else item for item in implausible}

    print("GDP, urbanisation, registration quality...", flush=True)
    # Municipal GDP stops at 2023: the period label is 2022-2024, the years used 2022-2023.
    gdp = pd.DataFrame(pib_per_capita(UFS, "2022-2023", LEVEL, pasta_cache=cache,
                                      periodos_incompletos="incluir"))
    urban = pd.DataFrame(urbanizacao(UFS, LEVEL, anos_censo=(2022,), pasta_cache=cache))
    quality = pd.DataFrame(qualidade_do_registro(UFS, YEARS, LEVEL, "0", pasta_cache=cache))

    table = e0[["codigo", "sexo", "obitos", "pessoas_ano", "e0", "e0_ic_inf", "e0_ic_sup"]]
    table = table.rename(columns={"codigo": "region", "sexo": "sex", "obitos": "deaths",
                                  "pessoas_ano": "person_years", "e0_ic_inf": "e0_low",
                                  "e0_ic_sup": "e0_high"})
    table["sex"] = table.sex.astype(str).map({"1": "male", "2": "female"})
    total_person_years = table.groupby("region").person_years.sum()
    table["state"] = table.region.str.rsplit(" - ", n=1).str[-1]
    table["population"] = table.region.map(total_person_years) / 3
    table["gdp_per_capita"] = table.region.map(gdp.set_index("codigo").pib_per_capita)
    table["urban_pct"] = 100 * table.region.map(urban.set_index("codigo").prop_urbana)
    table["ill_defined_pct"] = 100 * table.region.map(
        quality.set_index("codigo").prop_mal_definidas)
    table["admissions"] = table.region.map(admissions)
    table["outflow_pct"] = table.region.map(all_pct)
    table["outflow_no_obstetric_pct"] = table.region.map(no_obstetric)
    table["implausible_e0"] = table.region.isin(implausible).astype(int)

    DATA.mkdir(exist_ok=True)
    table.sort_values(["state", "region", "sex"]).to_csv(DATA / "regions.csv", index=False)
    pd.DataFrame([summary]).to_csv(DATA / "admissions_summary.csv", index=False)
    print(f"{table.region.nunique()} regions written to data/regions.csv")


if __name__ == "__main__":
    warnings.simplefilter("once")
    main()
