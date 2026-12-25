"""Autocorrelação espacial: índice de Moran global e LISA por microrregião.

Vizinhança: a malha de microrregiões do IBGE (API de malhas, formato
TopoJSON, em que fronteiras comuns são arcos compartilhados) define quem é
vizinho de quem. Por padrão usa contiguidade do tipo rainha (fronteira ou
vértice em comum), como o GeoDa e o TerraView; contiguidade="torre" exige
fronteira comum. Os pesos são padronizados na linha.

moran_global e lisa seguem as fórmulas usuais (Anselin, 1995) e a inferência
por permutação do PySAL/esda (permutação condicional no LISA), com semente
fixa. Unidades sem valor (por exemplo, suprimidas) ou sem vizinhos com valor
ficam de fora e são listadas no resultado.

Classes do LISA, como em Soares Filho et al. (2020): 0 não significante,
1 alto-alto, 2 baixo-baixo, 3 alto-baixo, 4 baixo-alto.
"""

import csv
import json
import logging
import math
import random
import time
import urllib.request

from .datasus import ErroDownload


URL_MALHA = ("https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR"
             "?formato=application/json&intrarregiao=microrregiao&qualidade=minima")
PERMUTACOES = 999
SEMENTE = 20261209
REVISAO_CACHE = 1
CLASSES = {0: "nao_significante", 1: "alto-alto", 2: "baixo-baixo",
           3: "alto-baixo", 4: "baixo-alto"}


def baixar_malha(timeout=300, tentativas=4, espera_base=5):
    """Baixa a malha de microrregiões do Brasil (TopoJSON) da API do IBGE."""
    ultimo_erro = None
    logging.getLogger("mosaico_sus.progresso").info("Baixando a malha do IBGE...")
    for tentativa in range(1, tentativas + 1):
        try:
            with urllib.request.urlopen(URL_MALHA, timeout=timeout) as resposta:
                return json.loads(resposta.read().decode("utf-8"))
        except Exception as erro:
            ultimo_erro = erro
            if tentativa < tentativas:
                time.sleep(espera_base * tentativa)
    raise ErroDownload("Falha ao baixar a malha do IBGE após %d tentativas: %s"
                       % (tentativas, ultimo_erro)) from ultimo_erro


def _arcos_da_geometria(geometria):
    """Índices (sem sinal) dos arcos de um Polygon ou MultiPolygon."""
    pilha, saida = [geometria.get("arcs", [])], set()
    while pilha:
        item = pilha.pop()
        if isinstance(item, list):
            pilha.extend(item)
        else:
            saida.add(item if item >= 0 else ~item)
    return saida


def _pontas(arco, quantizado):
    """Primeiro e último ponto de um arco (decodificando deltas se houver transform)."""
    primeiro = tuple(arco[0][:2])
    if not quantizado:
        return primeiro, tuple(arco[-1][:2])
    x, y = 0, 0
    for ponto in arco:
        x += ponto[0]
        y += ponto[1]
    return primeiro, (x, y)


def vizinhos_da_malha(topologia, contiguidade="rainha"):
    """Devolve {codarea: conjunto de vizinhos} a partir de um TopoJSON do IBGE."""
    if contiguidade not in ("rainha", "torre"):
        raise ValueError("contiguidade deve ser 'rainha' ou 'torre'")
    objetos = topologia.get("objects") or {}
    if not objetos:
        raise ValueError("TopoJSON sem objects")
    geometrias = []
    for objeto in objetos.values():
        geometrias.extend(objeto.get("geometries", []))
    arcos = topologia.get("arcs", [])
    quantizado = "transform" in topologia
    dono_arco, dono_ponto = {}, {}
    vizinhos = {}
    for geometria in geometrias:
        codigo = str(geometria.get("properties", {}).get("codarea", ""))
        if not codigo:
            continue
        vizinhos.setdefault(codigo, set())
        for indice in _arcos_da_geometria(geometria):
            if indice >= len(arcos):
                raise ValueError("a geometria %s usa o arco %d, mas a malha tem só %d arcos"
                                 % (codigo, indice, len(arcos)))
            dono_arco.setdefault(indice, set()).add(codigo)
            if contiguidade == "rainha":
                for ponto in _pontas(arcos[indice], quantizado):
                    dono_ponto.setdefault(ponto, set()).add(codigo)
    grupos = list(dono_arco.values()) + list(dono_ponto.values())
    for donos in grupos:
        for a in donos:
            vizinhos[a] |= donos - {a}
    return vizinhos


def vizinhos_microrregioes(pasta_cache=None, contiguidade="rainha"):
    """Vizinhança das microrregiões, com a malha guardada no cache."""
    from . import expectativa as exp

    cache = exp._pasta_cache(pasta_cache)
    agregado = exp._arquivo_agregado("IBGE_MALHA_MICRO_R%d" % REVISAO_CACHE, cache)
    dados = exp._ler_agregado(agregado)
    if dados is None:
        dados = {"versao": exp.VERSAO_AGREGADO, "topologia": baixar_malha()}
        exp._gravar_agregado(agregado, dados)
    return vizinhos_da_malha(dados["topologia"], contiguidade)


def _preparar(valores, vizinhos):
    """Mantém unidades com valor e com pelo menos um vizinho com valor."""
    com_valor = {str(k): float(v) for k, v in valores.items()
                 if v is not None and math.isfinite(float(v))}
    viz = {k: sorted(n for n in vizinhos.get(k, ()) if n in com_valor and n != k)
           for k in com_valor}
    unidades = sorted(k for k in com_valor if viz[k])
    usadas = set(unidades)
    viz = {k: [n for n in viz[k] if n in usadas] for k in unidades}
    # Uma unidade pode perder todos os vizinhos na segunda filtragem; repete até estabilizar.
    while any(not viz[k] for k in unidades):
        unidades = [k for k in unidades if viz[k]]
        usadas = set(unidades)
        viz = {k: [n for n in viz[k] if n in usadas] for k in unidades}
    excluidas = sorted(set(map(str, valores)) - set(unidades))
    if len(unidades) < 3:
        raise ValueError("menos de 3 unidades com valor e vizinhos")
    media = sum(com_valor[k] for k in unidades) / len(unidades)
    z = {k: com_valor[k] - media for k in unidades}
    if len({com_valor[k] for k in unidades}) == 1:
        # Valores idênticos: a variância é nula e a autocorrelação não está definida.
        # (Os desvios z podem sair como ruído de arredondamento, não como zeros exatos.)
        z = {k: 0.0 for k in unidades}
    return unidades, viz, z, excluidas


def _moran(unidades, viz, z):
    numerador = sum(z[i] * sum(z[j] for j in viz[i]) / len(viz[i]) for i in unidades)
    denominador = sum(z[i] ** 2 for i in unidades)
    return numerador / denominador if denominador else float("nan")


def moran_global(valores, vizinhos, permutacoes=PERMUTACOES, semente=SEMENTE):
    """Índice de Moran global com pesos padronizados na linha.

    Com pesos padronizados, S0 = n e I = soma_i z_i * média(z dos vizinhos)
    / soma_i z_i². Devolve I, o esperado -1/(n-1), o valor-p por permutação
    (unilateral, na direção do observado, como o esda) e as unidades usadas
    e excluídas.

    Se todas as unidades usadas têm o mesmo valor, a variância é nula e o
    índice não está definido: I e p_permutacao saem como NaN.
    """
    if not isinstance(permutacoes, int) or isinstance(permutacoes, bool) or permutacoes < 1:
        raise ValueError("permutacoes deve ser um inteiro positivo")
    unidades, viz, z, excluidas = _preparar(valores, vizinhos)
    n = len(unidades)
    if not any(z.values()):
        return {"I": float("nan"), "esperado": -1.0 / (n - 1), "p_permutacao": float("nan"),
                "permutacoes": permutacoes, "n": n, "excluidas": excluidas}
    observado = _moran(unidades, viz, z)
    rng = random.Random(semente)
    lista = [z[k] for k in unidades]
    maiores = 0
    for _ in range(permutacoes):
        rng.shuffle(lista)
        permutado = dict(zip(unidades, lista))
        if _moran(unidades, viz, permutado) >= observado:
            maiores += 1
    if permutacoes - maiores < maiores:
        maiores = permutacoes - maiores
    return {"I": observado, "esperado": -1.0 / (n - 1),
            "p_permutacao": (maiores + 1.0) / (permutacoes + 1.0),
            "permutacoes": permutacoes, "n": n, "excluidas": excluidas}


def lisa(valores, vizinhos, permutacoes=PERMUTACOES, semente=SEMENTE, alfa=0.05):
    """Moran local (LISA) por unidade, com permutação condicional.

    Ii = (z_i / m2) * média(z dos vizinhos), m2 = soma z² / (n - 1), como no esda. Cada linha traz
    codigo, valor, lag (média dos vizinhos, em desvios), I_local,
    p_permutacao, quadrante e classe (0 a 4, ver CLASSES), significante se
    p < alfa.

    Se todas as unidades usadas têm o mesmo valor, a variância é nula: I_local
    e p_permutacao saem como NaN, o quadrante como "indefinido" e a classe 0.
    """
    if not isinstance(permutacoes, int) or isinstance(permutacoes, bool) or permutacoes < 1:
        raise ValueError("permutacoes deve ser um inteiro positivo")
    if not isinstance(alfa, (int, float)) or not math.isfinite(alfa) or not 0 < alfa <= 1:
        raise ValueError("alfa deve estar no intervalo (0, 1]")
    unidades, viz, z, excluidas = _preparar(valores, vizinhos)
    n = len(unidades)
    if not any(z.values()):
        return [{"codigo": i, "valor": valores.get(i), "lag": 0.0, "I_local": float("nan"),
                 "p_permutacao": float("nan"), "quadrante": "indefinido", "classe": 0,
                 "classe_nome": CLASSES[0]} for i in unidades], excluidas
    m2 = sum(z[k] ** 2 for k in unidades) / (n - 1)
    rng = random.Random(semente)
    saida = []
    for i in unidades:
        lag = sum(z[j] for j in viz[i]) / len(viz[i])
        observado = z[i] * lag / m2 if m2 else float("nan")
        outros = [z[k] for k in unidades if k != i]
        k = len(viz[i])
        maiores = 0
        for _ in range(permutacoes):
            amostra = rng.sample(outros, k)
            if z[i] * (sum(amostra) / k) / m2 >= observado:
                maiores += 1
        if permutacoes - maiores < maiores:
            maiores = permutacoes - maiores
        p = (maiores + 1.0) / (permutacoes + 1.0)
        if z[i] > 0:
            quadrante = "alto-alto" if lag > 0 else "alto-baixo"
        else:
            quadrante = "baixo-baixo" if lag < 0 else "baixo-alto"
        classe = 0
        if p < alfa:
            classe = {"alto-alto": 1, "baixo-baixo": 2, "alto-baixo": 3, "baixo-alto": 4}[quadrante]
        saida.append({"codigo": i, "valor": valores[i] if i in valores else None,
                      "lag": lag, "I_local": observado, "p_permutacao": p,
                      "quadrante": quadrante, "classe": classe, "classe_nome": CLASSES[classe]})
    return saida, excluidas


def analisar_csv(entrada, campo, saida, pasta_cache=None, contiguidade="rainha",
                 permutacoes=PERMUTACOES, alfa=0.05):
    """Roda Moran global e LISA num CSV do Mosaico por microrregião.

    Analisa separadamente cada combinação de periodo e sexo (e de causa, se
    houver a coluna). Grava em saida uma linha por microrregião com o LISA e
    devolve a lista de resultados globais.
    """
    with open(entrada, newline="", encoding="utf-8") as arquivo:
        linhas = list(csv.DictReader(arquivo, delimiter=";"))
    if not linhas or campo not in linhas[0]:
        raise ValueError("o CSV não tem a coluna " + str(campo))
    if any(l.get("nivel") not in (None, "microrregiao") for l in linhas):
        raise ValueError("o CSV precisa ser do nível microrregiao (a análise espacial usa a "
                         "malha de microrregiões do IBGE; regiao_saude não é aceito)")
    vizinhos = vizinhos_microrregioes(pasta_cache, contiguidade)
    grupos = {}
    for l in linhas:
        chave = (l.get("periodo", ""), l.get("sexo", ""), l.get("causa", ""))
        texto = (l.get(campo) or "").strip()
        grupos.setdefault(chave, {})[l["codigo"]] = float(texto) if texto else None
    globais, locais = [], []
    for (periodo, sexo, causa), valores in sorted(grupos.items()):
        g = moran_global(valores, vizinhos, permutacoes=permutacoes)
        globais.append({"periodo": periodo, "sexo": sexo, "causa": causa, "campo": campo,
                        "I": g["I"], "esperado": g["esperado"],
                        "p_permutacao": g["p_permutacao"], "n": g["n"],
                        "excluidas": len(g["excluidas"])})
        resultado, _ = lisa(valores, vizinhos, permutacoes=permutacoes, alfa=alfa)
        for r in resultado:
            r.update({"periodo": periodo, "sexo": sexo, "causa": causa, "campo": campo})
            locais.append(r)
    campos = ["periodo", "sexo", "causa", "campo", "codigo", "valor", "lag", "I_local",
              "p_permutacao", "quadrante", "classe", "classe_nome"]
    with open(saida, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos, delimiter=";")
        escritor.writeheader()
        escritor.writerows(locais)
    return globais


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(
        description="Moran global e LISA por microrregião sobre um CSV do Mosaico SUS.")
    parser.add_argument("--entrada", required=True, help="CSV do Mosaico no nível microrregiao")
    parser.add_argument("--campo", required=True, help="Coluna analisada, por exemplo taxa_padronizada")
    parser.add_argument("--saida", required=True, help="CSV com o LISA de cada microrregião")
    parser.add_argument("--cache", default=None, help="Pasta de cache (malha do IBGE)")
    parser.add_argument("--contiguidade", choices=("rainha", "torre"), default="rainha")
    parser.add_argument("--permutacoes", type=int, default=PERMUTACOES)
    parser.add_argument("--atualizar", action="store_true",
                        help="Baixa a malha de novo, em vez de usar a do cache")
    args = parser.parse_args(argv)
    from .expectativa import atualizando

    with atualizando(args.atualizar):
        globais = analisar_csv(args.entrada, args.campo, args.saida, args.cache,
                               args.contiguidade, args.permutacoes)
    for g in globais:
        print("periodo %s sexo %s causa %s: I de Moran = %.4f (p = %.4f, n = %d)"
              % (g["periodo"], g["sexo"], g["causa"] or "-", g["I"], g["p_permutacao"], g["n"]))
    print("Arquivo gravado: " + args.saida)


if __name__ == "__main__":
    from .erros import executar

    executar(main)
