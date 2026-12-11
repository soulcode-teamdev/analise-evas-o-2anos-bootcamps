"""Regras de domínio, janela temporal e consultas SQL da Etapa 1."""

from domain.bootcamps import (
    classificar_categoria_preliminar,
    detectar_grupos_duplicidade_e_lote,
    normalizar_nome_curso,
)
from domain.evasao import (
    calcular_taxas_evasao_agregadas,
    classificar_faixa_progresso,
    classificar_situacao_evasao,
    eh_curso_teste_ou_rascunho,
    filtrar_cursos_validos_analise,
    identificar_programa_parceiro,
)
from domain.janela_temporal import (
    DATA_FIM_PADRAO,
    JanelaTemporal,
    classificar_aderencia_temporal,
    construir_janela_padrao,
)
from domain.sql_etapa1 import CONSULTAS_ETAPA1
from domain.sql_etapa2 import CONSULTAS_ETAPA2

__all__ = [
    "CONSULTAS_ETAPA1",
    "CONSULTAS_ETAPA2",
    "DATA_FIM_PADRAO",
    "JanelaTemporal",
    "calcular_taxas_evasao_agregadas",
    "classificar_aderencia_temporal",
    "classificar_categoria_preliminar",
    "classificar_faixa_progresso",
    "classificar_situacao_evasao",
    "construir_janela_padrao",
    "detectar_grupos_duplicidade_e_lote",
    "eh_curso_teste_ou_rascunho",
    "filtrar_cursos_validos_analise",
    "identificar_programa_parceiro",
    "normalizar_nome_curso",
]
