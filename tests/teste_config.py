"""Testes de carregamento seguro de configuração via variáveis de ambiente."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from shared.config import carregar_config_banco, carregar_env_local


class TesteConfigBanco(unittest.TestCase):
    def teste_carrega_config_sem_expor_senha(self) -> None:
        env = {
            "DB_HOST": "127.0.0.1",
            "DB_PORT": "3306",
            "DB_NAME": "db_moodle",
            "DB_USER": "leitor_moodle",
            "DB_PASSWORD": "segredo_super_confidencial",
        }
        cfg = carregar_config_banco(env=env)
        self.assertEqual(cfg.host, "127.0.0.1")
        self.assertEqual(cfg.port, 3306)
        self.assertEqual(cfg.database, "db_moodle")
        self.assertNotIn("segredo_super_confidencial", repr(cfg))
        self.assertNotIn("password", cfg.to_safe_dict())

    def teste_falha_quando_faltam_variaveis_obrigatorias(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            carregar_config_banco(env={"DB_HOST": "127.0.0.1"})
        self.assertIn("DB_NAME", str(ctx.exception))
        self.assertIn("DB_PASSWORD", str(ctx.exception))

    def teste_falha_quando_porta_invalida(self) -> None:
        env = {
            "DB_HOST": "127.0.0.1",
            "DB_PORT": "abc",
            "DB_NAME": "db_moodle",
            "DB_USER": "leitor",
            "DB_PASSWORD": "123",
        }
        with self.assertRaises(ValueError):
            carregar_config_banco(env=env)

    def teste_carregar_env_local_parser_padrao(self) -> None:
        chave = "TESTE_ANTIGRAVITY_ENV_VAR"
        os.environ.pop(chave, None)
        with tempfile.TemporaryDirectory() as tmpdir:
            arquivo_env = Path(tmpdir) / ".env"
            arquivo_env.write_text(f"# comentario\n{chave}=valor_teste\n", encoding="utf-8")
            carregado = carregar_env_local(arquivo_env, override=True)
            self.assertEqual(carregado, arquivo_env)
            self.assertEqual(os.environ.get(chave), "valor_teste")
        os.environ.pop(chave, None)

    def teste_modo_cloud_sql_connector_valida_instance_connection_name(self) -> None:
        env = {
            "DB_CONNECTION_MODE": "cloud_sql_connector",
            "CLOUD_SQL_INSTANCE_CONNECTION_NAME": "moodlesoulcode:southamerica-east1:moodle-para-cris-2",
            "DB_NAME": "db_moodle",
            "DB_USER": "leitor_moodle",
            "DB_PASSWORD": "segredo",
        }
        cfg = carregar_config_banco(env=env)
        self.assertEqual(cfg.connection_mode, "cloud_sql_connector")
        self.assertEqual(
            cfg.instance_connection_name,
            "moodlesoulcode:southamerica-east1:moodle-para-cris-2",
        )
        self.assertNotIn("segredo", repr(cfg))

        env_incompleto = dict(env)
        env_incompleto.pop("CLOUD_SQL_INSTANCE_CONNECTION_NAME")
        with self.assertRaises(ValueError) as ctx:
            carregar_config_banco(env=env_incompleto)
        self.assertIn("CLOUD_SQL_INSTANCE_CONNECTION_NAME", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
