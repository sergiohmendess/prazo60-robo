"""Prazo de oposição: 60 dias a partir da publicação na RPI (Lei 9.279/96, art. 158).

Duas datas são mostradas ao agente:
  - prazo_seguro: o 60º dia corrido, sem prorrogação. Protocolar até aqui nunca erra.
  - prazo_estimado: o 60º dia empurrado para o próximo dia útil quando cai em fim de
    semana ou feriado nacional fixo/Sexta-feira Santa. Feriados estaduais, pontos
    facultativos e suspensões do INPI NÃO são considerados: confira no INPI.
"""
from __future__ import annotations

from datetime import date, timedelta

PRAZO_DIAS = 60
FERIADOS_FIXOS = {(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25)}


def _pascoa(ano: int) -> date:
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return date(ano, mes, dia)


def dia_util(d: date) -> bool:
    if d.weekday() >= 5 or (d.month, d.day) in FERIADOS_FIXOS:
        return False
    return d != _pascoa(d.year) - timedelta(days=2)  # Sexta-feira Santa


def prazo_seguro(publicacao: date) -> date:
    return publicacao + timedelta(days=PRAZO_DIAS)


def prazo_estimado(publicacao: date) -> date:
    d = prazo_seguro(publicacao)
    while not dia_util(d):
        d += timedelta(days=1)
    return d


def dias_restantes(publicacao: date, hoje: date | None = None) -> int:
    return (prazo_seguro(publicacao) - (hoje or date.today())).days
