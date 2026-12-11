"""Guarda de segurança para garantir consultas SQL estritamente em modo de leitura."""

from __future__ import annotations

import re

_ALLOWED_FIRST_TOKENS = frozenset({"SELECT", "SHOW", "DESCRIBE", "DESC", "EXPLAIN", "WITH"})

_FORBIDDEN_KEYWORDS = frozenset(
    {
        "INSERT",
        "UPDATE",
        "DELETE",
        "DROP",
        "ALTER",
        "TRUNCATE",
        "CREATE",
        "REPLACE",
        "RENAME",
        "GRANT",
        "REVOKE",
        "CALL",
        "DO",
        "HANDLER",
        "LOAD",
        "LOCK",
        "UNLOCK",
        "SET",
        "COMMIT",
        "ROLLBACK",
        "START",
        "BEGIN",
        "OUTFILE",
        "DUMPFILE",
    }
)

_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", flags=re.DOTALL)
_LINE_COMMENT_RE = re.compile(r"(?:--[^\n]*|#[^\n]*)")
_STRING_LITERAL_RE = re.compile(r"'(?:\\.|''|[^'])*'|\"(?:\\.|\"\"|[^\"])*\"")
_TOKEN_RE = re.compile(r"\b[A-Z_]+\b")


class UnsafeSQLError(ValueError):
    """Erro levantado quando uma consulta SQL viola o modo estrito de leitura."""


def _sanitizar_sql(sql: str) -> str:
    """Remove comentários e literais de string para inspecionar a estrutura SQL."""
    sem_blocos = _BLOCK_COMMENT_RE.sub(" ", sql)
    sem_linhas = _LINE_COMMENT_RE.sub(" ", sem_blocos)
    sem_strings = _STRING_LITERAL_RE.sub(" '' ", sem_linhas)
    return sem_strings.strip()


def ensure_read_only_sql(sql: str) -> str:
    """Valida que a consulta SQL é única e estritamente de leitura (`SELECT`/`SHOW`/etc.).

    Retorna a consulta original sem espaços externos se válida; caso contrário,
    levanta `UnsafeSQLError`.
    """
    if not isinstance(sql, str) or not sql.strip():
        raise UnsafeSQLError("A consulta SQL não pode ser vazia.")

    limpa = _sanitizar_sql(sql)
    if not limpa:
        raise UnsafeSQLError("A consulta SQL não contém instruções válidas.")

    sem_ponto_virgula_final = limpa.rstrip().rstrip(";").strip()
    if ";" in sem_ponto_virgula_final:
        raise UnsafeSQLError(
            "Múltiplas instruções SQL separadas por ';' não são permitidas em modo de leitura."
        )

    tokens = _TOKEN_RE.findall(sem_ponto_virgula_final.upper())
    if not tokens:
        raise UnsafeSQLError("Não foi possível identificar o comando SQL.")

    primeiro = tokens[0]
    if primeiro not in _ALLOWED_FIRST_TOKENS:
        raise UnsafeSQLError(
            f"Comando SQL '{primeiro}' bloqueado: apenas consultas de leitura "
            f"({', '.join(sorted(_ALLOWED_FIRST_TOKENS))}) são permitidas."
        )

    if primeiro == "WITH" and "SELECT" not in tokens:
        raise UnsafeSQLError("Consultas CTE com WITH devem conter uma instrução SELECT.")

    proibidos_encontrados = sorted(_FORBIDDEN_KEYWORDS.intersection(tokens))
    if proibidos_encontrados:
        raise UnsafeSQLError(
            "Palavras-chave de escrita/alteração detectadas na consulta: "
            f"{', '.join(proibidos_encontrados)}."
        )

    if re.search(r"\bFOR\s+UPDATE\b", sem_ponto_virgula_final.upper()):
        raise UnsafeSQLError("Cláusula 'FOR UPDATE' não é permitida em modo de leitura.")

    return sql.strip()


def is_read_only_sql(sql: str) -> bool:
    """Retorna True se a consulta passar pela validação de somente leitura."""
    try:
        ensure_read_only_sql(sql)
        return True
    except UnsafeSQLError:
        return False
