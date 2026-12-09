"""Repositório do Módulo de Vendas (Balcão & Orçamentos)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

import psycopg

from src.database import fetch_all, fetch_one


def listar_vendas(
    status: str | None = None,
    cliente_id: int | None = None,
    limite: int = 200,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if status and status != "TODOS":
        clauses.append("v.status = %s")
        params.append(status)
    if cliente_id is not None:
        clauses.append("v.cliente_id = %s")
        params.append(cliente_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limite)
    return fetch_all(
        f"""
        SELECT v.*,
               COALESCE(c.nome, 'Consumidor Final') AS cliente_nome,
               c.cpf_cnpj AS cliente_cpf_cnpj,
               u.nome AS usuario_nome,
               (SELECT COUNT(*) FROM public.itens_venda iv WHERE iv.venda_id = v.id) AS qtd_itens
        FROM public.vendas v
        LEFT JOIN public.clientes c ON c.id = v.cliente_id
        JOIN public.usuarios u ON u.id = v.usuario_id
        {where}
        ORDER BY v.data_venda DESC, v.id DESC
        LIMIT %s
        """,
        params,
        conn=conn,
    )


def buscar_venda(venda_id: int, conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT v.*,
               COALESCE(c.nome, 'Consumidor Final') AS cliente_nome,
               c.cpf_cnpj AS cliente_cpf_cnpj,
               u.nome AS usuario_nome
        FROM public.vendas v
        LEFT JOIN public.clientes c ON c.id = v.cliente_id
        JOIN public.usuarios u ON u.id = v.usuario_id
        WHERE v.id = %s
        """,
        (venda_id,),
        conn=conn,
    )


def listar_itens_venda(venda_id: int, conn: psycopg.Connection | None = None) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT iv.id, iv.venda_id, iv.produto_id, p.sku, p.nome AS produto_nome,
               iv.quantidade, iv.preco_unitario, iv.custo_unitario_historico,
               iv.subtotal, iv.created_at
        FROM public.itens_venda iv
        JOIN public.produtos p ON p.id = iv.produto_id
        WHERE iv.venda_id = %s
        ORDER BY iv.id ASC
        """,
        (venda_id,),
        conn=conn,
    )


def inserir_venda(
    *,
    cliente_id: int | None,
    usuario_id: int,
    status: str,
    valor_bruto: Decimal,
    desconto: Decimal,
    valor_total: Decimal,
    forma_pagamento: str,
    data_venda: datetime | None,
    observacoes: str | None,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.vendas (
            cliente_id, usuario_id, status, valor_bruto, desconto, valor_total,
            forma_pagamento, data_venda, observacoes
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, COALESCE(%s, NOW()), %s)
        RETURNING *
        """,
        (
            cliente_id,
            usuario_id,
            status,
            valor_bruto,
            desconto,
            valor_total,
            forma_pagamento,
            data_venda,
            observacoes or None,
        ),
        conn=conn,
    )
    assert row is not None
    return row


def inserir_item_venda(
    *,
    venda_id: int,
    produto_id: int,
    quantidade: int,
    preco_unitario: Decimal,
    custo_unitario_historico: Decimal,
    created_at: datetime | None,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.itens_venda (
            venda_id, produto_id, quantidade, preco_unitario, custo_unitario_historico, created_at
        )
        VALUES (%s, %s, %s, %s, %s, COALESCE(%s, NOW()))
        RETURNING *
        """,
        (venda_id, produto_id, quantidade, preco_unitario, custo_unitario_historico, created_at),
        conn=conn,
    )
    assert row is not None
    return row


def atualizar_custo_historico_item(
    item_id: int,
    custo_unitario_historico: Decimal,
    conn: psycopg.Connection,
) -> None:
    fetch_one(
        """
        UPDATE public.itens_venda
        SET custo_unitario_historico = %s
        WHERE id = %s
        RETURNING id
        """,
        (custo_unitario_historico, item_id),
        conn=conn,
    )


def atualizar_status_venda(
    venda_id: int,
    status: str,
    forma_pagamento: str | None = None,
    data_venda: datetime | None = None,
    observacoes_extra: str | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any] | None:
    if observacoes_extra:
        return fetch_one(
            """
            UPDATE public.vendas
            SET status = %s,
                forma_pagamento = COALESCE(%s, forma_pagamento),
                data_venda = COALESCE(%s, data_venda),
                observacoes = TRIM(CONCAT_WS(' | ', observacoes, %s::text))
            WHERE id = %s
            RETURNING *
            """,
            (status, forma_pagamento, data_venda, observacoes_extra, venda_id),
            conn=conn,
        )
    return fetch_one(
        """
        UPDATE public.vendas
        SET status = %s,
            forma_pagamento = COALESCE(%s, forma_pagamento),
            data_venda = COALESCE(%s, data_venda)
        WHERE id = %s
        RETURNING *
        """,
        (status, forma_pagamento, data_venda, venda_id),
        conn=conn,
    )
