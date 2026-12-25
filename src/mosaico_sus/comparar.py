"""Diferença entre períodos ou entre territórios, com intervalo de 95%, em CSV.

Uso:
    python -m mosaico_sus.comparar --entrada e0.csv --inicial 2015-2019 --final 2022-2024 --saida mudanca.csv
    python -m mosaico_sus.comparar --entrada e0.csv --referencia 120040 --saida contra.csv

A diferença é "para menos de": final menos inicial, ou território menos referência.

O intervalo combina os dois intervalos de 95% já calculados (método MOVER, de
Zou e Donner, 2008), que aceita intervalos assimétricos. Ele supõe estimativas
independentes, como são as de períodos sem anos em comum ou de territórios
diferentes. Mede só o acaso das contagens, como os intervalos de origem.
"""

import argparse
import csv
import math

COLUNAS = ("nivel", "codigo", "nome", "sexo", "causa", "campo", "de", "para", "valor_de",
           "valor_para", "diferenca", "diferenca_ic_inf", "diferenca_ic_sup", "distinguivel",
           "observacao")


def _numero(texto):
    try:
        valor = float(texto)
    except (TypeError, ValueError):
        return None
    return valor if math.isfinite(valor) else None


def diferenca_com_intervalo(de, para):
    """de e para são (valor, inferior, superior). Devolve (diferença, inferior, superior).

    Sem algum dos valores, devolve (None, None, None); sem algum limite, só a diferença.
    """
    a, a_inf, a_sup = de
    b, b_inf, b_sup = para
    if a is None or b is None:
        return None, None, None
    d = b - a
    if None in (a_inf, a_sup, b_inf, b_sup):
        return d, None, None
    return (d, d - math.hypot(b - b_inf, a_sup - a), d + math.hypot(b_sup - b, a - a_inf))


def _chave(linha):
    return (linha.get("nivel") or "", linha.get("codigo") or "", linha.get("sexo") or "",
            linha.get("causa") or "")


def _indice(linhas, descricao):
    indice = {}
    for linha in linhas:
        chave = _chave(linha)
        if chave in indice:
            raise ValueError("mais de uma linha para o território %s, sexo %s em %s"
                             % (chave[1], chave[2], descricao))
        indice[chave] = linha
    return indice


def _comparar(chave, linha_de, linha_para, campo, de, para):
    valores, notas = [], []
    for rotulo, linha in ((de, linha_de), (para, linha_para)):
        if linha is None:
            valores.append((None, None, None))
            notas.append("sem linha em " + rotulo)
            continue
        valor = _numero(linha.get(campo))
        valores.append((valor, _numero(linha.get(campo + "_ic_inf")), _numero(linha.get(campo + "_ic_sup"))))
        if valor is None:
            notas.append("sem valor em " + rotulo)
        if linha.get("instavel") == "True":
            notas.append("instável em " + rotulo)
        if linha.get("periodo_completo") == "False":
            notas.append("período incompleto em " + rotulo)
    d, inferior, superior = diferenca_com_intervalo(*valores)
    base = linha_para or linha_de
    return {
        "nivel": chave[0], "codigo": chave[1], "nome": base.get("nome") or "", "sexo": chave[2],
        "causa": chave[3], "campo": campo, "de": de, "para": para,
        "valor_de": valores[0][0], "valor_para": valores[1][0],
        "diferenca": d, "diferenca_ic_inf": inferior, "diferenca_ic_sup": superior,
        # o intervalo não contém zero
        "distinguivel": None if inferior is None else inferior > 0 or superior < 0,
        "observacao": "; ".join(notas),
    }


def _conferir(linhas, campo):
    if not linhas:
        raise ValueError("o CSV não tem linhas")
    faltam = [c for c in ("codigo", "periodo", campo) if c not in linhas[0]]
    if faltam:
        raise ValueError("o CSV não tem a coluna " + ", ".join(faltam))


def comparar_periodos(linhas, inicial, final, campo="e0"):
    """Uma linha por território e sexo: valor no período final menos no inicial."""
    _conferir(linhas, campo)
    if inicial == final:
        raise ValueError("os dois períodos são iguais")
    presentes = sorted({l["periodo"] for l in linhas})
    for periodo in (inicial, final):
        if periodo not in presentes:
            raise ValueError("período %s não está no CSV; há: %s" % (periodo, ", ".join(presentes)))
    antes = _indice([l for l in linhas if l["periodo"] == inicial], inicial)
    depois = _indice([l for l in linhas if l["periodo"] == final], final)
    return [_comparar(chave, antes.get(chave), depois.get(chave), campo, inicial, final)
            for chave in sorted(set(antes) | set(depois))]


def comparar_com_referencia(linhas, referencia, campo="e0"):
    """Em cada período e sexo, cada território menos o território de referência."""
    _conferir(linhas, campo)
    if not any(l["codigo"] == referencia for l in linhas):
        raise ValueError("o território de referência %s não está no CSV" % referencia)
    saida = []
    for periodo in sorted({l["periodo"] for l in linhas}):
        indice = _indice([l for l in linhas if l["periodo"] == periodo], periodo)
        for chave, linha in sorted(indice.items()):
            if chave[1] == referencia:
                continue
            base = indice.get((chave[0], referencia, chave[2], chave[3]))
            resultado = _comparar(chave, base, linha, campo, referencia, chave[1])
            resultado["de"], resultado["para"] = "%s %s" % (referencia, periodo), "%s %s" % (chave[1], periodo)
            saida.append(resultado)
    return saida


def main(argv=None):
    parser = argparse.ArgumentParser(description="Diferença entre períodos ou territórios, com IC 95%.")
    parser.add_argument("--entrada", required=True, help="CSV gerado pelo Mosaico (separado por ;)")
    parser.add_argument("--saida", required=True, help="Arquivo CSV de saída")
    parser.add_argument("--campo", default="e0", help="Coluna comparada (padrão e0; por exemplo taxa_padronizada)")
    parser.add_argument("--inicial", help="Período inicial, como 2015-2019")
    parser.add_argument("--final", help="Período final, como 2022-2024")
    parser.add_argument("--referencia", help="Código do território de referência, em vez de períodos")
    args = parser.parse_args(argv)
    periodos = args.inicial is not None or args.final is not None
    if periodos == (args.referencia is not None) or (periodos and not (args.inicial and args.final)):
        parser.error("informe --inicial e --final, ou então --referencia")
    with open(args.entrada, newline="", encoding="utf-8-sig") as arquivo:
        linhas = list(csv.DictReader(arquivo, delimiter=";"))
    try:
        if periodos:
            saida = comparar_periodos(linhas, args.inicial, args.final, args.campo)
        else:
            saida = comparar_com_referencia(linhas, args.referencia, args.campo)
    except ValueError as erro:
        parser.error(str(erro))
    with open(args.saida, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS, delimiter=";")
        escritor.writeheader()
        escritor.writerows(saida)
    print("Arquivo gravado: " + args.saida)


if __name__ == "__main__":
    from .erros import executar

    executar(main)
