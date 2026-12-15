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


def normalizar_motivo_distrato(valor: Any) -> str:
    """Agrupa motivos de distrato em categorias analíticas limpas."""
    texto = str(valor or "").strip()
    if not texto or texto.lower() in {"nan", "none", "não informado", "motivo não informado"}:
        return "Motivo não informado / Sem registro"
    baixo = texto.lower()
    if "horário" in baixo or "horario" in baixo:
        return "Indisponibilidade de horário"
    if "abandono" in baixo:
        return "Abandono (ação SoulCode)"
    if "saúde" in baixo or "saude" in baixo:
        return "Questões de saúde"
    if "pessoais" in baixo:
        return "Motivos pessoais"
    if "emprego" in baixo:
        return "Conseguiu emprego"
    if "contrato" in baixo:
        return "Questões contratuais"
    if "outro bc" in baixo:
        return "Interesse em outro bootcamp"
    return texto


def _carregar_distratos(caminho_distratos: Path) -> pd.DataFrame:
    """Carrega o CSV de distratos removendo contas de teste e padronizando chaves de cruzamento."""
    dist = pd.read_csv(caminho_distratos, encoding="utf-8-sig", dtype=str)
    mask_teste = (
        dist["nomeCompleto"].fillna("").str.upper().str.contains("TESTE")
        | dist["email"].fillna("").str.lower().str.contains("teste")
    )
    dist = dist.loc[~mask_teste].copy()
    dist["_email_norm"] = dist["email"].fillna("").str.strip().str.lower()
    dist["_turma_norm"] = dist["turma"].fillna("").str.strip().str.lower()
    dist["_tem_motivo"] = dist["motivoDistrato"].notna() & (dist["motivoDistrato"].fillna("").str.strip() != "")
    dist = dist.sort_values(by=["_tem_motivo"], ascending=False)
    return dist


def carregar_e_tratar_csvs(
    pasta_bruta: str | Path,
    data_referencia: date = date(2026, 12, 15),
    arquivo_distratos: str | Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Lê os CSVs de turmas de `pasta_bruta`, cruza motivos de distrato, remove duplicatas e PII."""
    pasta = Path(pasta_bruta)
    arquivos = sorted(pasta.glob("turma_*.csv"))
    if not arquivos:
        arquivos = sorted(p for p in pasta.glob("*.csv") if "distrato" not in p.name.lower())
    if not arquivos:
        raise FileNotFoundError(f"Nenhum arquivo CSV de turma encontrado em {pasta}")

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

    # Cruza motivos/momentos de distrato por e-mail (antes de remover PII) apenas para evadidos.
    df["_email_norm"] = df["email"].fillna("").str.strip().str.lower() if "email" in df.columns else ""
    df["_turma_norm"] = df["turma_nome"].fillna("").str.strip().str.lower()
    df["status_matricula"] = _normalizar_texto_padrao(df["status_matricula"], "Não informado")
    df["evadido"] = df["status_matricula"].isin(STATUS_EVADIDOS)

    caminho_dist = Path(arquivo_distratos) if arquivo_distratos else (pasta / "distratos_motivos.csv")
    if caminho_dist.is_file():
        dist = _carregar_distratos(caminho_dist)
        cols_dist = ["momentoDistrato", "motivoDistrato", "racaOuCor", "escolaridade", "empregado"]
        dist_exato = dist.drop_duplicates(subset=["_email_norm", "_turma_norm"]).set_index(
            ["_email_norm", "_turma_norm"]
        )[cols_dist]
        dist_email = dist.drop_duplicates(subset=["_email_norm"]).set_index("_email_norm")[cols_dist]

        for col_orig, col_dest in [
            ("momentoDistrato", "momento_distrato"),
            ("motivoDistrato", "motivo_distrato"),
            ("racaOuCor", "raca_cor"),
            ("escolaridade", "escolaridade"),
            ("empregado", "empregado_no_distrato"),
        ]:
            valores = []
            for ev, em, tm in zip(df["evadido"], df["_email_norm"], df["_turma_norm"]):
                if not ev or not em:
                    valores.append(None)
                    continue
                if (em, tm) in dist_exato.index:
                    val = dist_exato.loc[(em, tm), col_orig]
                elif em in dist_email.index:
                    val = dist_email.loc[em, col_orig]
                else:
                    val = None
                valores.append(val)
            df[col_dest] = valores
        df["distrato_encontrado"] = df["motivo_distrato"].notna() | df["momento_distrato"].notna()
    else:
        for col_dest in ("momento_distrato", "motivo_distrato", "raca_cor", "escolaridade", "empregado_no_distrato"):
            df[col_dest] = None
        df["distrato_encontrado"] = False

    df = df.drop(columns=["_email_norm", "_turma_norm"])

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

    df["tipo_evasao"] = df["status_matricula"].where(df["evadido"], "Não evadido")
    df["momento_distrato"] = _normalizar_texto_padrao(df["momento_distrato"])
    df["motivo_distrato"] = _normalizar_texto_padrao(df["motivo_distrato"])
    df["motivo_distrato_grupo"] = df["motivo_distrato"].map(normalizar_motivo_distrato)
    df["raca_cor"] = _normalizar_texto_padrao(df["raca_cor"])
    df["escolaridade"] = _normalizar_texto_padrao(df["escolaridade"])
    df["empregado_no_distrato"] = (
        _normalizar_texto_padrao(df["empregado_no_distrato"])
        .str.lower()
        .replace({"sim": "Sim", "não": "Não", "nao": "Não", "não informado": "Não informado"})
    )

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
        "distrato_encontrado",
        "momento_distrato",
        "motivo_distrato",
        "motivo_distrato_grupo",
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
        "raca_cor",
        "escolaridade",
        "empregado_no_distrato",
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

    ev_com_motivo = evadidos[evadidos["distrato_encontrado"]].copy()
    if not ev_com_motivo.empty:
        por_motivo = (
            ev_com_motivo.groupby("motivo_distrato_grupo", dropna=False)
            .agg(quantidade=("aluno_id", "count"))
            .reset_index()
            .sort_values("quantidade", ascending=False)
        )
        por_motivo["participacao_pct"] = (por_motivo["quantidade"] / len(ev_com_motivo) * 100).round(2)
    else:
        por_motivo = pd.DataFrame(columns=["motivo_distrato_grupo", "quantidade", "participacao_pct"])

    return {
        "evadidos": evadidos,
        "por_turma": por_turma,
        "por_area_materia": por_area,
        "por_motivo": por_motivo,
    }


def classificar_faixa_evasao_turma(taxa_evasao_pct: float) -> str:
    """Classifica uma turma em faixa de evasão para comparação entre extremos."""
    if taxa_evasao_pct <= 5.0:
        return "Baixa (<=5%)"
    if taxa_evasao_pct <= 20.0:
        return "Moderada (5-20%)"
    return "Alta (>20%)"


def comparar_grupos_evasao(df: pd.DataFrame, df_turmas: pd.DataFrame) -> pd.DataFrame:
    """Compara turmas de Baixa (<=5%), Moderada (5-20%) e Alta (>20%) evasão."""
    mapa = df_turmas[["turma_sigla", "taxa_evasao_pct"]].copy()
    mapa["grupo_evasao"] = mapa["taxa_evasao_pct"].map(classificar_faixa_evasao_turma)
    base = df.merge(mapa, on="turma_sigla", how="left")

    linhas: list[dict[str, Any]] = []
    for grupo in ("Baixa (<=5%)", "Moderada (5-20%)", "Alta (>20%)"):
        sub = base[base["grupo_evasao"] == grupo]
        if sub.empty:
            continue
        qtd_turmas = int(sub["turma_sigla"].nunique())
        linhas.append(
            {
                "grupo_evasao": grupo,
                "qtd_turmas": qtd_turmas,
                "total_alunos": len(sub),
                "tamanho_medio_turma": round(len(sub) / qtd_turmas, 1),
                "taxa_evasao_pct": round(sub["evadido"].mean() * 100, 2),
                "pct_feminino": round((sub["genero_grupo"] == "Feminino").mean() * 100, 1),
                "pct_50_mais": round((sub["faixa_etaria"] == "50+").mean() * 100, 1),
                "pct_casado_uniao": round(
                    (sub["estado_civil_grupo"] == "Casado(a) / União estável").mean() * 100, 1
                ),
                "pct_pcd": round((sub["pcd"] == "Sim").mean() * 100, 1),
                "pct_sem_ingles": round((sub["nivel_ingles"] == "Sem conhecimento").mean() * 100, 1),
                "media_avaliacoes": round(sub["quantidade_avaliacoes"].mean(), 2),
                "media_notas": round(sub["media_notas"].mean(), 2),
            }
        )
    return pd.DataFrame(linhas)


def analisar_momento_saida(df: pd.DataFrame) -> dict[str, Any]:
    """Analisa o momento do abandono via avaliações entregues em turmas que registram avaliações."""
    max_por_turma = df.groupby("turma_sigla")["quantidade_avaliacoes"].max()
    turmas_com_av = max_por_turma[max_por_turma > 0].index
    sub = df[df["turma_sigla"].isin(turmas_com_av)].copy()

    if sub.empty:
        return {"turmas_com_avaliacoes": 0, "resumo": pd.DataFrame()}

    sub["max_av_turma"] = sub.groupby("turma_sigla")["quantidade_avaliacoes"].transform("max")
    sub["pct_avaliacoes_entregues"] = (sub["quantidade_avaliacoes"] / sub["max_av_turma"] * 100).round(1)

    resumo = (
        sub.groupby("evadido")
        .agg(
            total_alunos=("aluno_id", "count"),
            pct_zero_avaliacoes=("quantidade_avaliacoes", lambda s: round((s == 0).mean() * 100, 1)),
            pct_ate_uma_avaliacao=("quantidade_avaliacoes", lambda s: round((s <= 1).mean() * 100, 1)),
            media_pct_entregue=("pct_avaliacoes_entregues", "mean"),
            media_notas=("media_notas", "mean"),
        )
        .round(2)
        .reset_index()
    )
    resumo["grupo"] = resumo["evadido"].map({False: "Não evadido", True: "Evadido"})
    return {
        "turmas_com_avaliacoes": int(len(turmas_com_av)),
        "total_alunos": int(len(sub)),
        "total_evadidos": int(sub["evadido"].sum()),
        "resumo": resumo[
            [
                "grupo",
                "total_alunos",
                "pct_zero_avaliacoes",
                "pct_ate_uma_avaliacao",
                "media_pct_entregue",
                "media_notas",
            ]
        ],
    }


def calcular_correlacoes_turma(df: pd.DataFrame) -> pd.Series:
    """Calcula a correlação de Pearson entre atributos agregados da turma e sua taxa de evasão."""
    agg = df.groupby("turma_sigla").agg(
        taxa_evasao=("evadido", "mean"),
        max_avaliacoes_turma=("quantidade_avaliacoes", "max"),
        pct_casado_uniao=("estado_civil_grupo", lambda s: (s == "Casado(a) / União estável").mean()),
        pct_pcd=("pcd", lambda s: (s == "Sim").mean()),
        pct_feminino=("genero_grupo", lambda s: (s == "Feminino").mean()),
        tamanho_turma=("aluno_id", "count"),
        idade_media=("idade", "mean"),
        pct_50_mais=("faixa_etaria", lambda s: (s == "50+").mean()),
        media_notas=("media_notas", "mean"),
    )
    return agg.corr(numeric_only=True)["taxa_evasao"].drop("taxa_evasao").sort_values(ascending=False).round(3)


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
        "por_motivo": destino / "resumo_motivos_evasao.csv",
        "auditoria": destino / "auditoria_ingestao.csv",
    }

    df_tratado.to_csv(caminhos["tratado"], sep=";", index=False, encoding="utf-8-sig")
    resumos["evadidos"].to_csv(caminhos["evadidos"], sep=";", index=False, encoding="utf-8-sig")
    resumos["por_turma"].to_csv(caminhos["por_turma"], sep=";", index=False, encoding="utf-8-sig")
    resumos["por_area_materia"].to_csv(caminhos["por_area_materia"], sep=";", index=False, encoding="utf-8-sig")
    resumos["por_motivo"].to_csv(caminhos["por_motivo"], sep=";", index=False, encoding="utf-8-sig")
    df_auditoria.to_csv(caminhos["auditoria"], sep=";", index=False, encoding="utf-8-sig")

    return caminhos
