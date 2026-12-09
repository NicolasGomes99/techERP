"""Tela Inicial — Painel Operacional limpo, organizado e com atalhos diretos aos módulos."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.auth import usuario_tem_permissao
from src.repositories import compras_repo, estoque_repo, financeiro_repo, os_repo
from src.ui.components import (
    get_current_user,
    navigate_to,
    prioridade_badge,
    render_top_bar,
    status_badge,
)
from src.utils.formatters import format_brl, format_date


def render() -> None:
    usuario = get_current_user()
    render_top_bar(
        "Painel Operacional",
        "Visão rápida da bancada, reposição de peças e situação financeira do dia",
    )

    os_abertas = os_repo.listar_os(apenas_abertas=True, limite=50)
    estoque_critico = estoque_repo.listar_posicao_estoque(apenas_ativos=True, apenas_criticos=True)
    compras_pendentes = compras_repo.listar_compras(status="PENDENTE", limite=50)
    resumo_fin = financeiro_repo.resumo_fluxo_caixa()

    em_reparo = sum(1 for o in os_abertas if o["status"] == "APROVADA_EM_REPARO")
    aguardando = sum(1 for o in os_abertas if o["status"] == "AGUARDANDO_APROVACAO")

    # 1. KPIs principais (respirando em 4 colunas limpas)
    k1, k2, k3, k4 = st.columns(4, gap="medium")
    k1.metric(
        "OS em Andamento",
        len(os_abertas),
        delta=f"{em_reparo} em reparo",
        delta_color="off",
    )
    k2.metric(
        "Itens p/ Reposição",
        len(estoque_critico),
        delta="Atenção de estoque" if estoque_critico else "Tudo abastecido",
        delta_color="inverse" if estoque_critico else "normal",
    )
    k3.metric(
        "Compras a Receber",
        len(compras_pendentes),
        delta="Pedidos pendentes",
        delta_color="off",
    )
    k4.metric(
        "Títulos p/ Conciliar",
        int(resumo_fin["pendentes_conciliacao"]),
        delta="Conferência de caixa",
        delta_color="off",
    )

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)

    # 2. Barra de Atalhos Rápidos (orienta o operador imediatamente)
    atalhos = []
    if usuario_tem_permissao(usuario, "ordens_servico"):
        atalhos.append(("Nova Ordem de Serviço", ":material/add_circle:", "ordens_servico", {"os_open_new_dialog": True}))
    if usuario_tem_permissao(usuario, "vendas"):
        atalhos.append(("Nova Venda / PDV", ":material/point_of_sale:", "vendas", {"vendas_open_pdv": True}))
    if usuario_tem_permissao(usuario, "compras"):
        atalhos.append(("Novo Pedido de Compra", ":material/shopping_cart:", "compras", {"compras_open_new_dialog": True}))
    if usuario_tem_permissao(usuario, "estoque"):
        atalhos.append(("Gerenciar Estoque", ":material/inventory_2:", "estoque", {}))

    if atalhos:
        cols_at = st.columns(len(atalhos), gap="small")
        for col, (label, icon, dest, params) in zip(cols_at, atalhos):
            if col.button(label, icon=icon, use_container_width=True):
                navigate_to(dest, **params)

    st.markdown("<div style='height:0.8rem'></div>", unsafe_allow_html=True)

    # 3. Seção principal: Fila Ativa da Bancada (seleção na linha leva direto à OS)
    with st.container(border=True):
        h_left, h_right = st.columns([4, 1.3], vertical_alignment="center")
        with h_left:
            st.markdown('<div class="techerp-section-title">Fila Ativa da Bancada</div>', unsafe_allow_html=True)
            st.markdown(
                '<div class="techerp-section-sub">Clique em uma linha para abrir diretamente a Ordem de Serviço selecionada.</div>',
                unsafe_allow_html=True,
            )
        with h_right:
            if usuario_tem_permissao(usuario, "ordens_servico"):
                if st.button("Ver todas →", use_container_width=True):
                    navigate_to("ordens_servico")

        if os_abertas:
            df_os = pd.DataFrame(
                [
                    {
                        "OS": f"#{o['id']}",
                        "Status": status_badge(o["status"]),
                        "Prioridade": prioridade_badge(o["prioridade"]),
                        "Cliente": o["cliente_nome"],
                        "Equipamento": f"{o['marca']} {o['modelo']}",
                        "Técnico": o["tecnico_nome"],
                        "Previsão": format_date(o["data_prevista_entrega"]),
                    }
                    for o in os_abertas[:8]
                ]
            )
            ev_os = st.dataframe(
                df_os,
                use_container_width=True,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                column_config={
                    "OS": st.column_config.TextColumn("OS", width="small"),
                    "Status": st.column_config.TextColumn("Status", width="medium"),
                    "Prioridade": st.column_config.TextColumn("Prioridade", width="small"),
                    "Cliente": st.column_config.TextColumn("Cliente", width="medium"),
                    "Equipamento": st.column_config.TextColumn("Equipamento", width="medium"),
                    "Técnico": st.column_config.TextColumn("Técnico", width="small"),
                    "Previsão": st.column_config.TextColumn("Previsão", width="small"),
                },
            )
            if ev_os.selection.rows and usuario_tem_permissao(usuario, "ordens_servico"):
                os_sel = os_abertas[ev_os.selection.rows[0]]
                c_info, c_btn = st.columns([3.5, 1.5], vertical_alignment="center")
                c_info.info(f"Selecionada: **OS #{os_sel['id']}** — {os_sel['cliente_nome']} ({os_sel['marca']} {os_sel['modelo']})")
                if c_btn.button(f"Gerenciar OS #{os_sel['id']} →", type="primary", use_container_width=True):
                    navigate_to("ordens_servico", selected_os_id=os_sel["id"])
        else:
            st.success("Nenhuma Ordem de Serviço pendente na bancada no momento.")

    st.markdown("<div style='height:0.8rem'></div>", unsafe_allow_html=True)

    # 4. Duas seções inferiores bem separadas e limpas
    col_est, col_fin = st.columns([1.35, 1], gap="medium")

    with col_est:
        with st.container(border=True):
            e_l, e_r = st.columns([3, 1.4], vertical_alignment="center")
            with e_l:
                st.markdown('<div class="techerp-section-title">Alertas de Estoque</div>', unsafe_allow_html=True)
                st.markdown(
                    '<div class="techerp-section-sub">Produtos zerados ou abaixo do estoque mínimo.</div>',
                    unsafe_allow_html=True,
                )
            with e_r:
                if usuario_tem_permissao(usuario, "estoque"):
                    if st.button("Ver estoque →", use_container_width=True):
                        navigate_to("estoque")

            if estoque_critico:
                df_est = pd.DataFrame(
                    [
                        {
                            "Produto": f"{p['sku']} — {p['nome']}",
                            "Saldo": f"{int(p['estoque_atual'])} / {int(p['estoque_minimo'])}",
                            "Situação": status_badge(p["status_estoque"]),
                        }
                        for p in estoque_critico[:6]
                    ]
                )
                ev_est = st.dataframe(
                    df_est,
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    column_config={
                        "Produto": st.column_config.TextColumn("Produto", width="large"),
                        "Saldo": st.column_config.TextColumn("Saldo / Mín.", width="small"),
                        "Situação": st.column_config.TextColumn("Situação", width="small"),
                    },
                )
                if ev_est.selection.rows and usuario_tem_permissao(usuario, "estoque"):
                    p_sel = estoque_critico[ev_est.selection.rows[0]]
                    if st.button(f"Abrir '{p_sel['sku']}' em Estoque & Produtos →", type="primary", use_container_width=True):
                        navigate_to("estoque", selected_produto_id=p_sel["id"])
            else:
                st.success("Todos os itens estão acima do nível mínimo.")

    with col_fin:
        with st.container(border=True):
            f_l, f_r = st.columns([2.6, 1.5], vertical_alignment="center")
            with f_l:
                st.markdown('<div class="techerp-section-title">Resumo Financeiro</div>', unsafe_allow_html=True)
                st.markdown('<div class="techerp-section-sub">Posição consolidada do caixa.</div>', unsafe_allow_html=True)
            with f_r:
                if usuario_tem_permissao(usuario, "financeiro"):
                    if st.button("Ver tudo →", use_container_width=True):
                        navigate_to("financeiro")

            saldo_real = float(resumo_fin["entradas_realizadas"]) - float(resumo_fin["saidas_realizadas"])
            st.markdown(
                f"""
                <div style="display:flex; flex-direction:column; gap:0.65rem; padding-top:0.2rem;">
                    <div style="display:flex; justify-content:space-between; padding:0.55rem 0.75rem; background:#F8FAFC; border-radius:8px;">
                        <span style="color:#475569; font-size:0.88rem;">Saldo Realizado</span>
                        <strong style="color:#0F172A; font-size:0.95rem;">{format_brl(saldo_real)}</strong>
                    </div>
                    <div style="display:flex; justify-content:space-between; padding:0.55rem 0.75rem; background:#F0FDF4; border-radius:8px;">
                        <span style="color:#166534; font-size:0.88rem;">A Receber em Aberto</span>
                        <strong style="color:#15803D; font-size:0.95rem;">{format_brl(resumo_fin['entradas_previstas'])}</strong>
                    </div>
                    <div style="display:flex; justify-content:space-between; padding:0.55rem 0.75rem; background:#FEF2F2; border-radius:8px;">
                        <span style="color:#991B1B; font-size:0.88rem;">A Pagar em Aberto</span>
                        <strong style="color:#B91C1C; font-size:0.95rem;">{format_brl(resumo_fin['saidas_previstas'])}</strong>
                    </div>
                    <div style="display:flex; justify-content:space-between; padding:0.55rem 0.75rem; background:#FFFBEB; border-radius:8px;">
                        <span style="color:#92400E; font-size:0.88rem;">Recebíveis Atrasados</span>
                        <strong style="color:#B45309; font-size:0.95rem;">{format_brl(resumo_fin['receber_atrasado'])}</strong>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
