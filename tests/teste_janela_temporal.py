"""Testes das regras da janela temporal de 2 anos até 11/12/2026."""

from __future__ import annotations

import unittest
from datetime import date, datetime, timezone

from domain.janela_temporal import (
    DATA_FIM_PADRAO,
    classificar_aderencia_temporal,
    construir_janela_padrao,
)


class TesteJanelaTemporal(unittest.TestCase):
    def teste_janela_padrao_dois_anos_ate_11_12_2026(self) -> None:
        janela = construir_janela_padrao()
        self.assertEqual(janela.data_fim, DATA_FIM_PADRAO)
        self.assertEqual(janela.data_fim, date(2026, 12, 11))
        self.assertEqual(janela.data_inicio, date(2024, 12, 11))

        esperado_inicio = int(datetime(2024, 12, 11, 0, 0, 0, tzinfo=timezone.utc).timestamp())
        esperado_fim_excl = int(datetime(2026, 12, 12, 0, 0, 0, tzinfo=timezone.utc).timestamp())
        self.assertEqual(janela.inicio_unix, esperado_inicio)
        self.assertEqual(janela.fim_unix_exclusivo, esperado_fim_excl)
        self.assertTrue(janela.contem_unix(esperado_inicio))
        self.assertTrue(janela.contem_unix(esperado_fim_excl - 1))
        self.assertFalse(janela.contem_unix(esperado_inicio - 1))
        self.assertFalse(janela.contem_unix(esperado_fim_excl))
        self.assertFalse(janela.contem_unix(0))
        self.assertFalse(janela.contem_unix(None))
        self.assertFalse(janela.contem_unix(float("nan")))
        self.assertFalse(janela.contem_unix(float("inf")))

    def teste_classificacao_aderencia_temporal(self) -> None:
        janela = construir_janela_padrao()
        dentro = janela.inicio_unix + 86400
        antes = janela.inicio_unix - 86400

        self.assertEqual(
            classificar_aderencia_temporal(
                timecreated=dentro,
                startdate=dentro,
                primeira_matricula=dentro,
                janela=janela,
            ),
            "inicio_e_criacao_na_janela",
        )
        self.assertEqual(
            classificar_aderencia_temporal(
                timecreated=antes,
                startdate=dentro,
                primeira_matricula=dentro,
                janela=janela,
            ),
            "apenas_inicio_na_janela",
        )
        self.assertEqual(
            classificar_aderencia_temporal(
                timecreated=dentro,
                startdate=0,
                primeira_matricula=None,
                janela=janela,
            ),
            "apenas_criacao_na_janela",
        )
        self.assertEqual(
            classificar_aderencia_temporal(
                timecreated=antes,
                startdate=antes,
                primeira_matricula=dentro,
                janela=janela,
            ),
            "apenas_matricula_na_janela",
        )
        self.assertEqual(
            classificar_aderencia_temporal(
                timecreated=antes,
                startdate=antes,
                primeira_matricula=antes,
                janela=janela,
            ),
            "fora_da_janela",
        )


if __name__ == "__main__":
    unittest.main()
