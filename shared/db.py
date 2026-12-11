"""Cliente MySQL estritamente somente leitura para o `db_moodle`."""

from __future__ import annotations

from contextlib import contextmanager
import socket
from typing import Any, Iterator, Mapping, Sequence

from shared.config import DatabaseConfig, carregar_config_banco
from shared.sql_guard import ensure_read_only_sql


class ReadOnlyMySQLClient:
    """Executa exclusivamente consultas validadas pelo `sql_guard` no MySQL."""

    def __init__(self, config: DatabaseConfig | None = None) -> None:
        self.config = config or carregar_config_banco()

    def diagnosticar_conectividade(self, timeout_segundos: float = 5.0) -> dict[str, Any]:
        """Testa alcance TCP (sem expor segredos) antes da autenticação MySQL."""
        if self.config.connection_mode == "cloud_sql_connector":
            return {
                "modo": "cloud_sql_connector",
                "instance_connection_name": self.config.instance_connection_name,
                "alcancavel": None,
                "detalhe": "Modo cloud_sql_connector usa túnel gerenciado pelo SDK do Google Cloud.",
            }

        host = self.config.host
        port = self.config.port
        try:
            with socket.create_connection((host, port), timeout=timeout_segundos):
                return {
                    "modo": "tcp",
                    "host": host,
                    "port": port,
                    "alcancavel": True,
                    "detalhe": "Porta TCP acessível; pronto para autenticação somente leitura.",
                }
        except TimeoutError:
            dica = (
                "Timeout TCP. No Cloud SQL, isso geralmente indica que o IP público atual não "
                "está em Redes Autorizadas da instância ou há bloqueio de firewall na porta 3306. "
                "Prefira conectar via Cloud SQL Auth Proxy (DB_HOST=127.0.0.1) ou "
                "DB_CONNECTION_MODE=cloud_sql_connector."
            )
            return {
                "modo": "tcp",
                "host": host,
                "port": port,
                "alcancavel": False,
                "erro": "timeout",
                "detalhe": dica,
            }
        except ConnectionRefusedError:
            dica = (
                "Conexão recusada na porta configurada. Se estiver usando Cloud SQL Auth Proxy "
                "em 127.0.0.1, verifique se o processo do proxy está ativo e escutando nessa porta."
            )
            return {
                "modo": "tcp",
                "host": host,
                "port": port,
                "alcancavel": False,
                "erro": "connection_refused",
                "detalhe": dica,
            }
        except OSError as exc:
            return {
                "modo": "tcp",
                "host": host,
                "port": port,
                "alcancavel": False,
                "erro": type(exc).__name__,
                "detalhe": str(exc),
            }

    @contextmanager
    def _abrir_conexao(self) -> Iterator[Any]:
        try:
            import pymysql  # type: ignore[import-not-found]
            from pymysql.cursors import DictCursor  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "Pacote 'pymysql' não encontrado. Instale as dependências com "
                "`pip install -r requirements.txt`."
            ) from exc

        if self.config.connection_mode == "cloud_sql_connector":
            try:
                from google.cloud.sql.connector import Connector, IPTypes  # type: ignore[import-not-found]
            except ImportError as exc:
                raise RuntimeError(
                    "Modo 'cloud_sql_connector' requer `cloud-sql-python-connector[pymysql]`. "
                    "Instale com: pip install \"cloud-sql-python-connector[pymysql]\""
                ) from exc

            ip_type = (
                IPTypes.PRIVATE
                if self.config.ip_type == "PRIVATE"
                else IPTypes.PUBLIC
            )
            connector = Connector(ip_type=ip_type)
            conn = connector.connect(
                self.config.instance_connection_name,
                "pymysql",
                user=self.config.user,
                password=self.config.password,
                db=self.config.database,
                cursorclass=DictCursor,
                autocommit=True,
                charset=self.config.charset,
            )
            try:
                yield conn
            finally:
                conn.close()
                connector.close()
            return

        conn = pymysql.connect(
            host=self.config.host,
            port=self.config.port,
            user=self.config.user,
            password=self.config.password,
            database=self.config.database,
            charset=self.config.charset,
            connect_timeout=self.config.connect_timeout,
            cursorclass=DictCursor,
            autocommit=True,
        )
        try:
            yield conn
        finally:
            conn.close()

    def fetch_all(
        self,
        sql: str,
        params: Mapping[str, Any] | Sequence[Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Valida e executa uma consulta SQL de leitura, retornando lista de dicionários."""
        sql_validada = ensure_read_only_sql(sql)
        with self._abrir_conexao() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql_validada, params)
                return list(cursor.fetchall())

    def query_dataframe(
        self,
        sql: str,
        params: Mapping[str, Any] | Sequence[Any] | None = None,
    ) -> Any:
        """Valida e executa uma consulta SQL de leitura, retornando um `pandas.DataFrame`."""
        try:
            import pandas as pd  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "Pacote 'pandas' não encontrado. Instale as dependências com "
                "`pip install -r requirements.txt`."
            ) from exc

        linhas = self.fetch_all(sql, params=params)
        return pd.DataFrame(linhas)

    def testar_conexao(self) -> dict[str, Any]:
        """Executa uma consulta mínima de diagnóstico para validar conectividade."""
        resultado = self.fetch_all(
            "SELECT DATABASE() AS banco_atual, VERSION() AS versao_mysql, NOW() AS horario_servidor"
        )
        return resultado[0] if resultado else {}
