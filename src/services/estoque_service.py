"""Serviço de Estoque — controle transacional com lock de linha e histórico imutável."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

import psycopg

from src.database import get_transaction
from src.domain.validators import (
    BusinessRuleError,
    calculate_weighted_average_cost,
    to_money,
    validate_non_empty,
)
from src.repositories import estoque_repo


def registrar_entrada_compra(
    *,
    produto_id: int,
    quantidade: int,
    custo_unitario: Decimal,
    usuario_id: int,
    compra_id: int,
    observacao: str | None = None,
    data_movimentacao: datetime | None = None,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    """
    Executa entrada de estoque vinda de Compra:
    - Bloqueia produto (FOR UPDATE)
    - Recalcula Custo Médio Ponderado (CMP)
    - Atualiza estoque_atual e preco_custo
    - Grava histórico imutável em movimentacoes_estoque
    """
    if quantidade <= 0:
        raise BusinessRuleError("Quantidade de entrada deve ser maior que zero.")

    prod = estoque_repo.lock_produto(produto_id, conn)
    if not prod:
        raise BusinessRuleError(f"Produto #{produto_id} não encontrado.")

    saldo_anterior = int(prod["estoque_atual"])
    custo_anterior = to_money(prod["preco_custo"])
    custo_entrada = to_money(custo_unitario)

    novo_custo = calculate_weighted_average_cost(
        current_stock=saldo_anterior,
        current_cost=custo_anterior,
        incoming_qty=quantidade,
        incoming_cost=custo_entrada,
    )
    saldo_posterior = saldo_anterior + quantidade

    estoque_repo.atualizar_saldo_e_custo(produto_id, saldo_posterior, novo_custo, conn)
    return estoque_repo.inserir_movimentacao(
        produto_id=produto_id,
        usuario_id=usuario_id,
        tipo_movimentacao="ENTRADA",
        origem="COMPRA",
        referencia_id=compra_id,
        quantidade=quantidade,
        custo_unitario_momento=custo_entrada,
        saldo_anterior=saldo_anterior,
        saldo_posterior=saldo_posterior,
        observacao=observacao or f"Recebimento da Compra #{compra_id} (CMP: R$ {custo_anterior} -> R$ {novo_custo})",
        data_movimentacao=data_movimentacao,
        conn=conn,
    )


def registrar_saida(
    *,
    produto_id: int,
    quantidade: int,
    usuario_id: int,
    origem: str,
    referencia_id: int,
    observacao: str | None = None,
    data_movimentacao: datetime | None = None,
    conn: psycopg.Connection,
) -> tuple[dict[str, Any], Decimal]:
    """
    Executa saída controlada de estoque (Venda de Balcão ou Ordem de Serviço):
    - Bloqueia produto (FOR UPDATE)
    - Valida saldo disponível (impede estoque negativo)
    - Retorna (movimentacao, custo_unitario_momento) para congelamento de CMV no BI
    """
    if quantidade <= 0:
        raise BusinessRuleError("Quantidade de saída deve ser maior que zero.")

    prod = estoque_repo.lock_produto(produto_id, conn)
    if not prod:
        raise BusinessRuleError(f"Produto #{produto_id} não encontrado.")

    saldo_anterior = int(prod["estoque_atual"])
    if saldo_anterior < quantidade:
        raise BusinessRuleError(
            f"Estoque insuficiente para '{prod['nome']}' (SKU {prod['sku']}): "
            f"disponível {saldo_anterior}, solicitado {quantidade}."
        )

    custo_momento = to_money(prod["preco_custo"])
    saldo_posterior = saldo_anterior - quantidade

    estoque_repo.atualizar_saldo_e_custo(produto_id, saldo_posterior, None, conn)
    mov = estoque_repo.inserir_movimentacao(
        produto_id=produto_id,
        usuario_id=usuario_id,
        tipo_movimentacao="SAIDA",
        origem=origem,
        referencia_id=referencia_id,
        quantidade=quantidade,
        custo_unitario_momento=custo_momento,
        saldo_anterior=saldo_anterior,
        saldo_posterior=saldo_posterior,
        observacao=observacao,
        data_movimentacao=data_movimentacao,
        conn=conn,
    )
    return mov, custo_momento


def registrar_estorno_entrada(
    *,
    produto_id: int,
    quantidade: int,
    usuario_id: int,
    referencia_id: int,
    custo_unitario_momento: Decimal | None = None,
    observacao: str | None = None,
    data_movimentacao: datetime | None = None,
    conn: psycopg.Connection,
) -> dict[str, Any]:
    """Devolve peças/produtos ao estoque em cancelamentos de Venda ou OS."""
    if quantidade <= 0:
        raise BusinessRuleError("Quantidade de estorno deve ser maior que zero.")

    prod = estoque_repo.lock_produto(produto_id, conn)
    if not prod:
        raise BusinessRuleError(f"Produto #{produto_id} não encontrado.")

    saldo_anterior = int(prod["estoque_atual"])
    saldo_posterior = saldo_anterior + quantidade
    custo_reg = to_money(custo_unitario_momento if custo_unitario_momento is not None else prod["preco_custo"])

    estoque_repo.atualizar_saldo_e_custo(produto_id, saldo_posterior, None, conn)
    return estoque_repo.inserir_movimentacao(
        produto_id=produto_id,
        usuario_id=usuario_id,
        tipo_movimentacao="ESTORNO",
        origem="CANCELAMENTO",
        referencia_id=referencia_id,
        quantidade=quantidade,
        custo_unitario_momento=custo_reg,
        saldo_anterior=saldo_anterior,
        saldo_posterior=saldo_posterior,
        observacao=observacao or f"Estorno de estoque ref. #{referencia_id}",
        data_movimentacao=data_movimentacao,
        conn=conn,
    )


def ajustar_inventario(
    *,
    produto_id: int,
    tipo_ajuste: str,
    quantidade: int,
    usuario_id: int,
    observacao: str,
    data_movimentacao: datetime | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """Executa ajuste manual de inventário (AJUSTE_POSITIVO ou AJUSTE_NEGATIVO)."""
    if tipo_ajuste not in ("AJUSTE_POSITIVO", "AJUSTE_NEGATIVO"):
        raise BusinessRuleError("Tipo de ajuste deve ser AJUSTE_POSITIVO ou AJUSTE_NEGATIVO.")
    if quantidade <= 0:
        raise BusinessRuleError("Quantidade do ajuste deve ser maior que zero.")
    motivo = validate_non_empty(observacao, "Motivo / Observação do ajuste")

    with get_transaction(conn) as tx:
        prod = estoque_repo.lock_produto(produto_id, tx)
        if not prod:
            raise BusinessRuleError(f"Produto #{produto_id} não encontrado.")

        saldo_anterior = int(prod["estoque_atual"])
        if tipo_ajuste == "AJUSTE_POSITIVO":
            saldo_posterior = saldo_anterior + quantidade
        else:
            if saldo_anterior < quantidade:
                raise BusinessRuleError(
                    f"Ajuste negativo maior que o saldo atual de '{prod['nome']}' ({saldo_anterior} un.)."
                )
            saldo_posterior = saldo_anterior - quantidade

        custo_momento = to_money(prod["preco_custo"])
        estoque_repo.atualizar_saldo_e_custo(produto_id, saldo_posterior, None, tx)
        return estoque_repo.inserir_movimentacao(
            produto_id=produto_id,
            usuario_id=usuario_id,
            tipo_movimentacao=tipo_ajuste,
            origem="INVENTARIO_MANUAL",
            referencia_id=None,
            quantidade=quantidade,
            custo_unitario_momento=custo_momento,
            saldo_anterior=saldo_anterior,
            saldo_posterior=saldo_posterior,
            observacao=motivo,
            data_movimentacao=data_movimentacao,
            conn=tx,
        )
