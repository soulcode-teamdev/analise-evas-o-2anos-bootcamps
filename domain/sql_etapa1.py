"""Consultas SQL estritamente em modo de leitura (`SELECT`/`SHOW`) para a Etapa 1.

Regras observadas:
- Apenas comandos de leitura (`SELECT` / `SHOW`).
- Nenhuma coluna de dados pessoais (PII) de alunos é selecionada.
- Parâmetros temporais nomeados (`%(inicio_unix)s`, `%(fim_unix_exclusivo)s`) para
  a janela de 2 anos até 11/12/2026.
"""

from __future__ import annotations

SQL_SHOW_TABELAS_RELEVANTES = """
SHOW TABLE STATUS
WHERE Name IN (
    'mdl_course',
    'mdl_course_categories',
    'mdl_enrol',
    'mdl_user_enrolments',
    'mdl_course_completions',
    'mdl_course_completion_crit_compl',
    'mdl_context',
    'mdl_role',
    'mdl_role_assignments'
)
""".strip()


SQL_CATEGORIAS_COMPLETO = """
WITH matriculas_por_curso AS (
    SELECT
        e.courseid AS course_id,
        COUNT(DISTINCT ue.userid) AS total_matriculas,
        COUNT(DISTINCT CASE
            WHEN ue.timecreated >= %(inicio_unix)s AND ue.timecreated < %(fim_unix_exclusivo)s
            THEN ue.userid
        END) AS matriculas_na_janela
    FROM mdl_enrol e
    INNER JOIN mdl_user_enrolments ue
        ON ue.enrolid = e.id
    GROUP BY e.courseid
),
conclusoes_por_curso AS (
    SELECT
        cc.course AS course_id,
        COUNT(DISTINCT cc.userid) AS total_alunos_completions,
        COUNT(DISTINCT CASE
            WHEN cc.timecompleted IS NOT NULL AND cc.timecompleted > 0
            THEN cc.userid
        END) AS total_concluintes
    FROM mdl_course_completions cc
    GROUP BY cc.course
)
SELECT
    cat.id AS category_id,
    cat.name AS category_name,
    cat.parent AS parent_id,
    pai.name AS parent_name,
    cat.depth,
    cat.path,
    cat.visible AS category_visible,
    COUNT(c.id) AS total_cursos,
    SUM(CASE WHEN c.visible = 1 THEN 1 ELSE 0 END) AS cursos_visiveis,
    SUM(CASE
        WHEN c.startdate >= %(inicio_unix)s AND c.startdate < %(fim_unix_exclusivo)s
        THEN 1 ELSE 0
    END) AS cursos_startdate_na_janela,
    SUM(CASE
        WHEN c.timecreated >= %(inicio_unix)s AND c.timecreated < %(fim_unix_exclusivo)s
        THEN 1 ELSE 0
    END) AS cursos_timecreated_na_janela,
    COALESCE(SUM(m.total_matriculas), 0) AS soma_matriculas_cursos,
    COALESCE(SUM(m.matriculas_na_janela), 0) AS soma_matriculas_na_janela,
    COALESCE(SUM(co.total_alunos_completions), 0) AS soma_alunos_completions,
    COALESCE(SUM(co.total_concluintes), 0) AS soma_concluintes
FROM mdl_course_categories cat
LEFT JOIN mdl_course_categories pai
    ON pai.id = cat.parent
LEFT JOIN mdl_course c
    ON c.category = cat.id
    AND c.id <> 1
LEFT JOIN matriculas_por_curso m
    ON m.course_id = c.id
LEFT JOIN conclusoes_por_curso co
    ON co.course_id = c.id
GROUP BY
    cat.id,
    cat.name,
    cat.parent,
    pai.name,
    cat.depth,
    cat.path,
    cat.visible
ORDER BY
    cursos_startdate_na_janela DESC,
    total_cursos DESC,
    cat.id ASC
""".strip()


SQL_CURSOS_COMPARACAO_DATAS_JANELA = """
WITH matriculas_por_curso AS (
    SELECT
        e.courseid AS course_id,
        COUNT(DISTINCT ue.userid) AS total_matriculas,
        COUNT(DISTINCT CASE
            WHEN ue.timecreated >= %(inicio_unix)s AND ue.timecreated < %(fim_unix_exclusivo)s
            THEN ue.userid
        END) AS matriculas_na_janela,
        MIN(NULLIF(ue.timecreated, 0)) AS primeira_matricula_unix,
        MAX(NULLIF(ue.timecreated, 0)) AS ultima_matricula_unix,
        MIN(NULLIF(ue.timestart, 0)) AS primeiro_timestart_unix
    FROM mdl_enrol e
    INNER JOIN mdl_user_enrolments ue
        ON ue.enrolid = e.id
    GROUP BY e.courseid
),
conclusoes_por_curso AS (
    SELECT
        cc.course AS course_id,
        COUNT(DISTINCT cc.userid) AS total_alunos_completions,
        COUNT(DISTINCT CASE
            WHEN cc.timecompleted IS NOT NULL AND cc.timecompleted > 0
            THEN cc.userid
        END) AS total_concluintes,
        MIN(NULLIF(cc.timeenrolled, 0)) AS primeiro_timeenrolled_unix,
        MAX(NULLIF(cc.timecompleted, 0)) AS ultima_conclusao_unix
    FROM mdl_course_completions cc
    GROUP BY cc.course
),
criterios_por_curso AS (
    SELECT
        ccc.course AS course_id,
        COUNT(*) AS total_registros_criterios,
        COUNT(DISTINCT ccc.userid) AS total_alunos_criterios
    FROM mdl_course_completion_crit_compl ccc
    GROUP BY ccc.course
)
SELECT
    c.id AS course_id,
    c.category AS category_id,
    cat.name AS category_name,
    pai.name AS parent_category_name,
    c.shortname,
    c.fullname,
    c.visible,
    c.format,
    c.timecreated,
    FROM_UNIXTIME(NULLIF(c.timecreated, 0)) AS dt_timecreated,
    c.startdate,
    FROM_UNIXTIME(NULLIF(c.startdate, 0)) AS dt_startdate,
    c.enddate,
    FROM_UNIXTIME(NULLIF(c.enddate, 0)) AS dt_enddate,
    m.primeira_matricula_unix,
    FROM_UNIXTIME(m.primeira_matricula_unix) AS dt_primeira_matricula,
    m.ultima_matricula_unix,
    FROM_UNIXTIME(m.ultima_matricula_unix) AS dt_ultima_matricula,
    CASE WHEN c.timecreated >= %(inicio_unix)s AND c.timecreated < %(fim_unix_exclusivo)s THEN 1 ELSE 0 END AS flag_timecreated_janela,
    CASE WHEN c.startdate >= %(inicio_unix)s AND c.startdate < %(fim_unix_exclusivo)s THEN 1 ELSE 0 END AS flag_startdate_janela,
    CASE WHEN COALESCE(m.matriculas_na_janela, 0) > 0 THEN 1 ELSE 0 END AS flag_matricula_janela,
    DATEDIFF(
        FROM_UNIXTIME(NULLIF(c.startdate, 0)),
        FROM_UNIXTIME(NULLIF(c.timecreated, 0))
    ) AS diff_dias_startdate_vs_timecreated,
    DATEDIFF(
        FROM_UNIXTIME(m.primeira_matricula_unix),
        FROM_UNIXTIME(NULLIF(c.startdate, 0))
    ) AS diff_dias_primeira_matricula_vs_startdate,
    COALESCE(m.total_matriculas, 0) AS total_matriculas,
    COALESCE(m.matriculas_na_janela, 0) AS matriculas_na_janela,
    COALESCE(co.total_alunos_completions, 0) AS total_alunos_completions,
    COALESCE(co.total_concluintes, 0) AS total_concluintes,
    COALESCE(cr.total_alunos_criterios, 0) AS total_alunos_criterios,
    COALESCE(cr.total_registros_criterios, 0) AS total_registros_criterios
FROM mdl_course c
LEFT JOIN mdl_course_categories cat
    ON cat.id = c.category
LEFT JOIN mdl_course_categories pai
    ON pai.id = cat.parent
LEFT JOIN matriculas_por_curso m
    ON m.course_id = c.id
LEFT JOIN conclusoes_por_curso co
    ON co.course_id = c.id
LEFT JOIN criterios_por_curso cr
    ON cr.course_id = c.id
WHERE c.id <> 1
  AND (
      (c.startdate >= %(inicio_unix)s AND c.startdate < %(fim_unix_exclusivo)s)
      OR (c.timecreated >= %(inicio_unix)s AND c.timecreated < %(fim_unix_exclusivo)s)
      OR COALESCE(m.matriculas_na_janela, 0) > 0
  )
ORDER BY
    cat.name ASC,
    c.startdate DESC,
    c.id ASC
""".strip()


SQL_LOTES_MESMA_DATA_HORA = """
WITH cursos_janela AS (
    SELECT
        c.id AS course_id,
        c.category AS category_id,
        cat.name AS category_name,
        c.shortname,
        c.fullname,
        c.startdate,
        c.timecreated,
        DATE(FROM_UNIXTIME(NULLIF(c.startdate, 0))) AS data_inicio
    FROM mdl_course c
    LEFT JOIN mdl_course_categories cat
        ON cat.id = c.category
    WHERE c.id <> 1
      AND (
          (c.startdate >= %(inicio_unix)s AND c.startdate < %(fim_unix_exclusivo)s)
          OR (c.timecreated >= %(inicio_unix)s AND c.timecreated < %(fim_unix_exclusivo)s)
      )
),
matriculas AS (
    SELECT
        e.courseid AS course_id,
        COUNT(DISTINCT ue.userid) AS total_matriculas
    FROM mdl_enrol e
    INNER JOIN mdl_user_enrolments ue
        ON ue.enrolid = e.id
    GROUP BY e.courseid
),
conclusoes AS (
    SELECT
        cc.course AS course_id,
        COUNT(DISTINCT CASE WHEN cc.timecompleted IS NOT NULL AND cc.timecompleted > 0 THEN cc.userid END) AS total_concluintes
    FROM mdl_course_completions cc
    GROUP BY cc.course
)
SELECT
    'mesmo_startdate_exato' AS tipo_lote,
    cj.category_id,
    cj.category_name,
    FROM_UNIXTIME(cj.startdate) AS timestamp_referencia,
    COUNT(*) AS qtd_cursos_no_lote,
    SUM(COALESCE(m.total_matriculas, 0)) AS soma_matriculas,
    SUM(COALESCE(co.total_concluintes, 0)) AS soma_concluintes,
    GROUP_CONCAT(cj.course_id ORDER BY cj.course_id SEPARATOR ', ') AS course_ids,
    GROUP_CONCAT(cj.shortname ORDER BY cj.course_id SEPARATOR ' | ') AS shortnames
FROM cursos_janela cj
LEFT JOIN matriculas m ON m.course_id = cj.course_id
LEFT JOIN conclusoes co ON co.course_id = cj.course_id
WHERE cj.startdate > 0
GROUP BY cj.category_id, cj.category_name, cj.startdate
HAVING COUNT(*) > 1

UNION ALL

SELECT
    'mesmo_timecreated_exato' AS tipo_lote,
    cj.category_id,
    cj.category_name,
    FROM_UNIXTIME(cj.timecreated) AS timestamp_referencia,
    COUNT(*) AS qtd_cursos_no_lote,
    SUM(COALESCE(m.total_matriculas, 0)) AS soma_matriculas,
    SUM(COALESCE(co.total_concluintes, 0)) AS soma_concluintes,
    GROUP_CONCAT(cj.course_id ORDER BY cj.course_id SEPARATOR ', ') AS course_ids,
    GROUP_CONCAT(cj.shortname ORDER BY cj.course_id SEPARATOR ' | ') AS shortnames
FROM cursos_janela cj
LEFT JOIN matriculas m ON m.course_id = cj.course_id
LEFT JOIN conclusoes co ON co.course_id = cj.course_id
WHERE cj.timecreated > 0
GROUP BY cj.category_id, cj.category_name, cj.timecreated
HAVING COUNT(*) > 1

ORDER BY
    qtd_cursos_no_lote DESC,
    category_name ASC,
    timestamp_referencia DESC
""".strip()


SQL_DUPLICIDADES_NOME_EXATO_OU_PREFIXO = """
WITH cursos_janela AS (
    SELECT
        c.id AS course_id,
        c.category AS category_id,
        cat.name AS category_name,
        c.shortname,
        c.fullname,
        LOWER(TRIM(c.fullname)) AS fullname_norm,
        LOWER(TRIM(LEFT(c.fullname, 30))) AS prefixo_fullname,
        c.startdate,
        c.timecreated,
        c.visible
    FROM mdl_course c
    LEFT JOIN mdl_course_categories cat
        ON cat.id = c.category
    WHERE c.id <> 1
      AND (
          (c.startdate >= %(inicio_unix)s AND c.startdate < %(fim_unix_exclusivo)s)
          OR (c.timecreated >= %(inicio_unix)s AND c.timecreated < %(fim_unix_exclusivo)s)
      )
),
contagens AS (
    SELECT
        cj.*,
        COUNT(*) OVER (PARTITION BY cj.fullname_norm) AS qtd_fullname_exato,
        COUNT(*) OVER (PARTITION BY cj.category_id, cj.prefixo_fullname) AS qtd_mesmo_prefixo_cat
    FROM cursos_janela cj
),
matriculas AS (
    SELECT
        e.courseid AS course_id,
        COUNT(DISTINCT ue.userid) AS total_matriculas
    FROM mdl_enrol e
    INNER JOIN mdl_user_enrolments ue
        ON ue.enrolid = e.id
    GROUP BY e.courseid
),
conclusoes AS (
    SELECT
        cc.course AS course_id,
        COUNT(DISTINCT cc.userid) AS total_alunos_completions,
        COUNT(DISTINCT CASE WHEN cc.timecompleted IS NOT NULL AND cc.timecompleted > 0 THEN cc.userid END) AS total_concluintes
    FROM mdl_course_completions cc
    GROUP BY cc.course
)
SELECT
    ct.course_id,
    ct.category_id,
    ct.category_name,
    ct.shortname,
    ct.fullname,
    ct.visible,
    FROM_UNIXTIME(NULLIF(ct.startdate, 0)) AS dt_startdate,
    FROM_UNIXTIME(NULLIF(ct.timecreated, 0)) AS dt_timecreated,
    ct.qtd_fullname_exato,
    ct.qtd_mesmo_prefixo_cat,
    COALESCE(m.total_matriculas, 0) AS total_matriculas,
    COALESCE(co.total_alunos_completions, 0) AS total_alunos_completions,
    COALESCE(co.total_concluintes, 0) AS total_concluintes
FROM contagens ct
LEFT JOIN matriculas m ON m.course_id = ct.course_id
LEFT JOIN conclusoes co ON co.course_id = ct.course_id
WHERE ct.qtd_fullname_exato > 1
   OR ct.qtd_mesmo_prefixo_cat > 1
ORDER BY
    ct.category_name ASC,
    ct.prefixo_fullname ASC,
    ct.startdate DESC,
    ct.course_id ASC
""".strip()


SQL_RESUMO_PAPEIS_MATRICULAS = """
SELECT
    c.id AS course_id,
    cat.name AS category_name,
    c.shortname,
    c.fullname,
    r.shortname AS role_shortname,
    COUNT(DISTINCT ra.userid) AS total_usuarios_papel
FROM mdl_course c
INNER JOIN mdl_context ctx
    ON ctx.instanceid = c.id
    AND ctx.contextlevel = 50
INNER JOIN mdl_role_assignments ra
    ON ra.contextid = ctx.id
INNER JOIN mdl_role r
    ON r.id = ra.roleid
LEFT JOIN mdl_course_categories cat
    ON cat.id = c.category
WHERE c.id <> 1
  AND c.startdate >= %(inicio_unix)s
  AND c.startdate < %(fim_unix_exclusivo)s
GROUP BY
    c.id,
    cat.name,
    c.shortname,
    c.fullname,
    r.shortname
ORDER BY
    c.id ASC,
    total_usuarios_papel DESC
""".strip()


SQL_METADADOS_PARCEIROS_CURSOS = """
WITH cohorts_por_curso AS (
    SELECT
        e.courseid AS course_id,
        COUNT(DISTINCT co.id) AS qtd_cohorts,
        GROUP_CONCAT(DISTINCT co.name ORDER BY co.name SEPARATOR ' | ') AS cohorts_vinculados
    FROM mdl_enrol e
    INNER JOIN mdl_cohort co
        ON co.id = e.customint1
    WHERE e.enrol = 'cohort'
    GROUP BY e.courseid
),
customfields_por_curso AS (
    SELECT
        d.instanceid AS course_id,
        MAX(CASE WHEN f.shortname = 'marketplace' THEN TRIM(d.value) END) AS marketplace,
        MAX(CASE WHEN f.shortname = 'carreira' THEN TRIM(d.value) END) AS carreira,
        MAX(CASE WHEN f.shortname = 'cargahoraria' THEN TRIM(d.value) END) AS cargahoraria
    FROM mdl_customfield_field f
    INNER JOIN mdl_customfield_data d
        ON d.fieldid = f.id
    WHERE f.shortname IN ('marketplace', 'carreira', 'cargahoraria')
    GROUP BY d.instanceid
)
SELECT
    c.id AS course_id,
    COALESCE(ch.qtd_cohorts, 0) AS qtd_cohorts,
    COALESCE(ch.cohorts_vinculados, '') AS cohorts_vinculados,
    COALESCE(cf.marketplace, '') AS marketplace,
    COALESCE(cf.carreira, '') AS carreira,
    COALESCE(cf.cargahoraria, '') AS cargahoraria
FROM mdl_course c
LEFT JOIN cohorts_por_curso ch
    ON ch.course_id = c.id
LEFT JOIN customfields_por_curso cf
    ON cf.course_id = c.id
WHERE c.id <> 1
ORDER BY c.id ASC
""".strip()


CONSULTAS_ETAPA1: dict[str, str] = {
    "inventario_tabelas": SQL_SHOW_TABELAS_RELEVANTES,
    "categorias_completo": SQL_CATEGORIAS_COMPLETO,
    "cursos_comparacao_datas_janela": SQL_CURSOS_COMPARACAO_DATAS_JANELA,
    "lotes_mesma_data_hora": SQL_LOTES_MESMA_DATA_HORA,
    "duplicidades_nome_exato_ou_prefixo": SQL_DUPLICIDADES_NOME_EXATO_OU_PREFIXO,
    "resumo_papeis_matriculas": SQL_RESUMO_PAPEIS_MATRICULAS,
    "metadados_parceiros_cursos": SQL_METADADOS_PARCEIROS_CURSOS,
}
