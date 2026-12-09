"""Formatação brasileira de valores monetários, datas e rótulos."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from src.domain.enums import LABELS_STATUS


def format_brl(value: float | int | Decimal | None) -> str:
    if value is None:
        return "R$ 0,00"
    num = float(value)
    formatted = f"{num:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def format_date(value: date | datetime | str | None) -> str:
    if value is None:
        return "—"
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    return str(value)


def format_datetime(value: datetime | str | None) -> str:
    if value is None:
        return "—"
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y %H:%M")
    return str(value)


def format_status(status: str | None) -> str:
    if not status:
        return "—"
    return LABELS_STATUS.get(status, status)
