# Histórico de alterações

## 0.10.2

- Adiciona em `artigos/recuperacao-e0` os arquivos nacionais (`mosaico_br_ANO.csv`) que sustentam a Tabela 1. A biblioteca não mudou.

## 0.10.1

- Adiciona a pasta `artigos/recuperacao-e0` com o material de reprodução de um artigo (roteiro e tabelas). A biblioteca não mudou.

## 0.10.0
- `tabua_de_vida(..., faixa_final=90)` usa 20 faixas (0, 1-4, ..., 85-89, 90 e mais), com o mesmo método da ampliação do EXPVIDA; a população por faixa precisa ser informada, porque o POPSVS só traz o 80 e mais. O padrão continua com 18 faixas.
- Ambos os sexos: `sexo="0"` na tábua (com `somar_sexos`), em `agregar(..., ambos_sexos=True)`, em `expectativa_de_vida` e em `--sexo 0` na linha de comando; o nax das faixas 0 e 1-4 usa a média dos coeficientes de homens e mulheres.
- Filtro de causa por prefixo de até 4 caracteres do CID (por exemplo `B342`), com `tamanho_causa` em `contar_obitos`; os filtros por grupo e por intervalo de 3 caracteres não mudaram.

## 0.9.0

- Adiciona API `decompor_por_causa` para alocação proporcional descritiva das contribuições de Arriaga por cinco grupos de causas.
- Inclui resíduo de alocação quando a diferença das taxas totais por idade é nula ou quase nula.
- Mantém inalterada a função clássica `decompor`.

## 0.8.1
- Correção: com `causa`, o filtro dividia os óbitos da causa pela população inteira e inflava o e0 (em dado sintético, de 76,1 para 122,2 anos). Agora o cálculo usa a tábua com a causa eliminada: `e0` continua sendo o total e as linhas ganham `e0_sem_causa`, `ganho_e0`, `obitos_causa` e intervalos de 95% por simulação de Poisson.
- `procedencia()` informa o método da causa eliminada.
- Sem `causa`, os resultados não mudam.

## 0.8.0
- Filtro opcional por grupo de causa de morte (capítulos da CID-10 a partir de CAUSABAS), com `preservar_causa` em `contar_obitos` e o argumento `causa` em `expectativa_de_vida`.
- Opções opcionais na linha de comando: `--cache`, `--ano-inicial`/`--ano-final` e `--causa`.
- Exportação opcional para JSON (`--json`), sem alterar o CSV.
- Avisos de cobertura (anos sem dados ou poucos municípios), que nunca interrompem o cálculo.
- Função `procedencia` com fontes, parâmetros, limites de supressão, simulações e semente.
- `decompor` (Arriaga) exportada no pacote; `__version__` alinhada ao pyproject.toml.

## 0.7.2
- Validação com dados reais que roda sem internet e no CI: a tábua de vida reproduz os indicadores publicados pelo EXPVIDA para as 27 UFs e o Brasil, 6 períodos (2000-2024), homens e mulheres (2.016 comparações, diferença máxima igual ao arredondamento do arquivo).
- Incluídos em tests/ os agregados do EXPVIDA usados nessa validação (óbitos e pessoas-ano por idade; nenhum registro individual).

## 0.7.1
- Download do DATASUS com até quatro tentativas, novas conexões FTP e espera progressiva em falhas de rede; erro 550 continua indicando arquivo ausente sem repetição.
- Testes offline para sucesso após falhas, esgotamento das tentativas e arquivo inexistente.
- Renomeada a fixture territorial para evitar coleta indevida pelo pytest.

## 0.7.0
- Documentação completa de instalação, dados, método e limites de interpretação.
- Implementação da fórmula clássica de decomposição de Arriaga (1984), com efeitos diretos e indiretos mais interação.
- Metadados de citação em CITATION.cff.
- Rascunho de artigo no formato JOSS e referências bibliográficas.
- Correções nos fixtures DBF dos testes e remoção de código de inventário não utilizado do módulo DBC.

## 0.6.0
- Interface de alto nível para baixar e processar dados do SIM e POPSVS.
- Comando de linha de comando e exemplo para o Acre.
- Validação externa do Acre 2015-2019 marcada para execução com rede.

## 0.5.0
- Supressão de indicadores de territórios abaixo dos limites de óbitos ou população.
- Registro explícito do motivo da supressão.

## 0.4.0
- Componentes l, L e T disponíveis nas tábuas de vida.
- Decomposição exata da diferença de e0 por faixa etária.

## 0.3.0
- Agregação por município, microrregião, UF e Brasil.
- Soma de óbitos e pessoas-ano em períodos históricos.
- Marcação de unidades com menos de 100 óbitos por sexo e período.

## 0.2.0
- Leitura de arquivos DBC e DBF do SIM.
- Leitura de população do POPSVS e cadastro municipal.
- Contagem agregada de óbitos sem persistir registros individuais.

## 0.1.0
- Estrutura inicial do pacote.
- Faixas etárias, tábua de vida abreviada e intervalo de confiança por simulação.
