"""Regras de domínio para triagem de categorias, duplicidades e lotes de bootcamps."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
import math
from typing import Any, Mapping, Sequence

_TERMOS_CATEGORIA_TRANSVERSAL = (
    "softskill",
    "soft skill",
    "onboarding",
    "nivelamento",
    "ingles",
    "english",
    "carreira",
    "empregabilidade",
    "teste",
    "sandbox",
    "modelo",
    "template",
    "arquivo",
    "lixeira",
)

_TERMOS_CATEGORIA_TRILHA_BOOTCAMP = (
    "trilha",
    "bootcamp",
    "sap",
    "node",
    "java",
    "python",
    "dados",
    "data",
    "cloud",
    "salesforce",
    "full stack",
    "fullstack",
    "front",
    "back",
    "inteligencia artificial",
    "ia",
    "marketing",
    "inovacao",
    "dev",
    "qa",
    "cyber",
    "seguranca",
)

_SUFIXO_LOTE_OU_TURMA_RE = re.compile(
    r"\b(?:turma|lote|edicao|ed|grupo|cohort|copia|copy|v|t)\s*0*\d+\b"
    r"|\b(?:copia|copy|backup|bkp|duplicado|old|antigo|novo)\b"
    r"|\b20\d{2}\b",
    flags=re.IGNORECASE,
)
_NAO_ALFANUM_RE = re.compile(r"[^a-z0-9]+")


def remover_acentos(texto: str) -> str:
    """Remove diacríticos preservando caracteres ASCII básicos."""
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(ch for ch in normalizado if not unicodedata.combining(ch))


def normalizar_nome_curso(nome: Any) -> str:
    """Normaliza nome/shortname de curso removendo acentos e marcadores de turma/lote.

    Útil para agrupar cursos parecidos (ex.: 'Trilha Node.js - Turma 01' e
    'TRILHA NODE JS Lote 2') durante a auditoria de duplicidades.
    """
    if nome is None or (isinstance(nome, float) and math.isnan(nome)):
        return ""
    if not str(nome).strip():
        return ""

    sem_acentos = remover_acentos(str(nome)).lower()
    sem_pontuacao = _NAO_ALFANUM_RE.sub(" ", sem_acentos)
    sem_sufixos = _SUFIXO_LOTE_OU_TURMA_RE.sub(" ", sem_pontuacao)
    return " ".join(sem_sufixos.split())


def classificar_categoria_preliminar(nome_categoria: Any) -> str:
    """Sugere uma triagem inicial de categoria para validação humana com os dados reais.

    Retorna:
    - `transversal_ou_apoio`: categorias como SOFTSKILLS, onboarding ou testes;
    - `trilha_ou_bootcamp_candidato`: categorias com perfil de trilha/bootcamp técnico ou temático;
    - `revisar_manual`: demais categorias que precisam de inspeção no notebook.
    """
    if (
        nome_categoria is None
        or (isinstance(nome_categoria, float) and math.isnan(nome_categoria))
        or not str(nome_categoria).strip()
    ):
        return "revisar_manual"

    texto = " ".join(_NAO_ALFANUM_RE.sub(" ", remover_acentos(str(nome_categoria)).lower()).split())
    padded = f" {texto} "

    if any(f" {termo} " in padded or termo in texto for termo in _TERMOS_CATEGORIA_TRANSVERSAL):
        return "transversal_ou_apoio"

    if any(f" {termo} " in padded for termo in _TERMOS_CATEGORIA_TRILHA_BOOTCAMP):
        return "trilha_ou_bootcamp_candidato"

    return "revisar_manual"


def _para_int_seguro(valor: Any, padrao: int = 0) -> int:
    """Converte valores numéricos (incluindo float NaN do pandas) para int de forma segura."""
    if valor is None:
        return padrao
    try:
        numerico = float(valor)
    except (TypeError, ValueError):
        return padrao
    if not math.isfinite(numerico):
        return padrao
    return int(numerico)


def detectar_grupos_duplicidade_e_lote(
    cursos: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Enriquece uma lista de cursos com sinais de duplicidade, lote e volume.

    Espera dicionários com chaves compatíveis com a consulta `SQL_CURSOS_COMPARACAO_DATAS_JANELA`:
    `course_id`, `category_id`, `fullname`, `shortname`, `startdate`, `timecreated`,
    `total_matriculas`, `total_alunos_completions`, `total_concluintes`.
    """
    chaves_nome: list[str] = []
    chaves_lote_inicio: list[tuple[Any, Any] | None] = []
    chaves_lote_criacao: list[tuple[Any, Any] | None] = []

    for curso in cursos:
        nome_norm = normalizar_nome_curso(curso.get("fullname") or curso.get("shortname"))
        chaves_nome.append(nome_norm)

        cat = _para_int_seguro(curso.get("category_id"), padrao=-1)
        startdate = _para_int_seguro(curso.get("startdate"))
        timecreated = _para_int_seguro(curso.get("timecreated"))

        chaves_lote_inicio.append((cat, startdate) if startdate > 0 else None)
        chaves_lote_criacao.append((cat, timecreated) if timecreated > 0 else None)

    contagem_nome = Counter(chave for chave in chaves_nome if chave)
    contagem_lote_inicio = Counter(chave for chave in chaves_lote_inicio if chave is not None)
    contagem_lote_criacao = Counter(chave for chave in chaves_lote_criacao if chave is not None)

    resultado: list[dict[str, Any]] = []
    for idx, curso in enumerate(cursos):
        nome_norm = chaves_nome[idx]
        chave_inicio = chaves_lote_inicio[idx]
        chave_criacao = chaves_lote_criacao[idx]

        qtd_nome = contagem_nome[nome_norm] if nome_norm else 0
        qtd_inicio = contagem_lote_inicio[chave_inicio] if chave_inicio is not None else 0
        qtd_criacao = contagem_lote_criacao[chave_criacao] if chave_criacao is not None else 0

        total_matriculas = _para_int_seguro(curso.get("total_matriculas"))
        total_alunos_comp = _para_int_seguro(curso.get("total_alunos_completions"))
        total_concluintes = _para_int_seguro(curso.get("total_concluintes"))

        motivos: list[str] = []
        if qtd_nome > 1:
            motivos.append("nome_normalizado_repetido")
        if qtd_inicio > 1:
            motivos.append("mesmo_startdate_na_categoria")
        if qtd_criacao > 1:
            motivos.append("mesmo_timecreated_na_categoria")
        if total_matriculas == 0 and total_alunos_comp == 0:
            motivos.append("sem_matriculas_ou_completions")
        elif total_concluintes == 0:
            motivos.append("sem_concluintes")

        sinal_dup = qtd_nome > 1 or qtd_inicio > 1 or qtd_criacao > 1

        if total_matriculas == 0 and total_alunos_comp == 0:
            status_triagem = "descartar_sem_matriculas"
        elif sinal_dup:
            status_triagem = "revisar_duplicidade_ou_lote"
        else:
            status_triagem = "candidato_principal"

        enriquecido = dict(curso)
        enriquecido.update(
            {
                "chave_nome_normalizado": nome_norm,
                "qtd_mesmo_nome_normalizado": qtd_nome,
                "qtd_mesmo_lote_startdate": qtd_inicio,
                "qtd_mesmo_lote_timecreated": qtd_criacao,
                "sinal_duplicidade_ou_lote": sinal_dup,
                "motivos_revisao": ", ".join(motivos),
                "status_triagem_sugerido": status_triagem,
            }
        )
        resultado.append(enriquecido)

    return resultado
