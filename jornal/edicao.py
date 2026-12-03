"""Qual edição está sendo gerada e como escrever datas em português."""

from __future__ import annotations

from datetime import datetime, timedelta

DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MESES = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]


def edicao_mais_proxima(agora: datetime, horas: list[int]) -> datetime:
    """Horário de edição mais próximo de `agora`, antes ou depois.

    O Actions roda uns 20 minutos antes de cada edição e às vezes atrasa;
    escolher o mais próximo acerta nos dois casos.
    """
    base = agora.replace(minute=0, second=0, microsecond=0)
    candidatos = [
        (base + timedelta(days=d)).replace(hour=h)
        for d in (-1, 0, 1)
        for h in horas
    ]
    return min(candidatos, key=lambda c: abs((c - agora).total_seconds()))


def proxima_edicao(edicao: datetime, horas: list[int]) -> datetime:
    candidatos = sorted(
        (edicao + timedelta(days=d)).replace(hour=h) for d in (0, 1) for h in horas
    )
    return next(c for c in candidatos if c > edicao)


def data_por_extenso(dia: datetime) -> str:
    return f"{DIAS[dia.weekday()]}, {dia.day} de {MESES[dia.month - 1]} de {dia.year}"


def nome_edicao(edicao: datetime) -> str:
    return "edição da meia-noite" if edicao.hour == 0 else f"edição das {edicao.hour}h"
