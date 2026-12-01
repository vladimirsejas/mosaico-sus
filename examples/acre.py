"""Exemplo: indicadores municipais do Acre no período 2015-2019."""

import csv

from mosaico_sus.expectativa import expectativa_de_vida


def main():
    linhas = expectativa_de_vida("AC", "2015-2019", "municipio")
    campos = list(dict.fromkeys(chave for linha in linhas for chave in linha))
    with open("acre.csv", "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos, delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)


if __name__ == "__main__":
    main()
