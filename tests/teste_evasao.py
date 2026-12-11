"""Testes unitários das regras de tratamento de bootcamps válidos e métricas de evasão."""

from __future__ import annotations

import unittest

from domain.evasao import (
    calcular_taxas_evasao_agregadas,
    classificar_faixa_progresso,
    classificar_situacao_evasao,
    eh_curso_teste_ou_rascunho,
    filtrar_cursos_validos_analise,
    identificar_programa_parceiro,
)


class TesteEvasao(unittest.TestCase):
    def teste_identifica_cursos_teste_ou_rascunho(self) -> None:
        self.assertTrue(
            eh_curso_teste_ou_rascunho(
                {"category_name": "DESENVOLVIMENTO DE GAMES*", "fullname": "Godot 1"}
            )
        )
        self.assertTrue(
            eh_curso_teste_ou_rascunho(
                {"category_name": "Curso de Desenvolvimento", "fullname": "TESTE-TRIDENT"}
            )
        )
        self.assertTrue(
            eh_curso_teste_ou_rascunho(
                {
                    "category_name": "Negócios",
                    "fullname": "Curso X",
                    "cohorts_vinculados": "GP -exemplo | testerafael",
                }
            )
        )
        self.assertFalse(
            eh_curso_teste_ou_rascunho(
                {
                    "category_name": "DESENVOLVIMENTO DE GAMES",
                    "fullname": "FUNDAMENTOS DE GODOT ENGINE",
                    "cohorts_vinculados": "IFOOD",
                }
            )
        )

    def teste_identificar_programa_parceiro(self) -> None:
        self.assertEqual(
            identificar_programa_parceiro(
                {"cohorts_vinculados": "ACESSO GERAL - BCs | PREMIUM", "fullname": "Letramento IA"}
            ),
            "Bootcamps SoulCode (BCs)",
        )
        self.assertEqual(
            identificar_programa_parceiro({"cohorts_vinculados": "IFOOD", "fullname": "Godot"}),
            "Parceiro - iFood",
        )
        self.assertEqual(
            identificar_programa_parceiro({"marketplace": "claro", "fullname": "Marketing"}),
            "Parceiro - Claro",
        )
        self.assertEqual(
            identificar_programa_parceiro({"cohorts_vinculados": "SANTANDER Soul"}),
            "Parceiro - Santander",
        )

    def teste_filtrar_cursos_validos_remove_testes_vazios_e_deduplica_clones(self) -> None:
        cursos = [
            {
                "course_id": 385,
                "category_name": "DESENVOLVIMENTO DE GAMES",
                "fullname": 'CRIAÇÃO DE JOGO "MOTO DELIVERY"',
                "cohorts_vinculados": "IFOOD",
                "total_matriculas": 3834,
            },
            {
                "course_id": 396,
                "category_name": "DESENVOLVIMENTO DE GAMES",
                "fullname": "CRIAÇÃO DO JOGO “MOTO DELIVERY”",
                "cohorts_vinculados": "IFOOD",
                "total_matriculas": 3789,
            },
            {
                "course_id": 349,
                "category_name": "Curso de Desenvolvimento",
                "fullname": "TESTE-TRIDENT",
                "cohorts_vinculados": "TRIDENT",
                "total_matriculas": 697,
            },
            {
                "course_id": 999,
                "category_name": "TRILHA SAP",
                "fullname": "Molde SAP Vazio",
                "cohorts_vinculados": "",
                "total_matriculas": 3,
            },
        ]
        # Nota: "de jogo" vs "do jogo" têm tokens levemente diferentes; testemos clone idêntico normalizado
        cursos.append(
            {
                "course_id": 398,
                "category_name": "DESENVOLVIMENTO DE GAMES",
                "fullname": "Criação de Jogo Moto Delivery - Turma 02",
                "cohorts_vinculados": "IFOOD",
                "total_matriculas": 120,
            }
        )

        validos = filtrar_cursos_validos_analise(cursos, min_matriculas=10, deduplicar_no_programa=True)
        ids = [c["course_id"] for c in validos]
        self.assertIn(385, ids)
        self.assertNotIn(398, ids)  # deduplicado em favor do 385 (maior matrícula)
        self.assertNotIn(349, ids)  # removido por ser TESTE-TRIDENT
        self.assertNotIn(999, ids)  # removido por ter < 10 matrículas

    def teste_classificar_situacao_evasao(self) -> None:
        self.assertEqual(
            classificar_situacao_evasao(teve_certificado=True, percentual_atividades=40.0),
            "concluinte",
        )
        self.assertEqual(
            classificar_situacao_evasao(percentual_atividades=85.0),
            "concluinte",
        )
        self.assertEqual(
            classificar_situacao_evasao(
                acessou_curso=True,
                percentual_atividades=30.0,
                dias_desde_ultimo_evento=10,
                usuario_suspenso=False,
            ),
            "em_andamento_ativo",
        )
        self.assertEqual(
            classificar_situacao_evasao(
                acessou_curso=False,
                percentual_atividades=0.0,
                dias_desde_ultimo_evento=None,
                dias_desde_matricula=60,
                usuario_suspenso=False,
            ),
            "evadido_nunca_acessou",
        )
        self.assertEqual(
            classificar_situacao_evasao(
                acessou_curso=True,
                percentual_atividades=25.0,
                dias_desde_ultimo_evento=45,
                dias_desde_matricula=90,
                usuario_suspenso=False,
            ),
            "evadido_apos_inicio",
        )
        self.assertEqual(
            classificar_situacao_evasao(
                acessou_curso=True,
                percentual_atividades=25.0,
                dias_desde_ultimo_evento=5,
                usuario_suspenso=True,
            ),
            "evadido_apos_inicio",
        )

    def teste_faixa_progresso_e_taxas_agregadas(self) -> None:
        self.assertEqual(classificar_faixa_progresso(0), "0% (sem atividade concluída)")
        self.assertEqual(classificar_faixa_progresso(15), "01% a 24% (início)")
        self.assertEqual(classificar_faixa_progresso(40), "25% a 49% (meio inicial)")
        self.assertEqual(classificar_faixa_progresso(60), "50% a 79% (meio avançado)")
        self.assertEqual(classificar_faixa_progresso(90), "80% a 99% (reta final)")
        self.assertEqual(classificar_faixa_progresso(100), "100% (integral)")

        taxas = calcular_taxas_evasao_agregadas(
            {
                "total_alunos": 200,
                "qtd_concluintes": 50,
                "qtd_em_andamento": 10,
                "qtd_evadidos_nunca_acessou": 80,
                "qtd_evadidos_apos_inicio": 60,
            }
        )
        self.assertEqual(taxas["taxa_conclusao_pct"], 25.0)
        self.assertEqual(taxas["taxa_em_andamento_pct"], 5.0)
        self.assertEqual(taxas["taxa_evasao_nunca_acessou_pct"], 40.0)
        self.assertEqual(taxas["taxa_evasao_apos_inicio_pct"], 30.0)
        self.assertEqual(taxas["taxa_evasao_total_pct"], 70.0)


if __name__ == "__main__":
    unittest.main()
