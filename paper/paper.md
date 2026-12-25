---
title: "Mosaico SUS: A Python Library for Territorial Life Expectancy Indicators from Brazilian Public Health Data"
tags:
  - Brazil
  - public health
  - mortality
  - life tables
  - territorial indicators
  - demographic methods
  - open-source software
authors:
  - name: "Vladimir Queiroz Sejas"
    orcid: 0009-0001-6473-1879
    affiliation: 1
affiliations:
  - name: "Fatec Rio Claro Prof. Álvares Gracioli"
    index: 1
date: 2026-11-30
---

# Summary

Mosaico SUS is an open-source Python library that transforms public mortality and population data distributed by Brazil's Department of Informatics of the Unified Health System (DATASUS) into territorial life expectancy indicators. It reads mortality records from the Mortality Information System (SIM), population estimates from the IBGE/POPSVS files, and municipal geography metadata. The library calculates abridged life tables by sex for municipalities, microregions, health regions, states, and Brazil; reports life expectancy at birth and selected ages, age-specific mortality probabilities, and Poisson simulation-based confidence intervals; suppresses indicators for small territorial units, and flags unstable estimates without removing them, except those that are also outside its plausibility limits, which are left empty. The runtime package uses only the Python standard library and supports Python 3.9 or later.

# Statement of need

Brazilian public health and demographic analyses often require combining mortality counts, population denominators, and territorial reference tables distributed in different public data files. Analysts may need to download and parse compressed SIM files, decode DBF tables, harmonize municipal identifiers, aggregate observations across periods, and implement life-table calculations before they can answer basic territorial questions. These steps are repetitive and can lead to inconsistent implementations.

Mosaico SUS packages this workflow as a reusable, tested Python library. It is intended for researchers, public health analysts, students, and public institutions that need reproducible territorial indicators without requiring a scientific Python stack. The library emphasizes transparent transformations, deterministic uncertainty simulation, tests with synthetic DBF fixtures, continuous integration, and documentation of methodological limitations.

The indicators are ecological summaries. They describe populations in geographic areas and must not be interpreted as individual predictions or causal estimates. The confidence intervals are conditional on the observed population: only death counts are simulated, and the denominators (person-years) are held fixed, so the intervals exclude uncertainty in population estimates, coverage, and under-registration. The optional decomposition by age and cause of death follows the standard Arriaga approach [@arriaga1989; @preston2001] and is checked in the test suite against the continuous decomposition of @horiuchi2008; its results are descriptive and should not be given a causal interpretation.

# Software design

The package separates the workflow into small modules. The age-group definitions and abridged life-table calculations are isolated from uncertainty estimation. DBC decompression and DBF parsing are implemented with the Python standard library. DATASUS readers convert source files into aggregated counts by municipality, sex, and age group; individual death records are not retained by the aggregation interface. The territorial module sums deaths and person-years over defined periods and maps municipal records to microregions, health regions, states, and Brazil. A privacy module suppresses indicators when configurable death-count or population thresholds are not met.

The life-table formulas and age-group constants were ported from the EXPVIDA project (Sejas, 2026), which is the methodological source for this package. The port is tested against a literal reference implementation using synthetic inputs. The software also provides the discrete Arriaga (1984) decomposition of life-expectancy differences into age-specific direct and indirect-plus-interaction contributions, and a command-line interface for exporting results as CSV.

# Functionality

The high-level interface accepts one or more state abbreviations, a year range, a territorial aggregation level, and an optional sex filter. It downloads SIM and POPSVS files from the public DATASUS FTP service, parses the files in memory or in a user-selected cache directory, aggregates observations, calculates life-table indicators and confidence intervals, applies small-area suppression, and returns rows suitable for CSV export. A predefined period is reported only when every one of its years is present; partial periods are computed only on explicit request and are flagged in the output. Optional metadata report how many death records were discarded and why.

The library also counts deaths from avoidable causes according to the Brazilian list for ages 0-4 and 5-74 years [@malta2011], estimates years of potential life lost by cause group, and writes a plain-text report for one territory that compares these measures and life expectancy with its state.

It also estimates annual trends in life expectancy and age-standardized mortality rates, computes the unconditional probability of dying between ages 30 and 70 following the WHO definition for SDG 3.4.1 [@who2014ncd] without redistribution of ill-defined causes or under-registration adjustment, flags municipalities whose life expectancy stays below that of their state across periods, and calculates scenarios of partial cause-of-death reduction. These outputs are descriptive and are not forecasts.

The command-line interface is meant to be usable by people who do not program: it reports download progress, explains predictable failures in plain Portuguese, and recovers from interrupted or corrupted downloads.

The test suite uses small DBF files assembled in memory and does not require network access. An external validation test for Acre in 2015–2019 is marked separately because it requires access to DATASUS and the published EXPVIDA reference result. GitHub Actions runs the offline tests on Linux and Windows with Python 3.9, 3.12 and 3.13.

# Comparison with related tools

PySUS provides Python access to Brazilian public health datasets and supports downloading and working with DATASUS data (PySUS contributors, 2024). Mosaico SUS has a narrower purpose: it provides a self-contained pipeline from selected SIM and POPSVS source files to territorial life expectancy indicators, including abridged life tables, uncertainty intervals, territorial aggregation, and suppression rules. It is not intended to replace PySUS as a general-purpose interface to SUS databases.

General demographic and statistical software, including R packages for life-table analysis, offers broader analytical functionality. Mosaico SUS instead targets a reproducible workflow for a specific combination of Brazilian public data formats and territorial outputs, while avoiding runtime dependencies beyond Python's standard library.

# AI usage disclosure

ChatGPT and Claude were used as programming assistants during implementation, code review, and documentation drafting. The project scope, methodological decisions, interpretation of results, and validation criteria were determined and reviewed by the human author. The AI tools did not independently establish the validity of the statistical method or the empirical results.

# References

See the accompanying `paper.bib` file for references to the DATASUS data systems, PySUS, the original EXPVIDA implementation, and the demographic literature.
