"""Regressions of protocol.md on data/regions.csv. Writes results/."""

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
CONTROLS = ["ln_gdp", "ln_population", "urban10"]


def prepare(table):
    d = table.copy()
    d["outflow10"] = d.outflow_pct / 10
    d["outflow_no_obstetric10"] = d.outflow_no_obstetric_pct / 10
    d["ln_gdp"] = np.log(d.gdp_per_capita)
    d["ln_population"] = np.log(d.population)
    d["urban10"] = d.urban_pct / 10
    return d


def fit(d, terms, fixed_effect=True, errors="cluster", weights=None):
    """OLS of e0 on terms. Returns (result, number of regions, number of states)."""
    needed = ["e0", "state"] + terms + ([weights] if weights else [])
    d = d.dropna(subset=needed)
    if fixed_effect:  # a state with one region has no within-state information
        d = d[d.groupby("state").state.transform("size") > 1]
    x = d[terms].astype(float)
    if fixed_effect:
        x = pd.concat([x, pd.get_dummies(d.state, prefix="state", dtype=float)], axis=1)
    else:
        x = sm.add_constant(x)
    y = d.e0.astype(float)
    model = sm.WLS(y, x, weights=d[weights]) if weights else sm.OLS(y, x)
    if errors == "cluster":
        result = model.fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d.state)[0]},
                           use_t=True)
    else:
        result = model.fit(cov_type="HC3")
    return result, len(d), d.state.nunique()


def row(analysis, sex, term, fitted):
    result, regions, states = fitted
    low, high = result.conf_int().loc[term]
    return {"analysis": analysis, "sex": sex, "term": term, "estimate": result.params[term],
            "ci_low": low, "ci_high": high, "regions": regions, "states": states}


def analyses(d, sex):
    full = ["outflow10"] + CONTROLS
    primary = fit(d, full)
    rows = [row("primary", sex, term, primary) for term in full]

    def add(name, data, terms=full, term="outflow10", **options):
        rows.append(row(name, sex, term, fit(data, terms, **options)))

    add("1 crude (no controls, no state effect)", d, ["outflow10"], fixed_effect=False)
    add("2 state effect, no controls", d, ["outflow10"])
    add("3 HC3 standard errors", d, errors="HC3")
    add("4 population weighted", d, weights="population")
    add("5 e0 interval no wider than 3 years", d[d.e0_high - d.e0_low <= 3])
    add("6 without implausible e0", d[d.implausible_e0 == 0])
    add("7 plus ill-defined causes", d, full + ["ill_defined_pct"])
    add("8 outflow without obstetric admissions", d, ["outflow_no_obstetric10"] + CONTROLS,
        term="outflow_no_obstetric10")
    quartile = pd.qcut(d.outflow_pct, 4, labels=False)
    q = d.assign(q2=(quartile == 1).astype(float), q3=(quartile == 2).astype(float),
                 q4=(quartile == 3).astype(float))
    terms = ["q2", "q3", "q4"] + CONTROLS
    fitted = fit(q, terms)
    rows += [row("9 quartile of outflow vs lowest", sex, term, fitted) for term in terms[:3]]

    left_out = [row(state, sex, "outflow10", fit(d[d.state != state], full))
                for state in sorted(d.state.unique())]
    return rows, left_out


def describe(d):
    columns = ["e0", "outflow_pct", "outflow_no_obstetric_pct", "gdp_per_capita", "population",
               "urban_pct", "ill_defined_pct"]
    out = d[columns].describe(percentiles=[0.25, 0.5, 0.75]).T
    return out[["count", "mean", "std", "min", "25%", "50%", "75%", "max"]]


def main():
    d = prepare(pd.read_csv(HERE / "data" / "regions.csv"))
    RESULTS.mkdir(exist_ok=True)
    rows, left_out, descriptives = [], [], []
    for sex in ("male", "female"):
        part = d[d.sex == sex]
        if part.region.duplicated().any():
            raise ValueError("more than one row per region")
        estimates, omitted = analyses(part, sex)
        rows += estimates
        left_out += omitted
        descriptives.append(describe(part).assign(sex=sex))
    rows = pd.DataFrame(rows)
    left_out = pd.DataFrame(left_out).rename(columns={"analysis": "state_left_out"})
    for sex in ("male", "female"):
        each = left_out[left_out.sex == sex]
        for label, pick in (("lowest", each.estimate.idxmin()), ("highest", each.estimate.idxmax())):
            extra = each.loc[pick].to_dict()
            extra["analysis"] = f"10 leave one state out, {label} ({extra.pop('state_left_out')})"
            rows = pd.concat([rows, pd.DataFrame([extra])], ignore_index=True)
    rows.to_csv(RESULTS / "estimates.csv", index=False, float_format="%.4f")
    left_out.to_csv(RESULTS / "leave_one_state_out.csv", index=False, float_format="%.4f")
    pd.concat(descriptives).to_csv(RESULTS / "descriptives.csv", float_format="%.3f")
    print(rows.to_string(index=False, float_format=lambda v: f"{v:.3f}"))


if __name__ == "__main__":
    main()
