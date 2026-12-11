"""Testes de validação de segurança SQL somente leitura e das consultas da Etapa 1."""

from __future__ import annotations

import re
import unittest

from domain.sql_etapa1 import CONSULTAS_ETAPA1
from domain.sql_etapa2 import CONSULTAS_ETAPA2
from shared.sql_guard import UnsafeSQLError, ensure_read_only_sql, is_read_only_sql

COLUNAS_PII_PROIBIDAS_ETAPA1 = (
    "mdl_user",
    "email",
    "firstname",
    "lastname",
    "phone1",
    "phone2",
    "password",
    "username",
)

COLUNAS_PII_PROIBIDAS_GERAL = (
    "email",
    "firstname",
    "lastname",
    "phone1",
    "phone2",
    "password",
    "username",
    "address",
    "idnumber",
)


class TesteSQLGuard(unittest.TestCase):
    def teste_permite_select_show_e_cte(self) -> None:
        consultas_validas = [
            "SELECT * FROM mdl_course LIMIT 10;",
            "  SHOW TABLES  ",
            "WITH base AS (SELECT id FROM mdl_course) SELECT COUNT(*) FROM base",
            "-- comentário inicial\nSELECT 'DELETE permitido dentro de string' AS nota FROM mdl_course",
            "/* bloco */ SHOW TABLE STATUS WHERE Name = 'mdl_course'",
        ]
        for sql in consultas_validas:
            with self.subTest(sql=sql):
                self.assertTrue(is_read_only_sql(sql))
                self.assertEqual(ensure_read_only_sql(sql), sql.strip())

    def teste_bloqueia_comandos_escrita_ddl_e_multiplos_statements(self) -> None:
        consultas_proibidas = [
            "",
            "   ",
            "INSERT INTO mdl_course (fullname) VALUES ('x')",
            "UPDATE mdl_course SET visible = 0 WHERE id = 10",
            "DELETE FROM mdl_course WHERE id = 10",
            "DROP TABLE mdl_course",
            "ALTER TABLE mdl_course ADD COLUMN teste INT",
            "TRUNCATE TABLE mdl_course",
            "CREATE TABLE temp_x (id INT)",
            "SELECT 1; DROP TABLE mdl_course;",
            "SELECT * FROM mdl_course FOR UPDATE",
            "SET @x = 1",
            "WITH x AS (SELECT 1) DELETE FROM mdl_course",
        ]
        for sql in consultas_proibidas:
            with self.subTest(sql=sql):
                self.assertFalse(is_read_only_sql(sql))
                with self.assertRaises(UnsafeSQLError):
                    ensure_read_only_sql(sql)

    def teste_todas_consultas_etapa1_sao_somente_leitura_e_sem_pii(self) -> None:
        self.assertGreaterEqual(len(CONSULTAS_ETAPA1), 5)
        for nome, sql in CONSULTAS_ETAPA1.items():
            with self.subTest(consulta=nome):
                ensure_read_only_sql(sql)
                sql_lower = sql.lower()
                for termo in COLUNAS_PII_PROIBIDAS_ETAPA1:
                    padrao = rf"\b{re.escape(termo)}\b"
                    self.assertIsNone(
                        re.search(padrao, sql_lower),
                        f"Consulta Etapa 1 '{nome}' não deve referenciar '{termo}'.",
                    )

    def teste_todas_consultas_etapa2_sao_somente_leitura_e_sem_pii(self) -> None:
        self.assertGreaterEqual(len(CONSULTAS_ETAPA2), 3)
        for nome, sql in CONSULTAS_ETAPA2.items():
            with self.subTest(consulta=nome):
                ensure_read_only_sql(sql)
                sql_lower = sql.lower()
                for termo in COLUNAS_PII_PROIBIDAS_GERAL:
                    padrao = rf"\b{re.escape(termo)}\b"
                    self.assertIsNone(
                        re.search(padrao, sql_lower),
                        f"Consulta Etapa 2 '{nome}' não deve expor coluna PII '{termo}'.",
                    )


if __name__ == "__main__":
    unittest.main()
