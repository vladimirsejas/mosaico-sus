"""Ficha de uma Região de Saúde em Markdown, em linguagem simples.

Cada item traz o número, a comparação com o estado, quanto dá para confiar e
uma pergunta a investigar. O resultado é descritivo: não mostra causa nem
avalia hospital ou prefeitura.
"""

import csv
from collections import defaultdict

from .censo import _chave, baixar_sidra
from .datasus import CAMINHO_SIM
from .decomposicao_territorial import GRUPOS, decomposicao_territorial
from .evitaveis import mortes_evitaveis
from .expectativa import COD_UF, _anos, expectativa_de_vida
from .perfil import FAIXAS
from .qualidade import qualidade_do_registro
from .regioes import regiao_do_municipio, regioes_de_saude
from .relatorio import ROTULOS_GRUPOS, _achar, _num, _pct, _tabela
from .territorio import _periodos_disponiveis

# Convenções do pacote.
MINIMO_PREENCHIMENTO = 0.80  # um campo só aparece com ao menos 80% preenchido
MINIMO_CELULA = 5            # contagens de 1 a 4 não são mostradas
MINIMO_BASE = 20             # sem proporção com menos de 20 óbitos na base
MINIMO_OBITOS_TAXA = 20      # sem taxa por cor ou raça com menos de 20 óbitos
# Regra de "O que chama atenção" (documentada no README).
MAXIMO_DESTAQUES = 5
DIFERENCA_MINIMA = 5.0       # pontos percentuais
DIFERENCA_MINIMA_DOBRO = 2.0 # pontos, quando um valor é o dobro do outro ou mais

GLOSSARIO = (
    ("Causa mal definida", "a declaração de óbito não diz de que doença ou lesão a pessoa "
                           "morreu."),
    ("Intervalo de 95%", "a faixa em que o número provavelmente está, considerando o acaso; "
                         "quanto mais larga, menos certeza."),
    ("Taxa padronizada", "taxa ajustada pela idade, para comparar um lugar de população mais "
                         "velha com um de população mais nova."),
    ("APAC", "autorização do SUS para um tratamento, em geral de um mês; uma mesma pessoa pode "
             "ter várias."),
)

CORES = {"1": "Branca", "2": "Preta", "3": "Amarela", "4": "Parda", "5": "Indígena"}
ESCOLARIDADE = (("Até o fundamental I", "01"), ("Fundamental II", "2"), ("Médio", "3"),
                ("Superior (completo ou não)", "45"), ("Não informada", ""))
LOCAIS = (("Hospital", "1"), ("Outro serviço de saúde", "2"), ("Domicílio", "3"),
          ("Via pública", "4"), ("Outro lugar", "5"), ("Aldeia indígena", "6"))
CIRCUNSTANCIAS = (("Acidente", "1"), ("Suicídio", "2"), ("Homicídio", "3"), ("Outra", "4"))
NOMES_CAMPOS = (("LOCOCOR", "Local da morte"), ("CODMUNOCOR", "Município da morte"),
                ("ASSISTMED", "Assistência médica"), ("RACACOR", "Cor ou raça"),
                ("ESC2010", "Escolaridade (15 anos ou mais)"),
                ("CIRCOBITO", "Circunstância (causas externas)"),
                ("ACIDTRAB", "Acidente de trabalho (causas externas)"),
                ("OBITOGRAV", "Morte na gravidez (mulheres de 10 a 49)"),
                ("OBITOPUERP", "Morte no puerpério (mulheres de 10 a 49)"))

# Censo 2022, SIDRA 9606: cor ou raça (classificação 86) e idade (287).
ANOS_PERTO_DO_CENSO = (2022, 2023)
CORES_SIDRA = {"2776": "1", "2777": "2", "2778": "3", "2779": "4", "2780": "5"}
IDADES_SIDRA = {
    "0-14": (93070, 93084, 93085), "15-29": (93086, 93087, 93088),
    "30-44": (93089, 93090, 93091), "45-59": (93092, 93093, 93094),
    "60-74": (93095, 93096, 93097), "75+": (93098, 49108, 49109, 60040, 60041, 6653),
}
CONSULTA_COR = "/t/9606/n6/in%%20n3%%20%s/v/93/p/2022/c86/%s/c2/6794/c287/%s"

# Temas do arquivo gravado pelo territorio-sus (--dados-hospitais).
TEMAS = (
    ("internacoes", "Internações: onde os moradores são atendidos",
     "Conta internações do SUS em hospitais dos estados baixados, não pessoas.",
     "Para quais atendimentos as pessoas saem da região, e isso é o combinado na rede?"),
    ("leitos", "Leitos hospitalares (CNES)",
     "Cadastro declarado pelos estabelecimentos; leito cadastrado pode não estar em uso. "
     "Sair da região mesmo havendo leito pode ter outras razões.",
     "Os leitos cadastrados existem, funcionam e recebem os moradores da região?"),
    ("cuidado", "Internações por grupo de doença (SIH)",
     "Só descrição. Casos graves costumam ser transferidos, o que muda tempo, UTI e óbito "
     "de um lugar para outro.",
     "O que explica as diferenças: gravidade, transferências, registro ou acesso?"),
    ("cancer", "Quimioterapia e radioterapia (SIA)",
     "Conta procedimentos registrados no SUS pelo município de moradia informado.",
     "O deslocamento para tratar câncer é viável para quem mora aqui?"),
)


def _censo_cor(uf, cache):
    """{(município, faixa, cor): pessoas} do Censo 2022 para uma UF."""
    from . import expectativa as exp

    agregado = exp._arquivo_agregado("SIDRA_COR_2022_%s" % uf, cache)
    dados = exp._ler_agregado(agregado)
    if dados is None:
        faixa_de = {str(i): f for f, ids in IDADES_SIDRA.items() for i in ids}
        linhas = baixar_sidra(CONSULTA_COR % (
            COD_UF[uf], ",".join(CORES_SIDRA), ",".join(faixa_de)))
        k_mun = _chave(linhas[0], "Município (Código)")
        k_cor = _chave(linhas[0], "Cor ou raça (Código)")
        k_idade = _chave(linhas[0], "Idade (Código)")
        soma = defaultdict(int)
        for linha in linhas[1:]:
            valor = str(linha["V"]).strip()
            if valor.isdigit():
                soma[(str(linha[k_mun])[:6], faixa_de[str(linha[k_idade])],
                      CORES_SIDRA[str(linha[k_cor])])] += int(valor)
        dados = {"versao": exp.VERSAO_AGREGADO,
                 "cor": [list(k) + [n] for k, n in sorted(soma.items())]}
        exp._gravar_agregado(agregado, dados)
    return {(m, f, c): n for m, f, c, n in dados["cor"]}


def _perfil(uf, anos, cache):
    """Somas da ficha de uma UF nos anos pedidos, e os campos presentes em todos."""
    from . import expectativa as exp

    somas, presentes = defaultdict(int), None
    for ano in anos:
        parte, campos = exp._perfil_sim(CAMINHO_SIM % (uf, ano), cache)
        for chave, n in parte.items():
            somas[chave] += n
        presentes = set(campos) if presentes is None else presentes & set(campos)
    return somas, presentes or set()


def _recortar(somas, municipios):
    """{campo: {(município, estrato, valor): óbitos}} só com esses municípios."""
    saida = defaultdict(dict)
    for (municipio, campo, estrato, valor), n in somas.items():
        if municipio in municipios:
            saida[campo][(municipio, estrato, valor)] = n
    return saida


def _por_valor(campo, filtro=lambda estrato: True):
    soma = defaultdict(int)
    for (_m, estrato, valor), n in campo.items():
        if filtro(estrato):
            soma[valor] += n
    return soma


def preenchimento(campo):
    """Fração preenchida e base de um campo; (None, 0) sem óbitos na base."""
    soma = _por_valor(campo)
    base = sum(soma.values())
    return (None, 0) if not base else (1 - soma.get("", 0) / base, base)


def _contagem(n):
    return "menos de %d" % MINIMO_CELULA if 0 < n < MINIMO_CELULA else str(n)


def distribuicao(contagens):
    """Proporções de uma distribuição, sem células pequenas.

    contagens: lista de óbitos por categoria. Devolve a lista de proporções,
    com None nas células de 1 a 4; se só uma ficasse escondida, a segunda menor
    também é escondida, para não ser obtida por subtração.
    """
    total = sum(contagens)
    if total < MINIMO_BASE:
        return [None] * len(contagens)
    ocultas = {i for i, n in enumerate(contagens) if 0 < n < MINIMO_CELULA}
    if len(ocultas) == 1:
        demais = [(n, i) for i, n in enumerate(contagens) if n > 0 and i not in ocultas]
        if demais:
            ocultas.add(min(demais)[1])
    return [None if i in ocultas else n / total for i, n in enumerate(contagens)]


def _item(titulo, tabela, confianca, pergunta):
    return ["### " + titulo, tabela, "**Quanto dá para confiar:** " + confianca,
            "**Pergunta a investigar:** " + pergunta]


def _confianca_campo(campos, territorios):
    partes = []
    for nome, recorte in territorios:
        fracao, base = preenchimento(recorte.get(campos, {}))
        partes.append("%s: %s preenchido em %d óbitos"
                      % (nome, "sem dado" if fracao is None else _pct(fracao), base))
    return "; ".join(partes) + ". Abaixo de 80% o número não é mostrado."


def _visivel(recorte, campo, presentes):
    fracao, _ = preenchimento(recorte.get(campo, {}))
    return campo in presentes and fracao is not None and fracao >= MINIMO_PREENCHIMENTO


def _tabela_distribuicao(categorias, campo, territorios, presentes, filtro=lambda e: True,
                         com_ignorado=False):
    colunas = []
    for _nome, recorte in territorios:
        if not _visivel(recorte, campo, presentes):
            colunas.append(["não mostrado"] * len(categorias))
            continue
        soma = _por_valor(recorte[campo], filtro)
        contagens = [sum(n for valor, n in soma.items()
                         if (valor == "" if not codigos else valor and valor in codigos))
                     for _rotulo, codigos in categorias]
        colunas.append([_pct(p) for p in distribuicao(contagens)])
    return _tabela(["Categoria"] + [t[0] for t in territorios],
                   [[rotulo] + [c[i] for c in colunas]
                    for i, (rotulo, _codigos) in enumerate(categorias)])


def _numero_de_percentual(texto):
    """68,2% (seguido ou não de mais texto) vira 68.2; outro texto, None."""
    antes, sinal, _resto = str(texto).partition("%")
    if not sinal:
        return None
    try:
        return float(antes.replace(",", "."))
    except ValueError:
        return None


def chama_atencao(uf, expectativa, mal_definidas, percentuais):
    """Até 5 frases, por regra fixa, comparando a região com o estado.

    expectativa: (linha da região, linha do estado) da e0 de ambos os sexos.
    mal_definidas: (proporção na região, no estado), de 0 a 1.
    percentuais: [(descrição, região, estado)] em pontos percentuais; None
    quando o número não é mostrado na ficha.

    Ordem: expectativa de vida, se os intervalos de 95% não se cruzam; causas
    mal definidas; depois os demais, da maior diferença para a menor. Um
    percentual entra com 5 pontos ou mais de diferença, ou quando um valor é o
    dobro do outro ou mais e a diferença é de ao menos 2 pontos.
    """
    def passa(a, b):
        diferenca = abs(a - b)
        return diferenca >= DIFERENCA_MINIMA or (
            diferenca >= DIFERENCA_MINIMA_DOBRO and max(a, b) >= 2 * min(a, b))

    def frase(descricao, a, b):
        return "%s: %s%% na região e %s%% em %s (%s na região)." % (
            descricao, _num(a), _num(b), uf, "mais" if a > b else "menos")

    frases = []
    regiao, estado = expectativa
    if (regiao and estado and not regiao.get("instavel")
            and None not in [l.get(c) for l in expectativa
                             for c in ("e0", "e0_ic_inf", "e0_ic_sup")]
            and (regiao["e0_ic_sup"] < estado["e0_ic_inf"]
                 or regiao["e0_ic_inf"] > estado["e0_ic_sup"])):
        frases.append("Expectativa de vida: %s anos na região e %s em %s (%s na região)." % (
            _num(regiao["e0"]), _num(estado["e0"]), uf,
            "maior" if regiao["e0"] > estado["e0"] else "menor"))
    a, b = mal_definidas
    if a is not None and b is not None and passa(100 * a, 100 * b):
        frases.append(frase("Mortes com causa mal definida", 100 * a, 100 * b))
    demais = [p for p in percentuais if p[1] is not None and p[2] is not None and passa(*p[1:])]
    demais.sort(key=lambda p: -abs(p[1] - p[2]))  # empate: ordem da ficha
    frases += [frase(*p) for p in demais]
    return frases[:MAXIMO_DESTAQUES]


def _fontes(listas):
    """"CNES (dezembro de 2024); SIH 2024", sem repetir fonte."""
    return "; ".join(dict.fromkeys(p for fonte in listas for p in fonte.split(" e ")))


def _ler_hospitais(caminho, regiao, uf):
    """Temas e fontes do CSV do territorio-sus.

    Devolve ({tema: {item: [valor na região, valor no estado]}},
    {tema: [fontes]}).
    """
    temas, fontes = defaultdict(dict), defaultdict(list)
    with open(caminho, encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo, delimiter=";")
        if not {"tema", "territorio", "item", "valor", "ano", "fonte"} <= set(
                leitor.fieldnames or []):
            raise ValueError("arquivo de hospitais sem as colunas tema, territorio, item, valor, "
                             "ano e fonte; gere de novo com o territorio-sus")
        for linha in leitor:
            coluna = {regiao: 0, uf: 1}.get(linha["territorio"])
            if coluna is not None:
                temas[linha["tema"]].setdefault(linha["item"], ["—", "—"])[coluna] = linha["valor"]
                if linha["fonte"] not in fontes[linha["tema"]]:
                    fontes[linha["tema"]].append(linha["fonte"])
    return temas, fontes


def ficha(ufs, anos, territorio, pasta_cache=None, periodos_incompletos="excluir",
          dados_hospitais=None):
    """Texto Markdown da ficha de uma Região de Saúde (nome ou "Nome - UF")."""
    from . import expectativa as exp

    if isinstance(ufs, str):
        ufs = [ufs]
    ufs = [str(uf).upper() for uf in ufs]
    periodos, _ = _periodos_disponiveis(_anos(anos), True, periodos_incompletos)
    if not periodos:
        raise ValueError("os anos pedidos não completam nenhum período")
    periodo, anos_periodo = list(periodos.items())[-1]
    cache = exp._pasta_cache(pasta_cache)
    comum = {"pasta_cache": cache, "periodos_incompletos": periodos_incompletos}

    regioes = [{"codigo": r} for r in sorted(set(regioes_de_saude().values()))
               if r.rsplit(" - ", 1)[-1] in ufs]
    regiao = _achar(regioes, territorio, "regiao_saude")
    uf = regiao.rsplit(" - ", 1)[-1]
    nome = regiao.rsplit(" - ", 1)[0]
    titulos = ["Região de " + nome, uf]

    cadastro = exp._cadastro(cache)
    do_estado = {m for m, item in cadastro.items() if item.get("uf") == COD_UF[uf]}
    da_regiao = {m for m in do_estado if regiao_do_municipio(m) == regiao}
    somas, presentes = _perfil(uf, anos_periodo, cache)
    territorios = [(titulos[0], _recortar(somas, da_regiao)),
                   (uf, _recortar(somas, do_estado))]

    def par(funcao, **filtro):
        saida = []
        for nivel, codigo in (("regiao_saude", regiao), ("uf", COD_UF[uf])):
            saida.append(next((l for l in funcao(nivel) if l["codigo"] == codigo
                               and all(l[k] == v for k, v in filtro.items())), None))
        return saida

    def campo(linhas, chave):
        return [None if l is None else l.get(chave) for l in linhas]

    temas, fontes = (_ler_hospitais(dados_hospitais, regiao, uf) if dados_hospitais
                     else ({}, {}))
    percentuais = []  # (descrição, região, estado), na ordem da ficha

    def comparar(descricao, campo_, categorias, escolhida):
        """Percentual de uma categoria, só onde o campo é visível."""
        valores = []
        for _titulo, recorte in territorios:
            if not _visivel(recorte, campo_, presentes):
                valores.append(None)
                continue
            soma = _por_valor(recorte[campo_])
            contagens = [sum(n for v, n in soma.items() if (v and v in c) or (not c and not v))
                         for _r, c in categorias]
            p = distribuicao(contagens)[escolhida]
            valores.append(None if p is None else 100 * p)
        percentuais.append((descricao, *valores))

    texto = ["# Ficha da Região de Saúde de %s (%s)" % (nome, uf),
             "Período %s (anos %s). %d municípios. Fontes: SIM, POPSVS e IBGE."
             % (periodo, ", ".join(map(str, anos_periodo)), len(da_regiao)),
             "Os números descrevem o que está registrado. Eles não mostram causa e não "
             "avaliam hospital nem prefeitura. “—” e “não mostrado” querem dizer que o "
             "número é pequeno demais ou o campo está mal preenchido.",
             "A composição das regiões de saúde é a do DATASUS de junho de 2026. Regiões "
             "mudam; anos antigos são somados com a composição atual."]
    if set(anos_periodo) & {2020, 2021}:
        texto.append("**Atenção:** o período inclui a pandemia de covid-19 (2020-2021), que "
                     "muda a mortalidade e o uso dos hospitais.")

    onde_destaques = len(texto)
    texto += ["## Palavras usadas",
              "\n".join("- **%s:** %s" % par_ for par_ in GLOSSARIO)]

    # 1. Confiança no registro.
    qual = par(lambda n: qualidade_do_registro(uf, anos_periodo, n, "0", **comum))
    linhas = [["Causas mal definidas"] + [_pct(v) for v in campo(qual, "prop_mal_definidas")],
              ["Intenção indeterminada entre causas externas"]
              + [_pct(v) for v in campo(qual, "prop_indeterminadas_externas")]]
    for chave, rotulo in NOMES_CAMPOS:
        fracoes = [preenchimento(r.get(chave, {}))[0] if chave in presentes else None
                   for _t, r in territorios]
        linhas.append(["Preenchido: " + rotulo] + [_pct(f) for f in fracoes])
    texto.append("## 1. Confiança no registro")
    texto += _item("O que dá para saber pelas declarações de óbito",
                   _tabela(["Medida"] + titulos, linhas),
                   "é uma contagem direta dos registros. Não mede mortes que ficaram sem registro.",
                   "Quem preenche e revisa as declarações de óbito na região?")

    # 2. Expectativa de vida.
    linhas = []
    for sexo, rotulo in (("0", "Ambos"), ("1", "Homens"), ("2", "Mulheres")):
        celulas = []
        pares = par(lambda n: expectativa_de_vida(uf, anos_periodo, n, sexo, **comum))
        if sexo == "0":
            esperanca = pares
        for l in pares:
            if l is None or l.get("e0") is None:
                celulas.append("—")
            else:
                celulas.append("%s (%s a %s)%s" % (
                    _num(l["e0"]), _num(l.get("e0_ic_inf")), _num(l.get("e0_ic_sup")),
                    " — instável" if l.get("instavel") else ""))
        linhas.append([rotulo] + celulas)
    texto.append("## 2. Expectativa de vida")
    texto += _item("Anos que se espera viver ao nascer (intervalo de 95%)",
                   _tabela(["Sexo"] + titulos, linhas),
                   "o intervalo mede só o acaso dos números pequenos. Sub-registro de mortes "
                   "faz a expectativa parecer maior.",
                   "A diferença para o estado aparece em outros períodos e em fontes locais?")

    # 3. Causas.
    texto.append("## 3. Causas e mortes evitáveis")
    linha = next((l for l in decomposicao_territorial([uf], anos_periodo, "regiao_saude", "0",
                                                      **comum) if l["codigo"] == regiao), None)
    if linha is not None and linha["diferenca_e0"] is not None:
        partes = sorted(((g, linha["contrib_" + g]) for g in GRUPOS), key=lambda p: p[1])
        texto += _item(
            "Quais causas explicam a diferença para o estado (anos)",
            "Diferença total: %s. Valor negativo: a causa tira anos da região em relação ao "
            "estado.\n\n%s" % (_num(linha["diferenca_e0"], 2),
                              _tabela(["Grupo de causa", "Anos"],
                                      [[ROTULOS_GRUPOS[g], _num(v, 2)] for g, v in partes])),
            "causas mal definidas ou mal codificadas mudam essa divisão.",
            "O que os serviços locais sabem sobre as causas no topo da lista?")
    evit = {}

    def evitaveis(n):
        if n not in evit:
            evit[n] = mortes_evitaveis(uf, anos_periodo, n, "0", **comum)
        return evit[n]

    linhas = []
    for faixa in ("0-4", "5-74"):
        pares = par(evitaveis, faixa=faixa)
        percentuais.append(("Mortes evitáveis entre os óbitos de %s anos" % faixa,
                            *[None if v is None else 100 * v
                              for v in campo(pares, "prop_evitaveis")]))
        linhas.append(["%s anos: óbitos evitáveis" % faixa]
                      + ["—" if v is None else _contagem(v) for v in campo(pares, "evitaveis")])
        linhas.append(["%s anos: parte dos óbitos" % faixa]
                      + [_pct(v) for v in campo(pares, "prop_evitaveis")])
        linhas.append(["%s anos: taxa padronizada por 100 mil" % faixa]
                      + [_num(v) for v in campo(pares, "taxa_padronizada_evitaveis")])
    texto += _item("Mortes por causas que o sistema de saúde poderia reduzir",
                   _tabela(["Medida"] + titulos, linhas),
                   "é uma classificação por causa (lista brasileira); não diz que cada morte "
                   "teria sido evitada.",
                   "Quais grupos de causa evitável pesam mais aqui do que no estado?")
    texto += _item("Circunstância das mortes por causas externas",
                   _tabela_distribuicao(CIRCUNSTANCIAS, "CIRCOBITO", territorios, presentes),
                   _confianca_campo("CIRCOBITO", territorios),
                   "A circunstância registrada bate com a das fontes de segurança e trânsito?")

    # 4. Local e assistência.
    texto.append("## 4. Onde a pessoa morreu e se teve assistência")
    texto += _item("Local da morte", _tabela_distribuicao(LOCAIS, "LOCOCOR", territorios,
                                                          presentes),
                   _confianca_campo("LOCOCOR", territorios),
                   "As mortes em casa tiveram acompanhamento de um serviço de saúde?")
    celulas = []
    for _titulo, recorte in territorios:
        if not _visivel(recorte, "CODMUNOCOR", presentes):
            celulas.append("não mostrado")
            continue
        fora = dentro = 0
        for (residencia, _e, ocorrencia), n in recorte["CODMUNOCOR"].items():
            if ocorrencia:
                if regiao_do_municipio(residencia) == regiao_do_municipio(ocorrencia):
                    dentro += n
                else:
                    fora += n
        celulas.append(_pct(distribuicao([fora, dentro])[0]))
    texto += _item("Mortes fora da região onde a pessoa morava",
                   _tabela(["Medida"] + titulos, [["Fora da própria região"] + celulas]),
                   _confianca_campo("CODMUNOCOR", territorios)
                   + " Na coluna do estado, é a média das regiões.",
                   "Quem morre fora foi buscar atendimento que não havia na região?")
    texto += _item("Assistência médica durante a doença que levou à morte",
                   _tabela_distribuicao((("Teve assistência", "1"), ("Não teve", "2")),
                                        "ASSISTMED", territorios, presentes),
                   _confianca_campo("ASSISTMED", territorios),
                   "Por que este campo fica em branco, e o que acontece com quem não teve "
                   "assistência?")

    comparar("Mortes em hospital", "LOCOCOR", LOCAIS, 0)
    comparar("Mortes em casa", "LOCOCOR", LOCAIS, 2)
    comparar("Mortes com assistência médica", "ASSISTMED",
             (("Teve", "1"), ("Não teve", "2")), 0)
    if all(c != "não mostrado" for c in celulas):
        numeros = [_numero_de_percentual(c) for c in celulas]
        percentuais.append(("Mortes fora da região de moradia", *numeros))

    # 5. Quem morre.
    texto.append("## 5. Quem morre")
    texto.append("Comparações dentro da mesma faixa de idade. A cor ou raça da declaração de "
                 "óbito é anotada por outra pessoa; no Censo, é a própria pessoa que declara. "
                 "Por isso as taxas por cor podem errar para mais ou para menos.")
    anos_censo = [a for a in ANOS_PERTO_DO_CENSO if a in anos_periodo]
    faixas = [f for _i, f in FAIXAS]
    if not anos_censo:
        texto.append("Taxas por cor não calculadas: o período não inclui 2022 ou 2023, anos "
                     "próximos do Censo.")
    else:
        censo = _censo_cor(uf, cache)
        perto, _campos = _perfil(uf, anos_censo, cache)
        recortes = [(titulos[0], _recortar(perto, da_regiao), da_regiao),
                    (uf, _recortar(perto, do_estado), do_estado)]
        linhas = []
        for faixa in faixas:
            for codigo, cor in CORES.items():
                celulas = []
                for _titulo, recorte, municipios in recortes:
                    if not _visivel(recorte, "RACACOR", presentes):
                        celulas.append("não mostrado")
                        continue
                    obitos = _por_valor(recorte["RACACOR"],
                                        lambda e: e.split("|")[1] == faixa)[codigo]
                    pessoas = sum(censo.get((m, faixa, codigo), 0) for m in municipios)
                    if obitos < MINIMO_OBITOS_TAXA or not pessoas:
                        celulas.append("—")
                    else:
                        celulas.append(_num(obitos * 1e5 / (pessoas * len(anos_censo))))
                if any(c not in ("—", "não mostrado") for c in celulas):
                    linhas.append([faixa, cor] + celulas)
        texto += _item("Óbitos por 100 mil pessoas por ano, por idade e cor ou raça (%s)"
                       % " e ".join(map(str, anos_censo)),
                       _tabela(["Idade", "Cor ou raça"] + titulos, linhas) if linhas
                       else "Nenhuma célula com óbitos suficientes.",
                       _confianca_campo("RACACOR", [(t, r) for t, r, _m in recortes])
                       + " População do Censo 2022 (SIDRA, tabela 9606). Não há taxa com menos de "
                         "%d óbitos." % MINIMO_OBITOS_TAXA,
                       "As diferenças por cor se repetem em outros anos e no estado todo?")
    for faixa in faixas[1:]:
        texto += _item("Escolaridade de quem morreu, %s anos" % faixa,
                       _tabela_distribuicao(ESCOLARIDADE, "ESC2010", territorios, presentes,
                                            lambda e, f=faixa: e.split("|")[1] == f),
                       _confianca_campo("ESC2010", territorios)
                       + " São só proporções entre os mortos, não taxas: não dizem quem tem "
                         "mais risco.",
                       "Como isso se compara à escolaridade dos vivos da mesma idade?")

    def jovens(estrato):
        return estrato.split("|")[1] == "15-29"

    colunas = []
    for _titulo, recorte in territorios:
        soma = defaultdict(int)
        for (_m, estrato, _v), n in recorte.get("RACACOR", {}).items():
            if jovens(estrato):
                soma[estrato.split("|")[2]] += n
        colunas.append([_pct(p) for p in distribuicao([soma[g] for g in GRUPOS])])
    texto += _item("Jovens de 15 a 29 anos: de que morrem",
                   _tabela(["Causa"] + titulos,
                           [[ROTULOS_GRUPOS[g]] + [c[i] for c in colunas]
                            for i, g in enumerate(GRUPOS)]),
                   "parte dos óbitos de cada grupo; grupos pequenos não aparecem.",
                   "Que ações da região alcançam os jovens nas causas do topo?")
    texto += _item("Jovens de 15 a 29 anos: cor ou raça dos mortos",
                   _tabela_distribuicao(tuple((r, c) for c, r in CORES.items())
                                        + (("Não informada", ""),),
                                        "RACACOR", territorios, presentes, jovens),
                   _confianca_campo("RACACOR", territorios),
                   "A divisão por cor entre os mortos difere da dos jovens que moram aqui?")

    # 6. Trabalho, gravidez e puerpério.
    linhas = []
    for chave, codigos, rotulo in (("ACIDTRAB", "1", "Acidente de trabalho"),
                                   ("OBITOGRAV", "1", "Morte durante a gravidez"),
                                   ("OBITOPUERP", "12", "Morte até 1 ano após o parto"),
                                   ("MATERNA", "1", "Causa básica materna (capítulo O)")):
        celulas = []
        for _titulo, recorte in territorios:
            if chave != "MATERNA" and not _visivel(recorte, chave, presentes):
                celulas.append("não mostrado")
                continue
            soma = _por_valor(recorte.get(chave, {}))
            celulas.append(_contagem(sum(n for v, n in soma.items() if v and v in codigos)))
        linhas.append([rotulo] + celulas)
    texto.append("## 6. Mortes no trabalho, na gravidez e no puerpério")
    texto += _item("Contagens no período", _tabela(["Medida"] + titulos, linhas),
                   "os campos de trabalho e de gravidez são mal preenchidos em muitos lugares; "
                   "a causa básica materna não depende deles. Uma contagem baixa pode ser "
                   "falta de registro.",
                   "Os óbitos de mulheres em idade fértil e os acidentes são investigados?")

    # 7 em diante: hospitais.
    for numero, (chave, titulo, confianca, pergunta) in enumerate(TEMAS, start=7):
        texto.append("## %d. %s" % (numero, titulo))
        if temas.get(chave):
            texto.append("Fonte: %s." % _fontes(fontes[chave]))
        if chave == "internacoes" and temas.get(chave):
            texto.append("Na coluna do estado, “atendidas na própria região” é a média das "
                         "regiões, com cada uma pesando pelo seu número de internações.")
        if not temas.get(chave):
            texto.append("Sem dados nesta ficha. Gere o arquivo com o territorio-sus e informe "
                         "em --dados-hospitais.")
            continue
        texto += _item("Dados do territorio-sus",
                       _tabela(["Item"] + titulos,
                               [[item] + valores for item, valores in temas[chave].items()]),
                       confianca, pergunta)
    # Destaques, calculados com os números acima e colocados no topo.
    for tema, item, descricao in (
            ("internacoes", "Atendidas na própria região", "Internações atendidas na própria região"),
            ("cancer", "Quimioterapia: feitas na própria região", "Quimioterapia feita na própria região"),
            ("cancer", "Radioterapia: feitas na própria região", "Radioterapia feita na própria região")):
        valores = temas.get(tema, {}).get(item)
        if valores:
            anos_fonte = " (%s)" % _fontes(fontes[tema])
            percentuais.append((descricao + anos_fonte,
                                *[_numero_de_percentual(v) for v in valores]))
    destaques = chama_atencao(uf, esperanca, tuple(campo(qual, "prop_mal_definidas")),
                              percentuais)
    bloco = ["## O que chama atenção",
             "\n".join("- " + f for f in destaques) if destaques
             else "Nenhuma diferença para o estado passou da regra."]
    if fontes:
        todas = [f for lista in fontes.values() for f in lista]
        bloco.append("Anos diferentes: a mortalidade é de %s; os hospitais vêm de %s."
                     % (periodo, _fontes(todas)))
    texto[onde_destaques:onde_destaques] = bloco

    texto.append("Mortalidade e hospitais aparecem lado a lado; um número não explica o outro.")
    return "\n\n".join(texto) + "\n"
