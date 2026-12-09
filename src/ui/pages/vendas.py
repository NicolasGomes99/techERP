"""Módulo de Vendas & Orçamentos — Histórico limpo com ação na linha e sub-tela dedicada de PDV."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pandas as pd
import streamlit as st

from src.domain.enums import FORMAS_PAGAMENTO_A_VISTA, FORMAS_PAGAMENTO_VENDA, STATUS_VENDA
from src.domain.validators import BusinessRuleError
from src.repositories import cadastros_repo, vendas_repo
from src.services import vendas_service
from src.ui.components import get_current_user, render_top_bar, status_badge
from src.utils.formatters import format_brl, format_datetime, format_status
from src.utils.pdf_generator import gerar_comprovante_venda_pdf


def _render_subtela_pdv(usuario: dict) -> None:
    if "carrinho_venda" not in st.session_state:
        st.session_state["carrinho_venda"] = []

    b_back, b_tit = st.columns([1.2, 4.8], vertical_alignment="center")
    if b_back.button("← Voltar ao Histórico", use_container_width=True):
        st.session_state["vendas_modo_pdv"] = False
        st.rerun()
    b_tit.markdown("### Nova Venda / Orçamento (Balcão)")

    produtos = cadastros_repo.listar_produtos(apenas_ativos=True)
    if not produtos:
        st.warning("Cadastre produtos antes de realizar vendas.")
        return
    p_map = {p["id"]: p for p in produtos}

    col_esq, col_dir = st.columns([1.5, 1], gap="medium")

    with col_esq:
        with st.container(border=True):
            st.markdown('<div class="techerp-section-title">Adicionar Produtos</div>', unsafe_allow_html=True)
            with st.form("form_pdv_add"):
                c1, c2, c3 = st.columns([3, 0.9, 1.2])
                pid = c1.selectbox(
                    "Produto",
                    list(p_map.keys()),
                    format_func=lambda i: f"{p_map[i]['sku']} — {p_map[i]['nome']} (Saldo: {p_map[i]['estoque_atual']})",
                )
                qtd = c2.number_input("Qtd", min_value=1, value=1, step=1)
                preco = c3.number_input("Preço (R$)", min_value=0.0, value=float(p_map[pid]["preco_venda"]), step=1.0)
                if st.form_submit_button("+ Adicionar ao Carrinho", type="primary"):
                    p = p_map[pid]
                    st.session_state["carrinho_venda"].append(
                        {
                            "produto_id": pid,
                            "sku": p["sku"],
                            "nome": p["nome"],
                            "quantidade": int(qtd),
                            "preco_unitario": float(preco),
                            "subtotal": round(int(qtd) * float(preco), 2),
                        }
                    )
                    st.rerun()

            carrinho = st.session_state["carrinho_venda"]
            st.divider()
            st.markdown('<div class="techerp-section-title">Itens no Carrinho</div>', unsafe_allow_html=True)
            if carrinho:
                for idx, item in enumerate(carrinho):
                    r1, r2, r3, r4 = st.columns([3.4, 0.9, 1.3, 0.9], vertical_alignment="center")
                    r1.write(f"**{item['sku']}** — {item['nome']}")
                    r2.write(f"x{item['quantidade']}")
                    r3.write(f"**{format_brl(item['subtotal'])}**")
                    if r4.button("✕", key=f"rm_pdv_{idx}", use_container_width=True):
                        carrinho.pop(idx)
                        st.rerun()
            else:
                st.info("Carrinho vazio. Adicione itens acima.")

    with col_dir:
        with st.container(border=True):
            st.markdown('<div class="techerp-section-title">Fechamento</div>', unsafe_allow_html=True)
            carrinho = st.session_state["carrinho_venda"]
            valor_bruto = sum(i["subtotal"] for i in carrinho)

            clientes = cadastros_repo.listar_clientes(apenas_ativos=True)
            cli_opts = [(None, "Consumidor Final (Balcão)")] + [(c["id"], f"{c['nome']} ({c['cpf_cnpj']})") for c in clientes]
            cliente_id = st.selectbox("Cliente", cli_opts, format_func=lambda x: x[1])[0]
            forma_pg = st.selectbox("Forma de Pagamento", FORMAS_PAGAMENTO_VENDA)
            desconto = st.number_input("Desconto (R$)", min_value=0.0, max_value=float(valor_bruto), value=0.0, step=5.0)
            dt_venc = st.date_input(
                "Vencimento",
                value=date.today() if forma_pg in FORMAS_PAGAMENTO_A_VISTA else date.today() + timedelta(days=30),
            )
            obs = st.text_input("Observações")

            total_liq = round(valor_bruto - desconto, 2)
            st.divider()
            st.metric("Total Líquido", format_brl(total_liq), delta=f"Bruto {format_brl(valor_bruto)} | Desc. {format_brl(desconto)}", delta_color="off")

            disabled = len(carrinho) == 0
            if st.button("Concluir Venda", type="primary", use_container_width=True, disabled=disabled):
                try:
                    v = vendas_service.criar_venda(
                        usuario_id=usuario["id"],
                        itens=carrinho,
                        forma_pagamento=forma_pg,
                        cliente_id=cliente_id,
                        desconto=Decimal(str(desconto)),
                        salvar_como_orcamento=False,
                        data_vencimento=dt_venc,
                        observacoes=obs,
                    )
                    st.session_state["carrinho_venda"] = []
                    st.session_state["vendas_modo_pdv"] = False
                    st.session_state["ultima_venda_sucesso"] = v["id"]
                    st.rerun()
                except BusinessRuleError as exc:
                    st.error(str(exc))

            if st.button("Salvar como Orçamento", use_container_width=True, disabled=disabled):
                try:
                    orc = vendas_service.criar_venda(
                        usuario_id=usuario["id"],
                        itens=carrinho,
                        forma_pagamento=forma_pg,
                        cliente_id=cliente_id,
                        desconto=Decimal(str(desconto)),
                        salvar_como_orcamento=True,
                        observacoes=obs,
                    )
                    st.session_state["carrinho_venda"] = []
                    st.session_state["vendas_modo_pdv"] = False
                    st.session_state["ultima_venda_sucesso"] = orc["id"]
                    st.rerun()
                except BusinessRuleError as exc:
                    st.error(str(exc))


@st.dialog("Cancelar Venda / Estornar")
def _dialog_cancelar_venda(venda_id: int, status_atual: str, usuario_id: int) -> None:
    if status_atual == "CONCLUIDA":
        st.warning("Esta venda já foi concluída. O cancelamento estornará os itens ao estoque e cancelará/estornará o lançamento financeiro.")
    motivo = st.text_input("Motivo do Cancelamento *", placeholder="Ex.: Desistência do cliente")
    if st.button("Confirmar Cancelamento", type="primary", use_container_width=True):
        try:
            vendas_service.cancelar_venda(venda_id=venda_id, usuario_id=usuario_id, motivo=motivo or "Cancelamento pelo operador")
            st.rerun()
        except BusinessRuleError as exc:
            st.error(str(exc))


def render() -> None:
    usuario = get_current_user()
    render_top_bar(
        "Vendas & Orçamentos",
        "Ponto de venda de balcão, gestão de orçamentos, baixa automática de estoque e comprovantes PDF",
    )

    pode_operar = usuario["cargo"] in ("ADMIN", "VENDEDOR")
    if st.session_state.pop("vendas_open_pdv", False) and pode_operar:
        st.session_state["vendas_modo_pdv"] = True

    if st.session_state.get("vendas_modo_pdv") and pode_operar:
        _render_subtela_pdv(usuario)
        return

    if st.session_state.get("ultima_venda_sucesso"):
        vid_ok = st.session_state.pop("ultima_venda_sucesso")
        st.success(f"Operação **#{vid_ok}** registrada com sucesso!")

    f1, f2, f3 = st.columns([1.8, 2.5, 1.4], vertical_alignment="bottom")
    filtro_st = f1.selectbox("Status", ("TODOS",) + STATUS_VENDA, format_func=lambda s: "Todos" if s == "TODOS" else format_status(s))
    f2.empty()
    if pode_operar and f3.button("+ Nova Venda / Orçamento", type="primary", use_container_width=True):
        st.session_state["vendas_modo_pdv"] = True
        st.rerun()

    vendas = vendas_repo.listar_vendas(status=filtro_st)
    if not vendas:
        st.info("Nenhuma venda ou orçamento encontrado.")
        return

    st.markdown('<div class="techerp-selection-hint">Clique em uma linha para ver itens, baixar comprovante PDF, faturar orçamento ou cancelar/estornar.</div>', unsafe_allow_html=True)

    df = pd.DataFrame(
        [
            {
                "Venda": f"#{v['id']}",
                "Status": status_badge(v["status"]),
                "Data": format_datetime(v["data_venda"]),
                "Cliente": v["cliente_nome"],
                "Itens": int(v["qtd_itens"]),
                "Pagamento": v["forma_pagamento"],
                "Desconto": float(v["desconto"]),
                "Total": float(v["valor_total"]),
                "Vendedor": v["usuario_nome"],
            }
            for v in vendas
        ]
    )
    ev = st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "Venda": st.column_config.TextColumn("Venda", width="small"),
            "Status": st.column_config.TextColumn("Status", width="small"),
            "Data": st.column_config.TextColumn("Data", width="medium"),
            "Cliente": st.column_config.TextColumn("Cliente", width="medium"),
            "Itens": st.column_config.NumberColumn("Itens", width="small"),
            "Pagamento": st.column_config.TextColumn("Pagamento", width="small"),
            "Desconto": st.column_config.NumberColumn("Desconto", format="R$ %.2f", width="small"),
            "Total": st.column_config.NumberColumn("Total", format="R$ %.2f", width="small"),
            "Vendedor": st.column_config.TextColumn("Vendedor", width="small"),
        },
    )

    if ev.selection.rows:
        v_sel = vendas[ev.selection.rows[0]]
        itens = vendas_repo.listar_itens_venda(v_sel["id"])
        with st.container(border=True):
            h1, h2, h3, h4 = st.columns([2.6, 1.3, 1.4, 1.2], vertical_alignment="center")
            h1.markdown(f"**Operação #{v_sel['id']}** &nbsp; {status_badge(v_sel['status'])} &nbsp; • &nbsp; {v_sel['cliente_nome']}")
            h2.download_button(
                "Comprovante PDF",
                data=gerar_comprovante_venda_pdf(v_sel, itens),
                file_name=f"Venda_{v_sel['id']}_TechERP.pdf",
                mime="application/pdf",
                use_container_width=True,
                icon=":material/picture_as_pdf:",
            )
            if pode_operar and v_sel["status"] in ("ORCAMENTO", "ABERTA"):
                if h3.button("Faturar Orçamento", type="primary", use_container_width=True):
                    try:
                        vendas_service.converter_orcamento_em_venda(venda_id=v_sel["id"], usuario_id=usuario["id"])
                        st.success(f"Orçamento #{v_sel['id']} convertido em venda!")
                        st.rerun()
                    except BusinessRuleError as exc:
                        st.error(str(exc))
            if pode_operar and v_sel["status"] != "CANCELADA":
                if h4.button("Cancelar / Estornar", use_container_width=True):
                    _dialog_cancelar_venda(v_sel["id"], v_sel["status"], usuario["id"])

            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "SKU": i["sku"],
                            "Produto": i["produto_nome"],
                            "Qtd": int(i["quantidade"]),
                            "Unitário": float(i["preco_unitario"]),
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
                    "Unitário": st.column_config.NumberColumn("Unitário", format="R$ %.2f", width="small"),
                    "Subtotal": st.column_config.NumberColumn("Subtotal", format="R$ %.2f", width="small"),
                },
            )
