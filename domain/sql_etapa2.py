"""Consultas SQL estritamente somente leitura e sem PII para a Etapa 2 (Alunos, Perfil e Evasão).

Regras de segurança e privacidade (AGENTS.md):
- Apenas `SELECT` / `WITH ... SELECT`.
- Recorte temporal de 2 anos até 11/12/2026 aplicado sobre as matrículas realizadas na janela
  (`ue.timecreated >= %(inicio_unix)s AND ue.timecreated < %(fim_unix_exclusivo)s`), capturando
  tanto cursos novos quanto bootcamps contínuos com turmas recentes.
- Todas as saídas são agregadas (por curso, faixa de progresso ou perfil).
- Nenhuma coluna de PII (`email`, `firstname`, `lastname`, `username`, `phone1`, `phone2`,
  `password`, `address`, `idnumber`, URLs de LinkedIn/portfólio) é lida ou projetada.
- Sem símbolo `%` literal dentro de strings SQL para compatibilidade total com `PyMySQL` (`%(param)s`).
"""

from __future__ import annotations

SQL_MICRO_EVASAO_POR_CURSO = """
WITH matriculas_janela AS (
    SELECT
        e.courseid AS course_id,
        u.id AS user_id,
        u.suspended AS user_suspended,
        u.lastaccess AS user_lastaccess,
        MIN(ue.timecreated) AS dt_matricula_unix
    FROM mdl_user_enrolments ue
    INNER JOIN mdl_enrol e
        ON e.id = ue.enrolid
    INNER JOIN mdl_user u
        ON u.id = ue.userid
        AND u.deleted = 0
        AND u.id > 2
    INNER JOIN mdl_context ctx
        ON ctx.instanceid = e.courseid
        AND ctx.contextlevel = 50
    INNER JOIN mdl_role_assignments ra
        ON ra.contextid = ctx.id
        AND ra.userid = u.id
    INNER JOIN mdl_role r
        ON r.id = ra.roleid
        AND r.shortname = 'student'
    WHERE e.courseid <> 1
      AND ue.timecreated >= %(inicio_unix)s
      AND ue.timecreated < %(fim_unix_exclusivo)s
    GROUP BY
        e.courseid,
        u.id,
        u.suspended,
        u.lastaccess
),
cursos_ativos_janela AS (
    SELECT DISTINCT
        c.id AS course_id,
        c.category AS category_id,
        cat.name AS category_name,
        c.shortname,
        c.fullname,
        c.timecreated,
        c.startdate
    FROM mdl_course c
    INNER JOIN matriculas_janela mj
        ON mj.course_id = c.id
    LEFT JOIN mdl_course_categories cat
        ON cat.id = c.category
    WHERE c.id <> 1
),
cohorts_curso AS (
    SELECT
        e.courseid AS course_id,
        GROUP_CONCAT(DISTINCT co.name ORDER BY co.name SEPARATOR ' | ') AS cohorts_vinculados
    FROM mdl_enrol e
    INNER JOIN mdl_cohort co
        ON co.id = e.customint1
    WHERE e.enrol = 'cohort'
    GROUP BY e.courseid
),
customfields_curso AS (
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
),
atividades_curso AS (
    SELECT
        cm.course AS course_id,
        COUNT(*) AS total_atividades_rastreaveis
    FROM mdl_course_modules cm
    INNER JOIN cursos_ativos_janela caj
        ON caj.course_id = cm.course
    WHERE cm.completion > 0
      AND cm.deletioninprogress = 0
    GROUP BY cm.course
),
progresso_aluno_curso AS (
    SELECT
        cm.course AS course_id,
        cmc.userid AS user_id,
        COUNT(DISTINCT cm.id) AS atividades_concluidas,
        MAX(cmc.timemodified) AS ultima_atividade_unix
    FROM mdl_course_modules cm
    INNER JOIN cursos_ativos_janela caj
        ON caj.course_id = cm.course
    INNER JOIN mdl_course_modules_completion cmc
        ON cmc.coursemoduleid = cm.id
        AND cmc.completionstate IN (1, 2)
    WHERE cm.completion > 0
      AND cm.deletioninprogress = 0
    GROUP BY cm.course, cmc.userid
),
certificados_aluno_curso AS (
    SELECT
        cert.course AS course_id,
        ci.userid AS user_id,
        1 AS teve_certificado
    FROM mdl_customcert cert
    INNER JOIN cursos_ativos_janela caj
        ON caj.course_id = cert.course
    INNER JOIN mdl_customcert_issues ci
        ON ci.customcertid = cert.id
    GROUP BY cert.course, ci.userid
),
completions_aluno_curso AS (
    SELECT
        cc.course AS course_id,
        cc.userid AS user_id,
        1 AS teve_completion_moodle
    FROM mdl_course_completions cc
    INNER JOIN cursos_ativos_janela caj
        ON caj.course_id = cc.course
    WHERE cc.timecompleted IS NOT NULL
      AND cc.timecompleted > 0
    GROUP BY cc.course, cc.userid
),
acesso_curso AS (
    SELECT
        ula.courseid AS course_id,
        ula.userid AS user_id,
        MAX(ula.timeaccess) AS ultimo_acesso_curso_unix
    FROM mdl_user_lastaccess ula
    INNER JOIN cursos_ativos_janela caj
        ON caj.course_id = ula.courseid
    GROUP BY ula.courseid, ula.userid
),
base_classificada AS (
    SELECT
        mj.course_id,
        mj.user_id,
        mj.user_suspended,
        CASE WHEN COALESCE(acc.ultimo_acesso_curso_unix, 0) > 0 THEN 1 ELSE 0 END AS acessou_curso,
        COALESCE(atv.total_atividades_rastreaveis, 0) AS total_atividades,
        COALESCE(pac.atividades_concluidas, 0) AS atividades_concluidas,
        CASE
            WHEN COALESCE(atv.total_atividades_rastreaveis, 0) > 0
            THEN LEAST(100.0, 100.0 * COALESCE(pac.atividades_concluidas, 0) / atv.total_atividades_rastreaveis)
            ELSE 0.0
        END AS pct_atividades,
        COALESCE(cert.teve_certificado, 0) AS teve_certificado,
        COALESCE(comp.teve_completion_moodle, 0) AS teve_completion_moodle,
        GREATEST(
            COALESCE(acc.ultimo_acesso_curso_unix, 0),
            COALESCE(pac.ultima_atividade_unix, 0),
            COALESCE(mj.user_lastaccess, 0)
        ) AS ultimo_evento_unix,
        mj.dt_matricula_unix
    FROM matriculas_janela mj
    LEFT JOIN acesso_curso acc
        ON acc.course_id = mj.course_id
        AND acc.user_id = mj.user_id
    LEFT JOIN atividades_curso atv
        ON atv.course_id = mj.course_id
    LEFT JOIN progresso_aluno_curso pac
        ON pac.course_id = mj.course_id
        AND pac.user_id = mj.user_id
    LEFT JOIN certificados_aluno_curso cert
        ON cert.course_id = mj.course_id
        AND cert.user_id = mj.user_id
    LEFT JOIN completions_aluno_curso comp
        ON comp.course_id = mj.course_id
        AND comp.user_id = mj.user_id
),
status_por_matricula AS (
    SELECT
        bc.*,
        CASE
            WHEN bc.teve_certificado = 1
              OR bc.teve_completion_moodle = 1
              OR (bc.total_atividades > 0 AND bc.pct_atividades >= 80.0)
            THEN 'concluinte'
            WHEN bc.user_suspended = 0
              AND (
                  (bc.ultimo_evento_unix > 0 AND (%(fim_unix_exclusivo)s - bc.ultimo_evento_unix) < (30 * 86400))
                  OR (bc.ultimo_evento_unix = 0 AND (%(fim_unix_exclusivo)s - bc.dt_matricula_unix) < (30 * 86400))
              )
            THEN 'em_andamento_ativo'
            WHEN bc.acessou_curso = 0 AND bc.atividades_concluidas = 0
            THEN 'evadido_nunca_acessou'
            ELSE 'evadido_apos_inicio'
        END AS situacao_evasao
    FROM base_classificada bc
)
SELECT
    caj.course_id,
    caj.category_id,
    caj.category_name,
    caj.shortname,
    caj.fullname,
    FROM_UNIXTIME(NULLIF(caj.timecreated, 0)) AS dt_timecreated,
    FROM_UNIXTIME(NULLIF(caj.startdate, 0)) AS dt_startdate,
    COALESCE(ch.cohorts_vinculados, '') AS cohorts_vinculados,
    COALESCE(cf.marketplace, '') AS marketplace,
    COALESCE(cf.carreira, '') AS carreira,
    COALESCE(cf.cargahoraria, '') AS cargahoraria,
    COALESCE(atv.total_atividades_rastreaveis, 0) AS total_atividades_rastreaveis,
    COUNT(spm.user_id) AS total_alunos,
    SUM(CASE WHEN spm.situacao_evasao = 'concluinte' THEN 1 ELSE 0 END) AS qtd_concluintes,
    SUM(CASE WHEN spm.situacao_evasao = 'em_andamento_ativo' THEN 1 ELSE 0 END) AS qtd_em_andamento,
    SUM(CASE WHEN spm.situacao_evasao = 'evadido_nunca_acessou' THEN 1 ELSE 0 END) AS qtd_evadidos_nunca_acessou,
    SUM(CASE WHEN spm.situacao_evasao = 'evadido_apos_inicio' THEN 1 ELSE 0 END) AS qtd_evadidos_apos_inicio,
    SUM(CASE WHEN spm.teve_certificado = 1 THEN 1 ELSE 0 END) AS qtd_com_certificado,
    ROUND(COALESCE(AVG(spm.pct_atividades), 0), 2) AS media_progresso_pct
FROM cursos_ativos_janela caj
LEFT JOIN cohorts_curso ch
    ON ch.course_id = caj.course_id
LEFT JOIN customfields_curso cf
    ON cf.course_id = caj.course_id
LEFT JOIN atividades_curso atv
    ON atv.course_id = caj.course_id
LEFT JOIN status_por_matricula spm
    ON spm.course_id = caj.course_id
GROUP BY
    caj.course_id,
    caj.category_id,
    caj.category_name,
    caj.shortname,
    caj.fullname,
    caj.timecreated,
    caj.startdate,
    ch.cohorts_vinculados,
    cf.marketplace,
    cf.carreira,
    cf.cargahoraria,
    atv.total_atividades_rastreaveis
ORDER BY
    total_alunos DESC,
    caj.course_id ASC
""".strip()


SQL_PERFIL_ALUNOS_EVASAO_JANELA = """
WITH cursos_validos AS (
    SELECT
        c.id AS course_id
    FROM mdl_course c
    INNER JOIN mdl_course_categories cat
        ON cat.id = c.category
    WHERE c.id <> 1
      AND LOCATE('*', cat.name) = 0
      AND LOCATE('teste', LOWER(cat.name)) = 0
      AND LOCATE('teste', LOWER(c.fullname)) = 0
      AND LOCATE('teste', LOWER(c.shortname)) = 0
),
matriculas_aluno AS (
    SELECT
        u.id AS user_id,
        u.suspended AS user_suspended,
        COALESCE(NULLIF(TRIM(u.institution), ''), 'Não informado') AS instituicao_usuario,
        CASE WHEN COALESCE(TRIM(u.city), '') <> '' THEN 'Sim' ELSE 'Não' END AS informou_cidade,
        u.lastaccess AS user_lastaccess,
        cv.course_id,
        MIN(ue.timecreated) AS dt_matricula_unix
    FROM cursos_validos cv
    INNER JOIN mdl_enrol e
        ON e.courseid = cv.course_id
    INNER JOIN mdl_user_enrolments ue
        ON ue.enrolid = e.id
    INNER JOIN mdl_user u
        ON u.id = ue.userid
        AND u.deleted = 0
        AND u.id > 2
    INNER JOIN mdl_context ctx
        ON ctx.instanceid = cv.course_id
        AND ctx.contextlevel = 50
    INNER JOIN mdl_role_assignments ra
        ON ra.contextid = ctx.id
        AND ra.userid = u.id
    INNER JOIN mdl_role r
        ON r.id = ra.roleid
        AND r.shortname = 'student'
    WHERE ue.timecreated >= %(inicio_unix)s
      AND ue.timecreated < %(fim_unix_exclusivo)s
    GROUP BY
        u.id,
        u.suspended,
        u.institution,
        u.city,
        u.lastaccess,
        cv.course_id
),
cursos_com_matricula AS (
    SELECT DISTINCT course_id FROM matriculas_aluno
),
atividades_curso AS (
    SELECT
        cm.course AS course_id,
        COUNT(*) AS total_atividades_rastreaveis
    FROM mdl_course_modules cm
    INNER JOIN cursos_com_matricula ccm
        ON ccm.course_id = cm.course
    WHERE cm.completion > 0
      AND cm.deletioninprogress = 0
    GROUP BY cm.course
),
progresso_aluno_curso AS (
    SELECT
        cm.course AS course_id,
        cmc.userid AS user_id,
        COUNT(DISTINCT cm.id) AS atividades_concluidas,
        MAX(cmc.timemodified) AS ultima_atividade_unix
    FROM mdl_course_modules cm
    INNER JOIN cursos_com_matricula ccm
        ON ccm.course_id = cm.course
    INNER JOIN mdl_course_modules_completion cmc
        ON cmc.coursemoduleid = cm.id
        AND cmc.completionstate IN (1, 2)
    WHERE cm.completion > 0
      AND cm.deletioninprogress = 0
    GROUP BY cm.course, cmc.userid
),
certificados_aluno_curso AS (
    SELECT
        cert.course AS course_id,
        ci.userid AS user_id,
        1 AS teve_certificado
    FROM mdl_customcert cert
    INNER JOIN cursos_com_matricula ccm
        ON ccm.course_id = cert.course
    INNER JOIN mdl_customcert_issues ci
        ON ci.customcertid = cert.id
    GROUP BY cert.course, ci.userid
),
completions_aluno_curso AS (
    SELECT
        cc.course AS course_id,
        cc.userid AS user_id,
        1 AS teve_completion_moodle
    FROM mdl_course_completions cc
    INNER JOIN cursos_com_matricula ccm
        ON ccm.course_id = cc.course
    WHERE cc.timecompleted IS NOT NULL
      AND cc.timecompleted > 0
    GROUP BY cc.course, cc.userid
),
acesso_curso AS (
    SELECT
        ula.courseid AS course_id,
        ula.userid AS user_id,
        MAX(ula.timeaccess) AS ultimo_acesso_curso_unix
    FROM mdl_user_lastaccess ula
    INNER JOIN cursos_com_matricula ccm
        ON ccm.course_id = ula.courseid
    GROUP BY ula.courseid, ula.userid
),
campos_extras_perfil AS (
    SELECT
        d.userid AS user_id,
        MAX(CASE
            WHEN f.shortname = 'opentowork' AND TRIM(d.data) = '1' THEN 'Sim'
            WHEN f.shortname = 'opentowork' AND TRIM(d.data) = '0' THEN 'Não'
        END) AS opentowork,
        MAX(CASE
            WHEN f.shortname IN ('linkedin', 'portfolio') AND COALESCE(TRIM(d.data), '') <> ''
            THEN 1 ELSE 0
        END) AS tem_link_profissional
    FROM mdl_user_info_field f
    INNER JOIN mdl_user_info_data d
        ON d.fieldid = f.id
    WHERE f.shortname IN ('opentowork', 'linkedin', 'portfolio')
    GROUP BY d.userid
),
resumo_por_aluno AS (
    SELECT
        ma.user_id,
        ma.user_suspended,
        ma.instituicao_usuario,
        ma.informou_cidade,
        COUNT(DISTINCT ma.course_id) AS qtd_cursos_na_janela,
        MAX(CASE
            WHEN COALESCE(cert.teve_certificado, 0) = 1
              OR COALESCE(comp.teve_completion_moodle, 0) = 1
              OR (COALESCE(atv.total_atividades_rastreaveis, 0) > 0
                  AND (100.0 * COALESCE(pac.atividades_concluidas, 0) / atv.total_atividades_rastreaveis) >= 80.0)
            THEN 1 ELSE 0
        END) AS concluiu_algum_curso,
        MAX(CASE
            WHEN COALESCE(acc.ultimo_acesso_curso_unix, 0) > 0
              OR COALESCE(pac.atividades_concluidas, 0) > 0
            THEN 1 ELSE 0
        END) AS iniciou_algum_curso,
        AVG(
            CASE
                WHEN COALESCE(atv.total_atividades_rastreaveis, 0) > 0
                THEN LEAST(100.0, 100.0 * COALESCE(pac.atividades_concluidas, 0) / atv.total_atividades_rastreaveis)
                ELSE 0.0
            END
        ) AS media_progresso_aluno,
        MAX(
            GREATEST(
                COALESCE(acc.ultimo_acesso_curso_unix, 0),
                COALESCE(pac.ultima_atividade_unix, 0),
                COALESCE(ma.user_lastaccess, 0)
            )
        ) AS ultimo_evento_unix,
        MIN(ma.dt_matricula_unix) AS primeira_matricula_unix
    FROM matriculas_aluno ma
    LEFT JOIN acesso_curso acc
        ON acc.course_id = ma.course_id
        AND acc.user_id = ma.user_id
    LEFT JOIN atividades_curso atv
        ON atv.course_id = ma.course_id
    LEFT JOIN progresso_aluno_curso pac
        ON pac.course_id = ma.course_id
        AND pac.user_id = ma.user_id
    LEFT JOIN certificados_aluno_curso cert
        ON cert.course_id = ma.course_id
        AND cert.user_id = ma.user_id
    LEFT JOIN completions_aluno_curso comp
        ON comp.course_id = ma.course_id
        AND comp.user_id = ma.user_id
    GROUP BY
        ma.user_id,
        ma.user_suspended,
        ma.instituicao_usuario,
        ma.informou_cidade
),
aluno_classificado AS (
    SELECT
        rpa.user_id,
        rpa.instituicao_usuario,
        CASE WHEN rpa.user_suspended = 1 THEN 'Suspensa' ELSE 'Ativa' END AS status_conta,
        COALESCE(cep.opentowork, 'Não informado') AS opentowork,
        CASE WHEN COALESCE(cep.tem_link_profissional, 0) = 1 THEN 'Sim' ELSE 'Não' END AS preencheu_perfil_profissional,
        rpa.informou_cidade,
        CASE
            WHEN rpa.qtd_cursos_na_janela = 1 THEN '1 curso/módulo'
            WHEN rpa.qtd_cursos_na_janela BETWEEN 2 AND 3 THEN '2 a 3 cursos/módulos'
            WHEN rpa.qtd_cursos_na_janela BETWEEN 4 AND 6 THEN '4 a 6 cursos/módulos'
            ELSE '7+ cursos/módulos'
        END AS faixa_qtd_cursos,
        rpa.media_progresso_aluno,
        CASE
            WHEN rpa.concluiu_algum_curso = 1 THEN 'concluinte'
            WHEN rpa.user_suspended = 0
              AND (
                  (rpa.ultimo_evento_unix > 0 AND (%(fim_unix_exclusivo)s - rpa.ultimo_evento_unix) < (30 * 86400))
                  OR (rpa.ultimo_evento_unix = 0 AND (%(fim_unix_exclusivo)s - rpa.primeira_matricula_unix) < (30 * 86400))
              )
            THEN 'em_andamento_ativo'
            WHEN rpa.iniciou_algum_curso = 0 THEN 'evadido_nunca_acessou'
            ELSE 'evadido_apos_inicio'
        END AS situacao_aluno
    FROM resumo_por_aluno rpa
    LEFT JOIN campos_extras_perfil cep
        ON cep.user_id = rpa.user_id
)
SELECT
    ac.instituicao_usuario,
    ac.status_conta,
    ac.opentowork,
    ac.preencheu_perfil_profissional,
    ac.informou_cidade,
    ac.faixa_qtd_cursos,
    COUNT(*) AS total_alunos,
    SUM(CASE WHEN ac.situacao_aluno = 'concluinte' THEN 1 ELSE 0 END) AS qtd_concluintes,
    SUM(CASE WHEN ac.situacao_aluno = 'em_andamento_ativo' THEN 1 ELSE 0 END) AS qtd_em_andamento,
    SUM(CASE WHEN ac.situacao_aluno = 'evadido_nunca_acessou' THEN 1 ELSE 0 END) AS qtd_evadidos_nunca_acessou,
    SUM(CASE WHEN ac.situacao_aluno = 'evadido_apos_inicio' THEN 1 ELSE 0 END) AS qtd_evadidos_apos_inicio,
    ROUND(AVG(ac.media_progresso_aluno), 2) AS media_progresso_pct
FROM aluno_classificado ac
GROUP BY
    ac.instituicao_usuario,
    ac.status_conta,
    ac.opentowork,
    ac.preencheu_perfil_profissional,
    ac.informou_cidade,
    ac.faixa_qtd_cursos
ORDER BY
    total_alunos DESC
""".strip()


SQL_FUNIL_FAIXAS_PROGRESSO_JANELA = """
WITH cursos_validos AS (
    SELECT
        c.id AS course_id
    FROM mdl_course c
    INNER JOIN mdl_course_categories cat
        ON cat.id = c.category
    WHERE c.id <> 1
      AND LOCATE('*', cat.name) = 0
      AND LOCATE('teste', LOWER(cat.name)) = 0
      AND LOCATE('teste', LOWER(c.fullname)) = 0
      AND LOCATE('teste', LOWER(c.shortname)) = 0
),
matriculas_validas AS (
    SELECT DISTINCT
        cv.course_id,
        u.id AS user_id
    FROM cursos_validos cv
    INNER JOIN mdl_enrol e
        ON e.courseid = cv.course_id
    INNER JOIN mdl_user_enrolments ue
        ON ue.enrolid = e.id
    INNER JOIN mdl_user u
        ON u.id = ue.userid
        AND u.deleted = 0
        AND u.id > 2
    INNER JOIN mdl_context ctx
        ON ctx.instanceid = cv.course_id
        AND ctx.contextlevel = 50
    INNER JOIN mdl_role_assignments ra
        ON ra.contextid = ctx.id
        AND ra.userid = u.id
    INNER JOIN mdl_role r
        ON r.id = ra.roleid
        AND r.shortname = 'student'
    WHERE ue.timecreated >= %(inicio_unix)s
      AND ue.timecreated < %(fim_unix_exclusivo)s
),
atividades_curso AS (
    SELECT
        cm.course AS course_id,
        COUNT(*) AS total_atividades_rastreaveis
    FROM mdl_course_modules cm
    WHERE cm.completion > 0
      AND cm.deletioninprogress = 0
    GROUP BY cm.course
),
progresso AS (
    SELECT
        cm.course AS course_id,
        cmc.userid AS user_id,
        COUNT(DISTINCT cm.id) AS atividades_concluidas
    FROM mdl_course_modules cm
    INNER JOIN mdl_course_modules_completion cmc
        ON cmc.coursemoduleid = cm.id
        AND cmc.completionstate IN (1, 2)
    WHERE cm.completion > 0
      AND cm.deletioninprogress = 0
    GROUP BY cm.course, cmc.userid
),
percentuais AS (
    SELECT
        mv.course_id,
        mv.user_id,
        CASE
            WHEN COALESCE(ac.total_atividades_rastreaveis, 0) > 0
            THEN LEAST(100.0, 100.0 * COALESCE(p.atividades_concluidas, 0) / ac.total_atividades_rastreaveis)
            ELSE 0.0
        END AS pct
    FROM matriculas_validas mv
    INNER JOIN atividades_curso ac
        ON ac.course_id = mv.course_id
    LEFT JOIN progresso p
        ON p.course_id = mv.course_id
        AND p.user_id = mv.user_id
)
SELECT
    CASE
        WHEN pct = 0 THEN '00 pct (sem atividade concluida)'
        WHEN pct < 25 THEN '01 a 24 pct (inicio)'
        WHEN pct < 50 THEN '25 a 49 pct (meio inicial)'
        WHEN pct < 80 THEN '50 a 79 pct (meio avancado)'
        WHEN pct < 100 THEN '80 a 99 pct (reta final)'
        ELSE '100 pct (integral)'
    END AS faixa_progresso,
    COUNT(*) AS total_matriculas_aluno_curso,
    COUNT(DISTINCT user_id) AS alunos_distintos
FROM percentuais
GROUP BY faixa_progresso
ORDER BY faixa_progresso ASC
""".strip()


CONSULTAS_ETAPA2: dict[str, str] = {
    "micro_evasao_por_curso": SQL_MICRO_EVASAO_POR_CURSO,
    "perfil_alunos_evasao_janela": SQL_PERFIL_ALUNOS_EVASAO_JANELA,
    "funil_faixas_progresso_janela": SQL_FUNIL_FAIXAS_PROGRESSO_JANELA,
}
