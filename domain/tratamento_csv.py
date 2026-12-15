"""Pipeline de ingestão, higienização e tratamento de dados CSV dos bootcamps (zero PII)."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

COLUNAS_PII_REMOVER = ("nome", "email", "cid")

STATUS_EVADIDOS = frozenset({"Evasão", "Desistente"})

REGIOES_POR_UF: dict[str, str] = {
    "AC": "Norte",
    "AP": "Norte",
    "AM": "Norte",
    "PA": "Norte",
    "RO": "Norte",
    "RR": "Norte",
    "TO": "Norte",
    "AL": "Nordeste",
    "BA": "Nordeste",
    "CE": "Nordeste",
    "MA": "Nordeste",
    "PB": "Nordeste",
    "PE": "Nordeste",
    "PI": "Nordeste",
    "RN": "Nordeste",
    "SE": "Nordeste",
    "DF": "Centro-Oeste",
    "GO": "Centro-Oeste",
    "MT": "Centro-Oeste",
    "MS": "Centro-Oeste",
    "ES": "Sudeste",
    "MG": "Sudeste",
    "RJ": "Sudeste",
    "SP": "Sudeste",
    "PR": "Sul",
    "RS": "Sul",
    "SC": "Sul",
}


def mapear_area_materia(turma_sigla: Any, turma_nome: Any = "") -> str:
    """Agrupa cada turma em uma área/matéria principal do bootcamp."""
    sigla = str(turma_sigla or "").strip().upper()
    nome = str(turma_nome or "").strip().upper()

    if sigla.startswith("AD") or "ANALISTA DE DADOS" in nome:
        return "Análise de Dados"
    if sigla.startswith("IA") or "INTELIGÊNCIA ARTIFICIAL" in nome or "PROMPT" in nome:
        return "Inteligência Artificial"
    if sigla.startswith("GAM") or "GAMES" in nome:
        return "Desenvolvimento de Games"
    if sigla.startswith(("ET", "RN", "J&J")) or "FULL STACK" in nome or "1000DEVS" in nome:
        return "Desenvolvimento Full Stack"
    if sigla.startswith(("MDP", "GM")) or "MÍDIA" in nome or "MIDIA" in nome or "MARTECH" in nome:
        return "Mídia Digital e Martech"
    if sigla.startswith("LC") or sigla == "KP1" or "LOW CODE" in nome or "LOWCODE" in nome:
        return "Low Code e Agentes"
    if sigla.startswith("LD") or "LETRAMENTO DIGITAL" in nome:
        return "Letramento Digital"
    if sigla in {"KP2", "KP3", "PT3", "PT4", "ACC1", "ACT1"}:
        return "Consultoria, TI e Cloud"
    return "Outros"


def normalizar_genero(valor: Any) -> str:
    """Padroniza os rótulos de gênero mantendo categorias inclusivas."""
    texto = str(valor or "").strip()
    if not texto or texto.lower() in {"nan", "none", "não informado", "prefiro não responder"}:
        return "Não informado"

    baixo = texto.lower()
    if baixo in {"masculino", "homem cisgênero", "homem transgênero"}:
        return "Masculino"
    if baixo in {"feminino", "mulher cisgênero", "mulher transgênero"}:
        return "Feminino"
    if baixo in {"não-binário", "outros"}:
        return "Não-binário / Outros"
    return "Não informado"


def normalizar_estado_civil(valor: Any) -> str:
    """Agrupa estado civil em categorias analíticas comparáveis."""
    texto = str(valor or "").strip()
    if not texto or texto.lower() in {"nan", "none", "não informado"}:
        return "Não informado"

    baixo = texto.lower()
    if "solteiro" in baixo:
        return "Solteiro(a)"
    if "casado" in baixo or "união estável" in baixo:
        return "Casado(a) / União estável"
    if "divorciado" in baixo or "viúvo" in baixo:
        return "Divorciado(a) / Viúvo(a)"
    return "Não informado"


def mapear_regiao_uf(uf: Any) -> str:
    """Mapeia UF brasileira para a macrorregião geográfica."""
    sigla = str(uf or "").strip().upper()
    return REGIOES_POR_UF.get(sigla, "Não informado")


def calcular_idade(data_nascimento: Any, data_referencia: date = date(2026, 12, 15)) -> float | None:
    """Calcula idade inteira validada (14 a 90 anos) a partir da data de nascimento."""
    if data_nascimento is None or pd.isna(data_nascimento):
        return None
    dt = pd.to_datetime(str(data_nascimento).strip(), errors="coerce")
    if pd.isna(dt):
        return None
    nasc = dt.date()
    idade = data_referencia.year - nasc.year - (
        (data_referencia.month, data_referencia.day) < (nasc.month, nasc.day)
    )
    if idade < 14 or idade > 90:
        return None
    return float(idade)


def classificar_faixa_etaria(idade: float | None) -> str:
    """Classifica idade numérica em faixas etárias padronizadas."""
    if idade is None or pd.isna(idade):
        return "Não informado"
    if idade < 18:
        return "< 18"
    if idade <= 24:
        return "18-24"
    if idade <= 29:
        return "25-29"
    if idade <= 34:
        return "30-34"
    if idade <= 39:
        return "35-39"
    if idade <= 49:
        return "40-49"
    return "50+"


def _normalizar_texto_padrao(serie: pd.Series, fallback: str = "Não informado") -> pd.Series:
    return (
        serie.fillna(fallback)
        .astype(str)
        .str.strip()
        .replace({"": fallback, "nan": fallback, "None": fallback})
    )


def carregar_e_tratar_csvs(
    pasta_bruta: str | Path,
    data_referencia: date = date(2026, 12, 15),
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Lê todos os CSVs de `pasta_bruta`, remove duplicatas exatas e PII, e padroniza colunas."""
    pasta = Path(pasta_bruta)
    arquivos = sorted(pasta.glob("*.csv"))
    if not arquivos:
        raise FileNotFoundError(f"Nenhum arquivo CSV encontrado em {pasta}")

    frames: list[pd.DataFrame] = []
    auditoria: list[dict[str, Any]] = []
    pares_vistos: set[tuple[str, str]] = set()

    for arquivo in arquivos:
        df_raw = pd.read_csv(arquivo, sep=";", encoding="utf-8-sig", dtype=str)
        qtd_bruta = len(df_raw)
        if qtd_bruta == 0:
            auditoria.append(
                {
                    "arquivo": arquivo.name,
                    "status_ingestao": "ignorado_vazio",
                    "linhas_brutas": 0,
                    "linhas_mantidas": 0,
                }
            )
            continue

        # Remove registros já vistos no mesmo (turma_sigla, aluno_id), ex: export duplicado da ACT1.
        chaves = list(
            zip(
                df_raw["turma_sigla"].fillna("").str.strip(),
                df_raw["aluno_id"].fillna("").str.strip(),
            )
        )
        mascara_novos = [chave not in pares_vistos for chave in chaves]
        df_novos = df_raw.loc[mascara_novos].copy()
        for chave in chaves:
            if all(chave):
                pares_vistos.add(chave)

        qtd_mantida = len(df_novos)
        status_ing = "ingerido" if qtd_mantida == qtd_bruta else (
            "ignorado_duplicado" if qtd_mantida == 0 else "ingerido_parcial"
        )
        auditoria.append(
            {
                "arquivo": arquivo.name,
                "status_ingestao": status_ing,
                "linhas_brutas": qtd_bruta,
                "linhas_mantidas": qtd_mantida,
            }
        )

        if qtd_mantida > 0:
            df_novos["arquivo_origem"] = arquivo.name
            frames.append(df_novos)

    df = pd.concat(frames, ignore_index=True)

    # Remove explicitamente colunas de PII antes de construir colunas analíticas.
    colunas_para_remover = [c for c in COLUNAS_PII_REMOVER if c in df.columns]
    df = df.drop(columns=colunas_para_remover)

    # Remove colunas de avaliações específicas por turma no consolidado geral
    colunas_avaliacao = [c for c in df.columns if c.startswith("avaliacao_")]
    if colunas_avaliacao:
        df = df.drop(columns=colunas_avaliacao)

    df["turma_sigla"] = _normalizar_texto_padrao(df["turma_sigla"], "")
    df["turma_nome"] = _normalizar_texto_padrao(df["turma_nome"], "")
    df["turma_modalidade"] = _normalizar_texto_padrao(df["turma_modalidade"], "Regular")
    df["area_materia"] = [
        mapear_area_materia(sigla, nome)
        for sigla, nome in zip(df["turma_sigla"], df["turma_nome"])
    ]

    df["status_matricula"] = _normalizar_texto_padrao(df["status_matricula"], "Não informado")
    df["evadido"] = df["status_matricula"].isin(STATUS_EVADIDOS)
    df["tipo_evasao"] = df["status_matricula"].where(df["evadido"], "Não evadido")

    df["genero_original"] = _normalizar_texto_padrao(df["genero"])
    df["genero_grupo"] = df["genero_original"].map(normalizar_genero)

    df["estado_civil_original"] = _normalizar_texto_padrao(df["estado_civil"])
    df["estado_civil_grupo"] = df["estado_civil_original"].map(normalizar_estado_civil)

    df["uf"] = _normalizar_texto_padrao(df["uf"])
    df["regiao"] = df["uf"].map(mapear_regiao_uf)
    df["cidade"] = _normalizar_texto_padrao(df["cidade"])

    idades = df["data_nascimento"].map(lambda v: calcular_idade(v, data_referencia))
    df["idade"] = pd.to_numeric(idades, errors="coerce")
    df["faixa_etaria"] = df["idade"].map(classificar_faixa_etaria)
    df = df.drop(columns=["data_nascimento"])

    for col in ("pcd", "tipo_deficiencia", "empregabilidade", "idioma_ingles", "nivel_ingles"):
        df[col] = _normalizar_texto_padrao(df[col])

    for col in (
        "total_faltas",
        "total_faltas_injustificadas",
        "total_faltas_justificadas",
        "media_notas",
        "quantidade_avaliacoes",
    ):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    colunas_ordenadas = [
        "turma_sigla",
        "turma_nome",
        "turma_modalidade",
        "area_materia",
        "arquivo_origem",
        "aluno_id",
        "status_matricula",
        "evadido",
        "tipo_evasao",
        "genero_original",
        "genero_grupo",
        "estado_civil_original",
        "estado_civil_grupo",
        "idade",
        "faixa_etaria",
        "uf",
        "regiao",
        "cidade",
        "pcd",
        "tipo_deficiencia",
        "empregabilidade",
        "idioma_ingles",
        "nivel_ingles",
        "total_faltas",
        "total_faltas_injustificadas",
        "total_faltas_justificadas",
        "media_notas",
        "quantidade_avaliacoes",
    ]
    df = df[colunas_ordenadas]
    df_auditoria = pd.DataFrame(auditoria)
    return df, df_auditoria


def gerar_resumos_evasao(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Gera tabelas analíticas de evadidos e agregações por turma e área/matéria."""
    evadidos = df[df["evadido"]].copy()

    def _agregar(grupo_cols: list[str]) -> pd.DataFrame:
        agg = (
            df.groupby(grupo_cols, dropna=False)
            .agg(
                total_alunos=("aluno_id", "count"),
                evadidos_total=("evadido", "sum"),
                evasao_literal=("status_matricula", lambda s: (s == "Evasão").sum()),
                desistente=("status_matricula", lambda s: (s == "Desistente").sum()),
                concluido=("status_matricula", lambda s: (s == "Concluído").sum()),
                cursando=("status_matricula", lambda s: (s == "Cursando").sum()),
                reprovado=("status_matricula", lambda s: (s == "Reprovado").sum()),
            )
            .reset_index()
        )
        agg["taxa_evasao_pct"] = (agg["evadidos_total"] / agg["total_alunos"] * 100).round(2)
        return agg.sort_values(["taxa_evasao_pct", "evadidos_total"], ascending=[False, False])

    por_turma = _agregar(["turma_sigla", "turma_nome", "area_materia"])
    por_area = _agregar(["area_materia"])

    return {
        "evadidos": evadidos,
        "por_turma": por_turma,
        "por_area_materia": por_area,
    }


def exportar_dados_tratados(
    pasta_bruta: str | Path = "data",
    pasta_saida: str | Path = "data_tratada",
    data_referencia: date = date(2026, 12, 15),
) -> dict[str, Path]:
    """Executa o pipeline completo e salva os CSVs tratados sem PII em `pasta_saida`."""
    df_tratado, df_auditoria = carregar_e_tratar_csvs(pasta_bruta, data_referencia=data_referencia)
    resumos = gerar_resumos_evasao(df_tratado)

    destino = Path(pasta_saida)
    destino.mkdir(parents=True, exist_ok=True)

    caminhos = {
        "tratado": destino / "alunos_bootcamps_tratado.csv",
        "evadidos": destino / "alunos_evadidos.csv",
        "por_turma": destino / "resumo_por_turma.csv",
        "por_area_materia": destino / "resumo_por_area_materia.csv",
        "auditoria": destino / "auditoria_ingestao.csv",
    }

    df_tratado.to_csv(caminhos["tratado"], sep=";", index=False, encoding="utf-8-sig")
    resumos["evadidos"].to_csv(caminhos["evadidos"], sep=";", index=False, encoding="utf-8-sig")
    resumos["por_turma"].to_csv(caminhos["por_turma"], sep=";", index=False, encoding="utf-8-sig")
    resumos["por_area_materia"].to_csv(caminhos["por_area_materia"], sep=";", index=False, encoding="utf-8-sig")
    df_auditoria.to_csv(caminhos["auditoria"], sep=";", index=False, encoding="utf-8-sig")

    return caminhos
