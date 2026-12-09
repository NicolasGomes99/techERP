"""Serviço Financeiro — modelo híbrido realista + conciliação de caixa + despesas manuais."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import psycopg

from src.database import get_transaction
from src.domain.enums import (
    CATEGORIAS_DESPESA_MANUAL,
    FORMAS_PAGAMENTO_A_VISTA,
    FORMAS_PAGAMENTO_FINANCEIRO,
)
from src.domain.validators import BusinessRuleError, to_money, validate_non_empty
from src.repositories import financeiro_repo


def gerar_titulo_automatico(
    *,
    usuario_id: int,
    tipo: str,
    categoria_financeira: str,
    origem: str,
    referencia_id: int,
    descricao: str,
    valor: Decimal,
    forma_pagamento: str | None,
    data_competencia: date,
    data_vencimento: date | None = None,
    liquidar_no_ato: bool | None = None,
    data_pagamento: datetime | None = None,
    observacoes: str | None = None,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    """
    Cria título financeiro oriundo de Compra, Venda ou Ordem de Serviço.
    Regra híbrida:
    - RECEBER com PIX/DINHEIRO/CARTAO_DEBITO (quando liquidar_no_ato não for False):
      nasce PAGO (conciliado = FALSE para conferência posterior no Financeiro).
    - RECEBER com CARTAO_CREDITO/BOLETO ou liquidar_no_ato=False:
      nasce PENDENTE com vencimento configurável (+30 dias padrão).
    - PAGAR (Compras):
      nasce PENDENTE com vencimento configurável (+30 dias padrão).
    """
    val = to_money(valor)
    if val <= Decimal("0.00"):
        raise BusinessRuleError("Valor do lançamento financeiro deve ser maior que zero.")

    if tipo == "RECEBER":
        is_a_vista = (forma_pagamento in FORMAS_PAGAMENTO_A_VISTA) if liquidar_no_ato is None else liquidar_no_ato
        if is_a_vista:
            status = "PAGO"
            dt_venc = data_vencimento or data_competencia
            dt_pag = data_pagamento or datetime.now(timezone.utc)
        else:
            status = "PENDENTE"
            dt_venc = data_vencimento or (data_competencia + timedelta(days=30))
            dt_pag = None
    else:
        status = "PENDENTE"
        dt_venc = data_vencimento or (data_competencia + timedelta(days=30))
        dt_pag = None

    forma_valida = forma_pagamento if forma_pagamento in FORMAS_PAGAMENTO_FINANCEIRO else None

    return financeiro_repo.inserir_lancamento(
        usuario_id=usuario_id,
        tipo=tipo,
        categoria_financeira=categoria_financeira,
        origem=origem,
        referencia_id=referencia_id,
        descricao=descricao,
        valor=val,
        data_competencia=data_competencia,
        data_vencimento=dt_venc,
        status=status,
        forma_pagamento=forma_valida,
        data_pagamento=dt_pag,
        conciliado=False,
        observacoes=observacoes,
        conn=conn,
    )


def criar_lancamento_manual(
    *,
    usuario_id: int,
    tipo: str,
    categoria_financeira: str,
    descricao: str,
    valor: Decimal,
    data_competencia: date,
    data_vencimento: date,
    ja_pago: bool = False,
    forma_pagamento: str | None = None,
    data_pagamento: datetime | None = None,
    observacoes: str | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """Lança despesas fixas/operacionais ou receitas manuais no financeiro."""
    desc = validate_non_empty(descricao, "Descrição")
    val = to_money(valor)
    if val <= Decimal("0.00"):
        raise BusinessRuleError("Valor do lançamento deve ser maior que zero.")
    if tipo not in ("PAGAR", "RECEBER"):
        raise BusinessRuleError("Tipo financeiro inválido.")
    if tipo == "PAGAR" and categoria_financeira not in CATEGORIAS_DESPESA_MANUAL:
        raise BusinessRuleError("Despesas manuais devem usar categoria DESPESA_FIXA ou DESPESA_OPERACIONAL.")
    if ja_pago and forma_pagamento not in FORMAS_PAGAMENTO_FINANCEIRO:
        raise BusinessRuleError("Informe a forma de pagamento para lançamentos já pagos.")

    status = "PAGO" if ja_pago else "PENDENTE"
    dt_pag = (data_pagamento or datetime.now(timezone.utc)) if ja_pago else None

    with get_transaction(conn) as tx:
        return financeiro_repo.inserir_lancamento(
            usuario_id=usuario_id,
            tipo=tipo,
            categoria_financeira=categoria_financeira,
            origem="LANCAMENTO_MANUAL",
            referencia_id=None,
            descricao=desc,
            valor=val,
            data_competencia=data_competencia,
            data_vencimento=data_vencimento,
            status=status,
            forma_pagamento=forma_pagamento if forma_pagamento in FORMAS_PAGAMENTO_FINANCEIRO else None,
            data_pagamento=dt_pag,
            conciliado=False,
            observacoes=observacoes,
            conn=tx,
        )


def baixar_titulo(
    *,
    lancamento_id: int,
    forma_pagamento: str,
    data_pagamento: datetime | None = None,
    observacoes: str | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    if forma_pagamento not in FORMAS_PAGAMENTO_FINANCEIRO:
        raise BusinessRuleError("Forma de pagamento inválida.")

    with get_transaction(conn) as tx:
        titulo = financeiro_repo.buscar_por_id(lancamento_id, conn=tx)
        if not titulo:
            raise BusinessRuleError(f"Lançamento #{lancamento_id} não encontrado.")
        if titulo["status_armazenado"] == "PAGO":
            raise BusinessRuleError("Este título já foi baixado anteriormente.")
        if titulo["status_armazenado"] == "CANCELADO":
            raise BusinessRuleError("Não é possível baixar um título cancelado.")

        updated = financeiro_repo.baixar_titulo(
            lancamento_id=lancamento_id,
            forma_pagamento=forma_pagamento,
            data_pagamento=data_pagamento or datetime.now(timezone.utc),
            observacoes=observacoes,
            conn=tx,
        )
        assert updated is not None
        return updated


def conciliar_titulo(
    *,
    lancamento_id: int,
    usuario_id: int,
    conciliado: bool = True,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    with get_transaction(conn) as tx:
        titulo = financeiro_repo.buscar_por_id(lancamento_id, conn=tx)
        if not titulo:
            raise BusinessRuleError(f"Lançamento #{lancamento_id} não encontrado.")
        if titulo["status_armazenado"] != "PAGO":
            raise BusinessRuleError("Apenas títulos com status PAGO podem ser conciliados no caixa/extrato.")

        updated = financeiro_repo.atualizar_conciliacao(
            lancamento_id=lancamento_id,
            conciliado=conciliado,
            usuario_id=usuario_id if conciliado else None,
            conn=tx,
        )
        assert updated is not None
        return updated


def cancelar_ou_estornar_por_origem(
    *,
    origem: str,
    referencia_id: int,
    usuario_id: int,
    motivo: str,
    data_estorno: datetime | None = None,
    conn: psycopg.Connection,
) -> dict[str, Any] | None:
    """
    Trata o impacto financeiro de um cancelamento de Venda ou OS:
    - Se o título ainda está PENDENTE/ATRASADO -> marca como CANCELADO.
    - Se o título já foi PAGO -> preserva o histórico original e gera um título de ESTORNO
      em sentido inverso (ex.: estorno de RECEBER vira PAGAR/ESTORNO pago) para manter auditoria íntegra.
    """
    titulo = financeiro_repo.buscar_ativo_por_origem(origem, referencia_id, conn=conn)
    if not titulo:
        return None

    if titulo["status"] in ("PENDENTE", "ATRASADO"):
        return financeiro_repo.cancelar_titulo(titulo["id"], motivo, conn=conn)

    if titulo["status"] == "PAGO":
        dt_now = data_estorno or datetime.now(timezone.utc)
        tipo_inverso = "PAGAR" if titulo["tipo"] == "RECEBER" else "RECEBER"
        return financeiro_repo.inserir_lancamento(
            usuario_id=usuario_id,
            tipo=tipo_inverso,
            categoria_financeira="ESTORNO",
            origem=origem,
            referencia_id=referencia_id,
            descricao=f"Estorno ref. {titulo['descricao']}",
            valor=to_money(titulo["valor"]),
            data_competencia=dt_now.date(),
            data_vencimento=dt_now.date(),
            status="PAGO",
            forma_pagamento=titulo.get("forma_pagamento") or "PIX",
            data_pagamento=dt_now,
            conciliado=False,
            observacoes=f"Estorno automático por cancelamento: {motivo}",
            conn=conn,
        )
    return None
