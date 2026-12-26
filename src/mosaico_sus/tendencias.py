"""Tendência anual da esperança de vida e das taxas de mortalidade.

Para cada território e sexo, monta a série ano a ano e ajusta uma reta por
mínimos quadrados: a esperança de vida ao nascer contra o ano (anos ganhos
por ano) e o logaritmo da taxa padronizada contra o ano (variação percentual
anual, 100 * (exp(b) - 1)). Intervalos de 95% pela t de Student com n - 2
graus de liberdade. É uma única reta: não é joinpoint e não procura mudanças
de tendência.

O intervalo vem só da dispersão dos anos em torno da reta. Supõe anos
independentes; com autocorrelação tende a ficar estreito demais.
"""

from math import exp, log, sqrt

from .causas import causa_no_intervalo, intervalos_da_causa, prefixo_da_causa, validar_causa
from .idades import NG
from .privacidade import MINIMO_OBITOS, MINIMO_POPULACAO
from .tabua import tabua_de_vida
from .taxas import padronizar, populacao_padrao
from .territorio_causas import somar_por_territorio

MINIMO_ANOS = 5
# Abaixo desta média anual de óbitos a série oscila muito pelo acaso.
OBITOS_INSTAVEL = 300
# Quantil 97,5% da t de Student por graus de liberdade (1 a 30).
T_975 = (12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
         2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
         2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042)


def reta(anos, valores):
    """Inclinação da reta de mínimos quadrados e seu intervalo de 95%.

    Devolve (inclinacao, inferior, superior). Precisa de 3 pontos ou mais.
    """
    n = len(anos)
    if n < 3 or n != len(valores):
        raise ValueError("a reta precisa de pelo menos 3 anos")
    mx, my = sum(anos) / n, sum(valores) / n
    sxx = sum((x - mx) ** 2 for x in anos)
    b = sum((x - mx) * (y - my) for x, y in zip(anos, valores)) / sxx
    sqr = sum((y - my - b * (x - mx)) ** 2 for x, y in zip(anos, valores))
    erro = sqrt(sqr / (n - 2) / sxx)
    t = T_975[n - 3] if n - 2 <= len(T_975) else 1.96
    return b, b - t * erro, b + t * erro


def classificar(inferior, superior):
    if inferior > 0:
        return "subindo"
    if superior < 0:
        return "caindo"
    return "sem tendência distinguível"


def estimar(anos, valores, logaritmo):
    """Variação anual de uma série, ou o motivo para não estimar.

    Com logaritmo=True devolve a variação percentual anual. valores None são
    anos suprimidos ou não calculáveis.
    """
    vazio = dict.fromkeys(("variacao_anual", "ic_inf", "ic_sup"))
    vazio["classificacao"] = "não estimada"
    suprimidos = [a for a, v in zip(anos, valores) if v is None]
    if len(anos) < MINIMO_ANOS:
        return dict(vazio, motivo="menos de %d anos na série" % MINIMO_ANOS)
    if suprimidos:
        return dict(vazio, motivo="ano suprimido ou não calculável (poucos óbitos ou pouca "
                                  "população): %s" % ", ".join(map(str, suprimidos)))
    if logaritmo:
        zeros = [a for a, v in zip(anos, valores) if v <= 0]
        if zeros:
            return dict(vazio, motivo="taxa zero em %s: não existe logaritmo de zero"
                                      % ", ".join(map(str, zeros)))
        b, inferior, superior = reta(anos, [log(v) for v in valores])
        b, inferior, superior = (100 * (exp(x) - 1) for x in (b, inferior, superior))
    else:
        b, inferior, superior = reta(anos, valores)
    return {"variacao_anual": b, "ic_inf": inferior, "ic_sup": superior,
            "classificacao": classificar(inferior, superior), "motivo": ""}


def _da_causa(codigo, causa):
    if causa is None:
        return True
    prefixo = prefixo_da_causa(causa)
    if prefixo is not None:
        return str(codigo).upper().startswith(prefixo)
    return any(causa_no_intervalo(codigo, i) for i in intervalos_da_causa(causa))


def tendencias(ufs, anos, nivel, sexo=None, pasta_cache=None, causa=None, padrao=None):
    """Devolve (serie, tendencias) por território e sexo.

    serie tem uma linha por ano com e0 e taxa padronizada por 100 mil (de
    todas as causas ou da causa pedida); anos com menos de MINIMO_OBITOS
    óbitos (todas as causas) ou MINIMO_POPULACAO habitantes ficam sem valor.
    tendencias tem uma linha para "e0" (anos por ano) e uma para
    "taxa_padronizada" (% ao ano).
    """
    if causa is not None:
        validar_causa(causa)
    somas = somar_por_territorio(ufs, anos, nivel, sexo, pasta_cache, por_ano=True)
    pesos = list(padrao) if padrao is not None else populacao_padrao(pasta_cache)
    serie, grupos = [], {}
    for colunas, pessoas, causas in somas:
        obitos, da_causa = [0] * NG, [0] * NG
        for codigo, contagem in causas.items():
            entra = _da_causa(codigo, causa)
            for i in range(NG):
                obitos[i] += contagem[i]
                if entra:
                    da_causa[i] += contagem[i]
        base = {k: v for k, v in colunas.items()
                if k not in ("periodo", "anos_periodo", "periodo_completo")}
        linha = dict(base, ano=int(colunas["periodo"]), causa=causa or "todas",
                     obitos=sum(obitos), obitos_causa=sum(da_causa), pessoas_ano=sum(pessoas),
                     e0=None, taxa_padronizada=None, suprimido_por="")
        motivos = []
        if linha["obitos"] < MINIMO_OBITOS:
            motivos.append("obitos")
        if linha["pessoas_ano"] < MINIMO_POPULACAO:
            motivos.append("populacao")
        if motivos:
            linha["suprimido_por"] = "+".join(motivos)
        else:
            tabua = tabua_de_vida(obitos, pessoas, linha["sexo"])
            linha["e0"] = tabua["e0"] if tabua else None
            linha["taxa_padronizada"] = padronizar(da_causa, pessoas, pesos)[0]
        serie.append(linha)
        grupos.setdefault((linha["codigo"], linha["sexo"]), []).append(linha)

    resultado = []
    for (_codigo, _sexo), linhas in sorted(grupos.items()):
        linhas.sort(key=lambda l: l["ano"])
        lista = [l["ano"] for l in linhas]
        base = {k: linhas[0][k] for k in ("nivel", "codigo", "nome", "sexo") if k in linhas[0]}
        avisos = ["o intervalo supõe anos independentes (autocorrelação o estreita)"]
        if any(a in (2020, 2021) for a in lista):
            avisos.append("inclui 2020-2021, anos da pandemia de covid-19")
        media = sum(l["obitos"] for l in linhas) / len(linhas)
        if media < OBITOS_INSTAVEL:
            avisos.append("território pequeno (média de %d óbitos por ano): série instável" % media)
        for indicador, unidade, logaritmo in (("e0", "anos por ano", False),
                                              ("taxa_padronizada", "% ao ano", True)):
            saida = dict(base, indicador=indicador,
                         causa="todas" if indicador == "e0" else causa or "todas",
                         ano_inicial=lista[0], ano_final=lista[-1], n_anos=len(lista),
                         unidade=unidade)
            saida.update(estimar(lista, [l[indicador] for l in linhas], logaritmo))
            saida["avisos"] = "; ".join(avisos)
            resultado.append(saida)
    return serie, resultado
