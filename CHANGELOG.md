# Histórico de alterações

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
