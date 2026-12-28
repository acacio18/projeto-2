# Fórmulas, regras e indicadores (E4)

Como o SUAP V2 calcula cada número que mostra. Para cada um, o texto diz de onde vem (artigo do Regimento Didático dos Cursos Técnicos Integrados, IFPB 2024, ou decisão registrada em [14-decisoes-pendencias.md](../planejamento/14-decisoes-pendencias.md)) e onde está no código.

As regras ficam em `dominio/regras` e a estatística em `dominio/estatistica`. São funções puras, sem Django, com `Decimal`. Os limiares vêm de `notas.ParametroRegra` (`apps/analytics/parametros.py`).

## Princípios

- **O boletim é oficial.** MD, NAF, MFD, faltas e frequência lidos do PDF não são substituídos. O sistema só confere as contas e aponta diferenças (aviso na importação).
- **Sem arredondamento próprio** (PRC-01, decisão de 14/11/2026). O Regimento não define arredondamento. As contas do sistema são exatas: um 69,5 continua abaixo de 70. Na tela, os números aparecem com até 2 casas.
- **Nota ausente não é zero.** "–" fica fora das contas e é contado à parte ("Sem nota").
- **Estimativa, não resultado.** A situação projetada nunca diz "Reprovado". Quem decide é o Conselho de Classe (Arts. 51, 56 e 92 §2), e cada situação traz o motivo e o artigo.
- **Interpretações.** Onde o Regimento é ambíguo, vale a leitura mais favorável ao estudante e coerente com o texto (decisão do usuário, 14/11/2026).
- **Só até o corte.** Entram só as etapas até o bimestre informado no envio (PRC-17). Com corte antes do 4º bimestre, MD, AF e MFD do boletim não são usadas.
- **Quem fica de fora:** alunos cancelados ficam fora de tudo. Os marcados "fora de rankings e comparações" (Art. 72) ficam fora das estatísticas e do ranking, mas mantêm a sua situação e a sua frequência.

## Regras do Regimento (`dominio/regras`)

| Regra | Fórmula | Fonte | Código |
|---|---|---|---|
| Média anual (MA) | (N1 + N2 + N3 + N4) / 4, só com as 4 etapas lançadas | Art. 55 II | `medias.media_anual` |
| Recuperação bimestral | nota da etapa < 70 | Art. 63 | `medias.precisa_de_recuperacao` |
| Nota registrada | maior entre a média bimestral e a recuperação | Art. 63 §1 | `medias.nota_registrada` |
| Rendimento satisfatório | nota da etapa ≥ 70 | Art. 64; PRC-05 | `medias.rendimento_satisfatorio` |
| Média final (MF) | (6·MA + 4·AF) / 10 | Art. 91 | `medias.media_final` |
| Nota mínima na AF | ⌈(500 − 6·MA) / 4⌉; sem nota possível se passar de 100 | Art. 89 §1, Anexo 01 | `medias.nota_minima_na_avaliacao_final` |
| Limite de faltas | 25% das aulas previstas (parte inteira) | Art. 77 | `frequencia.faltas_permitidas` |
| Presença | (aulas − faltas) / aulas × 100 | Arts. 88 e 89 | `frequencia.percentual_de_presenca` |
| Frequência global | soma de aulas e faltas de todos os diários da turma no ano | Art. 88; PRC-03 | `frequencia.frequencia_global` |

A fórmula da nota mínima na AF reproduz os 53 pontos do Anexo 01 (MA 69 → 22 … MA 17 → 100). O teste `test_nota_minima_na_af_reproduz_o_anexo_01` confere a tabela inteira, transcrita do PDF do Regimento.

### Situação projetada de um componente (`situacao.situacao_do_componente`)

| Situação | Quando | Artigos |
|---|---|---|
| Cancelado | matrícula cancelada no SUAP | — |
| Em curso | ainda falta alguma das 4 notas | Art. 55 II |
| Risco de retenção | frequência **global** do ano < 75% (só quando todos os diários da turma estão importados) | Arts. 88 e 94 I |
| Aprovação projetada | MA ≥ 70 | Art. 88 |
| Aprovação projetada após a AF | fez a AF e MF ≥ 50 | Art. 91 |
| Conselho de Classe Final | fez a AF e MF < 50 | Arts. 91 e 92 |
| Avaliação Final | 40 ≤ MA < 70 (MA = 40 incluída, PRC-02), com a nota mínima | Arts. 89 e 91, Anexo 01 |
| Avaliação Final (média abaixo de 40) | 17 ≤ MA < 40: tem AF se estiver assim em até 3 componentes | Art. 89 §1, Anexo 01 |
| Conselho de Classe do 4º bimestre | MA < 17: nem 100 na AF chega à MF 50 | Art. 89 §2 |

### Situação do estudante no ano (`situacao.situacao_do_estudante`)

Junta todos os componentes. Os componentes optativos não contam (Art. 68).

| Situação | Quando |
|---|---|
| Risco de retenção | MA < 40 em mais de 6 componentes (Art. 94 II), MF < 50 em mais de 3 (Art. 94 III) ou frequência global baixa |
| Conselho de Classe do 4º bimestre | MA < 40 em 4 a 6 componentes, ou algum componente sem nota possível na AF (Art. 89 §2) |
| Conselho de Classe Final | MF < 50 em até 3 componentes, com possível Progressão Parcial (Arts. 92 e 93) |
| Em curso, AF ou aprovação | a pior situação restante entre os componentes |

A tela do diário mostra a situação **do componente**. A do estudante no ano depende de todos os diários da turma e entra nos painéis (E6).

## Estatística (`dominio/estatistica/descritiva.py`)

| Indicador | Definição |
|---|---|
| Alunos com nota / Sem nota | notas presentes / "–" |
| Média | soma / n |
| Mediana, 1º e 3º quartis | método inclusivo: posição (n − 1)·p com interpolação linear, igual ao QUARTIL.INC do Excel e ao padrão do numpy |
| Moda | valores mais frequentes; "não há" quando nenhum se repete; com mais de 3 empatados, a tela mostra quantos são |
| Variância e desvio-padrão | **populacionais** (÷ n): a turma é a população, não uma amostra (PRC-10) |
| Mínima, máxima, amplitude, IQR | — |
| Coeficiente de variação | desvio / média × 100. Leitura: até 15% homogênea, até 30% dispersão média, acima disso heterogênea (convenção usual em estatística) |
| % com 70 ou mais / % abaixo de 40 | sobre os alunos com nota |
| Faixas de desempenho | Crítica [0, 40), Mediana [40, 70), Boa [70, 86), Excelente [86, 100] (PRC-06) |
| z-score | (nota − média) / desvio; vazio se todos tiraram o mesmo |
| Posição (ranking, ID 22) | ranking denso: maior nota em 1º, empates na mesma posição, sem pular números. Só para professores e coordenação |
| "À frente de X% da turma" (painel do estudante, ID 20) | `a_frente_de`: % dos colegas (o próprio estudante sai da conta uma vez) com média de referência **menor**; empates não contam. Sem nomes dos colegas. No painel do estudante aparece só este percentual, porque o ranking denso ("11º" com muitos empates acima) confundia ao lado dele |

A coluna de referência é a MD do boletim quando o corte é o 4º bimestre. Antes disso, é a média das notas lançadas até o corte.

## Alerta para o Conselho de Classe (Art. 64)

Por etapa: alunos com nota < 70 / alunos com nota. O alerta aparece quando a proporção passa de 30% (30% exatos não disparam).

## Índice de recuperação (ID 24, `dominio/estatistica/recuperacao.py`)

O boletim não traz a nota da recuperação bimestral separada, só a nota já registrada (Art. 63 §1). Por isso o índice mede as recuperações que o boletim deixa ver:

- **Entre bimestres:** para cada aluno e cada etapa k com nota < 70 seguida de uma etapa k+1 lançada, conta se a nota k+1 chegou a 70. O índice é recuperados / casos, e o ganho médio é a média de (nota k+1 − nota k).
- **Na Avaliação Final:** dos que fizeram a AF, quantos chegaram à MF 50. O ganho médio é a média de (MFD − MD).

## Frequência na tela

- "Faltas até o limite" = 25% das aulas previstas no diário − faltas até o corte.
- Alerta (amarelo) quando as faltas já passaram da metade do permitido; erro (vermelho) quando passaram do limite.
- Aulas dadas: as "Aulas Ministradas" do boletim. Com corte antes do 4º bimestre num boletim completo, contam as aulas previstas proporcionais ao corte.
- As faltas são as brutas do boletim, porque abonos e justificativas (Arts. 78 a 84 e 94 §1) não aparecem nele.

## Guarda dos resultados

`apps/analytics/servicos.indicadores_da_versao` calcula na primeira vez que a versão é aberta e guarda em `SnapshotIndicadores`. A assinatura reúne três coisas, e um snapshot novo é criado sempre que uma delas muda:
- a versão do cálculo;
- os limiares e as confirmações;
- os alunos fora das comparações.

Os snapshots antigos ficam como histórico do que foi mostrado.

## Learning analytics (E5, `dominio/analise`)

Tudo nesta seção é **estimativa de apoio**, com o motivo à mostra. A decisão é do professor e do Conselho de Classe.

### Nível de risco (ID 8, `risco.avaliar`)

O critério principal é a **qualidade da nota**, na escala definida pelo usuário em 14/11/2026. Os limites ficam no parâmetro `RISCO_LIMITES` = 30;40;70;80.

| Nível | Nota | Leitura |
|---|---|---|
| Adequado | ≥ 80 | bom a ótimo |
| Atenção | [70, 80) | na média, mas sem folga ("mais ou menos") |
| Risco moderado | [40, 70) | abaixo de 70: algo está acontecendo |
| Risco alto | [30, 40) | abaixo de 40: está indo mal |
| Risco crítico | < 30 | situação péssima |

A nota avaliada é a de referência: a MD, com o ano completo, ou a média até o corte. Se a última nota lançada estiver numa faixa pior, vale a pior. Outros fatores só **aumentam** o nível:

| Fator | Nível mínimo | Fundamento |
|---|---|---|
| Rendimento nulo em todas as etapas lançadas | crítico | Art. 95 |
| Faltas acima de 25% das aulas previstas | crítico | Arts. 77, 94 I e 95 |
| Faltas acima da metade das permitidas | moderado | Art. 77 |
| Queda de 15 pontos ou mais entre bimestres seguidos (`RISCO_QUEDA_PONTOS`) | atenção | proposta do projeto, ajustável |
| Etapa até o corte sem nota | atenção | Arts. 59 a 61 (reposição) |

### Projeção (ID 25, `projecao.projetar`)

- **Média necessária** nos bimestres restantes = (70 × 4 − soma das notas lançadas) ÷ bimestres restantes. Uma etapa já passada sem nota conta como restante, porque pode ser reposta.
- **Já garantida:** a média necessária é ≤ 0.
- **Alcançável:** a média necessária é ≤ 100. O texto diz se o ritmo atual basta e, se não, de quanto precisaria na AF mantendo a média atual (Anexo 01).
- **Depende da AF:** nem 100 nos restantes leva a média anual a 70. O texto mostra a média anual máxima possível e a AF necessária com a média atual. Se nem 100 na AF basta, a situação vai ao Conselho de Classe (Art. 89 §2).
- **Sem projeção:** com o ano completo, a situação da E4 já diz o que falta.

### Recomendações (ID 26, `recomendacoes`)

O catálogo foi escrito pelo projeto (PRC-15). Cada sugestão tem um fundamento:
- **no Regimento:** Arts. 59 a 64, 88 a 92 e 95, e o Anexo 01;
- **na pesquisa educacional:** Black e Wiliam (1998), Hattie e Timperley (2007), Roediger e Karpicke (2006), Dunlosky et al. (2013) e Topping (2005).

Como funcionam:
- **Prioridade:** as sugestões disparam por regra, da mais urgente para a menos urgente: frequência, Conselho, Avaliação Final, nota ausente, recuperação do bimestre, queda e devolutiva/estudo ativo.
- **Exibição:** a tela mostra as **3 mais urgentes** por estudante. O texto completo fica numa legenda única.
- **Para a turma:** há sugestões quando o alerta do Art. 64 dispara, quando a média da turma fica abaixo de 70, quando o CV passa de 30% (turma heterogênea) e quando menos da metade se recupera entre bimestres (com pelo menos 5 casos).

### Comparações (ID 9, `comparacao.comparar`)

- **O que entra:** a versão vigente de cada diário, sempre dentro do escopo de quem pede.
- **O que se compara:** os mesmos indicadores da E4 para cada diário e a diferença da média de cada um para a média de todos os alunos juntos.
- **Avisos:** grupos com menos de `COMPARACAO_N_MINIMO` (5) alunos levam aviso, e diários em bimestres de corte diferentes também.
- **Boxplot:** mínima, Q1, mediana, Q3 e máxima numa escala de 0 a 100, com uma linha em 70.
- **Sem teste de significância**, para não apresentar acaso como conclusão.
- **Atalhos:** outras disciplinas da mesma turma, outras turmas da mesma disciplina no mesmo ano e a mesma disciplina em outros anos.

### Modelo estatístico opcional (ID 25, camada b, `modelo`)

**Desligado por padrão.** Liga-se com `ANALYTICS_MODELO_ESTATISTICO=True` no `.env`.

- **Variáveis:** média até o corte, última nota lançada e proporção de faltas sobre as aulas dadas.
- **Desfecho:** MD final < 70.
- **Dados de treino:** os alunos de anos anteriores do mesmo curso, a partir das versões completas e vigentes, recortados no mesmo bimestre.
- **Método:** regressão logística por mínimos quadrados reponderados, com penalidade L2 de 0,1 que não se aplica ao intercepto.
- **Validação temporal:** treina nos anos antigos e testa no mais recente.
- **Quando aparece:** com 2 anos ou mais, 30 alunos ou mais, os dois desfechos presentes e **AUC ≥ 0,7** na validação. Aí retreina com todos os anos e mostra a "chance estimada de ficar abaixo de 70" de cada estudante, junto com a AUC e os anos usados.
- **Métricas calculadas:** AUC (Mann-Whitney), Brier, sensibilidade e especificidade no limiar de 50%.

## Painéis (E6, `apps/paineis`)

Os painéis não fazem contas novas: leem o snapshot de cada versão vigente (`indicadores_da_versao`) e os parâmetros do ano letivo (`regras_do_ano`, que é `parametros.carregar` em 31/12 do ano).

| Número na tela | Origem |
|---|---|
| Média do diário (cartões, turma, outros anos) | `descritiva.resumir` das médias de referência dos alunos que contam (sem cancelados e "fora das comparações"); igual à média da coluna MD do snapshot com o ano completo |
| "% com 70+" na turma | `percentual_satisfatorio` do mesmo resumo, com o limite `rendimento_satisfatorio_minimo` |
| Alerta do Art. 64 | colunas do snapshot com `conselho.dispara` |
| Em risco | estudantes com risco ALTO ou CRÍTICO no snapshot (`NIVEIS_DE_RISCO_ALTO`) |
| Cor das células (mapa da turma, notas do estudante) | faixa de desempenho da nota (`FAIXAS_DESEMPENHO`, PRC-06); o número continua escrito na célula |
| Situação do ano (turma e estudante) | `situacao.situacao_do_estudante` com os componentes **visíveis** para quem olha (o professor vê só os seus diários e a tela avisa) |
| Média do estudante no ano | média simples das médias de referência das disciplinas visíveis; só apoio visual, sem valor normativo |
| Histograma | faixas de 10 pontos, [0, 10) … [90, 100] (a última inclui o 100) |
| Diferenças entre versões | por matrícula: nota e faltas de cada bimestre, MD, AF, MFD, total de faltas e situação no SUAP; estudantes que entraram ou saíram |
