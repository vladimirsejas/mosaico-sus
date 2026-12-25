# Protocol

**Question.** Do people live shorter lives where they must travel for hospital care?

Written on 2026-12-25, before any national result was computed or inspected. Changes made afterwards are listed under "Deviations".

## Design

Cross-sectional ecological study. The unit is the Brazilian health region (439 regions; municipal composition as in the DATASUS territorial base of June 2026). Period: 2022–2024, pooled. The analysis estimates an association. It does not estimate a causal effect.

## Data

| Variable | Source | Definition |
|---|---|---|
| Life expectancy at birth (outcome), by sex | SIM deaths and POPSVS population (DATASUS), via `mosaico_sus` | Abridged life table after summing deaths and person-years over the municipalities of each region |
| Outflow (exposure) | SIH/SUS reduced AIH files (RD), all months of 2022–2024 | Percentage of residents' admissions that occurred in a hospital outside their region of residence, counting hospitals in any state |
| GDP per capita | IBGE Municipal GDP (SIDRA table 5938) and POPSVS | Natural log. Latest available years: 2022–2023 |
| Population | POPSVS | Natural log of mean annual population, 2022–2024 |
| Urbanisation | 2022 Census (SIDRA table 9923) | Percentage of residents in urban areas |

Only SUS-funded admissions are recorded in SIH. Admissions are counted, not people. Years refer to DATASUS processing year.

## Primary analysis

For each sex separately, ordinary least squares:

e0(r) = b × outflow(r) / 10 + c1 × ln GDPpc(r) + c2 × ln population(r) + c3 × urban(r) / 10 + state fixed effect + error

- b is the difference in life expectancy, in years, associated with 10 percentage points more outflow, comparing regions of the same state.
- Unweighted: each region counts once.
- 95% confidence intervals use standard errors clustered by state, with a t distribution with (number of states − 1) degrees of freedom.
- A state with a single region (Federal District) carries no within-state information and is left out of the fixed-effect models.

## Pre-specified sensitivity analyses

1. Crude association (no controls, no fixed effect).
2. State fixed effect, no controls.
3. Heteroskedasticity-robust (HC3) standard errors instead of clustered.
4. Weighted by population.
5. Excluding regions whose 95% interval for e0 is wider than 3 years.
6. Excluding regions with implausible e0 (the `mosaico_sus.plausibilidade` default limits).
7. Adding the percentage of deaths with ill-defined cause (ICD-10 chapter XVIII) as a marker of registration quality.
8. Outflow computed without obstetric admissions (principal diagnosis in ICD-10 chapter XV).
9. Outflow in quartiles instead of a linear term.
10. Leaving out one state at a time.

All analyses are reported, whatever their direction.

## Anticipated limits

- Ecological data: nothing can be said about individuals.
- Reverse direction and shared causes: poorer, remote, sparsely populated places may have both less local hospital care and higher mortality.
- Under-registration of deaths raises estimated e0 and is likely larger in remote areas, which would bias b upwards.
- Leaving the region is not a failure of care in itself: some services are deliberately concentrated.
- Crossing a regional boundary is not a measure of distance or travel time.
- The regional division of June 2026 is applied to 2022–2024 data.
- The year 2022 still carries deaths from COVID-19.

## Deviations

(none yet)
