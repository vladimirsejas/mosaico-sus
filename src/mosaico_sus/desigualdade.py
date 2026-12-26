"""Desigualdade entre territórios, persistência e convergência.

Funções que recebem as linhas produzidas pelo Mosaico (por exemplo, de
expectativa_de_vida ou de decomposicao_territorial, no nível microrregião)
e medem a desigualdade entre os territórios em cada período, a persistência
das posições entre dois períodos e a contribuição de cada causa para a
desigualdade.

Ruído de pequenos números: parte da variação observada entre territórios é
ruído aleatório da estimativa de cada um. Quando as linhas trazem o
intervalo de 95% do campo (<campo>_ic_inf e <campo>_ic_sup), o erro-padrão
de cada território é aproximado por (sup - inf) / (2 * 1,96) e usado para
(1) calcular um desvio-padrão corrigido, que desconta a variância do ruído,
(2) propagar a incerteza para os índices por simulação e (3) corrigir a
convergência beta pela razão de confiabilidade (o ruído no período inicial
cria convergência aparente, a regressão à média).
"""

import math
import random

Z_95 = 1.959963984540054
SIMULACOES = 1000
SEMENTE = 20261209


def _numero(valor):
    if valor is None or valor == "":
        return None
    x = float(valor)
    return x if math.isfinite(x) else None


def _agrupar(linhas, campo, chaves=("periodo", "sexo")):
    grupos = {}
    for linha in linhas:
        valor = _numero(linha.get(campo))
        if valor is None:
            continue
        chave = tuple(str(linha.get(c, "")) for c in chaves)
        grupos.setdefault(chave, []).append(linha)
    return grupos


def _erro_padrao(linha, campo):
    inf, sup = _numero(linha.get(campo + "_ic_inf")), _numero(linha.get(campo + "_ic_sup"))
    if inf is None or sup is None:
        return None
    return max(0.0, (sup - inf) / (2 * Z_95))


def _quantil_ponderado(valores, pesos, p):
    ordem = sorted(zip(valores, pesos))
    total = sum(pesos)
    acumulado = 0.0
    for valor, peso in ordem:
        acumulado += peso
        if acumulado >= p * total:
            return valor
    return ordem[-1][0]


def _media_extremos(valores, pesos, fracao=0.2):
    """Médias ponderadas dos territórios que somam a fração mais baixa e mais alta da população."""
    ordem = sorted(zip(valores, pesos))
    total = sum(pesos)

    def media(itens):
        soma_p, soma_v = 0.0, 0.0
        for valor, peso in itens:
            falta = fracao * total - soma_p
            if falta <= 0:
                break
            usado = min(peso, falta)
            soma_p += usado
            soma_v += usado * valor
        return soma_v / soma_p

    return media(ordem), media(list(reversed(ordem)))


def _indices(valores, pesos):
    total = sum(pesos)
    media = sum(v * p for v, p in zip(valores, pesos)) / total
    variancia = sum(p * (v - media) ** 2 for v, p in zip(valores, pesos)) / total
    saida = {"media": media, "dp": math.sqrt(variancia),
             "cv": math.sqrt(variancia) / media if media else None}
    if all(v > 0 for v in valores):
        saida["theil"] = sum(p / total * (v / media) * math.log(v / media)
                             for v, p in zip(valores, pesos))
    else:
        saida["theil"] = None
    baixo, alto = _media_extremos(valores, pesos)
    saida["media_quintil_inferior"] = baixo
    saida["media_quintil_superior"] = alto
    saida["diferenca_quintis"] = alto - baixo
    saida["razao_quintis"] = alto / baixo if baixo else None
    saida["p10"] = _quantil_ponderado(valores, pesos, 0.10)
    saida["p90"] = _quantil_ponderado(valores, pesos, 0.90)
    saida["amplitude_p90_p10"] = saida["p90"] - saida["p10"]
    return saida, variancia


def indices_desigualdade(linhas, campo="e0", peso="pessoas_ano", simulacoes=SIMULACOES,
                         semente=SEMENTE, chaves=("periodo", "sexo")):
    """Índices de desigualdade entre territórios, por período e sexo.

    Para cada grupo de chaves: n, media (ponderada por peso), dp, cv, theil
    (só para valores positivos), média dos territórios no quinto inferior e
    superior da população e sua diferença e razão, p10, p90 e amplitude.
    Com os intervalos do campo nas linhas, também dp_corrigido (desconta o
    ruído) e, para cada índice, <indice>_corrigido e intervalo de 95%
    (<indice>_ic_inf, _ic_sup) por simulação paramétrica: os valores são
    sorteados de uma normal com o erro-padrão de cada território, e o
    intervalo básico (quantis refletidos em torno do observado) desconta o
    viés que o ruído introduz nos índices de dispersão. O intervalo se
    refere, portanto, à desigualdade sem o ruído de pequenos números.
    peso=None dá o mesmo peso a todos os territórios.
    """
    rng = random.Random(semente)
    saida = []
    for chave, grupo in sorted(_agrupar(linhas, campo, chaves).items()):
        valores = [_numero(l[campo]) for l in grupo]
        pesos = [1.0 if peso is None else (_numero(l.get(peso)) or 0.0) for l in grupo]
        mantidos = [(v, p, l) for v, p, l in zip(valores, pesos, grupo) if p > 0]
        if len(mantidos) < 5:
            continue
        valores = [m[0] for m in mantidos]
        pesos = [m[1] for m in mantidos]
        resultado, variancia = _indices(valores, pesos)
        linha = dict(zip(chaves, chave))
        linha.update({"campo": campo, "n": len(valores)})
        linha.update(resultado)
        erros = [_erro_padrao(m[2], campo) for m in mantidos]
        if all(e is not None for e in erros):
            total = sum(pesos)
            ruido = sum(p * e * e for p, e in zip(pesos, erros)) / total
            linha["dp_corrigido"] = math.sqrt(max(0.0, variancia - ruido))
            linha["parcela_ruido_variancia"] = ruido / variancia if variancia else None
            sorteios = {k: [] for k in resultado}
            for _ in range(simulacoes):
                simulados = [rng.gauss(v, e) for v, e in zip(valores, erros)]
                r, _var = _indices(simulados, pesos)
                for k, v in r.items():
                    if v is not None:
                        sorteios[k].append(v)
            for k, lista in sorteios.items():
                if len(lista) >= 20 and resultado.get(k) is not None:
                    lista.sort()
                    q_inf = lista[int(0.025 * (len(lista) - 1))]
                    q_sup = lista[int(0.975 * (len(lista) - 1))]
                    observado = resultado[k]
                    # Intervalo "básico": o ruído infla a dispersão dos sorteios na
                    # mesma medida em que infla a dos dados; refletir os quantis em
                    # torno do observado desconta esse viés.
                    # dp_corrigido já foi calculado acima (desconta a variância do ruído
                    # e nunca é negativo); a simulação não pode sobrescrevê-lo.
                    if k != "dp":
                        linha[k + "_corrigido"] = 2 * observado - sum(lista) / len(lista)
                    linha[k + "_ic_inf"] = 2 * observado - q_sup
                    linha[k + "_ic_sup"] = 2 * observado - q_inf
        saida.append(linha)
    return saida


def _postos(valores):
    """Postos médios (empates recebem a média dos postos)."""
    ordem = sorted(range(len(valores)), key=lambda i: valores[i])
    postos = [0.0] * len(valores)
    i = 0
    while i < len(ordem):
        j = i
        while j + 1 < len(ordem) and valores[ordem[j + 1]] == valores[ordem[i]]:
            j += 1
        for k in range(i, j + 1):
            postos[ordem[k]] = (i + j) / 2.0 + 1
        i = j + 1
    return postos


def _correlacao(x, y):
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    return sxy / math.sqrt(sxx * syy)


def _quintil(valores):
    postos = _postos(valores)
    n = len(valores)
    return [min(4, int((p - 0.5) * 5 / n)) for p in postos]


def persistencia(linhas, campo, periodo_inicial, periodo_final, sexo=None):
    """Persistência e convergência entre dois períodos, território a território.

    Usa os territórios com o campo nos dois períodos (e, se sexo for dado,
    só esse sexo). Devolve: n; spearman (correlação de postos) com intervalo
    de 95% pela transformação z de Fisher (erro-padrão 1,06/raiz(n-3));
    matriz_quintis (5x5: linha = quintil inicial, coluna = quintil final,
    contagens) e proporcao_mesmo_quintil; beta da regressão por mínimos
    quadrados da mudança (final - inicial) sobre o valor inicial, com
    intervalo de 95% (normal; n grande): beta < 0 indica convergência;
    beta_corrigido, que desconta o ruído do valor inicial pela razão de
    confiabilidade, quando as linhas trazem o intervalo do campo; e dp
    inicial e final (convergência sigma).
    """
    def selecionar(periodo):
        saida = {}
        for linha in linhas:
            if str(linha.get("periodo")) != str(periodo):
                continue
            if sexo is not None and str(linha.get("sexo")) != str(sexo):
                continue
            valor = _numero(linha.get(campo))
            if valor is not None:
                saida[str(linha["codigo"])] = (valor, _erro_padrao(linha, campo))
        return saida

    a, b = selecionar(periodo_inicial), selecionar(periodo_final)
    comuns = sorted(set(a) & set(b))
    n = len(comuns)
    if n < 10:
        raise ValueError("menos de 10 territórios com o campo nos dois períodos")
    x = [a[k][0] for k in comuns]
    y = [b[k][0] for k in comuns]
    rho = _correlacao(_postos(x), _postos(y))
    z = math.atanh(max(-0.999999, min(0.999999, rho)))
    margem = Z_95 * 1.06 / math.sqrt(n - 3)
    qx, qy = _quintil(x), _quintil(y)
    matriz = [[0] * 5 for _ in range(5)]
    for i, j in zip(qx, qy):
        matriz[i][j] += 1
    mudanca = [yy - xx for xx, yy in zip(x, y)]
    mx, md = sum(x) / n, sum(mudanca) / n
    sxx = sum((v - mx) ** 2 for v in x)
    beta = sum((v - mx) * (d - md) for v, d in zip(x, mudanca)) / sxx
    alfa = md - beta * mx
    residuos = [d - (alfa + beta * v) for v, d in zip(x, mudanca)]
    ep_beta = math.sqrt(sum(r * r for r in residuos) / (n - 2) / sxx)
    resultado = {
        "campo": campo, "periodo_inicial": periodo_inicial, "periodo_final": periodo_final,
        "sexo": sexo, "n": n,
        "spearman": rho, "spearman_ic_inf": math.tanh(z - margem),
        "spearman_ic_sup": math.tanh(z + margem),
        "matriz_quintis": matriz,
        "proporcao_mesmo_quintil": sum(matriz[i][i] for i in range(5)) / n,
        "beta": beta, "beta_ic_inf": beta - Z_95 * ep_beta, "beta_ic_sup": beta + Z_95 * ep_beta,
        "dp_inicial": math.sqrt(sxx / (n - 1)),
        "dp_final": math.sqrt(sum((v - sum(y) / n) ** 2 for v in y) / (n - 1)),
    }
    erros = [a[k][1] for k in comuns]
    if all(e is not None for e in erros):
        var_x = sxx / (n - 1)
        ruido = sum(e * e for e in erros) / n
        confiabilidade = max(1e-9, (var_x - ruido) / var_x)
        my = sum(y) / n
        inclinacao = sum((v - mx) * (w - my) for v, w in zip(x, y)) / sxx
        resultado["confiabilidade_inicial"] = confiabilidade
        resultado["beta_corrigido"] = inclinacao / confiabilidade - 1.0
    return resultado


def contribuicao_para_desigualdade(linhas, grupos=None, peso="pessoas_ano",
                                   chaves=("periodo", "sexo")):
    """Parcela da variância da diferença de e0 explicada por cada grupo de causa.

    Recebe as linhas de decomposicao_territorial. Como diferenca_e0 é a soma
    das contrib_<grupo> e do residuo, var(diferenca) = soma das cov(contrib,
    diferenca): a parcela de cada grupo é cov(contrib_g, diferenca) /
    var(diferenca), e as parcelas somam 1. É a decomposição da variância
    entre territórios, ponderada por peso. Devolve, por período e sexo,
    parcela_<grupo>, parcela_residuo, variancia e n.
    """
    from .decomposicao_territorial import GRUPOS

    grupos = tuple(grupos or GRUPOS)
    saida = []
    for chave, grupo in sorted(_agrupar(linhas, "diferenca_e0", chaves).items()):
        pesos = [1.0 if peso is None else (_numero(l.get(peso)) or 0.0) for l in grupo]
        total = sum(pesos)
        if len(grupo) < 5 or total <= 0:
            continue
        d = [_numero(l["diferenca_e0"]) for l in grupo]
        md = sum(p * v for p, v in zip(pesos, d)) / total
        variancia = sum(p * (v - md) ** 2 for p, v in zip(pesos, d)) / total
        linha = dict(zip(chaves, chave))
        linha.update({"n": len(grupo), "variancia": variancia})
        for g in grupos + ("residuo",):
            nome = g if g == "residuo" else "contrib_" + g
            c = [_numero(l.get(nome)) or 0.0 for l in grupo]
            mc = sum(p * v for p, v in zip(pesos, c)) / total
            cov = sum(p * (v - mc) * (w - md) for p, v, w in zip(pesos, c, d)) / total
            linha["parcela_" + g] = cov / variancia if variancia else None
        saida.append(linha)
    return saida


def _ler_csv(caminho):
    import csv

    with open(caminho, newline="", encoding="utf-8") as arquivo:
        return list(csv.DictReader(arquivo, delimiter=";"))


def _gravar_csv(linhas, caminho):
    import csv

    campos = list(dict.fromkeys(k for l in linhas for k in l))
    with open(caminho, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos, delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)


def main(argv=None):
    import argparse
    import json

    parser = argparse.ArgumentParser(
        description="Desigualdade entre territórios sobre um CSV do Mosaico SUS.")
    sub = parser.add_subparsers(dest="comando", required=True)
    a = sub.add_parser("indices", help="índices de desigualdade por período e sexo")
    a.add_argument("--entrada", required=True)
    a.add_argument("--campo", default="e0")
    a.add_argument("--saida", required=True)
    a.add_argument("--sem-peso", action="store_true", help="todos os territórios com o mesmo peso")
    a.add_argument("--excluir", default=None, help="CSV de territórios a excluir (do módulo plausibilidade)")
    b = sub.add_parser("persistencia", help="persistência e convergência entre dois períodos")
    b.add_argument("--entrada", required=True)
    b.add_argument("--campo", default="e0")
    b.add_argument("--inicial", required=True, help="período inicial, por exemplo 2000-2004")
    b.add_argument("--final", required=True, help="período final, por exemplo 2022-2024")
    b.add_argument("--sexo", default=None)
    b.add_argument("--excluir", default=None, help="CSV de territórios a excluir (do módulo plausibilidade)")
    b.add_argument("--saida", required=True, help="arquivo JSON")
    c = sub.add_parser("contribuicao", help="parcela de cada causa na desigualdade (CSV da decomposição)")
    c.add_argument("--entrada", required=True)
    c.add_argument("--excluir", default=None, help="CSV de territórios a excluir (do módulo plausibilidade)")
    c.add_argument("--saida", required=True)
    args = parser.parse_args(argv)
    linhas = _ler_csv(args.entrada)
    if args.excluir:
        from .plausibilidade import excluir_territorios

        linhas = excluir_territorios(linhas, _ler_csv(args.excluir))
    if args.comando == "indices":
        _gravar_csv(indices_desigualdade(linhas, args.campo,
                                         peso=None if args.sem_peso else "pessoas_ano"), args.saida)
    elif args.comando == "persistencia":
        resultado = persistencia(linhas, args.campo, args.inicial, args.final, args.sexo)
        with open(args.saida, "w", encoding="utf-8") as arquivo:
            json.dump(resultado, arquivo, ensure_ascii=False, indent=2)
    else:
        _gravar_csv(contribuicao_para_desigualdade(linhas), args.saida)
    print("Arquivo gravado: " + args.saida)


if __name__ == "__main__":
    from .erros import executar

    executar(main)
