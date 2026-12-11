"""Carregamento seguro de configurações via variáveis de ambiente (.env).

Nenhuma credencial deve ser definida diretamente no código-fonte.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping


def carregar_env_local(env_path: str | Path | None = None, *, override: bool = False) -> Path | None:
    """Carrega variáveis de ambiente a partir de um arquivo .env local, se existir.

    Usa `python-dotenv` quando disponível e recorre a um parser simples da biblioteca
    padrão caso o pacote não esteja instalado.
    """
    caminho = Path(env_path) if env_path is not None else Path.cwd() / ".env"
    if not caminho.is_file():
        return None

    try:
        from dotenv import load_dotenv  # type: ignore[import-not-found]

        load_dotenv(dotenv_path=caminho, override=override)
        return caminho
    except ImportError:
        pass

    for linha_bruta in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha_bruta.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        chave = chave.strip()
        valor = valor.strip().strip('"').strip("'")
        if chave and (override or chave not in os.environ):
            os.environ[chave] = valor

    return caminho


@dataclass(frozen=True)
class DatabaseConfig:
    """Parâmetros de conexão somente leitura para o MySQL `db_moodle`."""

    host: str
    port: int
    database: str
    user: str
    password: str = field(repr=False)
    charset: str = "utf8mb4"
    connect_timeout: int = 15
    connection_mode: str = "tcp"
    instance_connection_name: str | None = None
    ip_type: str = "PUBLIC"

    def to_safe_dict(self) -> dict[str, str | int | None]:
        """Retorna metadados de conexão sem expor a senha."""
        return {
            "connection_mode": self.connection_mode,
            "host": self.host,
            "port": self.port,
            "instance_connection_name": self.instance_connection_name,
            "ip_type": self.ip_type,
            "database": self.database,
            "user": self.user,
            "charset": self.charset,
            "connect_timeout": self.connect_timeout,
        }


def carregar_config_banco(
    env: Mapping[str, str] | None = None,
    *,
    env_path: str | Path | None = None,
    override_env: bool = True,
) -> DatabaseConfig:
    """Constrói `DatabaseConfig` exclusivamente a partir de variáveis de ambiente."""
    if env is None:
        carregar_env_local(env_path=env_path, override=override_env)
        fonte: Mapping[str, str] = os.environ
    else:
        fonte = env

    modo = (fonte.get("DB_CONNECTION_MODE", "tcp").strip() or "tcp").lower()
    if modo not in {"tcp", "cloud_sql_connector"}:
        raise ValueError(
            f"DB_CONNECTION_MODE inválido: {modo!r}. Use 'tcp' ou 'cloud_sql_connector'."
        )

    instance_conn = fonte.get("CLOUD_SQL_INSTANCE_CONNECTION_NAME", "").strip() or None
    obrigatorias = ["DB_NAME", "DB_USER", "DB_PASSWORD"]
    if modo == "tcp":
        obrigatorias.insert(0, "DB_HOST")
    elif not instance_conn:
        obrigatorias.insert(0, "CLOUD_SQL_INSTANCE_CONNECTION_NAME")

    faltantes = [chave for chave in obrigatorias if not fonte.get(chave, "").strip()]
    if faltantes:
        lista = ", ".join(faltantes)
        raise ValueError(
            f"Variáveis de ambiente obrigatórias ausentes para conexão ao banco: {lista}. "
            "Configure o arquivo .env local (baseado em .env.example)."
        )

    porta_bruta = fonte.get("DB_PORT", "3306").strip()
    timeout_bruto = fonte.get("DB_CONNECT_TIMEOUT", "15").strip()

    try:
        porta = int(porta_bruta)
    except ValueError as exc:
        raise ValueError(f"DB_PORT inválido: {porta_bruta!r}") from exc

    try:
        timeout = int(timeout_bruto)
    except ValueError as exc:
        raise ValueError(f"DB_CONNECT_TIMEOUT inválido: {timeout_bruto!r}") from exc

    return DatabaseConfig(
        host=fonte.get("DB_HOST", "127.0.0.1").strip() or "127.0.0.1",
        port=porta,
        database=fonte["DB_NAME"].strip(),
        user=fonte["DB_USER"].strip(),
        password=fonte["DB_PASSWORD"],
        charset=fonte.get("DB_CHARSET", "utf8mb4").strip() or "utf8mb4",
        connect_timeout=timeout,
        connection_mode=modo,
        instance_connection_name=instance_conn,
        ip_type=(fonte.get("CLOUD_SQL_IP_TYPE", "PUBLIC").strip() or "PUBLIC").upper(),
    )
