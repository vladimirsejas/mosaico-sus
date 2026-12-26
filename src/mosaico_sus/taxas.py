"""Taxas de mortalidade por causa, brutas e padronizadas por idade.

taxa_por_causa calcula, por território, período e sexo, a taxa bruta e a
taxa padronizada por idade pelo método direto (por 100 mil pessoas-ano),
com intervalo de 95%. É a medida usada nos estudos de mortalidade por
homicídio por microrregião (por exemplo, Soares Filho et al., 2020, Ciência
& Saúde Coletiva 25(8):3097-3105).

Intervalos: para a taxa bruta, limites exatos de Poisson (Garwood); para a
padronizada, o método de Dobson et al. (1991), que ajusta os limites de
Poisson da contagem total pela variância da taxa padronizada. Como no resto
do pacote, os intervalos são condicionais à população observada.

População padrão: por padrão, a população do Brasil em 2010 (POPSVS, ambos
os sexos, as mesmas 18 faixas etárias da tábua de vida), estimativa
ancorada no Censo 2010. Outra população padrão pode ser passada em
padrao= como lista de 18 pesos.

nivel aceita, além de "municipio", "microrregiao", "regiao_saude", "uf" e
"brasil", o nível
"porte": os municípios são agrupados pela população média no período, nas
classes definidas por limites_porte (padrão: até 50 mil, de 50 mil a 100
mil e acima de 100 mil habitantes, como em Soares Filho et al.).
"""

import math
import warnings
from numbers import Real

from .causas import filtrar_por_causa, validar_causa
from .datasus import CAMINHO_POP, CAMINHO_SIM
from .idades import NG
from .regioes import avisar_sem_regiao
from .privacidade import MINIMO_OBITOS, MINIMO_POPULACAO
from .territorio import (
    PERIODOS, _identificacao, _periodos_disponiveis, _unidade, validar_periodos_incompletos,
    _municipio_ignorado,
)

POR = 100000.0
Z_95 = 1.959963984540054
ANO_PADRAO = 2010
LIMITES_PORTE = (50000, 100000)
LIMITE_EXATO = 100


def _log_cdf_poisson(k, lam):
    """log P(X <= k) para X ~ Poisson(lam), somando termos em escala log."""
    termos = [i * math.log(lam) - lam - math.lgamma(i + 1) for i in range(k + 1)]
    maior = max(termos)
    return maior + math.log(sum(math.exp(t - maior) for t in termos))


def _bisseccao(funcao, baixo, alto, passos=200):
    for _ in range(passos):
        meio = (baixo + alto) / 2
        if funcao(meio):
            alto = meio
        else:
            baixo = meio
    return (baixo + alto) / 2


def _qui2_wh(p, gl):
    """Quantil da qui-quadrado pela aproximação de Wilson-Hilferty."""
    z = Z_95 if p > 0.5 else -Z_95
    return gl * (1 - 2 / (9 * gl) + z * math.sqrt(2 / (9 * gl))) ** 3


def limites_poisson(observado):
    """Limites de 95% de Garwood para uma contagem de Poisson.

    Exatos (por bissecção na distribuição de Poisson) até LIMITE_EXATO
    óbitos; acima disso, pela aproximação de Wilson-Hilferty, cujo erro já
    é desprezível nessa faixa.
    """
    o = int(observado)
    if o < 0:
        raise ValueError("contagem negativa")
    if o > LIMITE_EXATO:
        return _qui2_wh(0.025, 2 * o) / 2, _qui2_wh(0.975, 2 * o + 2) / 2
    alvo = math.log(0.025)
    superior = _bisseccao(lambda lam: _log_cdf_poisson(o, lam) <= alvo, 0.0, 10.0 * o + 20)
    if o == 0:
        return 0.0, superior
    inferior = _bisseccao(lambda lam: _log_cdf_poisson(o - 1, lam) <= math.log(0.975),
                          0.0, 10.0 * o + 20)
    return inferior, superior


def validar_pesos(pesos, faixas=NG):
    """Lista de pesos da população padrão: finitos, não negativos, com soma positiva."""
    lista = list(pesos)
    if (len(lista) != faixas
            or not all(isinstance(p, Real) and math.isfinite(p) and p >= 0 for p in lista)
            or sum(lista) <= 0):
        raise ValueError("população padrão inválida: informe %d pesos finitos, não negativos "
                         "e com soma maior que zero" % faixas)
    return lista


def padronizar(obitos, pessoas, pesos):
    """Taxa padronizada pelo método direto (por 100 mil) e intervalo de Dobson.

    obitos e pessoas são listas por faixa etária; pesos é a população padrão
    (qualquer escala). Devolve (taxa, inferior, superior). Se uma faixa com
    peso não tem pessoas-ano, a taxa dela não existe e o resultado é
    (None, None, None), nunca zero. inferior e superior são None sem óbitos
    observáveis na fórmula de Dobson (variância zero).
    """
    pesos = validar_pesos(pesos, len(obitos))
    if any(p > 0 and not pessoas[g] > 0 for g, p in enumerate(pesos)):
        return None, None, None
    total_peso = float(sum(pesos))
    w = [p / total_peso for p in pesos]
    taxa, variancia = 0.0, 0.0
    for g in range(len(obitos)):
        if pessoas[g] > 0:
            taxa += w[g] * obitos[g] / pessoas[g]
            variancia += (w[g] / pessoas[g]) ** 2 * obitos[g]
    o = sum(obitos)
    if o == 0 or variancia == 0:
        return taxa * POR, None, None
    inf_o, sup_o = limites_poisson(o)
    fator = math.sqrt(variancia / o)
    return (taxa * POR, max(0.0, taxa + fator * (inf_o - o)) * POR,
            (taxa + fator * (sup_o - o)) * POR)


def _classe_porte(habitantes, limites):
    anterior = 0
    for limite in limites:
        if habitantes <= limite:
            return "%d-%d" % (anterior, limite)
        anterior = limite
    return "mais_de_%d" % anterior


def populacao_padrao(pasta_cache=None, ano=ANO_PADRAO):
    """Pesos da população padrão: Brasil no ano dado (POPSVS, ambos os sexos)."""
    from . import expectativa as exp

    cache = exp._pasta_cache(pasta_cache)
    pesos = [0.0] * NG
    for grupos in exp._populacao_do_ano(CAMINHO_POP % (ano % 100), cache).values():
        for g in range(NG):
            pesos[g] += grupos[g]
    return pesos


def taxa_por_causa(ufs, anos, nivel, causa, sexo=None, pasta_cache=None,
                   periodos_incompletos="excluir", padrao=None, limites_porte=LIMITES_PORTE):
    """Taxa bruta e padronizada por idade de uma causa, por território, período e sexo.

    causa aceita os mesmos valores de expectativa_de_vida (por exemplo
    "homicidios", "suicidios", "transporte" ou "I00-I99"). sexo: "1", "2",
    "0" (ambos somados) ou None (uma linha por sexo). Cada linha traz
    obitos_causa, obitos (todas as causas), pessoas_ano, taxa_bruta e
    taxa_padronizada por 100 mil, com _ic_inf e _ic_sup. Linhas com menos de
    privacidade.MINIMO_OBITOS óbitos totais ou MINIMO_POPULACAO pessoas-ano
    ficam com as taxas em None e suprimido_por preenchido.
    """
    from . import expectativa as exp

    if isinstance(ufs, str):
        ufs = [ufs]
    ufs = [str(uf).upper() for uf in ufs]
    desconhecidas = [uf for uf in ufs if uf not in exp.COD_UF]
    if desconhecidas:
        raise ValueError("UF inválida: " + ", ".join(desconhecidas))
    if nivel not in ("municipio", "microrregiao", "regiao_saude", "uf", "brasil", "porte"):
        raise ValueError("nível territorial inválido")
    if sexo not in (None, "1", "2", "0"):
        raise ValueError("sexo deve ser None, '1', '2' ou '0' (ambos os sexos somados)")
    if causa is None:
        raise ValueError("informe a causa (por exemplo 'homicidios')")
    validar_causa(causa)
    validar_periodos_incompletos(periodos_incompletos)
    limites = tuple(sorted(int(x) for x in limites_porte))
    lista_anos = exp._anos(anos)
    if not lista_anos or any(a < 1996 or a > 2100 for a in lista_anos):
        raise ValueError("faixa de anos inválida (o SIM com CID-10 começa em 1996)")
    cache = exp._pasta_cache(pasta_cache)
    pesos = validar_pesos(padrao if padrao is not None else populacao_padrao(cache))
    cadastro = exp._cadastro(cache)
    codigos_uf = {exp.COD_UF[uf] for uf in ufs}
    municipios = {m for m, item in cadastro.items() if item.get("uf") in codigos_uf}
    periodos, incompletos = _periodos_disponiveis(lista_anos, True, periodos_incompletos)
    if incompletos and periodos_incompletos == "excluir":
        warnings.warn("períodos incompletos não calculados: "
                      + "; ".join(nome for nome, _ in incompletos)
                      + ". Peça todos os anos do período ou use periodos_incompletos='incluir'.",
                      UserWarning, stacklevel=2)

    def _sx(s):
        return "0" if sexo == "0" else s

    linhas = []
    for periodo, anos_periodo in periodos.items():
        # Somas por município primeiro; o nível "porte" depende da população do município.
        pop_mun, obt_mun, cau_mun = {}, {}, {}
        for ano in anos_periodo:
            for (m, s), grupos in exp._populacao_do_ano(CAMINHO_POP % (ano % 100), cache).items():
                if m in municipios and (sexo in (None, "0") or s == sexo):
                    destino = pop_mun.setdefault((m, _sx(s)), [0.0] * NG)
                    for g in range(NG):
                        destino[g] += grupos[g]
            for uf in ufs:
                contagens, _ign, tem_causa = exp._contagens_sim(CAMINHO_SIM % (uf, ano), cache)
                if not tem_causa:
                    raise ValueError("DBF do SIM sem o campo CAUSABAS")
                for (m, s, g, _c), n in contagens.items():
                    if m in municipios and (sexo in (None, "0") or s == sexo):
                        obt_mun.setdefault((m, _sx(s)), [0] * NG)[g] += n
                for (m, s, g), n in filtrar_por_causa(contagens, causa).items():
                    if m in municipios and (sexo in (None, "0") or s == sexo):
                        cau_mun.setdefault((m, _sx(s)), [0] * NG)[g] += n
        habitantes = {}
        for (m, _s), grupos in pop_mun.items():
            habitantes[m] = habitantes.get(m, 0.0) + sum(grupos) / len(anos_periodo)
        obitos_mun = {}
        for (m, _s), grupos in obt_mun.items():
            obitos_mun[m] = obitos_mun.get(m, 0) + sum(grupos)
        avisar_sem_regiao(nivel, set(habitantes) | set(obitos_mun), obitos_mun)
        soma = {}
        for chave in set(pop_mun) | set(obt_mun):
            m, s = chave
            if nivel == "porte":
                if _municipio_ignorado(m):
                    continue  # sem população: não pertence a nenhum porte
                unidade = _classe_porte(habitantes.get(m, 0.0), limites)
            else:
                unidade = _unidade(m, cadastro, nivel)
            if unidade is None:
                continue
            destino = soma.setdefault((unidade, s), [[0.0] * NG, [0] * NG, [0] * NG])
            for g in range(NG):
                destino[0][g] += pop_mun.get(chave, [0.0] * NG)[g]
                destino[1][g] += obt_mun.get(chave, [0] * NG)[g]
                destino[2][g] += cau_mun.get(chave, [0] * NG)[g]
        for (unidade, s), (pessoas, obitos, causa_g) in sorted(soma.items()):
            linha = {**_identificacao(nivel, unidade, cadastro), "periodo": periodo, "sexo": s,
                     "anos_periodo": ",".join(str(a) for a in anos_periodo),
                     "periodo_completo": len(anos_periodo) == len(PERIODOS[periodo]),
                     "causa": causa, "obitos_causa": sum(causa_g), "obitos": sum(obitos),
                     "pessoas_ano": sum(pessoas)}
            motivos = []
            if linha["obitos"] < MINIMO_OBITOS:
                motivos.append("obitos")
            if linha["pessoas_ano"] < MINIMO_POPULACAO:
                motivos.append("populacao")
            campos = ("taxa_bruta", "taxa_bruta_ic_inf", "taxa_bruta_ic_sup",
                      "taxa_padronizada", "taxa_padronizada_ic_inf", "taxa_padronizada_ic_sup")
            if motivos:
                linha.update(dict.fromkeys(campos))
            else:
                o, py = linha["obitos_causa"], linha["pessoas_ano"]
                inf_o, sup_o = limites_poisson(o)
                linha["taxa_bruta"] = o / py * POR
                linha["taxa_bruta_ic_inf"] = inf_o / py * POR
                linha["taxa_bruta_ic_sup"] = sup_o / py * POR
                tp, ti, ts = padronizar(causa_g, pessoas, pesos)
                linha["taxa_padronizada"] = tp
                linha["taxa_padronizada_ic_inf"] = ti
                linha["taxa_padronizada_ic_sup"] = ts
            linha["suprimido_por"] = "+".join(motivos)
            linhas.append(linha)
    return linhas
