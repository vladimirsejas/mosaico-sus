"""Relatório de um território em Markdown, só com tabelas e avisos.

Reúne, para o último período pedido, a esperança de vida, a diferença para o
estado por grupo de causa, as mortes evitáveis, os anos potenciais de vida
perdidos e a qualidade do registro. A referência é o estado do território e,
quando se pedem várias UFs, também o conjunto delas. Resultado descritivo.
"""

import unicodedata

from .apvp import anos_potenciais_perdidos
from .decomposicao_territorial import GRUPOS, decomposicao_territorial
from .desvantagem import MINIMO_PERIODOS, desvantagem_persistente
from .evitaveis import grupos_da_faixa, mortes_evitaveis
from .expectativa import COD_UF, _anos, expectativa_de_vida
from .prematura import morte_prematura
from .qualidade import qualidade_do_registro
from .tendencias import MINIMO_ANOS, tendencias
from .territorio import _periodos_disponiveis

NIVEIS = ("municipio", "microrregiao", "regiao_saude", "uf")
SEXOS = {"0": "Ambos", "1": "Homens", "2": "Mulheres"}
ROTULOS_GRUPOS = {
    # Causas (decomposição e APVP).
    "total": "Todas as causas", "covid": "Covid-19", "infecciosas": "Infecciosas",
    "neoplasias": "Neoplasias (câncer)", "circulatorias": "Circulatórias",
    "respiratorias": "Respiratórias", "mal_definidas": "Mal definidas",
    "transporte": "Acidentes de transporte", "homicidios": "Homicídios",
    "outras_externas": "Outras causas externas",
    "outras": "Demais (inclui perinatais e malformações)",
    # Grupos da lista de causas evitáveis.
    "imunoprevencao": "Imunoprevenção", "gestacao": "Atenção na gestação",
    "parto": "Atenção no parto", "recem_nascido": "Atenção ao recém-nascido",
    "diagnostico_tratamento": "Diagnóstico e tratamento", "promocao": "Promoção da saúde",
    "nao_transmissiveis": "Doenças não transmissíveis", "maternas": "Maternas",
    "externas": "Causas externas",
}


def _num(valor, casas=1):
    if valor is None:
        return "—"
    return ("%.*f" % (casas, valor)).replace(".", ",")


def _pct(valor):
    return "—" if valor is None else _num(valor * 100) + "%"


def _tabela(cabecalho, linhas):
    partes = ["| " + " | ".join(cabecalho) + " |", "|" + "---|" * len(cabecalho)]
    partes += ["| " + " | ".join(str(c) for c in linha) + " |" for linha in linhas]
    return "\n".join(partes)


def _simples(texto):
    """Sem acentos e em minúsculas, para quem digita "Brasileia"."""
    decomposto = unicodedata.normalize("NFD", str(texto))
    return "".join(c for c in decomposto if not unicodedata.combining(c)).casefold()


def _achar(linhas, territorio, nivel):
    """Código do território a partir do código ou do nome."""
    alvo = _simples(str(territorio).strip())
    opcoes = {l["codigo"]: l.get("nome") for l in linhas}
    for codigo, nome in opcoes.items():
        # Nas regiões de saúde o código é "Nome - UF"; aceita-se também só o nome.
        nomes = (str(codigo), str(codigo).rsplit(" - ", 1)[0], str(nome or ""))
        if alvo in (_simples(n) for n in nomes):
            return codigo
    exemplos = ", ".join(sorted("%s (%s)" % (c, n) if n else str(c)
                                for c, n in opcoes.items())[:30])
    raise ValueError("território %r não encontrado no nível %s. Exemplos: %s"
                     % (territorio, nivel, exemplos))


def relatorio(ufs, anos, nivel, territorio, pasta_cache=None, periodos_incompletos="excluir"):
    """Devolve o texto Markdown do relatório de um território.

    territorio é o código ou o nome (nas UFs, o código ou a sigla). Usa o último período
    calculável dos anos pedidos.
    """
    if isinstance(ufs, str):
        ufs = [ufs]
    ufs = [str(uf).upper() for uf in ufs]
    if nivel not in NIVEIS:
        raise ValueError("o relatório aceita nivel municipio, microrregiao, regiao_saude ou uf")
    periodos, _ = _periodos_disponiveis(_anos(anos), True, periodos_incompletos)
    if not periodos:
        raise ValueError("os anos pedidos não completam nenhum período")
    periodo, anos_periodo = list(periodos.items())[-1]
    comum = {"pasta_cache": pasta_cache, "periodos_incompletos": periodos_incompletos}

    def e0(estados, nivel_, sexo):
        return expectativa_de_vida(estados, anos_periodo, nivel_, sexo, **comum)

    ambos = e0(ufs, nivel, "0")
    codigo = _achar(ambos, territorio, nivel)
    nome = next((l.get("nome") for l in ambos if l["codigo"] == codigo), None) or codigo

    # O estado do território é a UF pedida em cuja soma ele aparece.
    estado = ufs[0]
    if len(ufs) > 1:
        for uf in ufs:
            if any(l["codigo"] == codigo for l in e0([uf], nivel, "0")):
                estado = uf
                break
    # Colunas de comparação: (título, UFs, nível, código).
    colunas = [(nome, ufs, nivel, codigo)]
    if nivel != "uf":
        colunas.append((estado, [estado], "uf", COD_UF[estado]))
    if len(ufs) > 1:
        colunas.append(("Conjunto (%d UFs)" % len(ufs), ufs, "brasil", "BR"))
    titulos = [c[0] for c in colunas]

    def valores(funcao, **filtro):
        """Uma linha do indicador por coluna de comparação (None se não houver)."""
        saida = []
        for _titulo, estados, nivel_, codigo_ in colunas:
            linhas = funcao(estados, nivel_)
            saida.append(next((l for l in linhas if l["codigo"] == codigo_
                               and all(l[k] == v for k, v in filtro.items())), None))
        return saida

    def campo(linhas, chave):
        return [None if l is None else l.get(chave) for l in linhas]

    texto = ["# %s" % nome,
             "Período %s (anos %s). Dados: SIM e POPSVS/DATASUS."
             % (periodo, ", ".join(map(str, anos_periodo)))]

    tabela = []
    for sexo, rotulo in SEXOS.items():
        linhas = valores(lambda u, n: e0(u, n, sexo))
        celulas = []
        for l in linhas:
            if l is None or l.get("e0") is None:
                celulas.append("—")
            else:
                celulas.append("%s (%s a %s)%s" % (_num(l["e0"]), _num(l.get("e0_ic_inf")),
                                                   _num(l.get("e0_ic_sup")),
                                                   " — instável" if l.get("instavel") else ""))
        tabela.append([rotulo] + celulas)
    texto += ["## Esperança de vida ao nascer (anos, IC 95%)", _tabela(["Sexo"] + titulos, tabela)]

    if nivel != "uf":
        linhas = decomposicao_territorial([estado], anos_periodo, nivel, "0", **comum)
        linha = next((l for l in linhas if l["codigo"] == codigo), None)
        texto.append("## Diferença para %s por grupo de causa (anos, ambos os sexos)" % estado)
        if linha is None or linha["diferenca_e0"] is None:
            texto.append("Não calculável para este território.")
        else:
            partes = sorted(((g, linha["contrib_" + g]) for g in GRUPOS), key=lambda p: p[1])
            texto.append("Diferença total: %s. Valor negativo: a causa tira anos do território "
                         "em relação ao estado." % _num(linha["diferenca_e0"], 2))
            texto.append(_tabela(["Grupo de causa", "Anos"],
                                 [[ROTULOS_GRUPOS[g], _num(v, 2)] for g, v in partes]
                                 + [["sem alocação", _num(linha["residuo"], 2)]]))

    texto.append("## Mortes evitáveis (lista brasileira, ambos os sexos)")
    evit = {}

    def evitaveis(u, n):
        chave = (tuple(u), n)
        if chave not in evit:
            evit[chave] = mortes_evitaveis(u, anos_periodo, n, "0", **comum)
        return evit[chave]

    for faixa in ("0-4", "5-74"):
        linhas = valores(evitaveis, faixa=faixa)
        tabela = [["Óbitos evitáveis"] + campo(linhas, "evitaveis"),
                  ["Parte dos óbitos da faixa"] + [_pct(v) for v in campo(linhas, "prop_evitaveis")],
                  ["Taxa padronizada por 100 mil"]
                  + [_num(v) for v in campo(linhas, "taxa_padronizada_evitaveis")]]
        base = linhas[0] or {}
        ignorar = ("mal_definidas", "demais")
        for grupo in grupos_da_faixa(faixa):
            if grupo not in ignorar and base.get(grupo):
                tabela.append(["Óbitos: " + ROTULOS_GRUPOS[grupo]] + campo(linhas, grupo))
        texto += ["### %s anos" % faixa, _tabela(["Indicador"] + titulos, tabela)]

    perdas = {}

    def apvp(u, n):
        chave = (tuple(u), n)
        if chave not in perdas:
            perdas[chave] = anos_potenciais_perdidos(u, anos_periodo, n, "0", **comum)
        return perdas[chave]

    por_causa = {g: valores(apvp, causa=g) for g in ("total",) + GRUPOS}
    ordem = sorted(GRUPOS, key=lambda g: -((por_causa[g][0] or {}).get("apvp") or 0))
    texto += ["## Anos potenciais de vida perdidos antes dos 70 anos",
              "Taxa padronizada por mil habitantes com menos de 70 anos; causas na ordem do "
              "território.",
              _tabela(["Causa"] + titulos,
                      [[ROTULOS_GRUPOS[g]] + [_num(v, 2) for v in campo(por_causa[g], "taxa_padronizada_apvp")]
                       for g in ["total"] + ordem])]

    prematuras = {}

    def prematura(u, n):
        chave = (tuple(u), n)
        if chave not in prematuras:
            prematuras[chave] = morte_prematura(u, anos_periodo, n, "0", **comum)
        return prematuras[chave]

    tabela = []
    for causa, rotulo in (("todas", "Todas as causas"),
                          ("dcnt", "Quatro doenças crônicas (ODS 3.4.1)")):
        linhas = valores(prematura, causa=causa)
        celulas = []
        for l in linhas:
            if l is None or l["probabilidade"] is None:
                celulas.append("—")
            else:
                celulas.append("%s (%s a %s)" % (_pct(l["probabilidade"]),
                                                 _pct(l["probabilidade_ic_inf"]),
                                                 _pct(l["probabilidade_ic_sup"])))
        tabela.append([rotulo] + celulas)
    texto += ["## Chance de morrer entre os 30 e os 70 anos (IC 95%)",
              _tabela(["Causas"] + titulos, tabela)]

    serie_anos = sorted(a for lista in periodos.values() for a in lista)
    texto.append("## Tendência ano a ano (ambos os sexos)")
    if len(serie_anos) < MINIMO_ANOS:
        texto.append("Peça pelo menos %d anos (por exemplo, 2010-2024) para estimar."
                     % MINIMO_ANOS)
    else:
        series = {}

        def tendencia(u, n):
            chave = (tuple(u), n)
            if chave not in series:
                series[chave] = tendencias(u, serie_anos, n, "0", pasta_cache=pasta_cache)[1]
            return series[chave]

        tabela, notas = [], []
        for indicador, rotulo, casas in (("e0", "Esperança de vida (anos por ano)", 2),
                                         ("taxa_padronizada",
                                          "Mortalidade padronizada (% ao ano)", 1)):
            linhas = valores(tendencia, indicador=indicador)
            celulas = []
            for titulo, l in zip(titulos, linhas):
                if l is None or l["variacao_anual"] is None:
                    celulas.append("não estimada")
                    if l is not None:
                        notas.append("%s: %s." % (titulo, l["motivo"]))
                else:
                    celulas.append("%s (%s a %s), %s" % (
                        _num(l["variacao_anual"], casas), _num(l["ic_inf"], casas),
                        _num(l["ic_sup"], casas), l["classificacao"]))
            tabela.append([rotulo] + celulas)
        primeira = valores(tendencia, indicador="e0")[0]
        texto.append("Anos %d a %d, uma única reta (não é joinpoint)."
                     % (serie_anos[0], serie_anos[-1]))
        texto.append(_tabela(["Indicador"] + titulos, tabela))
        notas = list(dict.fromkeys(notas))
        if primeira is not None:
            notas.append("Avisos para %s: %s." % (nome, primeira["avisos"]))
        texto += notas

    if nivel == "municipio" and len(periodos) >= MINIMO_PERIODOS:
        linhas = desvantagem_persistente(
            ufs, [a for lista in periodos.values() for a in lista], "0", pasta_cache=pasta_cache)
        linha = next((l for l in linhas if l["codigo"] == codigo), None)
        texto.append("## Esperança de vida abaixo da do estado ao longo do tempo")
        if linha is None:
            texto.append("Sem dados para este município.")
        else:
            texto.append("Abaixo do estado em %d de %d períodos avaliados: %s."
                         % (linha["periodos_abaixo"], linha["periodos_avaliados"],
                            linha["situacao"]))

    qual = valores(lambda u, n: qualidade_do_registro(u, anos_periodo, n, "0", **comum))
    texto += ["## Qualidade do registro",
              _tabela(["Medida"] + titulos,
                      [["Causas mal definidas"]
                       + [_pct(v) for v in campo(qual, "prop_mal_definidas")],
                       ["Intenção indeterminada entre causas externas"]
                       + [_pct(v) for v in campo(qual, "prop_indeterminadas_externas")]]),
              "## Como ler",
              "Comparações entre territórios são descritivas e não mostram causa. Muitas causas "
              "mal definidas ou de intenção indeterminada distorcem a comparação por causa. "
              "Morte evitável é uma classificação de causas que o sistema de saúde poderia "
              "reduzir; não significa que cada morte teria sido evitada. "
              "Não há correção de sub-registro. “—” significa suprimido ou não calculável."]
    return "\n\n".join(texto) + "\n"
