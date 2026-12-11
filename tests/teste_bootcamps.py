"""Testes das regras de triagem de categorias, duplicidades e lotes de bootcamps."""

from __future__ import annotations

import unittest

from domain.bootcamps import (
    classificar_categoria_preliminar,
    detectar_grupos_duplicidade_e_lote,
    normalizar_nome_curso,
)


class TesteBootcamps(unittest.TestCase):
    def teste_normalizar_nome_curso_remove_acentos_e_sufixos_turma(self) -> None:
        a = normalizar_nome_curso("INTELIGÊNCIA ARTIFICIAL - Turma 01 (2025)")
        b = normalizar_nome_curso("Inteligencia Artificial Lote 2")
        self.assertEqual(a, "inteligencia artificial")
        self.assertEqual(a, b)

    def teste_classificar_categoria_preliminar(self) -> None:
        self.assertEqual(classificar_categoria_preliminar("TRILHA SAP"), "trilha_ou_bootcamp_candidato")
        self.assertEqual(classificar_categoria_preliminar("TRILHA NODE.JS"), "trilha_ou_bootcamp_candidato")
        self.assertEqual(
            classificar_categoria_preliminar("INTELIGÊNCIA ARTIFICIAL"),
            "trilha_ou_bootcamp_candidato",
        )
        self.assertEqual(
            classificar_categoria_preliminar("Marketing Digital"),
            "trilha_ou_bootcamp_candidato",
        )
        self.assertEqual(
            classificar_categoria_preliminar("MARKETING E INOVAÇÃO"),
            "trilha_ou_bootcamp_candidato",
        )
        self.assertEqual(classificar_categoria_preliminar("SOFTSKILLS"), "transversal_ou_apoio")
        self.assertEqual(classificar_categoria_preliminar("Outros Assuntos"), "revisar_manual")

    def teste_detectar_grupos_duplicidade_e_lote(self) -> None:
        cursos = [
            {
                "course_id": 101,
                "category_id": 10,
                "fullname": "Trilha Node.js - Turma 01",
                "shortname": "NODE-T1",
                "startdate": 1750000000,
                "timecreated": 1749900000,
                "total_matriculas": 120,
                "total_alunos_completions": 115,
                "total_concluintes": 80,
            },
            {
                "course_id": 102,
                "category_id": 10,
                "fullname": "TRILHA NODE JS Lote 2",
                "shortname": "NODE-T2",
                "startdate": 1750000000,
                "timecreated": 1749900000,
                "total_matriculas": 5,
                "total_alunos_completions": 0,
                "total_concluintes": 0,
            },
            {
                "course_id": 103,
                "category_id": 11,
                "fullname": "Trilha SAP Basis",
                "shortname": "SAP-BASIS",
                "startdate": 1751000000,
                "timecreated": 1750500000,
                "total_matriculas": 90,
                "total_alunos_completions": 90,
                "total_concluintes": 65,
            },
            {
                "course_id": 104,
                "category_id": 11,
                "fullname": "Trilha SAP Modelo Vazio",
                "shortname": "SAP-TEMPLATE",
                "startdate": 1752000000,
                "timecreated": 1751500000,
                "total_matriculas": 0,
                "total_alunos_completions": 0,
                "total_concluintes": 0,
            },
        ]

        enriquecidos = {c["course_id"]: c for c in detectar_grupos_duplicidade_e_lote(cursos)}

        self.assertTrue(enriquecidos[101]["sinal_duplicidade_ou_lote"])
        self.assertEqual(enriquecidos[101]["qtd_mesmo_nome_normalizado"], 2)
        self.assertEqual(enriquecidos[101]["qtd_mesmo_lote_startdate"], 2)
        self.assertEqual(enriquecidos[101]["status_triagem_sugerido"], "revisar_duplicidade_ou_lote")

        self.assertEqual(enriquecidos[102]["status_triagem_sugerido"], "revisar_duplicidade_ou_lote")
        self.assertIn("sem_concluintes", enriquecidos[102]["motivos_revisao"])

        self.assertFalse(enriquecidos[103]["sinal_duplicidade_ou_lote"])
        self.assertEqual(enriquecidos[103]["status_triagem_sugerido"], "candidato_principal")

        self.assertEqual(enriquecidos[104]["status_triagem_sugerido"], "descartar_sem_matriculas")

    def teste_detectar_grupos_lida_com_nan_do_pandas(self) -> None:
        cursos = [
            {
                "course_id": 201,
                "category_id": 12,
                "fullname": "Curso Sem Matrícula",
                "shortname": "SEM-MAT",
                "startdate": float("nan"),
                "timecreated": float("nan"),
                "total_matriculas": float("nan"),
                "total_alunos_completions": float("nan"),
                "total_concluintes": float("nan"),
            }
        ]
        resultado = detectar_grupos_duplicidade_e_lote(cursos)
        self.assertEqual(resultado[0]["status_triagem_sugerido"], "descartar_sem_matriculas")


if __name__ == "__main__":
    unittest.main()
