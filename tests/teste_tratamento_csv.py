"""Testes unitários para o pipeline de tratamento dos CSVs dos bootcamps."""

from datetime import date
from pathlib import Path
import tempfile
import unittest

import pandas as pd

from domain.tratamento_csv import (
    calcular_idade,
    carregar_e_tratar_csvs,
    classificar_faixa_etaria,
    gerar_resumos_evasao,
    mapear_area_materia,
    mapear_regiao_uf,
    normalizar_estado_civil,
    normalizar_genero,
)


class TesteTratamentoCSV(unittest.TestCase):
    def teste_mapeamentos_e_normalizacoes(self) -> None:
        self.assertEqual(mapear_area_materia("AD12", "Analista de Dados"), "Análise de Dados")
        self.assertEqual(mapear_area_materia("IA5", "Inteligência Artificial LLM"), "Inteligência Artificial")
        self.assertEqual(mapear_area_materia("LC01", "Low Code"), "Low Code e Agentes")
        self.assertEqual(mapear_area_materia("J&J2", "Projeto 1000DEVs"), "Desenvolvimento Full Stack")

        self.assertEqual(normalizar_genero("Mulher Cisgênero"), "Feminino")
        self.assertEqual(normalizar_genero("Homem Transgênero"), "Masculino")
        self.assertEqual(normalizar_genero("Não-binário"), "Não-binário / Outros")
        self.assertEqual(normalizar_genero("Prefiro não responder"), "Não informado")

        self.assertEqual(normalizar_estado_civil("Casado(a)"), "Casado(a) / União estável")
        self.assertEqual(normalizar_estado_civil("União estável"), "Casado(a) / União estável")
        self.assertEqual(normalizar_estado_civil("Solteiro(a)"), "Solteiro(a)")

        self.assertEqual(mapear_regiao_uf("SP"), "Sudeste")
        self.assertEqual(mapear_regiao_uf("PE"), "Nordeste")

        idade = calcular_idade("2000-01-10", data_referencia=date(2026, 12, 15))
        self.assertEqual(idade, 26.0)
        self.assertEqual(classificar_faixa_etaria(idade), "25-29")
        self.assertIsNone(calcular_idade("1890-01-01", data_referencia=date(2026, 12, 15)))

    def teste_carregar_e_tratar_remove_pii_duplicatas_e_vazios(self) -> None:
        cabecalho = (
            "turma_sigla;turma_nome;turma_modalidade;aluno_id;nome;email;status_matricula;"
            "empregabilidade;data_nascimento;genero;pronome;orientacao_sexual;estado_civil;"
            "pcd;cid;tipo_deficiencia;cidade;uf;idioma_ingles;nivel_ingles;"
            "total_faltas;total_faltas_injustificadas;total_faltas_justificadas;media_notas;quantidade_avaliacoes\n"
        )
        linha_1 = (
            "AD12;Analista de Dados;Regular;u1;Fulano;f@x.com;Evasão;Disponível;1995-05-10;"
            "Mulher Cisgênero;Ela;Hetero;Solteiro(a);Não;Z00;;São Paulo;SP;Inglês;Básico;0;0;0;1.5;1\n"
        )
        linha_2 = (
            "AD12;Analista de Dados;Regular;u2;Beltrano;b@x.com;Concluído;Disponível;1990-01-01;"
            "Masculino;Ele;Hetero;Casado(a);Não;;;Recife;PE;Inglês;Avançado;0;0;0;9.5;3\n"
        )

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            (pasta / "turma_ad12_alunos_a.csv").write_text(cabecalho + linha_1 + linha_2, encoding="utf-8-sig")
            (pasta / "turma_ad12_alunos_b_dup.csv").write_text(cabecalho + linha_1, encoding="utf-8-sig")
            (pasta / "turma_vazia_alunos.csv").write_text(cabecalho, encoding="utf-8-sig")

            df, auditoria = carregar_e_tratar_csvs(pasta, data_referencia=date(2026, 12, 15))

            self.assertEqual(len(df), 2)
            for pii in ("nome", "email", "cid", "data_nascimento"):
                self.assertNotIn(pii, df.columns)

            self.assertEqual(int(df["evadido"].sum()), 1)
            self.assertEqual(set(auditoria["status_ingestao"]), {"ingerido", "ignorado_duplicado", "ignorado_vazio"})

            resumos = gerar_resumos_evasao(df)
            self.assertEqual(len(resumos["evadidos"]), 1)
            self.assertEqual(float(resumos["por_turma"].iloc[0]["taxa_evasao_pct"]), 50.0)


if __name__ == "__main__":
    unittest.main()
