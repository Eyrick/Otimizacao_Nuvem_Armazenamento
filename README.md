# Otimização de Armazenamento em Nuvem

Projeto Final de Projeto e Análise de Algoritmos (PAA) 2026.2, UFC, Campus de Russas.

Dado um conjunto de arquivos, cada um com tamanho (MB) e importância (1 a 100), e uma capacidade de armazenamento, o programa escolhe quais arquivos manter na nuvem para maximizar a importância total sem ultrapassar a capacidade. O problema é modelado como o Problema da Mochila 0/1.

## Integrantes

- Octávio Eyrick Almeida Galvão, Kauã Lucas Lima Costa, Ian Oliveira Silva, Sofia Duarte Rodrigues

## O problema

Para n arquivos com tamanhos wᵢ (MB, inteiros positivos), importâncias vᵢ (inteiros de 1 a 100) e capacidade C (MB, inteiro positivo), deseja-se escolher xᵢ ∈ {0, 1} que

```
maximize   Σ vᵢ · xᵢ
sujeito a  Σ wᵢ · xᵢ ≤ C
```

A importância é um julgamento do grupo (frequência de acesso e dificuldade de recriar o arquivo). Os tamanhos vêm do sistema de arquivos ou de instâncias geradas com semente fixa. A modelagem completa e a análise de complexidade estão no relatório do projeto.

## Algoritmos

| Algoritmo | Tempo | Espaço | Ótimo | Papel |
|---|---|---|---|---|
| Força Bruta (`src/forca_bruta.py`) | O(2ⁿ) | O(n) | Sim | Referência de correção |
| Programação Dinâmica (`src/programacao_dinamica.py`) | O(n · C) | O(n · C), ou O(C) só com o valor | Sim | Método principal |
| Guloso por razão vᵢ/wᵢ (`src/guloso.py`) | O(n log n) | O(n) | Não | Comparação de tempo e qualidade |

A Programação Dinâmica é pseudo-polinomial: seu custo depende do valor de C, não apenas do tamanho da entrada.

## Requisitos

- Python 3.10 ou superior.
- O programa, os testes, o gerador de exemplos e o script de experimentos usam apenas a biblioteca padrão.
- Os gráficos exigem o `matplotlib` (`pip install -r requirements.txt`). Sem ele, as tabelas são geradas normalmente e os gráficos são pulados, com um aviso.

Nos comandos abaixo, use `python3` no lugar de `python` se o seu sistema (Linux ou macOS) assim exigir.

## Como executar

Todos os comandos partem da raiz do projeto.

### Programa interativo

```
python main.py
```

O menu pergunta como obter os arquivos:

1. cadastro manual;
2. leitura de um CSV;
3. varredura de uma pasta do computador (todos os arquivos recebem importância 50; o programa oferece salvar um CSV para o grupo editar as importâncias);
4. instância sintética, com a quantidade de arquivos e a semente.

A capacidade é informada em MB ou como porcentagem do tamanho total (por exemplo, `30%`). Em seguida é possível executar cada algoritmo ou compará-los em uma tabela com importância, espaço usado, tempo e perda em relação ao ótimo. O programa pede confirmação antes de executar a Força Bruta com mais de 25 arquivos ou uma tabela de Programação Dinâmica com mais de 20 milhões de posições.

Para um teste rápido, use o CSV de exemplo: opção 2, caminho `data/exemplo.csv`, capacidade `30%`, e depois a opção 4 do menu seguinte (comparar os três).

### Formato do CSV

Com cabeçalho, codificação UTF-8 e separador vírgula (o ponto e vírgula do Excel em português também é aceito no programa):

```
nome,tamanho_mb,importancia
tcc_versao_final.pdf,12,95
```

### Testes

```
python -m unittest discover -s tests -v
```

Os testes cobrem o modelo, os três algoritmos (a Programação Dinâmica é comparada à Força Bruta em instâncias aleatórias, e o Guloso nunca pode superar o ótimo), a leitura de dados, o gerador, a interface e os scripts de experimentos. Se o `matplotlib` não estiver instalado, o teste dos gráficos é pulado.

### Exemplos grandes

```
python scripts/gerar_exemplos.py
```

Gera em `data/gerados/` CSVs de 50 a 100.000 arquivos e pastas de 100 e 1.000 arquivos, em três perfis (`uniforme`, `realista` e `correlacionado`). Essa pasta não é versionada: a mesma semente gera sempre os mesmos arquivos. As pastas são criadas com arquivos esparsos, que quase não ocupam disco em Linux e macOS. No Windows, use `--esparso` (exige disco NTFS); sem ele, pastas maiores que 1 GB são puladas. Em ambos os casos, prefira gerar as pastas fora de diretórios sincronizados (OneDrive, por exemplo): `--saida C:\temp\gerados`.

### Experimentos, tabelas e gráficos

```
python experiments/executar_experimentos.py
python experiments/gerar_tabelas_graficos.py
```

O primeiro script executa quatro experimentos e grava um CSV por experimento em `experiments/resultados/`, junto com `ambiente.txt` (máquina e parâmetros). O plano completo leva alguns minutos; `--rapido` executa uma versão reduzida para teste. O segundo script lê esses CSVs e grava `tabelas/` (Markdown e CSV) e `graficos/` (PNG) na mesma pasta.

| Experimento | O que mede |
|---|---|
| 1 | Crescimento do tempo com n (10 a 22 arquivos) nos três algoritmos |
| 2 | Programação Dinâmica com n e C variando isoladamente |
| 3 | Guloso de 1.000 a 100.000 arquivos |
| 4 | Perda do Guloso em relação ao ótimo em três perfis de instância |

Cada execução é medida três vezes e a mediana é registrada. Os scripts conferem que a Força Bruta e a Programação Dinâmica chegam ao mesmo valor e que o Guloso nunca o supera; se isso falhar, a execução é interrompida. Os tempos dependem da máquina, por isso `ambiente.txt` registra onde os dados foram obtidos.

## Estrutura do projeto

```
main.py                         ponto de entrada do programa interativo
requirements.txt                dependência opcional (matplotlib)
src/
  modelo.py                     Arquivo e Instancia, com validação dos dados
  resultado.py                  tipo Resultado compartilhado pelos algoritmos
  forca_bruta.py                Força Bruta
  programacao_dinamica.py       Programação Dinâmica (com tabela e só o valor)
  guloso.py                     Guloso por razão importância/tamanho
  leitura.py                    leitura de CSV e de pastas
  gerador.py                    instâncias sintéticas com semente
  cli.py                        menu interativo
tests/                          testes automatizados (unittest)
data/
  exemplo.csv                   instância pequena de exemplo
  gerados/                      exemplos grandes (gerados, não versionados)
scripts/
  gerar_exemplos.py             gera CSVs e pastas de exemplo
experiments/
  executar_experimentos.py      executa os experimentos
  gerar_tabelas_graficos.py     tabelas e gráficos a partir dos CSVs
  resultados/                   CSVs, tabelas e gráficos dos experimentos
```

## Reprodutibilidade

Todas as instâncias sintéticas usam `random.Random` com semente fixa (padrão 2026), de modo que os mesmos dados são gerados a cada execução. A semente de cada conjunto de arquivos depende de n e da repetição, mas não da capacidade: para um mesmo n e uma mesma repetição, as capacidades de 30%, 50% e 70% usam os mesmos arquivos, o que isola o efeito de C.
