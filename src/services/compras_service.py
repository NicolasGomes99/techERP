"""Serviço do Módulo de Compras — integração com Estoque (CMP) e Financeiro (Contas a Pagar)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import psycopg

from src.database import get_transaction
from src.domain.validators import BusinessRuleError, to_money
from src.repositories import cadastros_repo, compras_repo
from src.services import estoque_service, financeiro_service


def criar_compra(
    *,
    fornecedor_id: int,
    usuario_id: int,
    itens: list[dict[str, Any]],
    numero_nota: str | None = None,
    valor_frete: Decimal = Decimal("0.00"),
    data_compra: datetime | None = None,
    data_prevista_entrega: date | None = None,
    data_prevista_vencimento: date | None = None,
    observacoes: str | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """Cria pedido de compra com seus itens e calcula o valor total automaticamente."""
    if not itens:
        raise BusinessRuleError("Adicione pelo menos um item ao pedido de compra.")

    frete = to_money(valor_frete)
    if frete < Decimal("0.00"):
        raise BusinessRuleError("Valor do frete não pode ser negativo.")

    with get_transaction(conn) as tx:
        fornecedor = cadastros_repo.buscar_fornecedor(fornecedor_id, conn=tx)
        if not fornecedor:
            raise BusinessRuleError("Fornecedor não encontrado.")

        dt_ref = data_compra or datetime.now(timezone.utc)
        prazo_forn = int(fornecedor.get("prazo_medio_entrega_dias") or 7)
        dt_entrega = data_prevista_entrega or (dt_ref.date() + timedelta(days=prazo_forn))
        dt_venc = data_prevista_vencimento or (dt_ref.date() + timedelta(days=30))

        compra = compras_repo.inserir_compra(
            fornecedor_id=fornecedor_id,
            usuario_id=usuario_id,
            numero_nota=numero_nota,
            valor_frete=frete,
            valor_total=frete,
            data_compra=dt_ref,
            data_prevista_entrega=dt_entrega,
            data_prevista_vencimento=dt_venc,
            observacoes=observacoes,
            conn=tx,
        )

        for item in itens:
            qtd = int(item["quantidade"])
            custo = to_money(item["custo_unitario"])
            if qtd <= 0:
                raise BusinessRuleError("Quantidade do item deve ser maior que zero.")
            if custo < Decimal("0.00"):
                raise BusinessRuleError("Custo unitário não pode ser negativo.")
            compras_repo.inserir_item_compra(
                compra_id=compra["id"],
                produto_id=int(item["produto_id"]),
                quantidade=qtd,
                custo_unitario=custo,
                created_at=dt_ref,
                conn=tx,
            )

        total = compras_repo.recalcular_total_compra(compra["id"], tx)
        compra["valor_total"] = total
        return compra


def receber_compra(
    *,
    compra_id: int,
    usuario_id: int,
    data_recebimento: datetime | None = None,
    data_vencimento_titulo: date | None = None,
    forma_pagamento_prevista: str | None = "BOLETO",
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """
    Confirma o recebimento físico da compra (`PENDENTE` -> `RECEBIDA`):
    1. Valida status e existência de itens.
    2. Atualiza saldo de cada produto com Custo Médio Ponderado (CMP) e grava `ENTRADA` no estoque.
    3. Gera título `PAGAR` (`FORNECEDOR_COMPRA`, `PENDENTE`) no módulo Financeiro.
    """
    with get_transaction(conn) as tx:
        compra = compras_repo.buscar_compra(compra_id, conn=tx)
        if not compra:
            raise BusinessRuleError(f"Compra #{compra_id} não encontrada.")
        if compra["status"] != "PENDENTE":
            raise BusinessRuleError(f"Apenas compras PENDENTES podem ser recebidas (status atual: {compra['status']}).")

        itens = compras_repo.listar_itens_compra(compra_id, conn=tx)
        if not itens:
            raise BusinessRuleError("Não é possível receber uma compra sem itens cadastrados.")

        dt_rec = data_recebimento or datetime.now(timezone.utc)
        valor_total = compras_repo.recalcular_total_compra(compra_id, tx)

        for item in itens:
            estoque_service.registrar_entrada_compra(
                produto_id=int(item["produto_id"]),
                quantidade=int(item["quantidade"]),
                custo_unitario=to_money(item["custo_unitario"]),
                usuario_id=usuario_id,
                compra_id=compra_id,
                data_movimentacao=dt_rec,
                conn=tx,
            )

        updated = compras_repo.atualizar_status_compra(
            compra_id=compra_id,
            status="RECEBIDA",
            data_recebimento=dt_rec,
            conn=tx,
        )

        if valor_total > Decimal("0.00"):
            dt_venc = (
                data_vencimento_titulo
                or compra.get("data_prevista_vencimento")
                or (dt_rec.date() + timedelta(days=30))
            )
            nota_txt = f" (NF {compra['numero_nota']})" if compra.get("numero_nota") else ""
            financeiro_service.gerar_titulo_automatico(
                usuario_id=usuario_id,
                tipo="PAGAR",
                categoria_financeira="FORNECEDOR_COMPRA",
                origem="COMPRA",
                referencia_id=compra_id,
                descricao=f"Compra #{compra_id} - {compra['fornecedor_nome']}{nota_txt}",
                valor=valor_total,
                forma_pagamento=forma_pagamento_prevista,
                data_competencia=dt_rec.date(),
                data_vencimento=dt_venc,
                conn=tx,
            )

        assert updated is not None
        return updated


def cancelar_compra(
    *,
    compra_id: int,
    motivo: str | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """Cancela uma compra que ainda está PENDENTE."""
    with get_transaction(conn) as tx:
        compra = compras_repo.buscar_compra(compra_id, conn=tx)
        if not compra:
            raise BusinessRuleError(f"Compra #{compra_id} não encontrada.")
        if compra["status"] != "PENDENTE":
            raise BusinessRuleError("Somente compras PENDENTES podem ser canceladas.")

        updated = compras_repo.atualizar_status_compra(
            compra_id=compra_id,
            status="CANCELADA",
            observacoes_extra=f"Cancelada: {motivo}" if motivo else "Cancelada pelo usuário",
            conn=tx,
        )
        assert updated is not None
        return updated
