"""Execução do Mosaico SUS pela linha de comando."""

import argparse
import csv

from .expectativa import expectativa_de_vida


def main():
    parser = argparse.ArgumentParser(description="Calcula indicadores territoriais de expectativa de vida.")
    parser.add_argument("--uf", nargs="+", required=True, help="Sigla ou siglas de UF")
    parser.add_argument("--anos", required=True, help="Faixa, por exemplo 2015-2019")
    parser.add_argument("--nivel", choices=("municipio", "microrregiao", "uf", "brasil"), required=True)
    parser.add_argument("--sexo", choices=("1", "2"), default=None)
    parser.add_argument("--saida", required=True, help="Arquivo CSV de saída")
    args = parser.parse_args()
    linhas = expectativa_de_vida(args.uf, args.anos, args.nivel, args.sexo)
    if not linhas:
        raise SystemExit("Nenhum resultado calculável para os filtros informados.")
    campos = list(dict.fromkeys(chave for linha in linhas for chave in linha))
    with open(args.saida, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos, extrasaction="ignore", delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)
    print("Arquivo gravado: " + args.saida)


if __name__ == "__main__":
    main()
