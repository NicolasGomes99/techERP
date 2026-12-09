"""Serviço Operacional (Ordens de Serviço — Assistência Técnica Especializada)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

import psycopg

from src.database import get_transaction
from src.domain.enums import (
    CATEGORIAS_DEFEITO,
    FORMAS_PAGAMENTO_OS,
    OS_TRANSICOES_VALIDAS,
    PRIORIDADES_OS,
)
from src.domain.validators import BusinessRuleError, to_money, validate_non_empty
from src.repositories import cadastros_repo, os_repo
from src.services import estoque_service, financeiro_service

_ESTADOS_FINAIS_OS = frozenset({"ENTREGUE", "REJEITADA", "CANCELADA"})


def abrir_os(
    *,
    cliente_id: int,
    equipamento_id: int,
    tecnico_id: int,
    prioridade: str,
    categoria_defeito: str,
    defeito_relatado: str,
    data_prevista_entrega: date,
    is_garantia: bool = False,
    os_origem_garantia_id: int | None = None,
    data_abertura: datetime | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """Abre uma nova Ordem de Serviço validando vínculo cliente ↔ equipamento e garantia."""
    relato = validate_non_empty(defeito_relatado, "Defeito Relatado")
    if prioridade not in PRIORIDADES_OS:
        raise BusinessRuleError("Prioridade inválida.")
    if categoria_defeito not in CATEGORIAS_DEFEITO:
        raise BusinessRuleError("Categoria de defeito inválida.")

    with get_transaction(conn) as tx:
        equips = cadastros_repo.listar_equipamentos(cliente_id=cliente_id, conn=tx)
        if not any(int(e["id"]) == int(equipamento_id) for e in equips):
            raise BusinessRuleError(
                "O equipamento selecionado não pertence ao cliente informado. "
                "Cadastre o equipamento sob este cliente antes de abrir a OS."
            )

        if is_garantia and os_origem_garantia_id is not None:
            origem = os_repo.buscar_os(os_origem_garantia_id, conn=tx)
            if not origem:
                raise BusinessRuleError(f"OS de origem #{os_origem_garantia_id} não encontrada.")
            if int(origem["cliente_id"]) != int(cliente_id):
                raise BusinessRuleError("A OS de origem da garantia deve pertencer ao mesmo cliente.")

        return os_repo.inserir_os(
            cliente_id=cliente_id,
            equipamento_id=equipamento_id,
            tecnico_id=tecnico_id,
            prioridade=prioridade,
            categoria_defeito=categoria_defeito,
            defeito_relatado=relato,
            data_prevista_entrega=data_prevista_entrega,
            is_garantia=is_garantia,
            os_origem_garantia_id=os_origem_garantia_id if is_garantia else None,
            data_abertura=data_abertura,
            conn=tx,
        )


def adicionar_peca_os(
    *,
    os_id: int,
    produto_id: int,
    quantidade: int,
    usuario_id: int,
    preco_unitario: Decimal | None = None,
    data_movimentacao: datetime | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """
    Adiciona uma peça à OS:
    - Antes de APROVADA_EM_REPARO (`pecas_baixadas = FALSE`): apenas orça (sem baixar estoque ainda).
    - Em APROVADA_EM_REPARO (`pecas_baixadas = TRUE`): baixa imediatamente no estoque com validação de saldo.
    """
    if quantidade <= 0:
        raise BusinessRuleError("Quantidade da peça deve ser maior que zero.")

    with get_transaction(conn) as tx:
        os_row = os_repo.buscar_os(os_id, conn=tx)
        if not os_row:
            raise BusinessRuleError(f"OS #{os_id} não encontrada.")
        if os_row["status"] in ("CONCLUIDA", "ENTREGUE", "REJEITADA", "CANCELADA"):
            raise BusinessRuleError(f"Não é permitido incluir peças em uma OS no status '{os_row['status']}'.")

        prod = cadastros_repo.buscar_produto(produto_id, conn=tx)
        if not prod:
            raise BusinessRuleError(f"Produto #{produto_id} não encontrado.")

        preco_final = (
            Decimal("0.00")
            if os_row["is_garantia"] and preco_unitario is None
            else to_money(preco_unitario if preco_unitario is not None else prod["preco_venda"])
        )
        if preco_final < Decimal("0.00"):
            raise BusinessRuleError("Preço unitário não pode ser negativo.")

        if os_row["pecas_baixadas"]:
            _, custo_hist = estoque_service.registrar_saida(
                produto_id=produto_id,
                quantidade=quantidade,
                usuario_id=usuario_id,
                origem="ORDEM_SERVICO",
                referencia_id=os_id,
                observacao=f"Peça adicionada durante reparo da OS #{os_id}",
                data_movimentacao=data_movimentacao,
                conn=tx,
            )
        else:
            custo_hist = to_money(prod["preco_custo"])

        peca = os_repo.inserir_peca_os(
            os_id=os_id,
            produto_id=produto_id,
            quantidade=quantidade,
            preco_unitario=preco_final,
            custo_unitario_historico=custo_hist,
            conn=tx,
        )
        os_repo.recalcular_totais_os(os_id, conn=tx)
        return peca


def remover_peca_os(
    *,
    os_id: int,
    os_peca_id: int,
    usuario_id: int,
    conn: psycopg.Connection | None = None,
) -> None:
    """Remove peça da OS. Se as peças já foram baixadas na bancada, estorna automaticamente ao estoque."""
    with get_transaction(conn) as tx:
        os_row = os_repo.buscar_os(os_id, conn=tx)
        if not os_row:
            raise BusinessRuleError(f"OS #{os_id} não encontrada.")
        if os_row["status"] in ("CONCLUIDA", "ENTREGUE", "REJEITADA", "CANCELADA"):
            raise BusinessRuleError("Não é permitido remover peças de uma OS concluída/encerrada.")

        peca = os_repo.buscar_peca_os(os_peca_id, tx)
        if not peca or int(peca["os_id"]) != int(os_id):
            raise BusinessRuleError("Peça não encontrada nesta OS.")

        if os_row["pecas_baixadas"]:
            estoque_service.registrar_estorno_entrada(
                produto_id=int(peca["produto_id"]),
                quantidade=int(peca["quantidade"]),
                usuario_id=usuario_id,
                referencia_id=os_id,
                custo_unitario_momento=to_money(peca["custo_unitario_historico"]),
                observacao=f"Peça removida durante reparo da OS #{os_id}",
                conn=tx,
            )

        os_repo.remover_peca_os(os_peca_id, tx)
        os_repo.recalcular_totais_os(os_id, conn=tx)


def adicionar_servico_os(
    *,
    os_id: int,
    servico_id: int,
    tecnico_execucao_id: int | None = None,
    valor_cobrado: Decimal | None = None,
    horas_reais_gastas: Decimal | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    with get_transaction(conn) as tx:
        os_row = os_repo.buscar_os(os_id, conn=tx)
        if not os_row:
            raise BusinessRuleError(f"OS #{os_id} não encontrada.")
        if os_row["status"] in ("CONCLUIDA", "ENTREGUE", "REJEITADA", "CANCELADA"):
            raise BusinessRuleError(f"Não é permitido incluir serviços em uma OS no status '{os_row['status']}'.")

        srv = cadastros_repo.buscar_servico(servico_id, conn=tx)
        if not srv:
            raise BusinessRuleError(f"Serviço #{servico_id} não encontrado.")

        valor_final = (
            Decimal("0.00")
            if os_row["is_garantia"] and valor_cobrado is None
            else to_money(valor_cobrado if valor_cobrado is not None else srv["valor_base"])
        )
        horas_est = Decimal(str(srv["tempo_estimado_horas"]))
        horas_reais = Decimal(str(horas_reais_gastas)) if horas_reais_gastas is not None else horas_est
        if valor_final < Decimal("0.00") or horas_reais < Decimal("0.00"):
            raise BusinessRuleError("Valor cobrado e horas reais não podem ser negativos.")

        item = os_repo.inserir_servico_os(
            os_id=os_id,
            servico_id=servico_id,
            tecnico_execucao_id=tecnico_execucao_id or int(os_row["tecnico_id"]),
            valor_cobrado=valor_final,
            horas_estimadas_historico=horas_est,
            horas_reais_gastas=horas_reais,
            conn=tx,
        )
        os_repo.recalcular_totais_os(os_id, conn=tx)
        return item


def remover_servico_os(
    *,
    os_id: int,
    os_servico_id: int,
    conn: psycopg.Connection | None = None,
) -> None:
    with get_transaction(conn) as tx:
        os_row = os_repo.buscar_os(os_id, conn=tx)
        if not os_row:
            raise BusinessRuleError(f"OS #{os_id} não encontrada.")
        if os_row["status"] in ("CONCLUIDA", "ENTREGUE", "REJEITADA", "CANCELADA"):
            raise BusinessRuleError("Não é permitido remover serviços de uma OS concluída/encerrada.")
        os_repo.remover_servico_os(os_servico_id, tx)
        os_repo.recalcular_totais_os(os_id, conn=tx)


def atualizar_dados_tecnicos_os(
    *,
    os_id: int,
    diagnostico_tecnico: str | None = None,
    solucao_aplicada: str | None = None,
    desconto: Decimal | None = None,
    prioridade: str | None = None,
    tecnico_id: int | None = None,
    data_prevista_entrega: date | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    with get_transaction(conn) as tx:
        os_row = os_repo.buscar_os(os_id, conn=tx)
        if not os_row:
            raise BusinessRuleError(f"OS #{os_id} não encontrada.")
        if os_row["status"] in _ESTADOS_FINAIS_OS:
            raise BusinessRuleError("OS encerrada não permite edição de dados técnicos.")

        campos: dict[str, Any] = {}
        if diagnostico_tecnico is not None:
            campos["diagnostico_tecnico"] = diagnostico_tecnico.strip() or None
        if solucao_aplicada is not None:
            campos["solucao_aplicada"] = solucao_aplicada.strip() or None
        if prioridade is not None:
            if prioridade not in PRIORIDADES_OS:
                raise BusinessRuleError("Prioridade inválida.")
            campos["prioridade"] = prioridade
        if tecnico_id is not None:
            campos["tecnico_id"] = tecnico_id
        if data_prevista_entrega is not None:
            campos["data_prevista_entrega"] = data_prevista_entrega

        if campos:
            os_repo.atualizar_campos_os(os_id, campos, tx)

        if desconto is not None:
            desc = to_money(desconto)
            bruto = to_money(os_row["valor_pecas"]) + to_money(os_row["valor_servicos"])
            if desc < Decimal("0.00") or desc > bruto:
                raise BusinessRuleError("Desconto deve estar entre R$ 0,00 e o subtotal (peças + serviços).")
            return os_repo.recalcular_totais_os(os_id, desconto=desc, conn=tx)

        updated = os_repo.buscar_os(os_id, conn=tx)
        assert updated is not None
        return updated


def alterar_status_os(
    *,
    os_id: int,
    novo_status: str,
    usuario_id: int,
    forma_pagamento: str | None = None,
    liquidar_no_ato: bool | None = None,
    data_vencimento: date | None = None,
    motivo_rejeicao_cancelamento: str | None = None,
    solucao_aplicada: str | None = None,
    timestamp_evento: datetime | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """
    Orquestra a máquina de estados da Ordem de Serviço e todas as integrações com Estoque e Financeiro:
    - `-> APROVADA_EM_REPARO`: baixa automática de todas as peças orçadas (`SAIDA`, `ORDEM_SERVICO`) com `FOR UPDATE`.
    - `-> CONCLUIDA`: registra `data_conclusao_reparo` e gera título `RECEBER` (`RECEITA_OS`) se `valor_total > 0` e não garantia sem custo.
    - `-> ENTREGUE`: registra `data_entrega_cliente`.
    - `-> REJEITADA` / `CANCELADA`: exige motivo; se peças já foram baixadas, estorna estoque (`ESTORNO`); se já faturada, cancela/estorna título financeiro.
    """
    dt_evt = timestamp_evento or datetime.now(timezone.utc)

    with get_transaction(conn) as tx:
        os_row = os_repo.buscar_os(os_id, conn=tx)
        if not os_row:
            raise BusinessRuleError(f"OS #{os_id} não encontrada.")

        status_atual = os_row["status"]
        permitidos = OS_TRANSICOES_VALIDAS.get(status_atual, ())
        if novo_status not in permitidos:
            raise BusinessRuleError(
                f"Transição inválida de '{status_atual}' para '{novo_status}'. "
                f"Permitidas: {', '.join(permitidos) or 'nenhuma (status final)'}."
            )

        campos: dict[str, Any] = {"status": novo_status}
        if solucao_aplicada is not None and solucao_aplicada.strip():
            campos["solucao_aplicada"] = solucao_aplicada.strip()

        # 1. Aprovação e início do reparo -> baixa imediata das peças no estoque
        if novo_status == "APROVADA_EM_REPARO":
            campos["data_aprovacao_orcamento"] = dt_evt
            if not os_row["pecas_baixadas"]:
                pecas = os_repo.listar_pecas_os(os_id, conn=tx)
                for p in pecas:
                    _, custo_hist = estoque_service.registrar_saida(
                        produto_id=int(p["produto_id"]),
                        quantidade=int(p["quantidade"]),
                        usuario_id=usuario_id,
                        origem="ORDEM_SERVICO",
                        referencia_id=os_id,
                        observacao=f"Baixa automática no início do reparo — OS #{os_id}",
                        data_movimentacao=dt_evt,
                        conn=tx,
                    )
                    os_repo.atualizar_custo_historico_peca(p["id"], custo_hist, tx)
                campos["pecas_baixadas"] = True

        # 2. Conclusão do reparo -> consolida totais e gera título financeiro se aplicável
        elif novo_status == "CONCLUIDA":
            os_totais = os_repo.recalcular_totais_os(os_id, conn=tx)
            valor_total = to_money(os_totais["valor_total"])
            campos["data_conclusao_reparo"] = dt_evt

            if os_row["is_garantia"] and valor_total == Decimal("0.00"):
                campos["forma_pagamento"] = "GARANTIA_SEM_CUSTO"
            elif valor_total > Decimal("0.00"):
                forma = forma_pagamento or os_row.get("forma_pagamento")
                if not forma or forma not in FORMAS_PAGAMENTO_OS or forma == "GARANTIA_SEM_CUSTO":
                    raise BusinessRuleError(
                        "Informe uma forma de pagamento válida (PIX, Cartão, Dinheiro ou Boleto) "
                        "para faturar e concluir esta OS."
                    )
                campos["forma_pagamento"] = forma
                financeiro_service.gerar_titulo_automatico(
                    usuario_id=usuario_id,
                    tipo="RECEBER",
                    categoria_financeira="RECEITA_OS",
                    origem="ORDEM_SERVICO",
                    referencia_id=os_id,
                    descricao=f"OS #{os_id} - {os_row['cliente_nome']} ({os_row['marca']} {os_row['modelo']})",
                    valor=valor_total,
                    forma_pagamento=forma,
                    data_competencia=dt_evt.date(),
                    data_vencimento=data_vencimento,
                    liquidar_no_ato=liquidar_no_ato,
                    data_pagamento=dt_evt,
                    conn=tx,
                )

        # 3. Entrega ao cliente
        elif novo_status == "ENTREGUE":
            campos["data_entrega_cliente"] = dt_evt

        # 4. Rejeição ou Cancelamento -> motivo obrigatório + estorno de estoque/financeiro
        elif novo_status in ("REJEITADA", "CANCELADA"):
            motivo = validate_non_empty(
                motivo_rejeicao_cancelamento or "",
                "Motivo da rejeição/cancelamento",
            )
            campos["motivo_rejeicao_cancelamento"] = motivo

            if os_row["pecas_baixadas"]:
                pecas = os_repo.listar_pecas_os(os_id, conn=tx)
                for p in pecas:
                    estoque_service.registrar_estorno_entrada(
                        produto_id=int(p["produto_id"]),
                        quantidade=int(p["quantidade"]),
                        usuario_id=usuario_id,
                        referencia_id=os_id,
                        custo_unitario_momento=to_money(p["custo_unitario_historico"]),
                        observacao=f"Estorno por cancelamento da OS #{os_id}: {motivo}",
                        data_movimentacao=dt_evt,
                        conn=tx,
                    )
                campos["pecas_baixadas"] = False

            if status_atual == "CONCLUIDA":
                financeiro_service.cancelar_ou_estornar_por_origem(
                    origem="ORDEM_SERVICO",
                    referencia_id=os_id,
                    usuario_id=usuario_id,
                    motivo=motivo,
                    data_estorno=dt_evt,
                    conn=tx,
                )

        return os_repo.atualizar_campos_os(os_id, campos, tx)
