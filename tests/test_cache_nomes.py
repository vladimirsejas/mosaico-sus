"""Garante que o cache não confunde arquivos de UFs ou anos diferentes."""

from mosaico_sus import expectativa
from mosaico_sus.datasus import CAMINHO_POP, CAMINHO_SIM


def _simular(monkeypatch, tmp_path, caminhos):
    chamadas = []

    def falso_baixar(caminho, *args, **kwargs):
        chamadas.append(caminho)
        return ("conteudo de " + caminho).encode()

    monkeypatch.setattr(expectativa, "baixar", falso_baixar)
    lidos = [expectativa._ler_cache(c, tmp_path) for c in caminhos]
    return lidos, chamadas


def test_sim_de_ufs_e_anos_diferentes_nao_se_confundem(monkeypatch, tmp_path):
    caminhos = [
        CAMINHO_SIM % ("AC", 2018), CAMINHO_SIM % ("AC", 2019),
        CAMINHO_SIM % ("AM", 2018), CAMINHO_SIM % ("AM", 2019),
    ]
    lidos, chamadas = _simular(monkeypatch, tmp_path, caminhos)
    assert chamadas == caminhos
    assert lidos == [("conteudo de " + c).encode() for c in caminhos]
    # segunda leitura vem do cache, sem baixar de novo e com o conteúdo certo
    lidos2, chamadas2 = _simular(monkeypatch, tmp_path, caminhos)
    assert chamadas2 == []
    assert lidos2 == lidos


def test_populacao_de_anos_diferentes_nao_se_confunde(monkeypatch, tmp_path):
    caminhos = [CAMINHO_POP % (a % 100) for a in (2015, 2016, 2019)]
    lidos, chamadas = _simular(monkeypatch, tmp_path, caminhos)
    assert chamadas == caminhos
    assert len(set(lidos)) == 3
