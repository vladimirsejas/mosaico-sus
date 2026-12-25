# Do people live shorter lives where they must travel for hospital care? An ecological study of Brazilian health regions, 2022–2024

Vladimir Queiroz Sejas (ORCID 0009-0001-6473-1879), Fatec Rio Claro Prof. Álvares Gracioli

*Draft. Not peer reviewed and not submitted.*

## Abstract

**Background.** Many admissions in Brazil's public health system take place outside the patient's health region. We asked whether life expectancy is lower where that share is higher.

**Methods.** Ecological study of the 439 health regions, 2022–2024. Life expectancy at birth by sex was regressed on the percentage of residents' SUS admissions outside their region, adjusting for GDP per capita, population, urbanisation and state fixed effects (438 regions in 26 states).

**Results.** Of 40.0 million admissions, 14.9% were outside the region of residence; the median region was 20.8% (range 0.7% to 85.3%). Ten percentage points more outflow were associated with −0.03 years of male life expectancy (95% CI −0.16 to 0.10) and −0.10 years of female life expectancy (95% CI −0.18 to −0.01). The female estimate was small and not robust across sensitivity analyses.

**Conclusions.** These data do not show a clear association between travelling for hospital care and shorter lives. There is none detectable for men, and only weak, fragile evidence for women. The design cannot show cause or rule out an effect on individuals or on specific conditions.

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

SIH recorded 40,048,092 admissions, all with valid municipality codes, and 85.1% took place within the region of residence (14.9% outside, close to the 15.3% that Rocha, Rache and Nunes reported for 2019). The regions held a mean population of 211.6 million and 4,530,067 deaths; another 3,645 deaths had no identified municipality and belong to no region.

**Table 1. Health regions, 2022–2024 (n = 439)**

| Variable | Mean | SD | Median | Range |
|---|---:|---:|---:|---:|
| Life expectancy, men (years) | 73.3 | 1.5 | 73.3 | 69.0 to 79.3 |
| Life expectancy, women (years) | 80.0 | 1.3 | 80.0 | 76.6 to 86.6 |
| Admissions outside the region (%) | 23.4 | 16.2 | 20.8 | 0.7 to 85.3 |
| GDP per capita (BRL, 2022–2023) | 41,632 | 24,523 | 38,228 | 9,090 to 157,098 |
| Population (thousands) | 482 | 933 | 262 | 26 to 11,926 |
| Urban residents (%) | 79.9 | 13.4 | 81.8 | 43.5 to 99.9 |
| Deaths with ill-defined cause (%) | 5.9 | 3.7 | 5.3 | 0.4 to 22.2 |

**Table 2. Difference in life expectancy (years) per 10 percentage points more admissions outside the region**

| Analysis | Men (95% CI) | Women (95% CI) |
|---|---:|---:|
| **Primary** | **−0.03 (−0.16 to 0.10)** | **−0.10 (−0.18 to −0.01)** |
| 1. Crude | −0.09 (−0.22 to 0.04) | −0.08 (−0.19 to 0.04) |
| 2. State effect, no controls | 0.00 (−0.12 to 0.13) | −0.08 (−0.17 to 0.01) |
| 3. HC3 standard errors | −0.03 (−0.13 to 0.06) | −0.10 (−0.18 to −0.02) |
| 4. Population weighted | −0.11 (−0.27 to 0.05) | −0.14 (−0.28 to −0.01) |
| 5. e0 interval no wider than 3 years | −0.04 (−0.17 to 0.08) | −0.09 (−0.18 to 0.00) |
| 6. Without implausible e0 (none excluded) | −0.03 (−0.16 to 0.10) | −0.10 (−0.18 to −0.01) |
| 7. Plus ill-defined causes | −0.03 (−0.16 to 0.10) | −0.09 (−0.18 to −0.01) |
| 8. Without obstetric admissions | −0.04 (−0.18 to 0.10) | −0.10 (−0.19 to −0.01) |
| 10. Leaving one state out, range of estimates | −0.08 to −0.01 | −0.12 to −0.07 |

In analysis 5 the upper limit for women is above zero (0.001). In analysis 10, no omission made the male estimate distinguishable from zero; the female interval included zero in 5 of 27 omissions (Paraíba, Pernambuco, Paraná, Rio Grande do Norte and Sergipe). Analysis 5 kept 432 regions for men and 424 for women.

With outflow in quartiles (analysis 9), no quartile differed from the lowest one. Highest against lowest quartile: men 0.06 years (−0.66 to 0.78), women −0.19 years (−0.71 to 0.33).

## Discussion

Comparing health regions of the same state, we found no detectable association between outflow and male life expectancy. For women, more outflow went with slightly lower life expectancy: an interquartile difference in outflow (about 21 points) corresponds to about −0.2 years. This estimate is at the margin of statistical uncertainty, does not appear clearly without covariates or across quartiles, and was one of two primary tests without correction for multiplicity. It should be read as a hypothesis, not as a finding.

Several explanations are compatible with these results. Travelling may be how people obtain care that works, so that leaving the region offsets the lack of local services. Outflow mixes very different situations, from the absence of basic beds to planned referral for complex treatment, and from a short trip to a neighbouring city to hundreds of kilometres. Effects on specific conditions may be too small to move life expectancy at birth.

Limitations. The design is ecological, so nothing follows about individuals. Poorer and remote places may have both more outflow and higher mortality, and the adjustment is limited. Under-registration of deaths raises estimated life expectancy and is probably larger in remote areas, which could hide a negative association; the proportion of ill-defined causes is only a partial marker of it. SIH covers SUS-funded admissions only, so private care is absent. Crossing a regional boundary is not a measure of distance or time. The 2026 regional division was applied to 2022–2024, and 2022 still carries COVID-19 deaths. Intervals for life expectancy are not carried into the regression.

Next steps would be to use travel distance or time, to separate admissions for time-sensitive conditions such as stroke and myocardial infarction, and to look at cause-specific mortality.

## Data and code

All code is in this folder. `python artigos/viagem-e0/run.py` downloads the public data and reproduces the tables. The analysis table is in `data/regions.csv`.

## AI use

Claude (Anthropic) was used as an assistant to write code, run the analysis, search the literature and draft the text. The author is responsible for the content and must review it before any use.

## References

- Albuquerque PC, Felipe LL, Lopes JF, Tassinari WS, Zicker F, Fonseca BP. Geographic accessibility to hospital childbirths in Brazil (2010–2011 and 2018–2019): a cross-sectional study. *Lancet Regional Health – Americas*. 2025;42:100976. doi:10.1016/j.lana.2024.100976
- Rocha R, Rache B, Nunes L. *A Regionalização da Saúde no Brasil*. Estudo Institucional n. 7. São Paulo: Instituto de Estudos para Políticas de Saúde; 2022.
- Servo LMS, Andrade MV, Amaral P. Os caminhos da regionalização da saúde no Brasil: adequação e acesso geográfico nos anos 2000. *Planejamento e Políticas Públicas*. 2021;(60). doi:10.38116/ppp60art1
