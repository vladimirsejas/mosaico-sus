"""Recuperação da esperança de vida nas microrregiões, 2019 a 2024.

Lê os CSVs gerados pelo mosaico-sus (pasta Downloads) e calcula, para cada
microrregião: perda na pandemia, recuperação até 2024 e déficit em relação a 2019.
Não baixa nada e não altera os arquivos de entrada.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Pasta onde estão os CSVs do mosaico-sus. Sem argumento, usa Downloads.
PASTA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Downloads"
# Ano final da comparação (2024 por padrão; pode informar 2023 como segundo argumento).
ANO_FINAL = int(sys.argv[2]) if len(sys.argv) > 2 else 2024
ANOS = range(2019, 2025)
SEXOS = {0: "ambos", 1: "homens", 2: "mulheres"}

# 1) Juntar os arquivos de todos os anos numa só tabela.
tabelas = []
for ano in ANOS:
    for sufixo in ("", "_homens_mulheres"):  # ambos os sexos / homens e mulheres
        t = pd.read_csv(PASTA / f"mosaico_micro_{ano}{sufixo}.csv", sep=";")
        t["ano"] = ano
        tabelas.append(t)
dados = pd.concat(tabelas).drop_duplicates(["codigo", "sexo", "ano"])

# Códigos terminados em 000 não são microrregiões (municípios sem microrregião).
dados = dados[~dados["codigo"].astype(str).str.endswith("000")]

# Erro padrão da esperança de vida, a partir do intervalo de 95%.
dados["ep"] = (dados["e0_ic_sup"] - dados["e0_ic_inf"]) / (2 * 1.96)

# 2) Uma linha por microrregião e sexo, com uma coluna para cada ano.
larga = dados.pivot(index=["codigo", "sexo"], columns="ano",
                    values=["e0", "ep", "obitos", "pessoas_ano"])
larga.columns = [f"{c}_{a}" for c, a in larga.columns]
larga = larga.reset_index()

# 3) As medidas do artigo.
saida = pd.DataFrame({"codigo": larga["codigo"],
                      "sexo": larga["sexo"].map(SEXOS)})
for ano in ANOS:
    saida[f"e0_{ano}"] = larga[f"e0_{ano}"]
saida["obitos_2019"] = larga["obitos_2019"]
saida["pessoas_ano_2019"] = larga["pessoas_ano_2019"]

# Pior ano da pandemia: o menor e0 entre 2020 e 2021.
saida["e0_fundo"] = larga[["e0_2020", "e0_2021"]].min(axis=1)
saida["perda"] = larga["e0_2019"] - saida["e0_fundo"]            # quanto caiu
saida["recuperacao"] = larga[f"e0_{ANO_FINAL}"] - saida["e0_fundo"]  # quanto voltou
saida["deficit"] = larga["e0_2019"] - larga[f"e0_{ANO_FINAL}"]       # > 0: ainda abaixo de 2019

# Índice de recuperação (só quando a perda foi de pelo menos 0,5 ano).
saida["indice_recuperacao_pct"] = np.where(
    saida["perda"] >= 0.5, 100 * saida["recuperacao"] / saida["perda"], np.nan)

# Intervalo de 95% do déficit (aproximado: supõe anos independentes).
ep_deficit = np.sqrt(larga["ep_2019"] ** 2 + larga[f"ep_{ANO_FINAL}"] ** 2)
saida["deficit_ic_inf"] = saida["deficit"] - 1.96 * ep_deficit
saida["deficit_ic_sup"] = saida["deficit"] + 1.96 * ep_deficit


def classificar(linha):
    if pd.isna(linha["deficit"]) or pd.isna(linha["perda"]):
        return "nao classificavel"
    if linha["perda"] <= 0:
        return "sem perda identificavel"
    if linha["perda"] < 0.5:
        return "perda pequena (< 0,5 ano)"
    if linha["deficit"] <= 0:
        return "recuperacao integral"
    if linha["recuperacao"] > 0:
        return "recuperacao parcial"
    return "sem recuperacao"


saida["situacao"] = saida.apply(classificar, axis=1)

# 4) Gravar a tabela completa e mostrar o resumo.
NOME = "resultado_recuperacao_microrregioes.csv" if ANO_FINAL == 2024 \
    else f"resultado_recuperacao_microrregioes_ate_{ANO_FINAL}.csv"
saida.round(3).to_csv(PASTA / NOME, sep=";", index=False)
print(f"\nComparação: 2019 contra {ANO_FINAL}")

for sexo in SEXOS.values():
    v = saida[(saida["sexo"] == sexo) & saida["deficit"].notna() & saida["perda"].notna()]
    peso = v["pessoas_ano_2019"]
    print(f"\n=== {sexo}: {len(v)} microrregiões com cálculo nos 4 anos ===")
    print(v["situacao"].value_counts().to_string())
    print(f"Abaixo de 2019 em {ANO_FINAL}: {(v['deficit'] > 0).sum()} ({100 * (v['deficit'] > 0).mean():.1f}%)")
    print(f"Claramente abaixo (IC): {(v['deficit_ic_inf'] > 0).sum()}; claramente acima: {(v['deficit_ic_sup'] < 0).sum()}")
    print(f"Perda mediana: {v['perda'].median():.2f} ano; recuperação mediana: {v['recuperacao'].median():.2f} ano")
    print(f"Déficit mediano: {v['deficit'].median():.2f}; ponderado pela população: {np.average(v['deficit'], weights=peso):.2f}")
    print(f"Índice de recuperação mediano: {v['indice_recuperacao_pct'].median():.0f}%")

print("\nTabela completa gravada em:", PASTA / NOME)


# 5) Faixas de recuperação: que proporção da perda da pandemia foi recuperada.
LIMITES = [  # (limite inferior do índice, nome da faixa), do maior para o menor
    (100, "1 recuperacao integral (100% ou mais)"),
    (90, "2 parcial: 90% a menos de 100%"),
    (75, "3 parcial: 75% a menos de 90%"),
    (50, "4 parcial: 50% a menos de 75%"),
    (0.0000001, "5 parcial: menos de 50%"),
]


def faixa_de(indice):
    if pd.isna(indice):
        return None
    for limite, nome in LIMITES:
        if indice >= limite:
            return nome
    return "6 sem recuperacao (indice zero ou negativo)"


for sexo in SEXOS.values():
    v = saida[(saida["sexo"] == sexo) & saida["deficit"].notna() & (saida["perda"] >= 0.5)].copy()
    v["faixa"] = v["indice_recuperacao_pct"].map(faixa_de)
    por_faixa = v.groupby("faixa").agg(
        microrregioes=("codigo", "count"),
        populacao_2019=("pessoas_ano_2019", "sum"),
        indice_mediano_pct=("indice_recuperacao_pct", "median"),
        perda_mediana_anos=("perda", "median"),
        deficit_mediano_anos=("deficit", "median"),
        deficit_minimo=("deficit", "min"),
        deficit_maximo=("deficit", "max"),
    )
    por_faixa["pct_microrregioes"] = 100 * por_faixa["microrregioes"] / len(v)
    por_faixa["pct_populacao"] = 100 * por_faixa["populacao_2019"] / v["pessoas_ano_2019"].sum()
    arquivo = PASTA / (f"faixas_recuperacao_{sexo}.csv" if ANO_FINAL == 2024
                       else f"faixas_recuperacao_{sexo}_ate_{ANO_FINAL}.csv")
    por_faixa.round(2).to_csv(arquivo, sep=";")
    print(f"\n--- Faixas de recuperação ({sexo}, {len(v)} microrregiões com perda de 0,5 ano ou mais) ---")
    print(por_faixa[["microrregioes", "pct_microrregioes", "pct_populacao",
                     "indice_mediano_pct", "deficit_mediano_anos"]].round(2).to_string())
    ind = v["indice_recuperacao_pct"]
    print("Índice de recuperação (%): 5%, 25%, 50%, 75%, 95% =",
          ind.quantile([.05, .25, .5, .75, .95]).round(0).tolist())
    print("Gravado em:", arquivo)


# 6) Relação entre perda e índice (Spearman) e dispersão por quartis de população.
v = saida[(saida["sexo"] == "ambos") & (saida["perda"] >= 0.5) & saida["deficit"].notna()].copy()
rho = v["perda"].corr(v["indice_recuperacao_pct"], method="spearman")
print(f"\n--- Perda e índice (ambos, {len(v)} microrregiões) ---")
print(f"Correlação de Spearman entre perda e índice: {rho:.2f}")
v["quartil_populacao"] = pd.qcut(v["pessoas_ano_2019"], 4, labels=[1, 2, 3, 4])
g = v.groupby("quartil_populacao", observed=True)
quartis = pd.DataFrame({
    "microrregioes": g["codigo"].count(),
    "populacao_minima": g["pessoas_ano_2019"].min(),
    "populacao_maxima": g["pessoas_ano_2019"].max(),
    "indice_p25": g["indice_recuperacao_pct"].quantile(.25),
    "indice_mediano": g["indice_recuperacao_pct"].median(),
    "indice_p75": g["indice_recuperacao_pct"].quantile(.75),
})
print(quartis.round(1).to_string())
arq_q = PASTA / (f"indice_por_quartil_populacao.csv" if ANO_FINAL == 2024
                 else f"indice_por_quartil_populacao_ate_{ANO_FINAL}.csv")
quartis.round(2).to_csv(arq_q, sep=";")
print("Gravado em:", arq_q)
