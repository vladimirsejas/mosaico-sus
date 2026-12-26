# viagem-e0: travel for hospital care and life expectancy

Question: do people live shorter lives where they must travel for hospital care?

| File | Content |
|---|---|
| `protocol.md` | Analysis plan, committed before any national result |
| `manuscript.md` | Draft article (not peer reviewed, not submitted) |
| `literature.md` | What was found on the same question |
| `data/regions.csv` | Analysis table: one row per health region and sex |
| `results/` | Estimates, descriptive statistics and leave-one-state-out |

## Reproduce

From the repository root:

```
pip install -r artigos/viagem-e0/requirements.txt
python artigos/viagem-e0/run.py
```

The first run downloads 972 hospital admission files plus mortality, population, GDP and Census data, and takes a few hours. It can be interrupted and run again. Only counts are kept, in `cache/` (about 25 MB). DATASUS revises recent files, so a new download can give slightly different numbers.
