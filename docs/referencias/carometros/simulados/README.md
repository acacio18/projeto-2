# Carômetro simulado

Carômetro **fictício** no mesmo formato do carômetro da turma exportado pelo SUAP:
- A4 em pé, grade de 5 colunas por 4 linhas;
- em cada célula, a foto (3 × 4), a matrícula de 12 dígitos em negrito e o nome;
- quem está sem foto aparece com uma silhueta cinza.

**Os rostos são desenhos gerados pelo programa** (`tests/apoio/carometro_simulado.py`). Não são fotos de pessoas reais, públicas ou não, nem personagens com direito autoral. Cada matrícula gera sempre o mesmo desenho.

## Alunos

- Os 32 alunos do boletim de exemplo, com **as mesmas matrículas** dos boletins simulados (`../../boletins/simulados/`). As fotos se ligam a eles pela matrícula.
- Dois alunos que não estão nos boletins (Clara Monteiro Azevedo e Davi Nogueira Prado), para testar o aviso de "foto guardada, mas o aluno ainda não está em nenhum diário".
- Três alunos com a silhueta de "sem foto": Pedro Augusto Martins da Silva, Vinícius Rezende Candido e Davi Nogueira Prado.

## Como usar

Em **Importações → Enviar boletins**, envie este PDF no campo "Carômetro da turma", sozinho ou junto com os boletins. Depois, nas abas do diário, o nome dos alunos com foto vira um botão: ao clicar, aparece a foto.

Para gerar de novo:

```powershell
.\.venv\Scripts\python -m tests.apoio.carometro_simulado --saida docs\referencias\carometros\simulados
```
