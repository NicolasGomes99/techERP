"""Serviço do Módulo de Vendas (Orçamentos, Balcão, Estoque e Financeiro)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

import psycopg

from src.database import get_transaction
from src.domain.enums import FORMAS_PAGAMENTO_VENDA
from src.domain.validators import BusinessRuleError, to_money
from src.repositories import cadastros_repo, vendas_repo
from src.services import estoque_service, financeiro_service


def criar_venda(
    *,
    usuario_id: int,
    itens: list[dict[str, Any]],
    forma_pagamento: str,
    cliente_id: int | None = None,
    desconto: Decimal = Decimal("0.00"),
    salvar_como_orcamento: bool = False,
    data_venda: datetime | None = None,
    data_vencimento: date | None = None,
    observacoes: str | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """
    Cria um Orçamento (`ORCAMENTO`) ou já conclui uma Venda de Balcão (`CONCLUIDA`).
    - Orçamento: salva itens sem mexer no estoque ou financeiro.
    - Venda concluída: valida e baixa estoque (congelando custo histórico p/ BI) e gera título RECEBER.
    """
    if not itens:
        raise BusinessRuleError("Adicione pelo menos um produto à venda/orçamento.")
    if forma_pagamento not in FORMAS_PAGAMENTO_VENDA:
        raise BusinessRuleError(f"Forma de pagamento inválida: {forma_pagamento}.")

    desc = to_money(desconto)
    if desc < Decimal("0.00"):
        raise BusinessRuleError("Desconto não pode ser negativo.")

    valor_bruto = Decimal("0.00")
    itens_normalizados: list[dict[str, Any]] = []
    for item in itens:
        qtd = int(item["quantidade"])
        preco = to_money(item["preco_unitario"])
        if qtd <= 0:
            raise BusinessRuleError("Quantidade de cada item deve ser maior que zero.")
        if preco < Decimal("0.00"):
            raise BusinessRuleError("Preço unitário não pode ser negativo.")
        valor_bruto += preco * qtd
        itens_normalizados.append(
            {"produto_id": int(item["produto_id"]), "quantidade": qtd, "preco_unitario": preco}
        )

    valor_bruto = to_money(valor_bruto)
    if desc > valor_bruto:
        raise BusinessRuleError("O desconto não pode ser maior que o valor bruto da venda.")
    valor_total = to_money(valor_bruto - desc)
    dt_ref = data_venda or datetime.now(timezone.utc)
    status_inicial = "ORCAMENTO" if salvar_como_orcamento else "CONCLUIDA"

    with get_transaction(conn) as tx:
        venda = vendas_repo.inserir_venda(
            cliente_id=cliente_id,
            usuario_id=usuario_id,
            status=status_inicial,
            valor_bruto=valor_bruto,
            desconto=desc,
            valor_total=valor_total,
            forma_pagamento=forma_pagamento,
            data_venda=dt_ref,
            observacoes=observacoes,
            conn=tx,
        )

        for item in itens_normalizados:
            if salvar_como_orcamento:
                prod = cadastros_repo.buscar_produto(item["produto_id"], conn=tx)
                if not prod:
                    raise BusinessRuleError(f"Produto #{item['produto_id']} não encontrado.")
                custo_hist = to_money(prod["preco_custo"])
            else:
                _, custo_hist = estoque_service.registrar_saida(
                    produto_id=item["produto_id"],
                    quantidade=item["quantidade"],
                    usuario_id=usuario_id,
                    origem="VENDA_BALCAO",
                    referencia_id=venda["id"],
                    observacao=f"Saída automática — Venda de Balcão #{venda['id']}",
                    data_movimentacao=dt_ref,
                    conn=tx,
                )

            vendas_repo.inserir_item_venda(
                venda_id=venda["id"],
                produto_id=item["produto_id"],
                quantidade=item["quantidade"],
                preco_unitario=item["preco_unitario"],
                custo_unitario_historico=custo_hist,
                created_at=dt_ref,
                conn=tx,
            )

        if not salvar_como_orcamento and valor_total > Decimal("0.00"):
            cliente_nome = "Consumidor Final"
            if cliente_id:
                cli = cadastros_repo.buscar_cliente(cliente_id, conn=tx)
                if cli:
                    cliente_nome = cli["nome"]
            financeiro_service.gerar_titulo_automatico(
                usuario_id=usuario_id,
                tipo="RECEBER",
                categoria_financeira="RECEITA_VENDA",
                origem="VENDA_BALCAO",
                referencia_id=venda["id"],
                descricao=f"Venda Balcão #{venda['id']} - {cliente_nome}",
                valor=valor_total,
                forma_pagamento=forma_pagamento,
                data_competencia=dt_ref.date(),
                data_vencimento=data_vencimento,
                data_pagamento=dt_ref,
                conn=tx,
            )

        return venda


def converter_orcamento_em_venda(
    *,
    venda_id: int,
    usuario_id: int,
    forma_pagamento: str | None = None,
    data_venda: datetime | None = None,
    data_vencimento: date | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """Converte um orçamento (`ORCAMENTO` / `ABERTA`) em venda `CONCLUIDA` com baixa de estoque e título financeiro."""
    with get_transaction(conn) as tx:
        venda = vendas_repo.buscar_venda(venda_id, conn=tx)
        if not venda:
            raise BusinessRuleError(f"Venda/Orçamento #{venda_id} não encontrada.")
        if venda["status"] not in ("ORCAMENTO", "ABERTA"):
            raise BusinessRuleError("Apenas orçamentos ou vendas abertas podem ser faturados.")

        itens = vendas_repo.listar_itens_venda(venda_id, conn=tx)
        if not itens:
            raise BusinessRuleError("Orçamento sem itens não pode ser convertido em venda.")

        forma_final = forma_pagamento or venda["forma_pagamento"]
        if forma_final not in FORMAS_PAGAMENTO_VENDA:
            raise BusinessRuleError("Forma de pagamento inválida.")

        dt_ref = data_venda or datetime.now(timezone.utc)

        for item in itens:
            _, custo_hist = estoque_service.registrar_saida(
                produto_id=int(item["produto_id"]),
                quantidade=int(item["quantidade"]),
                usuario_id=usuario_id,
                origem="VENDA_BALCAO",
                referencia_id=venda_id,
                observacao=f"Faturamento do Orçamento/Venda #{venda_id}",
                data_movimentacao=dt_ref,
                conn=tx,
            )
            vendas_repo.atualizar_custo_historico_item(item["id"], custo_hist, tx)

        updated = vendas_repo.atualizar_status_venda(
            venda_id=venda_id,
            status="CONCLUIDA",
            forma_pagamento=forma_final,
            data_venda=dt_ref,
            conn=tx,
        )

        valor_total = to_money(venda["valor_total"])
        if valor_total > Decimal("0.00"):
            financeiro_service.gerar_titulo_automatico(
                usuario_id=usuario_id,
                tipo="RECEBER",
                categoria_financeira="RECEITA_VENDA",
                origem="VENDA_BALCAO",
                referencia_id=venda_id,
                descricao=f"Venda Balcão #{venda_id} - {venda['cliente_nome']}",
                valor=valor_total,
                forma_pagamento=forma_final,
                data_competencia=dt_ref.date(),
                data_vencimento=data_vencimento,
                data_pagamento=dt_ref,
                conn=tx,
            )

        assert updated is not None
        return updated


def cancelar_venda(
    *,
    venda_id: int,
    usuario_id: int,
    motivo: str,
    data_cancelamento: datetime | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """
    Cancela um Orçamento ou uma Venda Concluída.
    - Se `CONCLUIDA`: estorna todas as quantidades ao estoque (`ESTORNO`) e cancela/estorna o título financeiro.
    - Se `ORCAMENTO` / `ABERTA`: apenas altera o status para `CANCELADA`.
    """
    motivo_limpo = (motivo or "").strip() or "Cancelamento solicitado pelo operador"
    dt_ref = data_cancelamento or datetime.now(timezone.utc)

    with get_transaction(conn) as tx:
        venda = vendas_repo.buscar_venda(venda_id, conn=tx)
        if not venda:
            raise BusinessRuleError(f"Venda #{venda_id} não encontrada.")
        if venda["status"] == "CANCELADA":
            raise BusinessRuleError("Esta venda já está cancelada.")

        estava_concluida = venda["status"] == "CONCLUIDA"

        if estava_concluida:
            itens = vendas_repo.listar_itens_venda(venda_id, conn=tx)
            for item in itens:
                estoque_service.registrar_estorno_entrada(
                    produto_id=int(item["produto_id"]),
                    quantidade=int(item["quantidade"]),
                    usuario_id=usuario_id,
                    referencia_id=venda_id,
                    custo_unitario_momento=to_money(item["custo_unitario_historico"]),
                    observacao=f"Estorno por cancelamento da Venda #{venda_id}: {motivo_limpo}",
                    data_movimentacao=dt_ref,
                    conn=tx,
                )

            financeiro_service.cancelar_ou_estornar_por_origem(
                origem="VENDA_BALCAO",
                referencia_id=venda_id,
                usuario_id=usuario_id,
                motivo=motivo_limpo,
                data_estorno=dt_ref,
                conn=tx,
            )

        updated = vendas_repo.atualizar_status_venda(
            venda_id=venda_id,
            status="CANCELADA",
            observacoes_extra=f"Cancelada: {motivo_limpo}",
            conn=tx,
        )
        assert updated is not None
        return updated
