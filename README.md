# Análise de Evasão — Bootcamps Regulares SoulCode (~2 Anos)

Projeto analítico focado em diagnosticar a **evasão de alunos** nos bootcamps concluídos da modalidade **Regular** da SoulCode Academy ao longo de uma janela aproximada de **2 anos (`29/09/2024` a `20/09/2026`)**, entendendo as **turmas**, os **temas/matérias** com maior evasão e o **perfil dos evadidos**, sem exposição de dados pessoais (PII).

---

## Modalidades de Bootcamp na SoulCode

- **Regular:** empresa solicita a demanda; a SoulCode busca, recruta e seleciona os candidatos para a empresa *(escopo desta análise)*.
- **ONGs:** bootcamps voltados para ONGs e seu público/pessoal.
- **Corporativos:** turmas fechadas para um grupo específico de uma empresa.

---

## Processo Analítico

1. **Exportação dos CSVs (`data/`):** arquivos por turma (`turma_*.csv`) e base de distratos (`distratos_motivos.csv`) exportados da plataforma (mantidos fora do versionamento por conterem PII).
2. **Tratamento e Auditoria (`notebooks/01_tratamento_e_auditoria_dados.ipynb` + `domain/tratamento_csv.py`):**
   - Ignora arquivos vazios (`turma_cz02_alunos.csv`, `turma_lt02_alunos.csv`) e remove exportações duplicadas (`turma_act1_alunos (2).csv`).
   - Cruza os evadidos com `distratos_motivos.csv` (removendo registros de teste) para enriquecer com **motivo** e **momento do distrato** (`130` de `316` evadidos = `41,1%`), antes de descartar qualquer PII.
   - Remove estritamente colunas de PII (`nome`, `email`, `cid` e `data_nascimento` bruta — mantidas apenas `idade` e `faixa_etaria`).
   - Consolida a evasão (`evadido = True` para `status_matricula` em `{"Evasão", "Desistente"}`), preservando a abertura entre os dois rótulos.
   - Gera os datasets tratados em `data_tratada/`:
     - `alunos_bootcamps_tratado.csv`
     - `alunos_evadidos.csv`
     - `resumo_por_turma.csv`
     - `resumo_por_area_materia.csv`
     - `resumo_motivos_evasao.csv`
     - `auditoria_ingestao.csv`
3. **Análise Macro, Micro e Conclusões (`notebooks/02_analise_macro_micro_evasao.ipynb`):**
   - **Macro:** visão geral da evasão, ranking de **temas/matérias** (`area_materia`) e ranking de **turmas** (taxa % e volume absoluto).
   - **Micro (Perfil):** gênero, idade/faixa etária, estado civil, localização (região, UF, cidades) e indicadores complementares (PCD, inglês, empregabilidade e desempenho).
   - **Conclusões:** síntese executiva pronta para estruturar a apresentação no Google Apresentações.

---

## Estrutura do Repositório

```text
.
├── domain/
│   ├── __init__.py
│   └── tratamento_csv.py       # Ingestão, deduplicação, anonimização (zero PII) e agregações
├── notebooks/
│   ├── 01_tratamento_e_auditoria_dados.ipynb
│   └── 02_analise_macro_micro_evasao.ipynb
├── tests/
│   ├── __init__.py
│   └── teste_tratamento_csv.py # Testes unitários do pipeline de tratamento e privacidade
├── data/                       # CSVs brutos exportados (ignorado no Git)
├── data_tratada/               # CSVs tratados sem PII (ignorado no Git)
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

## Privacidade (Zero PII)

- As pastas `data/` e `data_tratada/` permanecem estritamente fora do controle de versão (`.gitignore`).
- O pipeline em `domain/tratamento_csv.py` descarta automaticamente `nome`, `email`, `cid` e `data_nascimento` bruta antes de salvar qualquer base tratada, comportamento validado em `tests/teste_tratamento_csv.py`.

---

## Como Executar

1. **Instale as dependências:**
   ```powershell
   pip install -r requirements.txt
   ```

2. **Execute os testes unitários:**
   ```powershell
   python -m unittest discover -s tests -p "teste_*.py" -v
   ```

3. **Execute os notebooks em ordem:**
   - `notebooks/01_tratamento_e_auditoria_dados.ipynb` — gera e audita os arquivos em `data_tratada/`.
   - `notebooks/02_analise_macro_micro_evasao.ipynb` — executa a análise macro, micro e a síntese executiva.
