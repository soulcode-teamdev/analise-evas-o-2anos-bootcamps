# Análise de Perfil e Evasão de Bootcamps (Janela de 2 Anos)

Projeto analítico modular para mapeamento, higienização de catálogo e diagnóstico **macro, micro e de perfil da evasão de alunos** nos bootcamps e programas educacionais da SoulCode Academy ao longo de uma janela de **2 anos (`11/12/2024` a `11/12/2026`)**, utilizando dados do Moodle (`db_moodle`) estritamente em **modo somente leitura** e **sem exposição de dados pessoais (PII)**.

---

## Escopo e Etapas da Análise

### Etapa 1 — Mapeamento e Tratamento do Catálogo de Bootcamps
- Levantamento completo das categorias (`mdl_course_categories`) e comparação entre datas de criação (`timecreated`), início (`startdate`) e matrícula efetiva (`mdl_user_enrolments`) na janela de 2 anos.
- Detecção de cursos criados/iniciados em lote, categorias-rascunho marcadas com asterisco (`*`), ambientes de teste/exemplo e cursos-molde sem matrículas.
- Mapeamento de **parceiros e programas** por meio do vínculo `mdl_enrol` (`enrol = 'cohort'`) → `mdl_cohort` e campos customizados de curso (`mdl_customfield_field` / `mdl_customfield_data`: `marketplace`, `carreira`, `cargahoraria`).

### Etapa 2 — Análise Macro, Micro e Perfil dos Alunos Associado à Evasão
- **Tratamento oficial (`domain/evasao.py`):**
  - Exclusão automática de cursos de teste/exemplo e categorias-rascunho (`*`);
  - Corte de cursos-molde sem turma representativa (`< 10` alunos matriculados);
  - Deduplicação de clones de módulos dentro do mesmo programa/parceiro, priorizando a instância canônica com evidência real de engajamento/certificação.
- **Classificação multidimensional de retenção e evasão:**
  Como diversos cursos no Moodle não utilizam `mdl_course_completions.timecompleted`, a classificação combina emissão de certificados (`mdl_customcert_issues`), conclusão oficial (`mdl_course_completions`) e progresso real em atividades rastreáveis (`mdl_course_modules_completion` sobre `mdl_course_modules` com `completion > 0`):
  - **`concluinte`**: certificado emitido, conclusão oficial registrada ou >= 80% das atividades rastreáveis concluídas;
  - **`em_andamento_ativo`**: conta ativa com acesso/atividade ou matrícula recente (< 30 dias da data de corte);
  - **`evadido_nunca_acessou` (No-show)**: matriculado sem acesso ao curso e 0 atividades concluídas após a janela inicial (ou conta suspensa sem início);
  - **`evadido_apos_inicio` (Abandono de jornada)**: iniciou acesso/atividades (< 80%), mas permaneceu inativo por >= 30 dias (ou conta suspensa antes da conclusão).
- **Três níveis analíticos no notebook:**
  1. **Macro:** taxas de conclusão, retenção e evasão (*no-show* vs. *pós-início*) consolidadas por Programa / Bootcamp / Parceiro.
  2. **Micro:** funil por faixa de progresso de atividades (`0%` a `100%`) e ranking de módulos críticos (gargalos pedagógicos vs. gargalos de ativação).
  3. **Perfil dos Alunos (100% agregado, zero PII):** cruzamento de evasão com canal/instituição (`mdl_user.institution`), disponibilidade para ofertas de emprego (`opentowork`), preenchimento de perfil profissional (LinkedIn/Portfólio — flag booleana sem leitura de URLs), quantidade de cursos matriculados e status da conta.

---

## Arquitetura do Repositório

```text
.
├── domain/
│   ├── bootcamps.py         # Normalização de nomes, triagem de categorias e detecção de lotes
│   ├── evasao.py            # Limpeza oficial de cursos válidos, agrupamento por parceiro e métricas de evasão
│   ├── janela_temporal.py   # Regra da janela de 2 anos (11/12/2024 a 11/12/2026)
│   ├── sql_etapa1.py        # Consultas SELECT/SHOW de mapeamento de catálogo e parceiros (sem PII)
│   └── sql_etapa2.py        # Consultas SELECT agregadas de evasão macro, micro, funil e perfil (sem PII)
├── shared/
│   ├── config.py            # Carregamento seguro de variáveis de ambiente (.env) sem expor segredos
│   ├── db.py                # Cliente MySQL somente leitura (TCP / Cloud SQL Auth Proxy / Python Connector)
│   └── sql_guard.py         # Validador estrito que bloqueia qualquer comando fora de SELECT/SHOW
├── notebooks/
│   ├── 01_etapa1_mapeamento_bootcamps.ipynb
│   └── 02_etapa2_analise_alunos_e_evasao.ipynb
├── tests/
│   ├── teste_bootcamps.py
│   ├── teste_config.py
│   ├── teste_evasao.py
│   ├── teste_janela_temporal.py
│   └── teste_sql_guard.py
├── .env.example
├── pyproject.toml
└── requirements.txt
```

---

## Segurança, Privacidade e Modo Somente Leitura

- **Somente Leitura (`SELECT` / `SHOW`):** Toda consulta executada por `ReadOnlyMySQLClient` passa obrigatoriamente por `ensure_read_only_sql` (`shared/sql_guard.py`), bloqueando qualquer instrução DDL/DML (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE`, `SET`, `FOR UPDATE` ou múltiplos statements).
- **Zero PII:** As consultas analíticas são testadas automaticamente em `tests/teste_sql_guard.py` para garantir que colunas de identificação pessoal (`email`, `firstname`, `lastname`, `username`, `phone1`, `phone2`, `password`, `address`, `idnumber`) nunca sejam consultadas ou exportadas.
- **Gestão de Segredos:** Credenciais, arquivos `.env`, chaves `.json` e exportações locais em `data/` (`*.csv`, `*.parquet`, `*.xlsx`) permanecem estritamente fora do controle de versão (`.gitignore`).

---

## Como Configurar e Executar

1. **Instale as dependências em um ambiente virtual:**
   ```powershell
   pip install -r requirements.txt
   ```

2. **Configure o arquivo `.env` local (a partir de `.env.example`):**
   - **Via Cloud SQL Auth Proxy (`DB_CONNECTION_MODE=tcp`):** aponte `DB_HOST=127.0.0.1` e a porta local do túnel.
   - **Via Cloud SQL Python Connector (`DB_CONNECTION_MODE=cloud_sql_connector`):** configure `CLOUD_SQL_INSTANCE_CONNECTION_NAME` e credenciais ADC / variável `GOOGLE_APPLICATION_CREDENTIALS` apontando para arquivo fora do repositório.

3. **Execute a suíte de testes unitários e de segurança:**
   ```powershell
   python -m unittest discover -s tests -p "teste_*.py" -v
   ```
   *(ou `pytest`)*

4. **Abra os notebooks em ordem:**
   - `notebooks/01_etapa1_mapeamento_bootcamps.ipynb` — auditoria de categorias, datas, lotes e geração opcional de catálogo local (sem PII) em `data/`.
   - `notebooks/02_etapa2_analise_alunos_e_evasao.ipynb` — tratamento oficial dos bootcamps e análise macro, micro, funil de progresso e perfil da evasão.
