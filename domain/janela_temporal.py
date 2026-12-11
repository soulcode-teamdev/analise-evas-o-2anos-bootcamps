"""Definições da janela temporal de 2 anos (até 11/12/2026) para o Moodle."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import math

DATA_FIM_PADRAO = date(2026, 12, 11)
ANOS_JANELA_PADRAO = 2


def _subtrair_anos(data_base: date, anos: int) -> date:
    """Subtrai anos de uma data lidando com 29 de fevereiro."""
    try:
        return data_base.replace(year=data_base.year - anos)
    except ValueError:
        return data_base.replace(year=data_base.year - anos, day=28)


@dataclass(frozen=True)
class JanelaTemporal:
    """Representa o intervalo fechado-aberto `[inicio_unix, fim_unix_exclusivo)` em UTC."""

    data_inicio: date
    data_fim: date

    @property
    def inicio_unix(self) -> int:
        dt = datetime(
            self.data_inicio.year,
            self.data_inicio.month,
            self.data_inicio.day,
            0,
            0,
            0,
            tzinfo=timezone.utc,
        )
        return int(dt.timestamp())

    @property
    def fim_unix_exclusivo(self) -> int:
        dia_seguinte = self.data_fim + timedelta(days=1)
        dt = datetime(
            dia_seguinte.year,
            dia_seguinte.month,
            dia_seguinte.day,
            0,
            0,
            0,
            tzinfo=timezone.utc,
        )
        return int(dt.timestamp())

    def contem_unix(self, timestamp: int | float | None) -> bool:
        """Verifica se um timestamp Unix (segundos) pertence à janela."""
        if timestamp is None:
            return False
        try:
            valor = float(timestamp)
        except (TypeError, ValueError):
            return False
        if not math.isfinite(valor) or valor <= 0:
            return False
        return self.inicio_unix <= int(valor) < self.fim_unix_exclusivo

    def para_parametros_sql(self) -> dict[str, int]:
        """Retorna parâmetros nomeados para consultas SQL parametrizadas."""
        return {
            "inicio_unix": self.inicio_unix,
            "fim_unix_exclusivo": self.fim_unix_exclusivo,
        }


def construir_janela_padrao(
    data_fim: date = DATA_FIM_PADRAO,
    anos: int = ANOS_JANELA_PADRAO,
) -> JanelaTemporal:
    """Constrói a janela padrão de 2 anos encerrando em `11/12/2026`."""
    if anos <= 0:
        raise ValueError("A duração da janela em anos deve ser positiva.")
    data_inicio = _subtrair_anos(data_fim, anos)
    return JanelaTemporal(data_inicio=data_inicio, data_fim=data_fim)


def classificar_aderencia_temporal(
    *,
    timecreated: int | None,
    startdate: int | None,
    primeira_matricula: int | None,
    janela: JanelaTemporal,
) -> str:
    """Classifica como as datas do curso se comportam em relação à janela de 2 anos."""
    criacao_ok = janela.contem_unix(timecreated)
    inicio_ok = janela.contem_unix(startdate)
    matricula_ok = janela.contem_unix(primeira_matricula)

    if inicio_ok and criacao_ok:
        return "inicio_e_criacao_na_janela"
    if inicio_ok and not criacao_ok:
        return "apenas_inicio_na_janela"
    if criacao_ok and not inicio_ok:
        return "apenas_criacao_na_janela"
    if matricula_ok:
        return "apenas_matricula_na_janela"
    return "fora_da_janela"
