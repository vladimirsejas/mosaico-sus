"""Agregação de indicadores por município, microrregião, UF e Brasil."""

from collections import defaultdict

from .idades import NG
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
SIMULACOES = 200
SEMENTE = 20261124
CAMPOS_CAUSA = (
    "e0_sem_causa", "ganho_e0", "e0_sem_causa_ic_inf", "e0_sem_causa_ic_sup",
    "ganho_e0_ic_inf", "ganho_e0_ic_sup",
)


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


def _periodos_disponiveis(anos, anual):
    if not anual:
        return {"periodo_total": ()}
    return {nome: tuple(a for a in lista if a in anos)
            for nome, lista in PERIODOS.items() if any(a in anos for a in lista)}


def _unidade(municipio, cadastro, nivel):
    if nivel == "municipio":
        return municipio
    item = cadastro.get(municipio, {})
    if nivel == "microrregiao":
        return item.get("micro") or None
    if nivel == "uf":
        return item.get("uf") or None
    return "BR"


def _juntar_sexos(dados):
    """Soma homens e mulheres sob o código de sexo '0' (ambos)."""
    junto = defaultdict(lambda: [0] * NG)
    for (ano, municipio, _sexo), valores in dados.items():
        _somar(junto[(ano, municipio, "0")], valores)
    return junto


def agregar(contagens, populacao, cadmun, nivel, contagens_causa=None, ambos_sexos=False):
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
    """
    if nivel not in ("municipio", "microrregiao", "uf", "brasil"):
        raise ValueError("nível territorial inválido")
    mortes, pessoas, anos, anual = _normalizar(contagens, populacao)
    if ambos_sexos:
        mortes, pessoas = _juntar_sexos(mortes), _juntar_sexos(pessoas)
    periodos = _periodos_disponiveis(anos, anual)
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
                "nivel": nivel, "codigo": unidade, "periodo": periodo, "sexo": sexo,
                "obitos": total_obitos, "pessoas_ano": sum(py),
                "instavel": total_obitos < LIMITE_INSTAVEL,
            }
            if contagens_causa is not None:
                linha["obitos_causa"] = sum(c_unidade[(unidade, sexo)])
            t = tabua_de_vida(d, py, sexo)
            if t is not None:
                linha.update(t)
                ic = intervalo_e0(d, py, sexo, simulacoes=SIMULACOES, semente=SEMENTE)
                if ic is not None:
                    linha["e0_ic_inf"] = ic["inferior"]
                    linha["e0_ic_sup"] = ic["superior"]
                if contagens_causa is not None:
                    sc = intervalo_causa(c_unidade[(unidade, sexo)], d, py, sexo,
                                         simulacoes=SIMULACOES, semente=SEMENTE)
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
            resultado.append(linha)
    return resultado
