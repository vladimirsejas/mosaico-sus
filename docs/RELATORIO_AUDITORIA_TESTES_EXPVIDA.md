# Auditoria de testes para EXPVIDA — Mosaico-SUS

**Data:** 09/12/2026  
**Repositório:** \`vladimirsejas/mosaico-sus\`  
**Branch:** \`expvida-bateria-90\`  
**Commit auditado:** \`ab6566e2e966377cd5007aadddd077cc10bdf1d8\`  
**Workflow:** [GitHub Actions — execução 48233922098](https://github.com/vladimirsejas/mosaico-sus/actions/runs/48233732861)

## Resultado automatizado

A suíte executou com sucesso em Python 3.9 e Python 3.12.

| Indicador | Python 3.9 | Python 3.12 |
|---|---:|---:|
| Cobertura total (linhas + ramificações) | 91,37% | 91,45% |
| Testes aprovados | 263 | 263 |
| Testes de rede excluídos | 4 | 4 |
| Resultado do job | sucesso | sucesso |

A configuração de CI mede cobertura de ramificações, gera \`coverage.xml\`, publica o artefato e exige pelo menos 90%.

## Cobertura por módulo — Python 3.12

| Módulo | Cobertura |
|---|---:|
| \`__init__.py\` | 100% |
| \`__main__.py\` | 94% |
| \`arriaga.py\` | 94% |
| \`arriaga_causas.py\` | 96% |
| \`causas.py\` | 100% |
| \`censo.py\` | 98% |
| \`cobertura.py\` | 82% |
| \`covariaveis.py\` | 90% |
| \`datasus.py\` | 86% |
| \`dbc.py\` | 71% |
| \`decomposicao_territorial.py\` | 88% |
| \`desigualdade.py\` | 93% |
| \`espacial.py\` | 84% |
| \`expectativa.py\` | 96% |
| \`exportacao.py\` | 100% |
| \`idades.py\` | 100% |
| \`incerteza.py\` | 95% |
| \`privacidade.py\` | 100% |
| \`qualidade.py\` | 95% |
| \`tabua.py\` | 98% |
| \`taxas.py\` | 93% |
| \`territorio.py\` | 97% |

## Testes acrescentados nesta etapa

- DBC/DBF: leitura de tabelas sintéticas, campos, tabelas sem registros, fluxo truncado, cabeçalhos inválidos, leitura de bits, decodificação Huffman e preservação do cabeçalho na conversão DBC→DBF.
- Arriaga: validação de dimensões, radix inicial e faixas sem sobreviventes.
- Arriaga por causa: oito cenários de validação de entradas, consistência de taxas e contribuições.
- Espacial: validação de número de permutações, alfa, mapas desconectados, TopoJSON sem objetos e contiguidade inválida.
- Incerteza: regimes de sorteio de Poisson, reprodutibilidade por semente, percentis, intervalo por causa e tábuas não calculáveis.
- Censo/SIDRA: respostas vazias, códigos desconhecidos, valores suprimidos, retentativas de consulta e população total zero.
- CLI: combinações incompatíveis de argumentos, período ausente ou conflitante e ausência de resultados calculáveis.

## Alteração de comportamento

Foi acrescentada validação de parâmetros em \`espacial.moran_global\` e \`espacial.lisa\`:
- permutações precisam ser um inteiro positivo;
- alfa do LISA precisa estar no intervalo (0, 1].

Isso evita divisão por zero, execução com parâmetros inválidos e resultados de significância sem interpretação definida.

## Lacunas que permanecem

A meta global de 90% foi atingida, mas isso não significa que cada módulo atingiu 90%. Os pontos que merecem a próxima rodada são:

1. **DBC (71%)** — ainda faltam caminhos de descompactação BLAST com fluxos válidos, referências ao dicionário, cópias sobrepostas, distâncias e códigos de comprimento. O teste de fluxo truncado não substitui uma bateria com arquivos DBC reais de referência.
2. **Espacial (84%)** — faltam caminhos de geometria e permutação, além de casos de fronteira. A malha real do IBGE está em teste marcado como rede e não entra na execução padrão.
3. **DATASUS (86%)** — faltam caminhos de parsing, registros malformados e algumas exceções de leitura.
4. **Decomposição territorial (88%)** — aprofundar supressão, população ausente por faixa, causa ausente e fechamento em dados sintéticos adversariais.
5. **Cobertura (82%)** — completar os limites de proporção e cenários de cobertura ausente.

## Interpretação correta

A cobertura mede quais linhas e ramificações do código foram executadas pelos testes. Ela não prova, isoladamente:
- validade dos dados do SIM e das populações;
- ausência de sub-registro;
- comparabilidade histórica de códigos territoriais;
- validade das hipóteses estatísticas;
- validade científica da interpretação dos resultados do EXPVIDA.

Os testes sintéticos verificam propriedades internas conhecidas, como fechamento aritmético, reprodutibilidade, regras de classificação e comportamento sob entradas controladas. Eles não substituem validação empírica com dados oficiais e documentação das fontes.

Os quatro testes marcados \`rede\` foram excluídos da execução padrão. A validação da malha real e de consultas externas deve ser executada separadamente, com registro da data e das respostas obtidas.

## Conclusão

A branch atingiu e ultrapassou o limiar configurado: 91,14% no Python 3.9 e 91,22% no Python 3.12, com 261 testes aprovados em cada ambiente. A próxima prioridade técnica não é aumentar artificialmente a porcentagem global, mas elevar a qualidade dos testes nos módulos DBC, espacial, DATASUS e decomposição territorial, que são particularmente relevantes para o fluxo de dados e para a pergunta científica do EXPVIDA.
