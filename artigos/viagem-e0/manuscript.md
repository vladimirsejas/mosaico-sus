# Do people live shorter lives where they must travel for hospital care? An ecological study of Brazilian health regions, 2022–2024

Vladimir Queiroz Sejas (ORCID 0009-0001-6473-1879), Fatec Rio Claro Prof. Álvares Gracioli

*Draft. Not peer reviewed and not submitted.*

## Abstract

RESULTS PENDING

## Introduction

Brazil's Unified Health System (SUS) organises municipalities into health regions, on the idea that neighbouring places can share a hospital network that solves most of their needs. Many admissions nevertheless happen outside the patient's region. Rocha, Rache and Nunes (2022) reported that the share rose from 11.3% in 1999 to 15.3% in 2019. Servo, Andrade and Amaral (2021) found that leaving the region for medium-complexity care usually meant travelling more than 100 km. For childbirth, longer travel has been observed among women who died or whose newborns died (Albuquerque et al., 2025).

We asked whether life expectancy at birth is lower in health regions where a larger share of residents' admissions take place outside the region. We did not find a study addressing this question in a quick search of PubMed and the web. The question is descriptive: an association at region level would not show that travelling shortens lives.

## Methods

The analysis followed a protocol written before national results were computed (`protocol.md`).

**Units and period.** The 439 health regions, with the municipal composition of the DATASUS territorial base of June 2026. Data from 2022 to 2024 were pooled.

**Outcome.** Life expectancy at birth by sex. Deaths from the Mortality Information System (SIM) and population estimates (POPSVS) were summed over the municipalities of each region before building an abridged life table with the `mosaico_sus` library. Intervals of 95% come from Poisson simulation of the death counts, with fixed denominators.

**Exposure.** Percentage of residents' SUS admissions (reduced AIH files of the Hospital Information System, SIH/SUS) in hospitals outside their region, counting hospitals in all states. Admissions, not people, are counted.

**Covariates.** Natural log of GDP per capita (IBGE Municipal GDP, 2022–2023, the latest years available), natural log of mean population (2022–2024) and percentage of urban residents (2022 Census).

**Model.** For each sex, ordinary least squares of life expectancy on outflow (per 10 percentage points), the three covariates and state fixed effects, with standard errors clustered by state. The Federal District, a single region, does not contribute to fixed-effect models. Ten sensitivity analyses were specified in advance.

**Ethics.** Only public, anonymous data aggregated by municipality were analysed.

## Results

RESULTS PENDING

## Discussion

RESULTS PENDING

## Data and code

All code is in this folder. `python artigos/viagem-e0/run.py` downloads the public data and reproduces the tables. The analysis table is in `data/regions.csv`.

## AI use

Claude (Anthropic) was used as an assistant to write code, run the analysis, search the literature and draft the text. The author is responsible for the content and must review it before any use.

## References

- Albuquerque PC, Felipe LL, Lopes JF, Tassinari WS, Zicker F, Fonseca BP. Geographic accessibility to hospital childbirths in Brazil (2010–2011 and 2018–2019): a cross-sectional study. *Lancet Regional Health – Americas*. 2025;42:100976. doi:10.1016/j.lana.2024.100976
- Rocha R, Rache B, Nunes L. *A Regionalização da Saúde no Brasil*. Estudo Institucional n. 7. São Paulo: Instituto de Estudos para Políticas de Saúde; 2022.
- Servo LMS, Andrade MV, Amaral P. Os caminhos da regionalização da saúde no Brasil: adequação e acesso geográfico nos anos 2000. *Planejamento e Políticas Públicas*. 2021;(60). doi:10.38116/ppp60art1
