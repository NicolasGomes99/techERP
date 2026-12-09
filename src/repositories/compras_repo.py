"""Repositório do Módulo de Compras."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import psycopg

from src.database import execute, fetch_all, fetch_one


def listar_compras(
    status: str | None = None,
    fornecedor_id: int | None = None,
    limite: int = 200,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if status and status != "TODOS":
        clauses.append("c.status = %s")
        params.append(status)
    if fornecedor_id is not None:
        clauses.append("c.fornecedor_id = %s")
        params.append(fornecedor_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limite)
    return fetch_all(
        f"""
        SELECT c.*,
               f.razao_social AS fornecedor_nome,
               f.nome_fantasia AS fornecedor_fantasia,
               u.nome AS usuario_nome,
               (SELECT COUNT(*) FROM public.itens_compra ic WHERE ic.compra_id = c.id) AS qtd_itens
        FROM public.compras c
        JOIN public.fornecedores f ON f.id = c.fornecedor_id
        JOIN public.usuarios u ON u.id = c.usuario_id
        {where}
        ORDER BY c.data_compra DESC, c.id DESC
        LIMIT %s
        """,
        params,
        conn=conn,
    )


def buscar_compra(compra_id: int, conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT c.*,
               f.razao_social AS fornecedor_nome,
               f.nome_fantasia AS fornecedor_fantasia,
               f.cnpj AS fornecedor_cnpj,
               u.nome AS usuario_nome
        FROM public.compras c
        JOIN public.fornecedores f ON f.id = c.fornecedor_id
        JOIN public.usuarios u ON u.id = c.usuario_id
        WHERE c.id = %s
        """,
        (compra_id,),
        conn=conn,
    )


def listar_itens_compra(compra_id: int, conn: psycopg.Connection | None = None) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT ic.id, ic.compra_id, ic.produto_id, p.sku, p.nome AS produto_nome,
               ic.quantidade, ic.custo_unitario, ic.subtotal, ic.created_at
        FROM public.itens_compra ic
        JOIN public.produtos p ON p.id = ic.produto_id
        WHERE ic.compra_id = %s
        ORDER BY ic.id ASC
        """,
        (compra_id,),
        conn=conn,
    )


def inserir_compra(
    *,
    fornecedor_id: int,
    usuario_id: int,
    numero_nota: str | None,
    valor_frete: Decimal,
    valor_total: Decimal,
    data_compra: datetime | None,
    data_prevista_entrega: date | None,
    data_prevista_vencimento: date | None,
    observacoes: str | None,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.compras (
            fornecedor_id, usuario_id, numero_nota, status, valor_frete, valor_total,
            data_compra, data_prevista_entrega, data_prevista_vencimento, observacoes
        )
        VALUES (%s, %s, %s, 'PENDENTE', %s, %s, COALESCE(%s, NOW()), %s, %s, %s)
        RETURNING *
        """,
        (
            fornecedor_id,
            usuario_id,
            numero_nota or None,
            valor_frete,
            valor_total,
            data_compra,
            data_prevista_entrega,
            data_prevista_vencimento,
            observacoes or None,
        ),
        conn=conn,
    )
    assert row is not None
    return row


def inserir_item_compra(
    *,
    compra_id: int,
    produto_id: int,
    quantidade: int,
    custo_unitario: Decimal,
    created_at: datetime | None,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.itens_compra (compra_id, produto_id, quantidade, custo_unitario, created_at)
        VALUES (%s, %s, %s, %s, COALESCE(%s, NOW()))
        RETURNING *
        """,
        (compra_id, produto_id, quantidade, custo_unitario, created_at),
        conn=conn,
    )
    assert row is not None
    return row


def recalcular_total_compra(compra_id: int, conn: psycopg.Connection) -> Decimal:
    row = fetch_one(
        """
        UPDATE public.compras c
        SET valor_total = ROUND(
            c.valor_frete + COALESCE((SELECT SUM(subtotal) FROM public.itens_compra WHERE compra_id = c.id), 0),
            2
        )
        WHERE c.id = %s
        RETURNING valor_total
        """,
        (compra_id,),
        conn=conn,
    )
    assert row is not None
    return Decimal(str(row["valor_total"]))


def atualizar_status_compra(
    compra_id: int,
    status: str,
    data_recebimento: datetime | None = None,
    observacoes_extra: str | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any] | None:
    if observacoes_extra:
        return fetch_one(
            """
            UPDATE public.compras
            SET status = %s,
                data_recebimento = COALESCE(%s, data_recebimento),
                observacoes = TRIM(CONCAT_WS(' | ', observacoes, %s::text))
            WHERE id = %s
            RETURNING *
            """,
            (status, data_recebimento, observacoes_extra, compra_id),
            conn=conn,
        )
    return fetch_one(
        """
        UPDATE public.compras
        SET status = %s,
            data_recebimento = COALESCE(%s, data_recebimento)
        WHERE id = %s
        RETURNING *
        """,
        (status, data_recebimento, compra_id),
        conn=conn,
    )


def remover_item_compra(item_id: int, conn: psycopg.Connection) -> int:
    return execute("DELETE FROM public.itens_compra WHERE id = %s", (item_id,), conn=conn)
