#!/usr/bin/env python3
"""Avalia a concordância entre Regiões de Saúde do SUS e recortes do IBGE.

Entradas:
  1) CSV municipal IBGE com codigo_ibge_6, codigo_micro_ibge, codigo_rgi,
     codigo_rgi_intermediaria e, opcionalmente, populacao_2022.
  2) CSV DATASUS com CO_MUNICIP e CO_REGSAUD.

O script não decide qual regionalização é "melhor". Quantifica semelhança,
fragmentação e distribuição populacional para subsidiar interpretação.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score


RECORTES = {
    "microrregiao_1989": "codigo_micro_ibge",
    "regiao_imediata_2017": "codigo_rgi",
    "regiao_intermediaria_2017": "codigo_rgi_intermediaria",
}


def weighted_pair_agreement(a, b, w):
    """Concordância de coagrupamento entre pares, ponderada por w_i*w_j."""
    a = pd.Series(a).reset_index(drop=True)
    b = pd.Series(b).reset_index(drop=True)
    w = pd.Series(w, dtype="float64").reset_index(drop=True)
    agree = total = 0.0
    for i in range(len(a)):
        same_a = a.eq(a.iloc[i]).to_numpy()
        same_b = b.eq(b.iloc[i]).to_numpy()
        pair_w = w.iloc[i] * w.iloc[i + 1 :].to_numpy()
        x = same_a[i + 1 :]
        y = same_b[i + 1 :]
        agree += float((pair_w * (x == y)).sum())
        total += float(pair_w.sum())
    return agree / total if total else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ibge_csv")
    ap.add_argument("sus_csv")
    ap.add_argument("--saida", default="resultados_regionalizacao")
    ap.add_argument("--populacao", default="populacao_2022",
                    help="Coluna opcional de população no CSV IBGE; use vazio para omitir.")
    args = ap.parse_args()
    out = Path(args.saida)
    out.mkdir(parents=True, exist_ok=True)

    ibge = pd.read_csv(args.ibge_csv, dtype={"codigo_ibge_6": str})
    sus = pd.read_csv(args.sus_csv, dtype={"CO_MUNICIP": str, "CO_REGSAUD": str})
    required_ibge = {"codigo_ibge_6", *RECORTES.values()}
    missing = required_ibge - set(ibge.columns)
    if missing:
        raise ValueError(f"Colunas ausentes no IBGE: {sorted(missing)}")
    if not {"CO_MUNICIP", "CO_REGSAUD"}.issubset(sus.columns):
        raise ValueError("DATASUS precisa conter CO_MUNICIP e CO_REGSAUD.")

    ibge["codigo_ibge_6"] = ibge["codigo_ibge_6"].str.zfill(6)
    sus["CO_MUNICIP"] = sus["CO_MUNICIP"].str.zfill(6)
    sus = sus[sus["CO_MUNICIP"].str.startswith("35")].copy()
    sus = sus.rename(columns={"CO_MUNICIP": "codigo_ibge_6",
                              "CO_REGSAUD": "codigo_regiao_saude"})
    if sus["codigo_ibge_6"].duplicated().any():
        raise ValueError("DATASUS contém códigos municipais duplicados.")
    if ibge["codigo_ibge_6"].duplicated().any():
        raise ValueError("IBGE contém códigos municipais duplicados.")

    base = ibge.merge(sus, on="codigo_ibge_6", how="outer", indicator=True)
    base.to_csv(out / "cruzamento_municipal_SUS_IBGE.csv", index=False,
                encoding="utf-8-sig")
    cobertura = base["_merge"].value_counts().rename_axis("situacao").reset_index(name="municipios")
    cobertura.to_csv(out / "cobertura_cruzamento.csv", index=False)
    if not base["_merge"].eq("both").all():
        raise SystemExit("CRUZAMENTO INCOMPLETO: não calcular índices antes de resolver ausências.")

    rows = []
    for nome, col in RECORTES.items():
        rows.append({
            "recorte": nome,
            "municipios": len(base),
            "regioes_saude": base["codigo_regiao_saude"].nunique(),
            "grupos_ibge": base[col].nunique(),
            "ARI": adjusted_rand_score(base["codigo_regiao_saude"], base[col]),
            "NMI": normalized_mutual_info_score(base["codigo_regiao_saude"], base[col]),
            "concordancia_pares_ponderada_pop": (
                weighted_pair_agreement(base["codigo_regiao_saude"], base[col],
                                         base[args.populacao])
                if args.populacao and args.populacao in base.columns else None
            ),
        })
        pd.crosstab(base[col], base["codigo_regiao_saude"]).to_csv(
            out / f"matriz_SUS_x_{nome}.csv", encoding="utf-8-sig"
        )
        # Fração da região de Saúde contida no recorte IBGE dominante.
        tab = pd.crosstab(base["codigo_regiao_saude"], base[col])
        dominant = tab.max(axis=1) / tab.sum(axis=1)
        dominant.rename("fracao_regiao_saude_no_grupo_IBGE_dominante").to_csv(
            out / f"dominancia_{nome}.csv", encoding="utf-8-sig"
        )

    pd.DataFrame(rows).to_csv(out / "indices_concordancia.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))
    print(f"\nArquivos gravados em: {out.resolve()}")


if __name__ == "__main__":
    main()
