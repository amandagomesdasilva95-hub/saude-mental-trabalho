<img src="imagens/faixa.png" width="100%" alt="Saúde mental e trabalho. Estudo de caso de RH com dados reais do INSS.">

# Saúde mental e trabalho

[![Pipeline](https://github.com/amandagomesdasilva95-hub/saude-mental-trabalho/actions/workflows/pipeline.yml/badge.svg)](https://github.com/amandagomesdasilva95-hub/saude-mental-trabalho/actions/workflows/pipeline.yml)

Estudo de caso de RH: **quem se afasta por saúde mental, por quê, quanto custa e onde a empresa deve agir primeiro**. Um pipeline baixa os dados do INSS, soma, testa e atualiza painel e insights.

### [Abrir o painel](https://amandagomesdasilva95-hub.github.io/saude-mental-trabalho/)

[![Página de insights do painel](imagens/painel.png)](https://amandagomesdasilva95-hub.github.io/saude-mental-trabalho/)

> **Dados reais e públicos:** 13 milhões de afastamentos do [INSS](https://dadosabertos.inss.gov.br/dataset/beneficios-concedidos-plano-de-dados-abertos-jun-2023-a-dez-2027), de junho de 2023 a novembro de 2026, e o total de empregados do [IBGE](https://sidra.ibge.gov.br/tabela/4097).

## O problema

O RH sabe que os afastamentos por saúde mental pesam, mas costuma decidir sem três respostas: o problema ainda cresce, quem é mais atingido e se um programa de prevenção se paga. A norma [NR-1](https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/inspecao-do-trabalho/manuais-e-publicacoes/2026/perguntas-e-respostas-gro-pgr-maio-2026) também passou a exigir que a empresa avalie riscos psicossociais, como sobrecarga e assédio.

## O que os dados mostraram

Empregados com carteira, de dezembro de 2025 a novembro de 2026:

| Pergunta | Resposta |
|---|---|
| Ainda cresce? | **Não, mas o nível segue alto.** Foram 281.958 afastamentos, 5% a menos que no ano anterior. São 14,9% do total, ou 1 em cada 7 |
| O que mudou? | **Os casos ligados ao trabalho dobraram:** de 15.059 para 30.002 |
| Quem se afasta mais? | Mulheres: 10,9 por mil empregadas ao ano, contra 4,0 por mil homens |
| Em que idade pesa mais? | De 30 a 39 anos, 19,7% dos afastamentos são por saúde mental |
| Por qual motivo? | Ansiedade e depressão somam 71% dos casos |
| Quanto custa? | R$ 6,3 mil de custo direto por afastamento |

**A conclusão que muda a decisão:** uma empresa com 500 empregados espera cerca de 3,4 afastamentos por ano, com custo direto de R$ 22 mil. **Só o custo direto não paga um programa caro.** O argumento mais forte é o risco: os casos ligados ao trabalho dobraram, e quem volta desse afastamento tem 12 meses de estabilidade.

## Recomendação para o RH

| Ordem | Ação | Como medir |
|---|---|---|
| 1 | Incluir carga de trabalho, metas e assédio no mapa de riscos e registrar o que foi feito | Áreas avaliadas e ações concluídas |
| 2 | Treinar gestores e oferecer consulta rápida, com foco em ansiedade e depressão | Tempo até a primeira consulta |
| 3 | Comparar carga e jornada entre homens e mulheres da mesma área | Diferença na taxa de afastamento |
| 4 | Só propor programa maior depois de somar rotatividade e queda de produção | Resultado no simulador |

O painel tem um **simulador**: com número de empregados, salário e custo do programa, ele mostra se o investimento se paga.

**Uso responsável:** estes dados servem para melhorar o trabalho. Nunca devem ser usados para contratar, promover ou desligar alguém.

## Como funciona

```mermaid
flowchart LR
    A[INSS e IBGE<br>fontes oficiais] --> B{Mês novo ou<br>corrigido?}
    B -->|sim| S[Silver<br>totais por mês,<br>sem pessoas]
    B -->|não| G
    S --> G[Gold<br>regras de negócio]
    G --> Q{Testes}
    Q -->|aprovado| I[Insights<br>e painel]
    Q -->|reprovado| X[Desfaz<br>e avisa]
```

| Problema real da fonte | Como o pipeline resolve |
|---|---|
| Planilhas de 100 MB por mês, com até 890 mil linhas | Lê com DuckDB em segundos e guarda só os totais |
| **O INSS mudou o nome e a ordem das colunas várias vezes** | Acha cada coluna pelo nome aproximado. Se uma sumir, a carga para |
| Título antes do cabeçalho em alguns meses | Procura em que linha estão os nomes das colunas |
| O código do benefício troca de coluna | Lê as duas e usa a que tem o código |
| Registros sem diagnóstico subiram de 1% para mais de 5% | Ficam fora da parcela. Sem isso, a queda pareceria maior do que é |
| **O campo de atividade marca quase todos os empregados como "comerciário"** | Descartado: não permite comparar setores |
| **O INSS recusa consultas vindas dos servidores do GitHub** | O mês novo é carregado fora do GitHub, com um comando. No GitHub, o painel usa os totais já salvos e avisa na tela |
| O INSS pode corrigir um mês já publicado | O mês inteiro é substituído, sem duplicar |

**Privacidade:** a data de nascimento é usada só para calcular a idade, e o município não é lido. A tabela com uma linha por pessoa é temporária e some logo depois da soma. O painel não mostra motivo ou idade com menos de 10 casos.

**Conferência:** a soma de 2025 deu 550.690 afastamentos por saúde mental, contra cerca de [546 mil divulgados na imprensa](https://www.folhape.com.br/economia/crescem-afastamentos-por-transtornos-mentais-no-brasil/489221/), diferença de 0,8%.

## Regras de cálculo

| Indicador | Regra |
|---|---|
| Afastamento por saúde mental | Auxílio por incapacidade (códigos 31 e 91) com diagnóstico do capítulo F da classificação de doenças |
| Ligado ao trabalho | Código 91, auxílio por acidente ou doença do trabalho |
| Parcela | Saúde mental ÷ afastamentos com diagnóstico informado |
| Taxa por mil | Afastamentos em 12 meses ÷ empregados com carteira (IBGE, média de quatro trimestres; divisão por sexo do Censo 2022) |
| Duração média | Do início ao fim do benefício, de 1 dia a 2 anos |
| Custo direto | (15 dias de salário + adicional de 50% para cobrir a ausência) + 8% de FGTS |

A empresa paga os 15 primeiros dias e o INSS paga o restante ([Lei 8.213, artigos 59 e 60](https://www.planalto.gov.br/ccivil_03/leis/l8213cons.htm)). A estabilidade de 12 meses está no artigo 118.

## Limites

- Só aparecem afastamentos longos, em geral acima de 15 dias. Atestados curtos ficam de fora.
- Os dados mostram quem se afasta, não a causa. A parcela ligada ao trabalho também subiu nas outras doenças, de 12% para 15%, então parte do aumento pode vir da análise do INSS.
- Parte da queda no total vem do aumento de registros sem diagnóstico.
- Uma pessoa pode ter mais de um afastamento.
- O estado pode ser o da agência que analisou o pedido, não o da residência.
- Esgotamento profissional (burnout) tem outro código e fica fora da conta.
- O custo usa o salário médio e supõe cobertura com hora extra. Não inclui rotatividade, queda de produção nem processos.

## Tabelas

| Tabela | Granularidade (1 linha por) |
|---|---|
| `tb_silver_afastamentos` | mês, estado, sexo, faixa etária, motivo e ligação com o trabalho |
| `tb_silver_empregos` | estado e sexo |
| `tb_gold_meses` | mês, estado e sexo |
| `tb_gold_motivos` | estado, sexo e motivo, em 12 meses |
| `tb_gold_idades` | estado, sexo e faixa etária, em 12 meses |
| `tb_gold_taxas` | estado e sexo, em 12 meses |
| `tb_controle_meses` | mês carregado |

## Testes

- **19 testes no código:** formatos do INSS, mês repetido, mês corrigido, mês incompleto, INSS e IBGE fora do ar, custo e privacidade.
- **9 testes nos dados, a cada execução:** o painel só é atualizado se todos passarem.

## Como executar

```bash
pip install -r requirements.txt
python src/pipeline.py
python -m http.server -d saida/painel
```

Depois, abra `http://localhost:8000`. A primeira execução parte dos totais em `dados/`.

### Carregar um mês novo

O INSS publica um arquivo por mês. Este comando acha o mês que falta, carrega, testa e grava os totais em `dados/`:

```bash
python src/pipeline.py --salvar
```

Ao enviar `dados/` para o GitHub, o painel é testado e publicado de novo automaticamente.

**Tecnologias:** Python, SQL, DuckDB, API REST, pytest, JavaScript, GitHub Actions e GitHub Pages.

Projeto de **Amanda Gomes** · [Portfólio](https://github.com/amandagomesdasilva95-hub)
