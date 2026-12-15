"""Regras de domínio para ingestão, higienização e análise de evasão dos bootcamps regulares."""

from domain.tratamento_csv import (
    COLUNAS_PII_REMOVER,
    REGIOES_POR_UF,
    STATUS_EVADIDOS,
    calcular_idade,
    carregar_e_tratar_csvs,
    classificar_faixa_etaria,
    exportar_dados_tratados,
    gerar_resumos_evasao,
    mapear_area_materia,
    mapear_regiao_uf,
    normalizar_estado_civil,
    normalizar_genero,
)

__all__ = [
    "COLUNAS_PII_REMOVER",
    "REGIOES_POR_UF",
    "STATUS_EVADIDOS",
    "calcular_idade",
    "carregar_e_tratar_csvs",
    "classificar_faixa_etaria",
    "exportar_dados_tratados",
    "gerar_resumos_evasao",
    "mapear_area_materia",
    "mapear_regiao_uf",
    "normalizar_estado_civil",
    "normalizar_genero",
]
