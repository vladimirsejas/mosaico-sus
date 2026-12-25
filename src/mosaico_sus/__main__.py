"""Execução do Mosaico SUS pela linha de comando."""

import argparse
import csv

from .exportacao import exportar_json
from .expectativa import _ligar_atualizacao, atualizando, COD_UF, expectativa_de_vida
from .apvp import LIMITE_PADRAO, anos_potenciais_perdidos
from .censo import urbanizacao
from .covariaveis import estrutura_etaria, pib_per_capita
from .decomposicao_territorial import decomposicao_territorial
from .desvantagem import desvantagem_persistente
from .evitaveis import mortes_evitaveis
from .prematura import morte_prematura
from .qualidade import qualidade_do_registro
from .relatorio import relatorio
from .ficha import ficha
from .taxas import taxa_por_causa
from .tendencias import tendencias


def main(argv=None):
    with atualizando(False):
        _main(argv)


def _main(argv):
    parser = argparse.ArgumentParser(description="Calcula indicadores territoriais de expectativa de vida.")
    parser.add_argument("--uf", nargs="+", required=True, help="Sigla ou siglas de UF; BR pede as 27")
    parser.add_argument("--anos", default=None, help="Faixa, por exemplo 2015-2019")
    parser.add_argument("--ano-inicial", type=int, default=None, help="Alternativa a --anos: primeiro ano")
    parser.add_argument("--ano-final", type=int, default=None, help="Alternativa a --anos: último ano")
    parser.add_argument("--nivel", choices=("municipio", "microrregiao", "regiao_saude", "uf", "brasil", "porte"), required=True,
                        help="regiao_saude usa a lista de Regiões de Saúde do pacote (junho de 2026); "
                             "porte (classes de tamanho dos municípios) só com --taxa")
    parser.add_argument("--sexo", choices=("1", "2", "0"), default=None,
                        help="1 homens, 2 mulheres, 0 ambos somados; sem a opção, uma linha por sexo")
    parser.add_argument("--saida", required=True, help="Arquivo CSV de saída")
    parser.add_argument("--cache", default=None, help="Pasta de cache dos downloads")
    parser.add_argument("--causa", default=None,
                        help="Grupo de causa (neoplasias, circulatorias, respiratorias, externas, transporte, suicidios, agressoes, homicidios), intervalo CID-10, como I00-I99, ou prefixo de 3 a 4 caracteres, como B342")
    parser.add_argument("--json", default=None, help="Arquivo JSON de saída adicional")
    parser.add_argument("--incluir-periodos-incompletos", action="store_true",
                        help="Calcula também períodos com parte dos anos (comportamento anterior à 0.11.0); "
                             "as colunas anos_periodo e periodo_completo mostram os anos usados")
    parser.add_argument("--simulacoes", type=int, default=None,
                        help="Número de simulações de Poisson dos intervalos de 95%% (padrão 200, mínimo 20)")
    parser.add_argument("--metadados", default=None,
                        help="Arquivo JSON com registros descartados, períodos incompletos e parâmetros")
    parser.add_argument("--qualidade", action="store_true",
                        help="Em vez da tábua de vida, calcula a qualidade do registro: proporção de "
                             "causas mal definidas (R00-R99) e de intenção indeterminada (Y10-Y34) "
                             "entre as causas externas, com intervalos de 95%%")
    parser.add_argument("--urbanizacao", action="store_true",
                        help="Em vez da tábua de vida, grava a população total, urbana e rural e a "
                             "proporção urbana dos Censos 2000, 2010 e 2022 (IBGE/SIDRA); não usa --anos")
    parser.add_argument("--pib", action="store_true",
                        help="Em vez da tábua de vida, grava o PIB per capita por período (IBGE, PIB dos "
                             "Municípios, desde 2002), também relativo ao Brasil")
    parser.add_argument("--estrutura-etaria", action="store_true",
                        help="Em vez da tábua de vida, grava a proporção de pessoas e de homens de 15 a "
                             "29 anos na população, por período")
    parser.add_argument("--taxa", action="store_true",
                        help="Em vez da tábua de vida, grava a taxa bruta e a padronizada por idade "
                             "(método direto, padrão Brasil 2010) da --causa, por 100 mil, com IC 95%%; "
                             "aceita também --nivel porte")
    parser.add_argument("--decomposicao", action="store_true",
                        help="Em vez da tábua de vida, decompõe e0 de cada território menos e0 da "
                             "referência (soma das UFs pedidas) por idade e grupo de causa (Arriaga)")
    parser.add_argument("--evitaveis", action="store_true",
                        help="Em vez da tábua de vida, grava as mortes evitáveis (lista brasileira, "
                             "0-4 e 5-74 anos) por grupo, com taxas; evitável não "
                             "significa que cada morte teria sido evitada")
    parser.add_argument("--apvp", action="store_true",
                        help="Em vez da tábua de vida, grava os anos potenciais de vida perdidos "
                             "por grupo de causa")
    parser.add_argument("--limite-apvp", type=int, default=None,
                        help="Idade limite dos anos potenciais de vida perdidos (padrão 70)")
    parser.add_argument("--relatorio", action="store_true",
                        help="Grava em --saida um relatório em Markdown do --territorio")
    parser.add_argument("--ficha", action="store_true",
                        help="Grava em --saida a ficha em linguagem simples da Região de Saúde "
                             "do --territorio")
    parser.add_argument("--dados-hospitais", default=None,
                        help="Com --ficha, arquivo CSV gerado pelo territorio-sus (leitos, "
                             "internações e tratamento do câncer)")
    parser.add_argument("--territorio", default=None,
                        help="Código ou nome do território do --relatorio (nas UFs, o código ou a sigla)")
    parser.add_argument("--tendencia", action="store_true",
                        help="Em vez da tábua de vida, diz se a esperança de vida e a mortalidade "
                             "(todas as causas, ou a --causa) estão subindo ou caindo ano a ano; "
                             "precisa de 5 anos ou mais")
    parser.add_argument("--serie", default=None,
                        help="Com --tendencia, arquivo CSV com os valores de cada ano")
    parser.add_argument("--prematura", action="store_true",
                        help="Em vez da tábua de vida, grava a chance de morrer entre os 30 e os 70 "
                             "anos (todas as causas e as quatro doenças crônicas do ODS 3.4.1)")
    parser.add_argument("--persistencia", action="store_true",
                        help="Em vez da tábua de vida, marca os municípios com esperança de vida "
                             "abaixo da do estado em todos os períodos (use --nivel municipio e "
                             "3 períodos ou mais, como --anos 2010-2024)")
    parser.add_argument("--reducao", type=float, default=None,
                        help="Com --causa, cenário com essa porcentagem (0 a 100) de óbitos da "
                             "causa a menos; é um cálculo de cenário, não uma previsão")
    parser.add_argument("--atualizar", action="store_true",
                        help="Baixa de novo os dados usados, em vez de usar o que está no cache")
    args = parser.parse_args(argv)
    if args.atualizar:
        _ligar_atualizacao()
    if any(uf.upper() == "BR" for uf in args.uf):
        if len(args.uf) > 1:
            parser.error("--uf BR já inclui todas as UFs; não junte outras siglas")
        args.uf = list(COD_UF)
    if args.decomposicao and args.nivel in ("brasil", "porte"):
        parser.error("--decomposicao só aceita --nivel municipio, microrregiao, regiao_saude ou uf")
    if args.urbanizacao:
        if args.causa is not None or args.qualidade or args.sexo is not None:
            parser.error("--urbanizacao não aceita --causa, --qualidade nem --sexo")
        _gravar(urbanizacao(args.uf, args.nivel, pasta_cache=args.cache), args)
        return
    anos = args.anos
    if anos is None:
        if args.ano_inicial is None or args.ano_final is None:
            parser.error("informe --anos ou então --ano-inicial e --ano-final")
        anos = "%d-%d" % (args.ano_inicial, args.ano_final)
    elif args.ano_inicial is not None or args.ano_final is not None:
        parser.error("use --anos ou --ano-inicial/--ano-final, não os dois")
    escolhidos = [n for n in ("qualidade", "pib", "estrutura_etaria", "taxa", "decomposicao",
                              "evitaveis", "apvp", "relatorio", "ficha", "tendencia", "prematura",
                              "persistencia") if getattr(args, n)]
    if len(escolhidos) > 1:
        parser.error("use só uma entre --qualidade, --pib, --estrutura-etaria, --taxa, "
                     "--decomposicao, --evitaveis, --apvp, --relatorio, --tendencia, "
                     "--prematura e --persistencia")
    if args.serie is not None and not args.tendencia:
        parser.error("--serie só funciona com --tendencia")
    if args.reducao is not None:
        if args.causa is None or escolhidos or args.urbanizacao:
            parser.error("--reducao só funciona na tábua de vida, junto com --causa "
                         "(por exemplo --causa circulatorias --reducao 20)")
        if not 0 <= args.reducao <= 100:
            parser.error("--reducao é uma porcentagem, de 0 a 100")
    if args.tendencia or args.prematura or args.persistencia:
        if args.simulacoes is not None or args.metadados is not None:
            parser.error("--tendencia, --prematura e --persistencia não aceitam --simulacoes "
                         "nem --metadados")
        if args.causa is not None and not args.tendencia:
            parser.error("--prematura e --persistencia não aceitam --causa")
        if args.nivel == "porte":
            parser.error("--nivel porte só funciona com --taxa")
        if args.tendencia:
            serie, linhas = tendencias(args.uf, anos, args.nivel, args.sexo,
                                       pasta_cache=args.cache, causa=args.causa)
            if args.serie is not None and serie:
                _gravar_tabela(serie, args.serie)
        elif args.prematura:
            linhas = morte_prematura(
                args.uf, anos, args.nivel, args.sexo, pasta_cache=args.cache,
                periodos_incompletos="incluir" if args.incluir_periodos_incompletos else "excluir")
        else:
            if args.nivel != "municipio":
                parser.error("--persistencia precisa de --nivel municipio")
            if args.incluir_periodos_incompletos:
                parser.error("--persistencia usa só períodos completos")
            linhas = desvantagem_persistente(args.uf, anos, args.sexo or "0",
                                             pasta_cache=args.cache)
        _gravar(linhas, args)
        return
    if args.limite_apvp is not None and not args.apvp:
        parser.error("--limite-apvp só funciona com --apvp")
    if args.territorio is not None and not (args.relatorio or args.ficha):
        parser.error("--territorio só funciona com --relatorio ou --ficha")
    if args.dados_hospitais is not None and not args.ficha:
        parser.error("--dados-hospitais só funciona com --ficha")
    if args.ficha:
        if args.territorio is None:
            parser.error("--ficha precisa de --territorio (nome da Região de Saúde)")
        if (args.causa is not None or args.simulacoes is not None or args.metadados is not None
                or args.sexo is not None or args.json is not None):
            parser.error("--ficha não aceita --causa, --simulacoes, --metadados, --sexo nem --json")
        if args.nivel not in (None, "regiao_saude"):
            parser.error("--ficha é sempre por região de saúde (--nivel regiao_saude)")
        try:
            texto = ficha(args.uf, anos, args.territorio, pasta_cache=args.cache,
                          periodos_incompletos="incluir" if args.incluir_periodos_incompletos
                          else "excluir", dados_hospitais=args.dados_hospitais)
        except (ValueError, OSError) as erro:
            parser.error(str(erro))
        with open(args.saida, "w", encoding="utf-8") as arquivo:
            arquivo.write(texto)
        print("Arquivo gravado: " + args.saida)
        return
    if args.evitaveis or args.apvp or args.relatorio:
        if args.causa is not None or args.simulacoes is not None or args.metadados is not None:
            parser.error("--evitaveis, --apvp e --relatorio não aceitam --causa, --simulacoes "
                         "nem --metadados")
        if args.nivel == "porte":
            parser.error("--nivel porte só funciona com --taxa")
        periodos = "incluir" if args.incluir_periodos_incompletos else "excluir"
        if args.relatorio:
            if args.territorio is None:
                parser.error("--relatorio precisa de --territorio (código ou nome)")
            if args.sexo is not None or args.json is not None:
                parser.error("--relatorio não aceita --sexo nem --json")
            try:
                texto = relatorio(args.uf, anos, args.nivel, args.territorio,
                                  pasta_cache=args.cache, periodos_incompletos=periodos)
            except ValueError as erro:
                parser.error(str(erro))
            with open(args.saida, "w", encoding="utf-8") as arquivo:
                arquivo.write(texto)
            print("Arquivo gravado: " + args.saida)
            return
        opcoes = {"pasta_cache": args.cache, "periodos_incompletos": periodos}
        if args.apvp:
            limite = LIMITE_PADRAO if args.limite_apvp is None else args.limite_apvp
            linhas = anos_potenciais_perdidos(args.uf, anos, args.nivel, args.sexo,
                                              limite=limite, **opcoes)
        else:
            linhas = mortes_evitaveis(args.uf, anos, args.nivel, args.sexo, **opcoes)
        _gravar(linhas, args)
        return
    if args.decomposicao:
        if args.causa is not None or args.simulacoes is not None or args.metadados is not None:
            parser.error("--decomposicao não aceita --causa, --simulacoes nem --metadados")
        linhas = decomposicao_territorial(
            args.uf, anos, args.nivel, args.sexo or "0", pasta_cache=args.cache,
            periodos_incompletos="incluir" if args.incluir_periodos_incompletos else "excluir")
        _gravar(linhas, args)
        return
    if args.nivel == "porte" and not args.taxa:
        parser.error("--nivel porte só funciona com --taxa")
    if args.taxa:
        if args.causa is None:
            parser.error("--taxa precisa de --causa (por exemplo --causa homicidios)")
        if args.simulacoes is not None or args.metadados is not None:
            parser.error("--taxa não aceita --simulacoes nem --metadados")
        linhas = taxa_por_causa(
            args.uf, anos, args.nivel, args.causa, args.sexo, pasta_cache=args.cache,
            periodos_incompletos="incluir" if args.incluir_periodos_incompletos else "excluir")
        _gravar(linhas, args)
        return
    if args.pib or args.estrutura_etaria:
        if args.causa is not None or args.sexo is not None or args.simulacoes is not None \
                or args.metadados is not None:
            parser.error("--pib e --estrutura-etaria não aceitam --causa, --sexo, --simulacoes nem --metadados")
        funcao = pib_per_capita if args.pib else estrutura_etaria
        linhas = funcao(args.uf, anos, args.nivel, pasta_cache=args.cache,
                        periodos_incompletos="incluir" if args.incluir_periodos_incompletos else "excluir")
        _gravar(linhas, args)
        return
    if args.qualidade:
        if args.causa is not None or args.simulacoes is not None or args.metadados is not None:
            parser.error("--qualidade não aceita --causa, --simulacoes nem --metadados")
        linhas = qualidade_do_registro(
            args.uf, anos, args.nivel, args.sexo, pasta_cache=args.cache,
            periodos_incompletos="incluir" if args.incluir_periodos_incompletos else "excluir")
        _gravar(linhas, args)
        return
    opcoes = {}
    if args.cache is not None:
        opcoes["pasta_cache"] = args.cache
    if args.causa is not None:
        opcoes["causa"] = args.causa
    if args.reducao is not None:
        opcoes["reducao"] = args.reducao / 100
    if args.incluir_periodos_incompletos:
        opcoes["periodos_incompletos"] = "incluir"
    if args.simulacoes is not None:
        opcoes["simulacoes"] = args.simulacoes
    metadados = None
    if args.metadados is not None:
        opcoes["retornar_metadados"] = True
        linhas, metadados = expectativa_de_vida(args.uf, anos, args.nivel, args.sexo, **opcoes)
    else:
        linhas = expectativa_de_vida(args.uf, anos, args.nivel, args.sexo, **opcoes)
    if metadados is not None:
        exportar_json(metadados, args.metadados)
        print("Arquivo gravado: " + args.metadados)
    _gravar(linhas, args)


def _gravar_tabela(linhas, caminho):
    campos = list(dict.fromkeys(chave for linha in linhas for chave in linha))
    with open(caminho, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos, extrasaction="ignore", delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)
    print("Arquivo gravado: " + caminho)


def _gravar(linhas, args):
    if not linhas:
        mensagem = "Nenhum resultado calculável para os filtros informados."
        if not args.incluir_periodos_incompletos:
            mensagem += (" Se os anos pedidos não completam nenhum período (por exemplo, um único ano),"
                         " use --incluir-periodos-incompletos.")
        raise SystemExit(mensagem)
    _gravar_tabela(linhas, args.saida)
    if args.json is not None:
        exportar_json(linhas, args.json)
        print("Arquivo gravado: " + args.json)


if __name__ == "__main__":
    from .erros import executar

    executar(main)
