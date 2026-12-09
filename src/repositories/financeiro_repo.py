"""Repositório Financeiro (Contas a Pagar, Receber, Conciliação e Fluxo de Caixa)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import psycopg

from src.database import fetch_all, fetch_one


def inserir_lancamento(
    *,
    usuario_id: int,
    tipo: str,
    categoria_financeira: str,
    origem: str,
    referencia_id: int | None,
    descricao: str,
    valor: Decimal,
    data_competencia: date,
    data_vencimento: date,
    status: str = "PENDENTE",
    forma_pagamento: str | None = None,
    data_pagamento: datetime | None = None,
    conciliado: bool = False,
    conciliado_em: datetime | None = None,
    conciliado_por: int | None = None,
    observacoes: str | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.lancamentos_financeiros (
            usuario_id, tipo, categoria_financeira, origem, referencia_id,
            descricao, valor, data_competencia, data_vencimento, data_pagamento,
            status, forma_pagamento, conciliado, conciliado_em, conciliado_por, observacoes
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            usuario_id,
            tipo,
            categoria_financeira,
            origem,
            referencia_id,
            descricao,
            valor,
            data_competencia,
            data_vencimento,
            data_pagamento,
            status,
            forma_pagamento,
            conciliado,
            conciliado_em,
            conciliado_por,
            observacoes,
        ),
        conn=conn,
    )
    assert row is not None
    return row


def buscar_por_id(lancamento_id: int, conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        "SELECT * FROM public.vw_lancamentos_financeiros WHERE id = %s",
        (lancamento_id,),
        conn=conn,
    )


def buscar_ativo_por_origem(
    origem: str,
    referencia_id: int,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT *
        FROM public.lancamentos_financeiros
        WHERE origem = %s
          AND referencia_id = %s
          AND categoria_financeira <> 'ESTORNO'
          AND status <> 'CANCELADO'
        ORDER BY id DESC
        LIMIT 1
        """,
        (origem, referencia_id),
        conn=conn,
    )


def listar_lancamentos(
    tipo: str | None = None,
    status_efetivo: str | None = None,
    categoria: str | None = None,
    conciliado: bool | None = None,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    limite: int = 300,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if tipo and tipo != "TODOS":
        clauses.append("tipo = %s")
        params.append(tipo)
    if status_efetivo and status_efetivo != "TODOS":
        clauses.append("status_efetivo = %s")
        params.append(status_efetivo)
    if categoria and categoria != "TODAS":
        clauses.append("categoria_financeira = %s")
        params.append(categoria)
    if conciliado is not None:
        clauses.append("conciliado = %s")
        params.append(conciliado)
    if data_inicio is not None:
        clauses.append("data_vencimento >= %s")
        params.append(data_inicio)
    if data_fim is not None:
        clauses.append("data_vencimento <= %s")
        params.append(data_fim)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limite)
    return fetch_all(
        f"""
        SELECT *
        FROM public.vw_lancamentos_financeiros
        {where}
        ORDER BY data_vencimento DESC, id DESC
        LIMIT %s
        """,
        params,
        conn=conn,
    )


def baixar_titulo(
    lancamento_id: int,
    forma_pagamento: str,
    data_pagamento: datetime,
    observacoes: str | None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any] | None:
    return fetch_one(
        """
        UPDATE public.lancamentos_financeiros
        SET status = 'PAGO',
            forma_pagamento = %s,
            data_pagamento = %s,
            observacoes = COALESCE(%s, observacoes)
        WHERE id = %s
        RETURNING *
        """,
        (forma_pagamento, data_pagamento, observacoes, lancamento_id),
        conn=conn,
    )


def atualizar_conciliacao(
    lancamento_id: int,
    conciliado: bool,
    usuario_id: int | None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any] | None:
    if conciliado:
        return fetch_one(
            """
            UPDATE public.lancamentos_financeiros
            SET conciliado = TRUE, conciliado_em = NOW(), conciliado_por = %s
            WHERE id = %s
            RETURNING *
            """,
            (usuario_id, lancamento_id),
            conn=conn,
        )
    return fetch_one(
        """
        UPDATE public.lancamentos_financeiros
        SET conciliado = FALSE, conciliado_em = NULL, conciliado_por = NULL
        WHERE id = %s
        RETURNING *
        """,
        (lancamento_id,),
        conn=conn,
    )


def cancelar_titulo(
    lancamento_id: int,
    motivo: str,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any] | None:
    return fetch_one(
        """
        UPDATE public.lancamentos_financeiros
        SET status = 'CANCELADO',
            observacoes = TRIM(CONCAT_WS(' | ', observacoes, %s::text))
        WHERE id = %s
        RETURNING *
        """,
        (f"Cancelado: {motivo}", lancamento_id),
        conn=conn,
    )


def resumo_fluxo_caixa(
    data_inicio: date | None = None,
    data_fim: date | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    clauses = ["status_efetivo <> 'CANCELADO'"]
    params: list[Any] = []
    if data_inicio is not None:
        clauses.append("data_vencimento >= %s")
        params.append(data_inicio)
    if data_fim is not None:
        clauses.append("data_vencimento <= %s")
        params.append(data_fim)
    where = f"WHERE {' AND '.join(clauses)}"
    row = fetch_one(
        f"""
        SELECT
            COALESCE(SUM(valor) FILTER (WHERE tipo = 'RECEBER' AND status_efetivo = 'PAGO'), 0) AS entradas_realizadas,
            COALESCE(SUM(valor) FILTER (WHERE tipo = 'PAGAR' AND status_efetivo = 'PAGO'), 0) AS saidas_realizadas,
            COALESCE(SUM(valor) FILTER (WHERE tipo = 'RECEBER' AND status_efetivo IN ('PENDENTE', 'ATRASADO')), 0) AS entradas_previstas,
            COALESCE(SUM(valor) FILTER (WHERE tipo = 'PAGAR' AND status_efetivo IN ('PENDENTE', 'ATRASADO')), 0) AS saidas_previstas,
            COALESCE(SUM(valor) FILTER (WHERE tipo = 'RECEBER' AND status_efetivo = 'ATRASADO'), 0) AS receber_atrasado,
            COALESCE(SUM(valor) FILTER (WHERE tipo = 'PAGAR' AND status_efetivo = 'ATRASADO'), 0) AS pagar_atrasado,
            COUNT(*) FILTER (WHERE status_efetivo = 'PAGO' AND conciliado = FALSE) AS pendentes_conciliacao
        FROM public.vw_lancamentos_financeiros
        {where}
        """,
        params,
        conn=conn,
    )
    assert row is not None
    return row
