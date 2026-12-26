"""Agregação de indicadores por município, microrregião, região de saúde, UF e Brasil."""

import warnings
from collections import defaultdict

from .idades import NG
from .plausibilidade import DIFERENCA_MAXIMA, LIMITE_HOMENS, LIMITE_MULHERES
from .regioes import avisar_sem_regiao, regiao_do_municipio
from .tabua import tabua_de_vida
from .incerteza import intervalo_causa, intervalo_e0

PERIODOS = {
    "2000-2004": (2000, 2001, 2002, 2003, 2004),
    "2005-2009": (2005, 2006, 2007, 2008, 2009),
    "2010-2014": (2010, 2011, 2012, 2013, 2014),
    "2015-2019": (2015, 2016, 2017, 2018, 2019),
    "2020-2021 pandemia": (2020, 2021),
    "2022-2024": (2022, 2023, 2024),
}
LIMITE_INSTAVEL = 100
# Intervalo de 95% de e0 mais largo que isto (em anos), ou sem intervalo, também
# marca a linha como instável. É uma convenção do pacote, não um padrão validado.
LARGURA_INSTAVEL = 5.0
SIMULACOES = 200
SEMENTE = 20261124
# Com menos de 20 simulações o intervalo não é calculado.
MINIMO_SIMULACOES = 20
PERIODOS_INCOMPLETOS = ("excluir", "incluir")
CAMPOS_CAUSA = (
    "e0_sem_causa", "ganho_e0", "e0_sem_causa_ic_inf", "e0_sem_causa_ic_sup",
    "ganho_e0_ic_inf", "ganho_e0_ic_sup",
)
CAMPOS_CENARIO = {campo: campo.replace("e0_sem_causa", "e0_cenario")
                  .replace("ganho_e0", "ganho_e0_cenario") for campo in CAMPOS_CAUSA}


def _somar(destino, origem):
    """Soma os grupos etários sem alterar a lista de origem."""
    for indice in range(NG):
        destino[indice] += origem[indice]


def _normalizar(contagens, populacao):
    """Converte chaves anuais e não anuais para uma forma interna comum."""
    mortes = defaultdict(lambda: [0] * NG)
    pessoas = defaultdict(lambda: [0.0] * NG)
    anos = set()
    anual = False
    for chave, valor in contagens.items():
        if len(chave) == 4:
            ano, municipio, sexo, grupo = chave
            anos.add(int(ano))
            anual = True
        else:
            municipio, sexo, grupo = chave
            ano = None
        mortes[(ano, str(municipio), str(sexo))][int(grupo)] += int(valor)
    for chave, valores in populacao.items():
        if len(chave) == 3:
            ano, municipio, sexo = chave
            anos.add(int(ano))
            anual = True
        else:
            municipio, sexo = chave
            ano = None
        _somar(pessoas[(ano, str(municipio), str(sexo))], valores)
    return mortes, pessoas, sorted(anos), anual


def validar_simulacoes(simulacoes):
    """Confere o número de simulações de Poisson e o devolve como int."""
    if isinstance(simulacoes, bool) or not isinstance(simulacoes, int):
        raise ValueError("simulacoes deve ser um número inteiro")
    if simulacoes < MINIMO_SIMULACOES:
        raise ValueError("simulacoes deve ser pelo menos %d (com menos, o intervalo "
                         "de 95%% não é calculado)" % MINIMO_SIMULACOES)
    return simulacoes


def validar_periodos_incompletos(valor):
    if valor not in PERIODOS_INCOMPLETOS:
        raise ValueError("periodos_incompletos deve ser 'excluir' (padrão) ou 'incluir'")
    return valor


def _periodos_disponiveis(anos, anual, periodos_incompletos="excluir"):
    """Devolve {nome: anos usados} e a lista dos períodos incompletos.

    Um período só é calculado quando todos os seus anos estão nos dados.
    Com periodos_incompletos="incluir", os períodos com parte dos anos
    também são calculados (comportamento anterior à versão 0.11.0).
    """
    if not anual:
        return {"periodo_total": ()}, []
    presentes = set(anos)
    disponiveis, incompletos = {}, []
    for nome, lista in PERIODOS.items():
        usados = tuple(a for a in lista if a in presentes)
        if not usados:
            continue
        if len(usados) == len(lista):
            disponiveis[nome] = usados
        else:
            incompletos.append((nome, usados))
            if periodos_incompletos == "incluir":
                disponiveis[nome] = usados
    return disponiveis, incompletos


def periodos_incompletos_dos_anos(anos):
    """Lista (período, anos presentes, anos faltantes) dos períodos incompletos.

    Útil para avisar o usuário antes ou depois do cálculo.
    """
    presentes = {int(a) for a in anos}
    saida = []
    for nome, lista in PERIODOS.items():
        usados = tuple(a for a in lista if a in presentes)
        if usados and len(usados) != len(lista):
            saida.append((nome, usados, tuple(a for a in lista if a not in presentes)))
    return saida


def _municipio_ignorado(municipio):
    """True para o código "município ignorado" de uma UF (ex.: 350000 em SP)."""
    return municipio.endswith("0000")


def _unidade(municipio, cadastro, nivel):
    """Território do município no nível pedido; None quando não se aplica.

    O CADMUN lista um "município ignorado" por UF. Ele não é um território,
    então não gera linha de município nem de microrregião; os óbitos com esse
    código continuam contados nos totais da UF e do Brasil.
    """
    if nivel in ("municipio", "microrregiao") and _municipio_ignorado(municipio):
        return None
    if nivel == "municipio":
        return municipio
    item = cadastro.get(municipio, {})
    if nivel == "microrregiao":
        return item.get("micro") or None
    if nivel == "regiao_saude":
        # Lista própria do pacote; "município ignorado" não está nela (o de DF, 530000, está).
        return regiao_do_municipio(municipio)
    if nivel == "uf":
        return item.get("uf") or None
    return "BR"


SIGLAS_UF = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
    "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
    "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
    "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF",
}


def _identificacao(nivel, unidade, cadastro):
    """Primeiras colunas de cada linha: nível, código e, quando se conhece, o nome.

    O nome vem do CADMUN nos municípios e é a sigla nas UFs. Nos outros níveis
    não há coluna nova (em regiao_saude o próprio código já é o nome).
    """
    colunas = {"nivel": nivel, "codigo": unidade}
    if nivel == "municipio":
        nome = cadastro.get(unidade, {}).get("nome")
    elif nivel == "uf":
        nome = SIGLAS_UF.get(unidade)
    else:
        nome = None
    if nome:
        colunas["nome"] = nome
    return colunas


def _juntar_sexos(dados):
    """Soma homens e mulheres sob o código de sexo '0' (ambos)."""
    junto = defaultdict(lambda: [0] * NG)
    for (ano, municipio, _sexo), valores in dados.items():
        _somar(junto[(ano, municipio, "0")], valores)
    return junto


def _esvaziar_implausiveis(linhas):
    """Apaga a esperança de vida que é ao mesmo tempo instável e implausível.

    Os limites são os de plausibilidade.py; a linha ganha
    suprimido_por="implausivel".
    """
    marcadas = set()
    pares = {}
    for i, l in enumerate(linhas):
        if l.get("e0") is None:
            continue
        sexo = l["sexo"]
        limite = {"1": LIMITE_HOMENS, "2": LIMITE_MULHERES}.get(
            sexo, (LIMITE_HOMENS + LIMITE_MULHERES) / 2)
        if l["e0"] > limite:
            marcadas.add(i)
        pares.setdefault((l["codigo"], l["periodo"]), {})[sexo] = i
    for par in pares.values():
        if "1" in par and "2" in par:
            diferenca = linhas[par["2"]]["e0"] - linhas[par["1"]]["e0"]
            if diferenca < 0 or diferenca > DIFERENCA_MAXIMA:
                marcadas.update((par["1"], par["2"]))
    for i in marcadas:
        l = linhas[i]
        if not l["instavel"]:
            continue
        for campo in ("e0", "e0_80", "e15", "e40", "e60", "e0_ic_inf", "e0_ic_sup",
                      "e0_cenario", "ganho_e0_cenario") + CAMPOS_CAUSA:
            if campo in l:
                l[campo] = None
        l["suprimido_por"] = "implausivel"
    return linhas


def agregar(contagens, populacao, cadmun, nivel, contagens_causa=None, ambos_sexos=False,
            periodos_incompletos="excluir", simulacoes=SIMULACOES, reducao=None):
    """Agrega óbitos e população por território e período e calcula indicadores.

    contagens aceita chaves (município, sexo, grupo) ou
    (ano, município, sexo, grupo). população aceita (município, sexo)
    ou (ano, município, sexo). O resultado é uma lista de dicionários.

    contagens_causa (opcional) tem o mesmo formato de contagens e traz só os
    óbitos de uma causa. Com ela, cada linha ganha obitos_causa, e0_sem_causa
    e ganho_e0 (e0 sem a causa menos e0 total), com intervalos de 95%. Os
    demais campos continuam sendo os do total, como sem esta opção.

    ambos_sexos=True soma óbitos e população dos dois sexos e devolve uma
    linha por território com sexo "0" (em vez de uma por sexo).

    Com dados anuais, um período de PERIODOS só é calculado quando todos os
    seus anos estão presentes (periodos_incompletos="excluir", o padrão); os
    períodos descartados geram um UserWarning. Com
    periodos_incompletos="incluir", períodos com parte dos anos também são
    calculados, mantendo o nome do período (comportamento anterior à 0.11.0),
    sem aviso: a escolha é explícita e cada linha traz periodo_completo.
    Em ambos os casos, linhas com dados anuais trazem anos_periodo (anos
    efetivamente somados) e periodo_completo.

    reducao (0 a 1, só com contagens_causa) troca a causa eliminada por um
    cenário de redução parcial; as colunas passam a ser reducao_percentual,
    e0_cenario e ganho_e0_cenario (com os intervalos).

    simulacoes é o número de sorteios de Poisson dos intervalos de 95%
    (padrão SIMULACOES = 200, com semente fixa SEMENTE).
    """
    if nivel not in ("municipio", "microrregiao", "regiao_saude", "uf", "brasil"):
        raise ValueError("nível territorial inválido")
    validar_periodos_incompletos(periodos_incompletos)
    simulacoes = validar_simulacoes(simulacoes)
    mortes, pessoas, anos, anual = _normalizar(contagens, populacao)
    if ambos_sexos:
        mortes, pessoas = _juntar_sexos(mortes), _juntar_sexos(pessoas)
    if nivel == "regiao_saude":
        por_municipio = defaultdict(int)
        for (_ano, municipio, _sexo), valores in mortes.items():
            por_municipio[municipio] += sum(valores)
        avisar_sem_regiao(nivel, set(por_municipio) | {chave[1] for chave in pessoas},
                          por_municipio)
    periodos, incompletos = _periodos_disponiveis(anos, anual, periodos_incompletos)
    if incompletos and periodos_incompletos == "excluir":
        descricao = "; ".join("%s (anos presentes: %s)" % (nome, ", ".join(map(str, usados)))
                              for nome, usados in incompletos)
        warnings.warn("períodos incompletos não calculados: " + descricao
                      + ". Use periodos_incompletos='incluir' para calculá-los "
                      "com os anos disponíveis.", UserWarning, stacklevel=2)
    if contagens_causa is not None:
        mortes_causa = _normalizar(contagens_causa, {})[0]
        if ambos_sexos:
            mortes_causa = _juntar_sexos(mortes_causa)
    resultado = []
    for periodo, anos_periodo in periodos.items():
        d_unidade = defaultdict(lambda: [0] * NG)
        p_unidade = defaultdict(lambda: [0.0] * NG)
        c_unidade = defaultdict(lambda: [0] * NG)
        unidades = set()
        chaves = set(mortes) | set(pessoas)
        for ano, municipio, sexo in chaves:
            if anual and ano not in anos_periodo:
                continue
            unidade = _unidade(municipio, cadmun, nivel)
            if unidade is None:
                continue
            unidades.add((unidade, sexo))
            _somar(d_unidade[(unidade, sexo)], mortes[(ano, municipio, sexo)])
            _somar(p_unidade[(unidade, sexo)], pessoas[(ano, municipio, sexo)])
            if contagens_causa is not None:
                _somar(c_unidade[(unidade, sexo)], mortes_causa[(ano, municipio, sexo)])
        if nivel == "brasil":
            unidades = {("BR", sexo) for _, sexo in unidades}
        for unidade, sexo in sorted(unidades):
            d = d_unidade[(unidade, sexo)]
            py = p_unidade[(unidade, sexo)]
            total_obitos = sum(d)
            linha = {
                **_identificacao(nivel, unidade, cadmun), "periodo": periodo, "sexo": sexo,
                "obitos": total_obitos, "pessoas_ano": sum(py),
                "instavel": total_obitos < LIMITE_INSTAVEL,
            }
            if anual:
                linha["anos_periodo"] = ",".join(str(a) for a in anos_periodo)
                linha["periodo_completo"] = len(anos_periodo) == len(PERIODOS[periodo])
            if contagens_causa is not None:
                linha["obitos_causa"] = sum(c_unidade[(unidade, sexo)])
            t = tabua_de_vida(d, py, sexo)
            if t is not None:
                linha.update(t)
                ic = intervalo_e0(d, py, sexo, simulacoes=simulacoes, semente=SEMENTE)
                if ic is not None:
                    linha["e0_ic_inf"] = ic["inferior"]
                    linha["e0_ic_sup"] = ic["superior"]
                    largura = (None if ic["superior"] is None
                               else ic["superior"] - ic["inferior"])
                    if largura is None or largura > LARGURA_INSTAVEL:
                        linha["instavel"] = True
                if contagens_causa is not None:
                    sc = intervalo_causa(c_unidade[(unidade, sexo)], d, py, sexo,
                                         simulacoes=simulacoes, semente=SEMENTE,
                                         reducao=1.0 if reducao is None else reducao)
                    for campo in CAMPOS_CAUSA:
                        linha[campo] = sc[campo] if sc is not None else None
            else:
                for campo in ("e0", "e0_80", "e15", "e40", "e60", "q0", "q1_4", "q15_60"):
                    linha[campo] = None
                linha["e0_ic_inf"] = None
                linha["e0_ic_sup"] = None
                if contagens_causa is not None:
                    for campo in CAMPOS_CAUSA:
                        linha[campo] = None
            if reducao is not None and contagens_causa is not None:
                # Redução parcial não é "sem a causa": as colunas mudam de nome.
                linha["reducao_percentual"] = round(100 * reducao, 6)
                for campo in CAMPOS_CAUSA:
                    linha[CAMPOS_CENARIO[campo]] = linha.pop(campo)
            resultado.append(linha)
    return resultado
