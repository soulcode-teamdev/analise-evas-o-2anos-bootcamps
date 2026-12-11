"""Regras de domínio para tratamento de bootcamps válidos e classificação de evasão."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from domain.bootcamps import normalizar_nome_curso

_PADRAO_TESTE_EXEMPLO_RE = re.compile(
    r"\b(?:teste|testes|testerafael|testegames|testetaon|exemplo|sandbox|rascunho|homolog)\b",
    flags=re.IGNORECASE,
)

DIAS_INATIVIDADE_EVASAO_PADRAO = 30
LIMIAR_CONCLUSAO_PCT_PADRAO = 80.0


def _num_seguro(valor: Any, padrao: float = 0.0) -> float:
    if valor is None:
        return padrao
    try:
        v = float(valor)
    except (TypeError, ValueError):
        return padrao
    return v if math.isfinite(v) else padrao


def _int_seguro(valor: Any, padrao: int = 0) -> int:
    return int(_num_seguro(valor, float(padrao)))


def _str_segura(valor: Any) -> str:
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return ""
    return str(valor).strip()


def eh_curso_teste_ou_rascunho(curso: Mapping[str, Any]) -> bool:
    """Identifica cursos de teste, exemplo ou categorias-rascunho (marcadas com '*')."""
    categoria = _str_segura(curso.get("category_name"))
    fullname = _str_segura(curso.get("fullname"))
    shortname = _str_segura(curso.get("shortname"))
    cohorts = _str_segura(curso.get("cohorts_vinculados"))

    if "*" in categoria:
        return True

    for texto in (categoria, fullname, shortname):
        if _PADRAO_TESTE_EXEMPLO_RE.search(texto):
            return True

    # Se todos os cohorts vinculados forem apenas cohorts de teste/exemplo
    if cohorts:
        lista_cohorts = [c.strip() for c in cohorts.split("|") if c.strip()]
        if lista_cohorts and all(_PADRAO_TESTE_EXEMPLO_RE.search(c) for c in lista_cohorts):
            return True

    return False


def identificar_programa_parceiro(curso: Mapping[str, Any]) -> str:
    """Agrupa um curso em seu programa/bootcamp ou parceiro principal de negócio."""
    cohorts = _str_segura(curso.get("cohorts_vinculados")).lower()
    marketplace = _str_segura(curso.get("marketplace")).lower()
    categoria = _str_segura(curso.get("category_name")).lower()
    fullname = _str_segura(curso.get("fullname")).lower()
    combinado = f"{cohorts} | {marketplace} | {categoria} | {fullname}"

    regras = (
        (
            (
                "acesso geral - bcs",
                "bc ",
                "bc-",
                "-bc",
                "trilha sap",
                "trilha node",
                "desenvolvedor ",
                "desenvolvimento backend",
                "engenheiro de dados",
                "fullstack",
                "salesforce",
            ),
            "Bootcamps SoulCode (BCs)",
        ),
        (("ifood",), "Parceiro - iFood"),
        (("santander",), "Parceiro - Santander"),
        (("trident",), "Parceiro - Trident"),
        (("claro",), "Parceiro - Claro"),
        (("cittamobi",), "Parceiro - Cittamobi"),
        (("petrópolis", "petropolis", "gp-"), "Parceiro - Grupo Petrópolis"),
        (("embraer",), "Parceiro - Embraer"),
        (("gael",), "Programa - Gael"),
        (("starter",), "Programa - Starter"),
        (("elasempreendedoras", "elas empreendedoras"), "Programa - Elas Empreendedoras"),
        (("favela gaming", "finallevel", "final level"), "Programa - Games / FinalLevel"),
        (("ong ", "ong-", "casa do zezinho", "verde escola", "favela radical"), "Parceiro - ONGs"),
        (("passaporte digital", "único", "unico", "premium"), "Catálogo - Passaporte Digital / Único"),
    )

    for termos, rotulo in regras:
        if any(termo in combinado for termo in termos):
            return rotulo

    return "Outros Cursos / Trilhas"


def filtrar_cursos_validos_analise(
    cursos: Sequence[Mapping[str, Any]],
    *,
    min_matriculas: int = 10,
    deduplicar_no_programa: bool = True,
) -> list[dict[str, Any]]:
    """Trata o catálogo de cursos da janela de 2 anos para análise oficial de evasão.

    Etapas de tratamento:
    1. Remove cursos de teste, exemplo ou categorias-rascunho (`*`).
    2. Remove moldes vazios ou sem turma representativa (`total_matriculas < min_matriculas`).
    3. Atribui `programa_parceiro` e `chave_nome_normalizado`.
    4. Marca e opcionalmente remove clones/duplicatas do mesmo módulo dentro do mesmo
       `programa_parceiro`, preservando a instância canônica com maior número de matrículas.
    """
    pre_selecionados: list[dict[str, Any]] = []
    for curso in cursos:
        if eh_curso_teste_ou_rascunho(curso):
            continue
        matriculas = _int_seguro(
            curso.get(
                "total_alunos",
                curso.get("alunos_matriculados", curso.get("total_matriculas", 0)),
            )
        )
        if matriculas < min_matriculas:
            continue

        item = dict(curso)
        item["programa_parceiro"] = identificar_programa_parceiro(curso)
        item["chave_nome_normalizado"] = normalizar_nome_curso(
            curso.get("fullname") or curso.get("shortname")
        )
        evidencia_real = (
            _int_seguro(curso.get("qtd_concluintes"))
            + _int_seguro(curso.get("qtd_com_certificado"))
            + _int_seguro(curso.get("qtd_evadidos_apos_inicio"))
            + _int_seguro(curso.get("qtd_em_andamento"))
        )
        item["_evidencia_ord"] = evidencia_real
        item["_matriculas_ord"] = matriculas
        item["_course_id_ord"] = _int_seguro(curso.get("course_id"))
        pre_selecionados.append(item)

    pre_selecionados.sort(
        key=lambda c: (
            c["programa_parceiro"],
            c["chave_nome_normalizado"],
            -c["_evidencia_ord"],
            -c["_matriculas_ord"],
            c["_course_id_ord"],
        )
    )

    vistos: set[tuple[str, str]] = set()
    finais: list[dict[str, Any]] = []
    for item in pre_selecionados:
        chave_dup = (item["programa_parceiro"], item["chave_nome_normalizado"])
        eh_duplicata = bool(item["chave_nome_normalizado"]) and (chave_dup in vistos)
        if item["chave_nome_normalizado"]:
            vistos.add(chave_dup)

        item["eh_duplicata_no_programa"] = eh_duplicata
        item.pop("_evidencia_ord", None)
        item.pop("_matriculas_ord", None)
        item.pop("_course_id_ord", None)

        if deduplicar_no_programa and eh_duplicata:
            continue
        finais.append(item)

    return finais


def classificar_faixa_progresso(percentual_atividades: float | int | None) -> str:
    """Agrupa o percentual de conclusão de atividades em faixas de diagnóstico."""
    pct = max(0.0, min(100.0, _num_seguro(percentual_atividades, 0.0)))
    if pct == 0.0:
        return "0% (sem atividade concluída)"
    if pct < 25.0:
        return "01% a 24% (início)"
    if pct < 50.0:
        return "25% a 49% (meio inicial)"
    if pct < 80.0:
        return "50% a 79% (meio avançado)"
    if pct < 100.0:
        return "80% a 99% (reta final)"
    return "100% (integral)"


def classificar_situacao_evasao(
    *,
    teve_certificado: bool = False,
    teve_completion_moodle: bool = False,
    percentual_atividades: float | int | None = 0.0,
    acessou_curso: bool = False,
    dias_desde_ultimo_evento: int | float | None = None,
    dias_desde_matricula: int | float | None = None,
    usuario_suspenso: bool = False,
    limiar_conclusao_pct: float = LIMIAR_CONCLUSAO_PCT_PADRAO,
    dias_inatividade_evasao: int = DIAS_INATIVIDADE_EVASAO_PADRAO,
) -> str:
    """Classifica a situação de retenção/evasão de um aluno em um curso ou programa.

    Categorias retornadas:
    - `concluinte`: emitiu certificado, concluiu oficialmente no Moodle ou atingiu >= `limiar_conclusao_pct` das atividades.
    - `em_andamento_ativo`: ainda não concluiu, conta ativa, e tem acesso recente ou matrícula recente (< `dias_inatividade_evasao`).
    - `evadido_nunca_acessou`: não concluiu, 0% de atividades, nunca acessou o curso e já passou da janela inicial (ou conta suspensa).
    - `evadido_apos_inicio`: acessou ou iniciou atividades (< limiar), mas ficou inativo por >= `dias_inatividade_evasao` (ou conta suspensa).
    """
    pct = _num_seguro(percentual_atividades, 0.0)
    if teve_certificado or teve_completion_moodle or pct >= limiar_conclusao_pct:
        return "concluinte"

    iniciou_algo = acessou_curso or pct > 0.0

    inativo_por_tempo = (
        dias_desde_ultimo_evento is not None
        and _num_seguro(dias_desde_ultimo_evento, 0.0) >= dias_inatividade_evasao
    )
    matricula_antiga = (
        dias_desde_matricula is None
        or _num_seguro(dias_desde_matricula, float(dias_inatividade_evasao)) >= dias_inatividade_evasao
    )

    if not usuario_suspenso:
        if iniciou_algo and not inativo_por_tempo and dias_desde_ultimo_evento is not None:
            return "em_andamento_ativo"
        if not iniciou_algo and not matricula_antiga:
            return "em_andamento_ativo"

    if not iniciou_algo:
        return "evadido_nunca_acessou"
    return "evadido_apos_inicio"


def calcular_taxas_evasao_agregadas(registro: Mapping[str, Any]) -> dict[str, float]:
    """Calcula taxas percentuais padronizadas a partir de contagens agregadas."""
    total = _int_seguro(registro.get("total_alunos"))
    if total <= 0:
        return {
            "taxa_conclusao_pct": 0.0,
            "taxa_em_andamento_pct": 0.0,
            "taxa_evasao_nunca_acessou_pct": 0.0,
            "taxa_evasao_apos_inicio_pct": 0.0,
            "taxa_evasao_total_pct": 0.0,
        }

    concl = _int_seguro(registro.get("qtd_concluintes"))
    ativos = _int_seguro(registro.get("qtd_em_andamento"))
    ev_nunca = _int_seguro(registro.get("qtd_evadidos_nunca_acessou"))
    ev_inicio = _int_seguro(registro.get("qtd_evadidos_apos_inicio"))
    ev_total = ev_nunca + ev_inicio

    return {
        "taxa_conclusao_pct": round(100.0 * concl / total, 2),
        "taxa_em_andamento_pct": round(100.0 * ativos / total, 2),
        "taxa_evasao_nunca_acessou_pct": round(100.0 * ev_nunca / total, 2),
        "taxa_evasao_apos_inicio_pct": round(100.0 * ev_inicio / total, 2),
        "taxa_evasao_total_pct": round(100.0 * ev_total / total, 2),
    }
