"""Óbitos por causa e população por território, período e sexo.

Soma comum aos indicadores de causas evitáveis e de anos potenciais de vida
perdidos; segue as mesmas regras de agregação da tábua de vida.
"""

import warnings

from .datasus import CAMINHO_POP, CAMINHO_SIM
from .idades import NG
from .regioes import avisar_sem_regiao
from .territorio import (
    PERIODOS, _identificacao, _periodos_disponiveis, _unidade, validar_periodos_incompletos,
)

NIVEIS = ("municipio", "microrregiao", "regiao_saude", "uf", "brasil")


def somar_por_territorio(ufs, anos, nivel, sexo=None, pasta_cache=None,
                         periodos_incompletos="excluir", por_ano=False):
    """Lista de (colunas de identificação, pessoas-ano, {causa: óbitos por faixa}).

    sexo: "1", "2", "0" (ambos somados) ou None (uma entrada por sexo). As
    causas são os códigos de 4 caracteres de CAUSABAS. Com por_ano=True,
    cada ano é um "período" próprio (série anual), de qualquer ano a partir
    de 1996.
    """
    from . import expectativa as exp

    if isinstance(ufs, str):
        ufs = [ufs]
    ufs = [str(uf).upper() for uf in ufs]
    desconhecidas = [uf for uf in ufs if uf not in exp.COD_UF]
    if desconhecidas:
        raise ValueError("UF inválida: " + ", ".join(desconhecidas))
    if nivel not in NIVEIS:
        raise ValueError("nível territorial inválido")
    if sexo not in (None, "1", "2", "0"):
        raise ValueError("sexo deve ser None, '1', '2' ou '0' (ambos os sexos somados)")
    validar_periodos_incompletos(periodos_incompletos)
    lista_anos = exp._anos(anos)
    if not lista_anos or any(a < 1996 or a > 2100 for a in lista_anos):
        raise ValueError("faixa de anos inválida (o SIM com CID-10 começa em 1996)")
    cache = exp._pasta_cache(pasta_cache)
    cadastro = exp._cadastro(cache)
    codigos_uf = {exp.COD_UF[uf] for uf in ufs}
    municipios = {m for m, item in cadastro.items() if item.get("uf") in codigos_uf}
    if por_ano:
        periodos, incompletos = {str(a): (a,) for a in sorted(lista_anos)}, []
    else:
        periodos, incompletos = _periodos_disponiveis(lista_anos, True, periodos_incompletos)
    if incompletos and periodos_incompletos == "excluir":
        warnings.warn("períodos incompletos não calculados: "
                      + "; ".join(nome for nome, _ in incompletos)
                      + ". Peça todos os anos do período ou use periodos_incompletos='incluir'.",
                      UserWarning, stacklevel=3)

    saida = []
    for periodo, anos_periodo in periodos.items():
        soma, obitos_mun, habitantes = {}, {}, set()

        def _destino(municipio, sx):
            unidade = _unidade(municipio, cadastro, nivel)
            if unidade is None:
                return None
            chave = (unidade, "0" if sexo == "0" else sx)
            return soma.setdefault(chave, ([0.0] * NG, {}))

        for ano in anos_periodo:
            for (m, s), grupos in exp._populacao_do_ano(CAMINHO_POP % (ano % 100), cache).items():
                if m not in municipios or (sexo in ("1", "2") and s != sexo):
                    continue
                habitantes.add(m)
                destino = _destino(m, s)
                if destino is not None:
                    for g in range(NG):
                        destino[0][g] += grupos[g]
            for uf in ufs:
                contagens, _ign, tem_causa = exp._contagens_sim(CAMINHO_SIM % (uf, ano), cache)
                if not tem_causa:
                    raise ValueError("DBF do SIM sem o campo CAUSABAS")
                for (m, s, g, causa), n in contagens.items():
                    if m not in municipios or (sexo in ("1", "2") and s != sexo):
                        continue
                    obitos_mun[m] = obitos_mun.get(m, 0) + n
                    destino = _destino(m, s)
                    if destino is not None:
                        destino[1].setdefault(causa, [0] * NG)[g] += n
        avisar_sem_regiao(nivel, habitantes | set(obitos_mun), obitos_mun)
        for (unidade, sx), (pessoas, causas) in sorted(soma.items()):
            colunas = {**_identificacao(nivel, unidade, cadastro), "periodo": periodo, "sexo": sx,
                       "anos_periodo": ",".join(str(a) for a in anos_periodo),
                       "periodo_completo": por_ano or len(anos_periodo) == len(PERIODOS[periodo])}
            saida.append((colunas, pessoas, causas))
    return saida
