"""Reproduce the article with one command:

    python artigos/viagem-e0/run.py

Downloads public data from DATASUS and IBGE (kept only as counts in cache/),
builds data/regions.csv and writes results/. The first run takes hours because
of the 972 hospital admission files; it can be interrupted and run again.
"""

import analyze
import build_data
import get_flows

if __name__ == "__main__":
    get_flows.main()
    build_data.main()
    analyze.main()
