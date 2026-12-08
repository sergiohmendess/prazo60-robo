# Prazo60

Vigilância de marcas e oposição para agentes de propriedade industrial.
Toda terça o sistema lê a RPI (Revista da Propriedade Industrial) do INPI, acha pedidos
novos parecidos com as marcas de uma carteira e calcula o prazo de 60 dias para oposição.

Versão atual: **0.1 — semana 1 (validação)**. Ainda não há site, painel nem minuta.

## O que já funciona

| Comando | O que faz | Saída |
| --- | --- | --- |
| `python -m prazo60 procuradores --ultimas 8` | Baixa as 8 últimas RPIs de Marcas e conta quantos processos cada procurador representa | `saida/procuradores.csv` + números no terminal |
| `python -m prazo60 casar --carteira carteira.csv --rpi dados/RM2917.zip` | Compara uma carteira de marcas com os pedidos abertos para oposição numa RPI | `saida/colisoes.csv` com nota, motivo e prazos |

A carteira é um CSV com as colunas `marca;classes;cliente;processo`
(classes separadas por espaço; `processo` é opcional e evita casar o cliente com ele mesmo).

## Como rodar no seu computador (Windows)

1. Instale o Python 3.12 em python.org (marque "Add Python to PATH").
2. Abra a pasta do projeto no terminal e rode `python -m pip install pytest`.
3. Rode os testes: `python -m pytest -q` (devem passar todos).
4. Rode `python -m prazo60 procuradores --ultimas 8`.

Não há dependências além do Python: tudo usa a biblioteca padrão.

## Execução automática (GitHub Actions)

O arquivo `.github/workflows/coleta-semanal.yml` roda toda terça às 18h17 (Brasília).
Para rodar agora: aba **Actions** → **Coleta semanal da RPI** → **Run workflow**.
O resultado fica para download em **Artifacts** na página da execução, por 30 dias.
Se algo falhar, o GitHub manda e-mail para o dono do repositório.

## Estrutura

```
prazo60/
  coletor.py       baixa RM<numero>.zip do portal do INPI (idempotente, 3 tentativas)
  parser.py        lê o XML em streaming (o arquivo semanal é grande)
  procuradores.py  agrega procuradores; acentos e maiúsculas não duplicam escritório
  casamento.py     nota de 0 a 100: fonética PT, radical, contenção, grafia, classe NCL
  prazo.py         prazo seguro (60º dia) e prazo estimado (próximo dia útil)
tests/             40 testes, incluindo 30 casos de casamento
```

## Manutenção

- **O INPI mudou o XML ou o endereço?** O job falha ou o comando avisa "nenhum procurador
  encontrado". Compare com o manual "layout .xml da RPI Marcas" e ajuste `parser.py`;
  o endereço do arquivo pode ser trocado pela variável `PRAZO60_URL_RPI`.
- **Número da RPI:** calculado a partir de RPI 2917 = 01/12/2026, uma por semana.
  Se o INPI pular ou repetir uma semana, ajuste `REFERENCIA` em `coletor.py`.
- **Calibrar o casamento:** acrescente o caso que errou em `tests/test_casamento.py`
  antes de mexer em `casamento.py`. O limiar de alerta é 70 (`LIMIAR_ALERTA`).
- **Prazos:** feriados estaduais, pontos facultativos e suspensões do INPI não são
  considerados. O "prazo seguro" nunca depende deles.

## Limites conhecidos (v0.1)

- Só compara o elemento nominativo; marcas figurativas sem nome ficam de fora.
- A nota é triagem para o agente decidir, não parecer jurídico.
- Endereço confirmado no portal do INPI em 08/12/2026: `revistas.inpi.gov.br/txt/RM<numero>.zip`.
  Quando a edição da semana ainda não saiu, o INPI responde com uma página HTML; o coletor
  pula essa edição. Se as 3 mais recentes faltarem, o job falha e avisa.
