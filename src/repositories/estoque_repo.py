"""Repositório de Estoque (posição atual e histórico imutável de movimentações)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

import psycopg

from src.database import fetch_all, fetch_one


def lock_produto(produto_id: int, conn: psycopg.Connection) -> dict[str, Any] | None:
    """Bloqueia a linha do produto dentro da transação atual para evitar condição de corrida."""
    return fetch_one(
        """
        SELECT id, sku, nome, preco_custo, preco_venda, estoque_atual, estoque_minimo, ativo
        FROM public.produtos
        WHERE id = %s
        FOR UPDATE
        """,
        (produto_id,),
        conn=conn,
    )


def atualizar_saldo_e_custo(
    produto_id: int,
    novo_saldo: int,
    novo_custo: Decimal | None,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    if novo_custo is not None:
        row = fetch_one(
            """
            UPDATE public.produtos
            SET estoque_atual = %s, preco_custo = %s
            WHERE id = %s
            RETURNING *
            """,
            (novo_saldo, novo_custo, produto_id),
            conn=conn,
        )
    else:
        row = fetch_one(
            """
            UPDATE public.produtos
            SET estoque_atual = %s
            WHERE id = %s
            RETURNING *
            """,
            (novo_saldo, produto_id),
            conn=conn,
        )
    assert row is not None
    return row


def inserir_movimentacao(
    *,
    produto_id: int,
    usuario_id: int,
    tipo_movimentacao: str,
    origem: str,
    referencia_id: int | None,
    quantidade: int,
    custo_unitario_momento: Decimal,
    saldo_anterior: int,
    saldo_posterior: int,
    observacao: str | None,
    data_movimentacao: datetime | None,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.movimentacoes_estoque (
            produto_id, usuario_id, tipo_movimentacao, origem, referencia_id,
            quantidade, custo_unitario_momento, saldo_anterior, saldo_posterior,
            observacao, data_movimentacao
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, COALESCE(%s, NOW()))
        RETURNING *
        """,
        (
            produto_id,
            usuario_id,
            tipo_movimentacao,
            origem,
            referencia_id,
            quantidade,
            custo_unitario_momento,
            saldo_anterior,
            saldo_posterior,
            observacao,
            data_movimentacao,
        ),
        conn=conn,
    )
    assert row is not None
    return row


def listar_posicao_estoque(
    apenas_ativos: bool = True,
    apenas_criticos: bool = False,
    categoria: str | None = None,
    busca: str | None = None,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if apenas_ativos:
        clauses.append("ativo = TRUE")
    if apenas_criticos:
        clauses.append("status_estoque IN ('ZERADO', 'CRITICO')")
    if categoria and categoria != "TODAS":
        clauses.append("categoria = %s")
        params.append(categoria)
    if busca and busca.strip():
        like = f"%{busca.strip()}%"
        clauses.append("(sku ILIKE %s OR nome ILIKE %s OR marca ILIKE %s OR localizacao_estoque ILIKE %s)")
        params.extend([like, like, like, like])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return fetch_all(
        f"""
        SELECT *
        FROM public.vw_estoque_posicao
        {where}
        ORDER BY
            CASE status_estoque WHEN 'ZERADO' THEN 1 WHEN 'CRITICO' THEN 2 ELSE 3 END,
            nome ASC
        """,
        params,
        conn=conn,
    )


def listar_movimentacoes(
    produto_id: int | None = None,
    tipo_movimentacao: str | None = None,
    origem: str | None = None,
    limite: int = 200,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if produto_id is not None:
        clauses.append("m.produto_id = %s")
        params.append(produto_id)
    if tipo_movimentacao and tipo_movimentacao != "TODOS":
        clauses.append("m.tipo_movimentacao = %s")
        params.append(tipo_movimentacao)
    if origem and origem != "TODAS":
        clauses.append("m.origem = %s")
        params.append(origem)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limite)
    return fetch_all(
        f"""
        SELECT m.id, m.data_movimentacao, p.sku, p.nome AS produto_nome,
               m.tipo_movimentacao, m.origem, m.referencia_id,
               m.quantidade, m.custo_unitario_momento,
               m.saldo_anterior, m.saldo_posterior,
               u.nome AS usuario_nome, m.observacao
        FROM public.movimentacoes_estoque m
        JOIN public.produtos p ON p.id = m.produto_id
        JOIN public.usuarios u ON u.id = m.usuario_id
        {where}
        ORDER BY m.data_movimentacao DESC, m.id DESC
        LIMIT %s
        """,
        params,
        conn=conn,
    )
