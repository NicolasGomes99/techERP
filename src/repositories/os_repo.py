"""Repositório do Módulo Operacional (Ordens de Serviço, Peças e Serviços)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import psycopg

from src.database import execute, fetch_all, fetch_one


def listar_os(
    status: str | None = None,
    tecnico_id: int | None = None,
    prioridade: str | None = None,
    apenas_abertas: bool = False,
    limite: int = 200,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if status and status != "TODOS":
        clauses.append("o.status = %s")
        params.append(status)
    if tecnico_id is not None:
        clauses.append("o.tecnico_id = %s")
        params.append(tecnico_id)
    if prioridade and prioridade != "TODAS":
        clauses.append("o.prioridade = %s")
        params.append(prioridade)
    if apenas_abertas:
        clauses.append("o.status IN ('ABERTA', 'EM_ORCAMENTO', 'AGUARDANDO_APROVACAO', 'APROVADA_EM_REPARO', 'CONCLUIDA')")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limite)
    return fetch_all(
        f"""
        SELECT o.*,
               c.nome AS cliente_nome,
               c.telefone AS cliente_telefone,
               e.tipo_equipamento,
               e.marca,
               e.modelo,
               e.numero_serie,
               u.nome AS tecnico_nome
        FROM public.ordens_servico o
        JOIN public.clientes c ON c.id = o.cliente_id
        JOIN public.equipamentos_clientes e ON e.id = o.equipamento_id
        JOIN public.usuarios u ON u.id = o.tecnico_id
        {where}
        ORDER BY o.data_abertura DESC, o.id DESC
        LIMIT %s
        """,
        params,
        conn=conn,
    )


def buscar_os(os_id: int, conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT o.*,
               c.nome AS cliente_nome,
               c.telefone AS cliente_telefone,
               c.cpf_cnpj AS cliente_cpf_cnpj,
               e.tipo_equipamento,
               e.marca,
               e.modelo,
               e.numero_serie,
               u.nome AS tecnico_nome
        FROM public.ordens_servico o
        JOIN public.clientes c ON c.id = o.cliente_id
        JOIN public.equipamentos_clientes e ON e.id = o.equipamento_id
        JOIN public.usuarios u ON u.id = o.tecnico_id
        WHERE o.id = %s
        """,
        (os_id,),
        conn=conn,
    )


def listar_pecas_os(os_id: int, conn: psycopg.Connection | None = None) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT op.id, op.os_id, op.produto_id, p.sku, p.nome AS produto_nome,
               p.estoque_atual, op.quantidade, op.preco_unitario,
               op.custo_unitario_historico, op.subtotal, op.created_at
        FROM public.os_pecas op
        JOIN public.produtos p ON p.id = op.produto_id
        WHERE op.os_id = %s
        ORDER BY op.id ASC
        """,
        (os_id,),
        conn=conn,
    )


def listar_servicos_os(os_id: int, conn: psycopg.Connection | None = None) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT os.id, os.os_id, os.servico_id, s.codigo, s.nome AS servico_nome,
               s.garantia_dias, os.tecnico_execucao_id, u.nome AS tecnico_execucao_nome,
               os.valor_cobrado, os.horas_estimadas_historico, os.horas_reais_gastas, os.created_at
        FROM public.os_servicos os
        JOIN public.servicos s ON s.id = os.servico_id
        LEFT JOIN public.usuarios u ON u.id = os.tecnico_execucao_id
        WHERE os.os_id = %s
        ORDER BY os.id ASC
        """,
        (os_id,),
        conn=conn,
    )


def inserir_os(
    *,
    cliente_id: int,
    equipamento_id: int,
    tecnico_id: int,
    prioridade: str,
    categoria_defeito: str,
    defeito_relatado: str,
    data_prevista_entrega: date,
    is_garantia: bool,
    os_origem_garantia_id: int | None,
    data_abertura: datetime | None,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.ordens_servico (
            cliente_id, equipamento_id, tecnico_id, status, prioridade, categoria_defeito,
            defeito_relatado, is_garantia, os_origem_garantia_id, data_abertura, data_prevista_entrega,
            forma_pagamento
        )
        VALUES (%s, %s, %s, 'ABERTA', %s, %s, %s, %s, %s, COALESCE(%s, NOW()), %s, %s)
        RETURNING *
        """,
        (
            cliente_id,
            equipamento_id,
            tecnico_id,
            prioridade,
            categoria_defeito,
            defeito_relatado,
            is_garantia,
            os_origem_garantia_id,
            data_abertura,
            data_prevista_entrega,
            "GARANTIA_SEM_CUSTO" if is_garantia else None,
        ),
        conn=conn,
    )
    assert row is not None
    return row


def inserir_peca_os(
    *,
    os_id: int,
    produto_id: int,
    quantidade: int,
    preco_unitario: Decimal,
    custo_unitario_historico: Decimal,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.os_pecas (
            os_id, produto_id, quantidade, preco_unitario, custo_unitario_historico
        )
        VALUES (%s, %s, %s, %s, %s)
        RETURNING *
        """,
        (os_id, produto_id, quantidade, preco_unitario, custo_unitario_historico),
        conn=conn,
    )
    assert row is not None
    return row


def buscar_peca_os(os_peca_id: int, conn: psycopg.Connection) -> dict[str, Any] | None:
    return fetch_one("SELECT * FROM public.os_pecas WHERE id = %s", (os_peca_id,), conn=conn)


def remover_peca_os(os_peca_id: int, conn: psycopg.Connection) -> int:
    return execute("DELETE FROM public.os_pecas WHERE id = %s", (os_peca_id,), conn=conn)


def atualizar_custo_historico_peca(
    os_peca_id: int,
    custo_unitario_historico: Decimal,
    conn: psycopg.Connection,
) -> None:
    execute(
        "UPDATE public.os_pecas SET custo_unitario_historico = %s WHERE id = %s",
        (custo_unitario_historico, os_peca_id),
        conn=conn,
    )


def inserir_servico_os(
    *,
    os_id: int,
    servico_id: int,
    tecnico_execucao_id: int | None,
    valor_cobrado: Decimal,
    horas_estimadas_historico: Decimal,
    horas_reais_gastas: Decimal,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.os_servicos (
            os_id, servico_id, tecnico_execucao_id, valor_cobrado,
            horas_estimadas_historico, horas_reais_gastas
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            os_id,
            servico_id,
            tecnico_execucao_id,
            valor_cobrado,
            horas_estimadas_historico,
            horas_reais_gastas,
        ),
        conn=conn,
    )
    assert row is not None
    return row


def remover_servico_os(os_servico_id: int, conn: psycopg.Connection) -> int:
    return execute("DELETE FROM public.os_servicos WHERE id = %s", (os_servico_id,), conn=conn)


def recalcular_totais_os(
    os_id: int,
    desconto: Decimal | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    row = fetch_one(
        """
        WITH somas AS (
            SELECT
                COALESCE((SELECT SUM(subtotal) FROM public.os_pecas WHERE os_id = %s), 0) AS sum_pecas,
                COALESCE((SELECT SUM(valor_cobrado) FROM public.os_servicos WHERE os_id = %s), 0) AS sum_servicos
        )
        UPDATE public.ordens_servico o
        SET valor_pecas = ROUND(s.sum_pecas, 2),
            valor_servicos = ROUND(s.sum_servicos, 2),
            desconto = LEAST(
                COALESCE(%s, o.desconto),
                ROUND(s.sum_pecas + s.sum_servicos, 2)
            ),
            valor_total = ROUND(
                (s.sum_pecas + s.sum_servicos) - LEAST(
                    COALESCE(%s, o.desconto),
                    ROUND(s.sum_pecas + s.sum_servicos, 2)
                ),
                2
            )
        FROM somas s
        WHERE o.id = %s
        RETURNING o.*
        """,
        (os_id, os_id, desconto, desconto, os_id),
        conn=conn,
    )
    assert row is not None
    return row


def atualizar_campos_os(
    os_id: int,
    campos: dict[str, Any],
    conn: psycopg.Connection,
) -> dict[str, Any]:
    if not campos:
        existing = buscar_os(os_id, conn=conn)
        assert existing is not None
        return existing

    allowed = {
        "tecnico_id",
        "status",
        "prioridade",
        "categoria_defeito",
        "diagnostico_tecnico",
        "solucao_aplicada",
        "pecas_baixadas",
        "motivo_rejeicao_cancelamento",
        "forma_pagamento",
        "data_prevista_entrega",
        "data_aprovacao_orcamento",
        "data_conclusao_reparo",
        "data_entrega_cliente",
    }
    sets: list[str] = []
    params: list[Any] = []
    for k, v in campos.items():
        if k not in allowed:
            continue
        sets.append(f"{k} = %s")
        params.append(v)

    params.append(os_id)
    row = fetch_one(
        f"""
        UPDATE public.ordens_servico
        SET {', '.join(sets)}
        WHERE id = %s
        RETURNING *
        """,
        params,
        conn=conn,
    )
    assert row is not None
    return row
