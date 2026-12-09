"""Exceções de regra de negócio e validações reutilizáveis."""

from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP


class BusinessRuleError(ValueError):
    """Erro lançado quando uma operação viola uma regra de negócio do ERP."""


def to_money(value: float | int | str | Decimal) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def sanitize_digits(text: str) -> str:
    return re.sub(r"\D+", "", text or "")


def validate_cpf_cnpj(value: str, tipo_cliente: str | None = None) -> str:
    cleaned = (value or "").strip()
    digits = sanitize_digits(cleaned)
    if tipo_cliente == "PF" and len(digits) != 11:
        raise BusinessRuleError("CPF deve conter exatamente 11 dígitos numéricos.")
    if tipo_cliente == "PJ" and len(digits) != 14:
        raise BusinessRuleError("CNPJ deve conter exatamente 14 dígitos numéricos.")
    if tipo_cliente is None and len(digits) not in (11, 14):
        raise BusinessRuleError("CPF/CNPJ deve conter 11 (CPF) ou 14 (CNPJ) dígitos numéricos.")
    return cleaned


def validate_cnpj(value: str) -> str:
    return validate_cpf_cnpj(value, tipo_cliente="PJ")


def validate_email(email: str) -> str:
    cleaned = (email or "").strip().lower()
    if not cleaned or "@" not in cleaned or "." not in cleaned.split("@")[-1]:
        raise BusinessRuleError("Informe um endereço de e-mail válido.")
    return cleaned


def validate_non_empty(value: str, field_name: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise BusinessRuleError(f"O campo '{field_name}' é obrigatório.")
    return cleaned


def calculate_weighted_average_cost(
    current_stock: int,
    current_cost: Decimal,
    incoming_qty: int,
    incoming_cost: Decimal,
) -> Decimal:
    """Calcula o Custo Médio Ponderado (CMP) no recebimento de compras."""
    if incoming_qty <= 0:
        raise BusinessRuleError("Quantidade recebida deve ser maior que zero.")
    if incoming_cost < Decimal("0.00"):
        raise BusinessRuleError("Custo unitário de compra não pode ser negativo.")
    if current_stock <= 0:
        return to_money(incoming_cost)

    total_value = (Decimal(current_stock) * to_money(current_cost)) + (
        Decimal(incoming_qty) * to_money(incoming_cost)
    )
    total_qty = Decimal(current_stock + incoming_qty)
    return (total_value / total_qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
