"""Exportação opcional dos resultados para JSON."""

import json


def exportar_json(linhas, caminho):
    """Grava a lista de resultados em um arquivo JSON (UTF-8, com recuo)."""
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(linhas, arquivo, ensure_ascii=False, indent=2)
        arquivo.write("\n")
