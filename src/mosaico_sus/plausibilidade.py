"""Marcação de territórios com esperança de vida implausível.

Estimativas de e0 por território podem sair altas demais por sub-registro de
óbitos ou por denominador populacional inflado. Nesses casos o intervalo de
confiança não ajuda, porque ele mede só o acaso de números pequenos. Esta
verificação aponta os territórios cuja e0 passa de um limite plausível, em
qualquer período, ou cuja diferença entre mulheres e homens está fora do
razoável, para que as análises possam ser repetidas sem eles e comparadas
(teste de robustez). A marcação não corrige nem remove nada: devolve a lista.

Limites padrão: e0 de homens acima de 85 anos e de mulheres acima de 90 anos
(valores acima dos maiores já medidos em países inteiros), e diferença
mulheres menos homens abaixo de 0 ou acima de 15 anos. Cada limite pode ser
trocado; limites mais apertados dão uma segunda análise de sensibilidade.
Territórios sem e0 (suprimidos) não são avaliados. Só pegar casos extremos
não prova que o resto do registro esteja completo.
"""

import math

LIMITE_HOMENS = 85.0
LIMITE_MULHERES = 90.0
DIFERENCA_MAXIMA = 15.0


def _numero(valor):
    if valor is None or str(valor).strip() == "":
        return None
    numero = float(valor)
    return numero if math.isfinite(numero) else None


def territorios_implausiveis(linhas, campo="e0", limite_homens=LIMITE_HOMENS,
                             limite_mulheres=LIMITE_MULHERES, diferenca_maxima=DIFERENCA_MAXIMA,
                             chave="codigo"):
    """Lista os territórios com algum período implausível.

    linhas: dicionários com chave, periodo, sexo ("1" homens, "2" mulheres,
    "0" ambos) e o campo. Devolve uma linha por território marcado, com chave,
    n_periodos_sexos (quantas combinações falharam), motivos e e0_maximo.
    """
    marcas = {}
    por_periodo = {}
    for linha in linhas:
        valor = _numero(linha.get(campo))
        if valor is None:
            continue
        sexo = str(linha.get("sexo"))
        por_periodo.setdefault((linha[chave], linha.get("periodo")), {})[sexo] = valor
        if sexo == "1":
            limite = limite_homens
        elif sexo == "2":
            limite = limite_mulheres
        else:
            limite = (limite_homens + limite_mulheres) / 2
        info = marcas.setdefault(linha[chave], {"combinacoes": set(), "motivos": set(), "maximo": valor})
        info["maximo"] = max(info["maximo"], valor)
        if valor > limite:
            info["combinacoes"].add((linha.get("periodo"), sexo))
            info["motivos"].add("e0_acima_do_limite")
    for (territorio, periodo), valores in por_periodo.items():
        if "1" in valores and "2" in valores:
            diferenca = valores["2"] - valores["1"]
            if diferenca < 0 or diferenca > diferenca_maxima:
                info = marcas[territorio]
                info["combinacoes"].update({(periodo, "1"), (periodo, "2")})
                info["motivos"].add("diferenca_entre_sexos")
    return [
        {chave: territorio, "n_periodos_sexos": len(info["combinacoes"]),
         "motivos": "+".join(sorted(info["motivos"])), campo + "_maximo": round(info["maximo"], 2)}
        for territorio, info in sorted(marcas.items()) if info["combinacoes"]
    ]


def excluir_territorios(linhas, marcados, chave="codigo"):
    """Devolve as linhas sem os territórios da lista de marcados."""
    fora = {m[chave] for m in marcados}
    return [l for l in linhas if l.get(chave) not in fora]


def main(argv=None):
    import argparse
    import csv

    parser = argparse.ArgumentParser(
        description="Lista os territórios com e0 implausível num CSV do Mosaico SUS.")
    parser.add_argument("--entrada", required=True, help="CSV com uma linha por sexo, em ponto e vírgula")
    parser.add_argument("--campo", default="e0")
    parser.add_argument("--saida", required=True, help="CSV com os territórios marcados")
    parser.add_argument("--limite-homens", type=float, default=LIMITE_HOMENS)
    parser.add_argument("--limite-mulheres", type=float, default=LIMITE_MULHERES)
    parser.add_argument("--diferenca-maxima", type=float, default=DIFERENCA_MAXIMA)
    args = parser.parse_args(argv)
    with open(args.entrada, newline="", encoding="utf-8") as arquivo:
        linhas = list(csv.DictReader(arquivo, delimiter=";"))
    marcados = territorios_implausiveis(linhas, args.campo, args.limite_homens,
                                        args.limite_mulheres, args.diferenca_maxima)
    campos = ["codigo", "n_periodos_sexos", "motivos", args.campo + "_maximo"]
    with open(args.saida, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos, delimiter=";")
        escritor.writeheader()
        escritor.writerows(marcados)
    total = len({l["codigo"] for l in linhas})
    print("Territórios marcados: %d de %d. Arquivo gravado: %s" % (len(marcados), total, args.saida))


if __name__ == "__main__":
    from .erros import executar

    executar(main)
