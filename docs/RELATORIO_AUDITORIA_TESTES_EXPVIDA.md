# Auditoria de testes para EXPVIDA — Mosaico-SUS

**Data:** 09/12/2026
**Repositório:** vladimirsejas/mosaico-sus
**Branch:** `expvida-bateria-90` (não mesclada na `main`; nenhuma versão publicada; nenhum PR aberto)
**Último commit medido:** `27ca176`
**CI:** [GitHub Actions, execução 48239059093](https://github.com/vladimirsejas/mosaico-sus/actions/runs/48239059093) — jobs `pytest (3.9)` e `pytest (3.12)` concluídos com sucesso, com `--cov-branch --cov-fail-under=90`.

## 1. Resultado

| Indicador | Antes (início desta bateria) | Depois |
|---|---:|---:|
| Cobertura total, linhas + ramificações (Python 3.12, medição local) | 91,62% | **98,49%** |
| Testes aprovados | 292 | **558** |
| Testes de rede excluídos (`-m "not rede"`) | 4 | 4 |
| Falhas | 0 | 0 |

A meta de 90% (linhas e ramificações) foi atingida e superada. O valor de 87% citado no enunciado estava desatualizado: a medição real no início era 91,62%. Python 3.9 não está instalado localmente; sua verificação é a do CI (job verde no commit `27ca176`; o número de cobertura de 3.9 está no log do job).

## 2. Cobertura por módulo (Python 3.12, linhas + ramificações)

| Módulo | Antes | Depois | Linhas/ramos restantes |
|---|---:|---:|---|
| `dbc.py` | 71% | 99% | 141 (defensiva), 34->33 |
| `espacial.py` | 84% | 100% | — |
| `datasus.py` | 86% | 100% | — |
| `arriaga.py` | 94% | 100% | — |
| `arriaga_causas.py` | 96% | 100% | — |
| `decomposicao_territorial.py` | 92% | 100% | — |
| `territorio.py` | 97% | 99% | ramo 220->223 |
| `desigualdade.py` | 93% | 98% | 60, 70->77, 217->211, 354 |
| `__main__.py` | 94% | 100% | — |
| `incerteza.py` | 95% | 100% | — |
| `qualidade.py` | 95% | 100% | — |
| `tabua.py` | 98% | 100% | — |
| `expectativa.py` | 96% | 100% | — |
| `censo.py` | 98% | 98% | 128 |
| `taxas.py` | 93% | 93% | 75, 99->98, 151, 155, 163, 173, 194, 212, 228 |
| `covariaveis.py` | 90% | 90% | 28, 61, 63, 70, 110, 117, 152, 155 |
| demais (`__init__`, `causas`, `cobertura`, `exportacao`, `idades`, `privacidade`) | 100% | 100% | — |

## 3. Testes acrescentados (arquivos novos em `tests/`)

- `blast_referencia.py` + `test_dbc_blast.py` (64 testes): codificador PKWARE DCL **independente**, escrito nos testes, usado para gerar fluxos válidos (literais codificados e simples, referências ao dicionário de 1, 2 e 3 bits, cópias sobrepostas, todos os comprimentos, distâncias inválidas, fluxos truncados, cabeçalhos inválidos, DBF malformado, limites de tamanho). Oráculos: vetor de teste do `blast.c` de Mark Adler e soma de Kraft = 1 (completude do código de Huffman), além de fuzzing.
- `test_decomposicao_cientifica.py` (36): propriedades de Arriaga e da alocação por causa — fechamento (soma das contribuições = diferença de e0), antissimetria, identidade exata de que alterar um único grupo etário concentra toda a diferença nele, contribuições negativas, causas compensatórias, grupos sem sobreviventes, extremos (q = 1), taxas inconsistentes.
- `sintetico_sus.py` + `test_decomposicao_territorial_integracao.py` (21): ambiente sintético SIM/POPSVS/CADMUN em memória e integração ponta a ponta (mesmas faixas etárias para óbitos e população, totais por causa versus total, comparabilidade de períodos pré-pandemia, pandemia e pós-pandemia, consistência por sexo e território, supressão de áreas pequenas, sensibilidade a denominador e composição de causas).
- `test_espacial_robustez.py` (~40): grade com torre e rainha, arcos invertidos, TopoJSON com e sem quantização, buracos, ilhas, geometrias sem código, invariância à ordem das geometrias e à renumeração dos arcos, Moran de anel alternado (−1 exato), soma dos Moran locais = (n−1) × Moran global, semente e permutações, download com repetição, CLI.
- `test_datasus_robustez.py` (48): FTP (falha ao conectar, 550, outros erros permanentes), códigos de idade do SIM, registros apagados e truncados, motivos de descarte, causa de 1 a 4 caracteres, POPSVS (vírgula decimal, negativos, ZIP sem DBF), CADMUN.
- `test_lacunas_complementares.py` (33): roteamento e validações da CLI, agregação, cache agregado corrompido, incerteza (a largura do IC cai com a raiz do tamanho da população), qualidade do registro.
- `test_desigualdade_robustez.py` (~20): índices conferidos à mão, pesos, correção por ruído, persistência com beta exato (−0,5), parcelas da variância somando 1.

## 4. Defeitos comprovados e corrigidos (cada um com teste de regressão)

1. **`espacial.moran_global` com valores constantes** devolvia I = NaN com p = 1/(permutações+1), isto é, "altamente significante". Agora I e p são NaN.
2. **`espacial.lisa` com valores constantes** levantava `ZeroDivisionError` (derrubaria `analisar_csv` inteiro). Agora devolve NaN, quadrante "indefinido", classe 0.
3. **`vizinhos_da_malha` com arco inexistente:** "torre" aceitava em silêncio e "rainha" lançava `IndexError`. Agora `ValueError` com o arco e o total de arcos.
4. **Docstrings de `moran_global` e `lisa`** perdidas (a validação vinha antes da string).
5. **`desigualdade.indices_desigualdade`:** com erros-padrão informados e ≥ 20 simulações, `dp_corrigido` (≥ 0, documentado) era sobrescrito por `2·dp − média simulada`, que chegou a −4,23 em reprodução. O campo analítico agora é preservado; os demais índices e intervalos não mudam.

Refatoração sem mudança de comportamento: condição aninhada redundante removida em `territorio.agregar`.

Os testes iniciais de DBC que falharam eram erros do codificador de teste e de expectativas minhas, não do decodificador (validado contra o vetor de Adler).

## 5. Comandos

```
python -m pytest -q -m "not rede" --cov=mosaico_sus --cov-branch --cov-report=term-missing --cov-fail-under=90
python -m pytest -q -m rede        # quatro testes de rede, separados; não executados nesta bateria
```

## 6. Lacunas que permanecem

- `dbc.py` linha 141: ramo defensivo que o fuzzing não conseguiu alcançar; mantido como lacuna declarada, sem exclusão da métrica.
- `taxas.py` (93%), `covariaveis.py` (90%), `censo.py` linha 128, `desigualdade.py` (quatro pontos, entre eles o retorno de segurança de `_quantil_ponderado`, atingível só por erro de arredondamento) e `territorio.py` 220->223.
- Os quatro testes de rede (malha real do IBGE, SIDRA, FTP) não rodaram; exigem execução separada com registro de data e respostas.
- Python 3.9 verificado somente pelo CI.

## 7. O que cada medida prova (e o que não prova)

| Categoria | Situação |
|---|---|
| **Cobertura de código** | 98,49% de linhas e ramificações; mostra o que foi executado, não que está certo. |
| **Correção funcional** | 558 testes com resultados esperados verificáveis; 5 defeitos reais encontrados e corrigidos. |
| **Validação matemática** | Fechamento da decomposição de Arriaga, antissimetria, identidades exatas, vetor de referência do BLAST, soma de Kraft, I de Moran de casos conferidos à mão. |
| **Validação científica** | **Não realizada.** Os dados são sintéticos e não constituem evidência científica. A alocação por causa é descritiva (proporcional), não causal. |
| **Validação empírica com dados reais** | **Não realizada** nesta bateria (testes de rede não executados). Sub-registro, comparabilidade histórica de códigos e hipóteses estatísticas continuam fora do alcance dos testes. |
