"""Módulo de Compras — Lista limpa com seleção por linha, sub-tela de novo pedido e modal de recebimento."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pandas as pd
import streamlit as st

from src.domain.enums import FORMAS_PAGAMENTO_FINANCEIRO, STATUS_COMPRA
from src.domain.validators import BusinessRuleError
from src.repositories import cadastros_repo, compras_repo
from src.services import compras_service
from src.ui.components import get_current_user, render_top_bar, status_badge
from src.utils.formatters import format_brl, format_date, format_status


@st.dialog("Confirmar Recebimento da Compra")
def _dialog_receber_compra(comp: dict, usuario_id: int) -> None:
    st.write(f"**Compra #{comp['id']}** — {comp['fornecedor_fantasia'] or comp['fornecedor_nome']} ({format_brl(comp['valor_total'])})")
    st.info("Ao confirmar, o sistema somará as quantidades no estoque, recalculará o Custo Médio Ponderado (CMP) e gerará o título em Contas a Pagar.")
    dt_v = st.date_input("Vencimento do Título a Pagar", value=comp.get("data_prevista_vencimento") or (date.today() + timedelta(days=30)))
    fp = st.selectbox("Forma de Pagamento Prevista", FORMAS_PAGAMENTO_FINANCEIRO, index=4)
    if st.button("Confirmar Recebimento", type="primary", use_container_width=True):
        try:
            compras_service.receber_compra(
                compra_id=comp["id"],
                usuario_id=usuario_id,
                data_vencimento_titulo=dt_v,
                forma_pagamento_prevista=fp,
            )
            st.rerun()
        except BusinessRuleError as exc:
            st.error(str(exc))


def _render_subtela_nova_compra(usuario: dict) -> None:
    if "carrinho_compra" not in st.session_state:
        st.session_state["carrinho_compra"] = []

    b_back, b_tit = st.columns([1.2, 4.8], vertical_alignment="center")
    if b_back.button("← Voltar aos Pedidos", use_container_width=True):
        st.session_state["compras_modo_novo"] = False
        st.rerun()
    b_tit.markdown("### Novo Pedido de Compra")

    fornecedores = cadastros_repo.listar_fornecedores(apenas_ativos=True)
    produtos = cadastros_repo.listar_produtos(apenas_ativos=True)
    if not fornecedores or not produtos:
        st.warning("Cadastre ao menos um fornecedor e um produto ativos antes de lançar compras.")
        return

    p_map = {p["id"]: p for p in produtos}
    f_map = {f["id"]: f for f in fornecedores}

    col_esq, col_dir = st.columns([1.5, 1], gap="medium")
    with col_esq:
        with st.container(border=True):
            st.markdown('<div class="techerp-section-title">Itens da Nota</div>', unsafe_allow_html=True)
            with st.form("form_compra_add"):
                c1, c2, c3 = st.columns([3, 0.9, 1.3])
                pid = c1.selectbox("Produto / Peça", list(p_map.keys()), format_func=lambda i: f"{p_map[i]['sku']} — {p_map[i]['nome']}")
                qtd = c2.number_input("Qtd", min_value=1, value=5, step=1)
                custo = c3.number_input("Custo Unit. (R$)", min_value=0.0, value=float(p_map[pid]["preco_custo"]), step=5.0)
                if st.form_submit_button("+ Incluir Item", type="primary"):
                    p = p_map[pid]
                    st.session_state["carrinho_compra"].append(
                        {
                            "produto_id": pid,
                            "sku": p["sku"],
                            "nome": p["nome"],
                            "quantidade": int(qtd),
                            "custo_unitario": float(custo),
                            "subtotal": round(int(qtd) * float(custo), 2),
                        }
                    )
                    st.rerun()

            itens = st.session_state["carrinho_compra"]
            st.divider()
            if itens:
                for idx, item in enumerate(itens):
                    r1, r2, r3, r4 = st.columns([3.4, 0.9, 1.3, 0.9], vertical_alignment="center")
                    r1.write(f"**{item['sku']}** — {item['nome']}")
                    r2.write(f"x{item['quantidade']}")
                    r3.write(f"**{format_brl(item['subtotal'])}**")
                    if r4.button("✕", key=f"rm_cp_{idx}", use_container_width=True):
                        itens.pop(idx)
                        st.rerun()
            else:
                st.info("Nenhum item adicionado ao pedido.")

    with col_dir:
        with st.container(border=True):
            st.markdown('<div class="techerp-section-title">Dados do Fornecedor</div>', unsafe_allow_html=True)
            itens = st.session_state["carrinho_compra"]
            soma = sum(i["subtotal"] for i in itens)
            with st.form("form_compra_fim"):
                fid = st.selectbox("Fornecedor *", list(f_map.keys()), format_func=lambda i: f"{f_map[i]['nome_fantasia'] or f_map[i]['razao_social']}")
                nf = st.text_input("Número da NF-e")
                frete = st.number_input("Frete (R$)", min_value=0.0, value=0.0, step=10.0)
                prazo = int(f_map[fid].get("prazo_medio_entrega_dias") or 7)
                dt_ent = st.date_input("Previsão de Entrega", value=date.today() + timedelta(days=prazo))
                dt_venc = st.date_input("Vencimento da Fatura", value=date.today() + timedelta(days=30))
                obs = st.text_input("Observações")
                st.metric("Total Estimado", format_brl(soma + frete))
                if st.form_submit_button("Salvar Pedido (PENDENTE)", type="primary", use_container_width=True, disabled=len(itens) == 0):
                    try:
                        compras_service.criar_compra(
                            fornecedor_id=fid,
                            usuario_id=usuario["id"],
                            itens=itens,
                            numero_nota=nf,
                            valor_frete=Decimal(str(frete)),
                            data_prevista_entrega=dt_ent,
                            data_prevista_vencimento=dt_venc,
                            observacoes=obs,
                        )
                        st.session_state["carrinho_compra"] = []
                        st.session_state["compras_modo_novo"] = False
                        st.rerun()
                    except BusinessRuleError as exc:
                        st.error(str(exc))


def render() -> None:
    usuario = get_current_user()
    render_top_bar(
        "Compras & Suprimentos",
        "Pedidos a fornecedores integrados à entrada de estoque (Custo Médio Ponderado) e Contas a Pagar",
    )

    if st.session_state.pop("compras_open_new_dialog", False):
        st.session_state["compras_modo_novo"] = True

    if st.session_state.get("compras_modo_novo"):
        _render_subtela_nova_compra(usuario)
        return

    f1, f2, f3 = st.columns([1.8, 2.5, 1.4], vertical_alignment="bottom")
    filtro_st = f1.selectbox("Status", ("TODOS",) + STATUS_COMPRA, format_func=lambda s: "Todos" if s == "TODOS" else format_status(s))
    f2.empty()
    if f3.button("+ Novo Pedido de Compra", type="primary", use_container_width=True):
        st.session_state["compras_modo_novo"] = True
        st.rerun()

    compras = compras_repo.listar_compras(status=filtro_st)
    if not compras:
        st.info("Nenhum pedido de compra encontrado.")
        return

    st.markdown('<div class="techerp-selection-hint">Clique em um pedido para inspecionar os itens, confirmar o recebimento ou cancelar.</div>', unsafe_allow_html=True)

    df = pd.DataFrame(
        [
            {
                "Pedido": f"#{c['id']}",
                "Status": status_badge(c["status"]),
                "Fornecedor": c["fornecedor_fantasia"] or c["fornecedor_nome"],
                "NF": c["numero_nota"] or "—",
                "Data": format_date(c["data_compra"]),
                "Prev. Entrega": format_date(c["data_prevista_entrega"]),
                "Frete": float(c["valor_frete"]),
                "Total": float(c["valor_total"]),
            }
            for c in compras
        ]
    )
    ev = st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "Pedido": st.column_config.TextColumn("Pedido", width="small"),
            "Status": st.column_config.TextColumn("Status", width="small"),
            "Fornecedor": st.column_config.TextColumn("Fornecedor", width="large"),
            "NF": st.column_config.TextColumn("NF", width="small"),
            "Data": st.column_config.TextColumn("Data", width="small"),
            "Prev. Entrega": st.column_config.TextColumn("Prev. Entrega", width="small"),
            "Frete": st.column_config.NumberColumn("Frete", format="R$ %.2f", width="small"),
            "Total": st.column_config.NumberColumn("Total", format="R$ %.2f", width="small"),
        },
    )

    if ev.selection.rows:
        comp = compras[ev.selection.rows[0]]
        itens = compras_repo.listar_itens_compra(comp["id"])
        with st.container(border=True):
            h1, h2, h3 = st.columns([3.2, 1.5, 1.2], vertical_alignment="center")
            h1.markdown(f"**Compra #{comp['id']}** &nbsp; {status_badge(comp['status'])} &nbsp; • &nbsp; {comp['fornecedor_fantasia'] or comp['fornecedor_nome']}")
            if comp["status"] == "PENDENTE":
                if h2.button("Confirmar Recebimento", type="primary", use_container_width=True):
                    _dialog_receber_compra(comp, usuario["id"])
                if h3.button("Cancelar Pedido", use_container_width=True):
                    try:
                        compras_service.cancelar_compra(compra_id=comp["id"], motivo="Cancelado pelo operador")
                        st.rerun()
                    except BusinessRuleError as exc:
                        st.error(str(exc))

            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "SKU": i["sku"],
                            "Produto": i["produto_nome"],
                            "Qtd": int(i["quantidade"]),
                            "Custo Unit.": float(i["custo_unitario"]),
                            "Subtotal": float(i["subtotal"]),
                        }
                        for i in itens
                    ]
                ),
                use_container_width=True,
                hide_index=True,
                column_config={
                    "SKU": st.column_config.TextColumn("SKU", width="small"),
                    "Produto": st.column_config.TextColumn("Produto", width="large"),
                    "Qtd": st.column_config.NumberColumn("Qtd", width="small"),
                    "Custo Unit.": st.column_config.NumberColumn("Custo Unit.", format="R$ %.2f", width="small"),
                    "Subtotal": st.column_config.NumberColumn("Subtotal", format="R$ %.2f", width="small"),
                },
            )
