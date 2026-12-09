"""Módulo Estoque & Produtos — gestão unificada com seleção direta na linha e modais."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.domain.enums import CATEGORIAS_PRODUTO, ORIGENS_ESTOQUE, TIPOS_MOVIMENTACAO_ESTOQUE
from src.domain.validators import BusinessRuleError
from src.repositories import cadastros_repo, estoque_repo
from src.services import cadastros_service, estoque_service
from src.ui.components import (
    ativo_badge,
    get_current_user,
    render_top_bar,
    status_badge,
    tipo_mov_badge,
)
from src.utils.formatters import format_brl, format_datetime


@st.dialog("Cadastrar Novo Produto / Peça", width="large")
def _dialog_novo_produto(usuario_id: int) -> None:
    with st.form("form_dlg_novo_prod"):
        a1, a2, a3 = st.columns([1.2, 2.4, 1.4])
        sku = a1.text_input("SKU *", placeholder="Ex.: SSD-NVME-1TB")
        nome = a2.text_input("Nome do Produto / Peça *")
        cat = a3.selectbox("Categoria *", CATEGORIAS_PRODUTO)
        b1, b2, b3, b4 = st.columns(4)
        marca = b1.text_input("Marca")
        custo = b2.number_input("Custo (R$)", min_value=0.0, value=0.0, step=5.0)
        venda = b3.number_input("Venda (R$)", min_value=0.0, value=0.0, step=5.0)
        loc = b4.text_input("Localização", placeholder="Prat. A1")
        c1, c2 = st.columns(2)
        est_ini = c1.number_input("Estoque Inicial", min_value=0, value=0, step=1)
        est_min = c2.number_input("Estoque Mínimo", min_value=0, value=5, step=1)
        if st.form_submit_button("Salvar Produto", type="primary", use_container_width=True):
            try:
                cadastros_service.salvar_produto(
                    {
                        "sku": sku, "nome": nome, "categoria": cat, "marca": marca,
                        "preco_custo": custo, "preco_venda": venda,
                        "estoque_atual": int(est_ini), "estoque_minimo": int(est_min),
                        "localizacao_estoque": loc, "ativo": True,
                    },
                    usuario_id=usuario_id,
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


@st.dialog("Editar Produto / Peça", width="large")
def _dialog_editar_produto(prod: dict, usuario_id: int) -> None:
    st.caption(f"Saldo atual: **{prod['estoque_atual']} un.** (para alterar quantidade, use Compras ou Ajuste de Inventário).")
    with st.form(f"form_dlg_ed_prod_{prod['id']}"):
        a1, a2, a3 = st.columns([1.2, 2.4, 1.4])
        sku = a1.text_input("SKU *", value=prod["sku"])
        nome = a2.text_input("Nome *", value=prod["nome"])
        cat = a3.selectbox("Categoria *", CATEGORIAS_PRODUTO, index=CATEGORIAS_PRODUTO.index(prod["categoria"]))
        b1, b2, b3, b4 = st.columns(4)
        marca = b1.text_input("Marca", value=prod.get("marca") or "")
        custo = b2.number_input("Custo (R$)", min_value=0.0, value=float(prod["preco_custo"]), step=5.0)
        venda = b3.number_input("Venda (R$)", min_value=0.0, value=float(prod["preco_venda"]), step=5.0)
        loc = b4.text_input("Localização", value=prod.get("localizacao_estoque") or "")
        c1, c2 = st.columns(2)
        est_min = c1.number_input("Estoque Mínimo", min_value=0, value=int(prod["estoque_minimo"]), step=1)
        ativo = c2.checkbox("Produto Ativo", value=bool(prod["ativo"]))

        b_save, b_del = st.columns([2, 1])
        if b_save.form_submit_button("Salvar Alterações", type="primary", use_container_width=True):
            try:
                cadastros_service.salvar_produto(
                    {
                        "sku": sku, "nome": nome, "categoria": cat, "marca": marca,
                        "preco_custo": custo, "preco_venda": venda,
                        "estoque_minimo": int(est_min), "localizacao_estoque": loc, "ativo": ativo,
                    },
                    usuario_id=usuario_id,
                    produto_id=prod["id"],
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))

        if b_del.form_submit_button("Excluir", use_container_width=True):
            try:
                cadastros_service.excluir_produto(prod["id"])
                st.session_state.pop("selected_produto_id", None)
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


@st.dialog("Ajuste Manual de Inventário")
def _dialog_ajuste_estoque(prod: dict, usuario_id: int) -> None:
    st.write(f"**{prod['sku']} — {prod['nome']}**")
    st.caption(f"Saldo atual em prateleira: **{prod['estoque_atual']} un.**")
    with st.form(f"form_dlg_aj_{prod['id']}"):
        c1, c2 = st.columns([1.8, 1])
        tipo = c1.selectbox(
            "Tipo de Ajuste *",
            ("AJUSTE_POSITIVO", "AJUSTE_NEGATIVO"),
            format_func=lambda t: "Entrada (+ Sobra)" if t == "AJUSTE_POSITIVO" else "Saída (- Perda / Avaria)",
        )
        qtd = c2.number_input("Quantidade *", min_value=1, value=1, step=1)
        motivo = st.text_input("Justificativa obrigatória *", placeholder="Ex.: Contagem física mensal")
        if st.form_submit_button("Confirmar Ajuste", type="primary", use_container_width=True):
            try:
                estoque_service.ajustar_inventario(
                    produto_id=prod["id"],
                    tipo_ajuste=tipo,
                    quantidade=int(qtd),
                    usuario_id=usuario_id,
                    observacao=motivo,
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


@st.dialog("Extrato de Movimentações do Produto", width="large")
def _dialog_extrato_produto(prod: dict) -> None:
    st.write(f"**{prod['sku']} — {prod['nome']}** (Saldo atual: **{prod['estoque_atual']} un.**)")
    movs = estoque_repo.listar_movimentacoes(produto_id=prod["id"], limite=80)
    if not movs:
        st.info("Sem movimentações registradas para este produto.")
        return
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Data": format_datetime(m["data_movimentacao"]),
                    "Tipo": tipo_mov_badge(m["tipo_movimentacao"]),
                    "Origem": f"{m['origem']} #{m['referencia_id']}" if m["referencia_id"] else m["origem"],
                    "Qtd": int(m["quantidade"]),
                    "Antes": int(m["saldo_anterior"]),
                    "Depois": int(m["saldo_posterior"]),
                    "Usuário": m["usuario_nome"],
                }
                for m in movs
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )


def render() -> None:
    usuario = get_current_user()
    pode_gerenciar = usuario["cargo"] in ("ADMIN", "FINANCEIRO")

    render_top_bar(
        "Estoque & Produtos",
        "Gestão de catálogo de peças/produtos, saldos em tempo real, inventário e rastreabilidade",
    )

    t_pos, t_ext = st.tabs(["Produtos & Posição de Estoque", "Extrato Geral de Movimentações"])

    with t_pos:
        # Filtros limpos + botão "+ Novo Produto"
        f1, f2, f3, f4, f5 = st.columns([2.2, 1.3, 1.1, 1.1, 1.2], vertical_alignment="bottom")
        busca = f1.text_input("Buscar SKU, nome, marca ou local", placeholder="Digite para filtrar...")
        cat = f2.selectbox("Categoria", ("TODAS",) + CATEGORIAS_PRODUTO)
        so_crit = f3.checkbox("Críticos/Zerados")
        ver_inat = f4.checkbox("Ver inativos")
        if pode_gerenciar and f5.button("+ Novo Produto", type="primary", use_container_width=True):
            _dialog_novo_produto(usuario["id"])

        itens = estoque_repo.listar_posicao_estoque(
            apenas_ativos=not ver_inat,
            apenas_criticos=so_crit,
            categoria=cat,
            busca=busca,
        )

        # KPIs
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("SKUs Exibidos", len(itens))
        m2.metric("Unidades em Estoque", sum(int(i["estoque_atual"]) for i in itens))
        m3.metric("Em Nível Crítico / Zerado", sum(1 for i in itens if i["status_estoque"] in ("ZERADO", "CRITICO")))
        m4.metric("Capital Imobilizado (CMP)", format_brl(sum(float(i["capital_imobilizado"]) for i in itens)))

        if not itens:
            st.info("Nenhum produto encontrado com os filtros aplicados.")
        else:
            st.markdown(
                '<div class="techerp-selection-hint">Clique em qualquer produto na tabela para editar cadastro, ajustar inventário ou consultar o extrato.</div>',
                unsafe_allow_html=True,
            )
            df = pd.DataFrame(
                [
                    {
                        "SKU": i["sku"],
                        "Produto": i["nome"],
                        "Categoria": i["categoria"],
                        "Local": i["localizacao_estoque"] or "—",
                        "Saldo": int(i["estoque_atual"]),
                        "Mín.": int(i["estoque_minimo"]),
                        "Situação": status_badge(i["status_estoque"]),
                        "Custo (CMP)": float(i["preco_custo"]),
                        "Venda": float(i["preco_venda"]),
                        "Ativo": ativo_badge(bool(i["ativo"])),
                    }
                    for i in itens
                ]
            )
            ev = st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                column_config={
                    "SKU": st.column_config.TextColumn("SKU", width="small"),
                    "Produto": st.column_config.TextColumn("Produto", width="large"),
                    "Categoria": st.column_config.TextColumn("Categoria", width="small"),
                    "Local": st.column_config.TextColumn("Local", width="small"),
                    "Saldo": st.column_config.NumberColumn("Saldo", width="small"),
                    "Mín.": st.column_config.NumberColumn("Mín.", width="small"),
                    "Situação": st.column_config.TextColumn("Situação", width="small"),
                    "Custo (CMP)": st.column_config.NumberColumn("Custo (CMP)", format="R$ %.2f", width="small"),
                    "Venda": st.column_config.NumberColumn("Venda", format="R$ %.2f", width="small"),
                    "Ativo": st.column_config.TextColumn("Status", width="small"),
                },
            )

            # Resolve produto selecionado (via clique na linha ou atalho vindo do Painel Inicial)
            prod_sel = None
            if ev.selection.rows:
                prod_sel = itens[ev.selection.rows[0]]
                st.session_state["selected_produto_id"] = prod_sel["id"]
            elif st.session_state.get("selected_produto_id"):
                pid_state = st.session_state["selected_produto_id"]
                prod_sel = next((i for i in itens if int(i["id"]) == int(pid_state)), None)

            if prod_sel:
                with st.container(border=True):
                    c_info, c_b1, c_b2, c_b3 = st.columns([2.8, 1.2, 1.3, 1.2], vertical_alignment="center")
                    c_info.markdown(
                        f"**{prod_sel['sku']} — {prod_sel['nome']}** &nbsp; {status_badge(prod_sel['status_estoque'])} &nbsp; • &nbsp; Saldo: **{prod_sel['estoque_atual']} un.**"
                    )
                    if pode_gerenciar and c_b1.button("Editar Produto", type="primary", use_container_width=True):
                        prod_full = cadastros_repo.buscar_produto(prod_sel["id"])
                        if prod_full:
                            _dialog_editar_produto(prod_full, usuario["id"])
                    if pode_gerenciar and c_b2.button("Ajustar Inventário", use_container_width=True):
                        _dialog_ajuste_estoque(prod_sel, usuario["id"])
                    if c_b3.button("Ver Extrato", use_container_width=True):
                        _dialog_extrato_produto(prod_sel)

    with t_ext:
        prods = cadastros_repo.listar_produtos()
        p_opts = [(None, "Todos os Produtos")] + [(p["id"], f"{p['sku']} — {p['nome']}") for p in prods]
        e1, e2, e3 = st.columns(3)
        p_id = e1.selectbox("Produto", p_opts, format_func=lambda x: x[1])[0]
        tp = e2.selectbox("Tipo", ("TODOS",) + TIPOS_MOVIMENTACAO_ESTOQUE)
        orig = e3.selectbox("Origem", ("TODAS",) + ORIGENS_ESTOQUE)

        movs = estoque_repo.listar_movimentacoes(produto_id=p_id, tipo_movimentacao=tp, origem=orig, limite=250)
        if not movs:
            st.info("Nenhuma movimentação registrada.")
        else:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Data": format_datetime(m["data_movimentacao"]),
                            "SKU": m["sku"],
                            "Produto": m["produto_nome"],
                            "Tipo": tipo_mov_badge(m["tipo_movimentacao"]),
                            "Origem": f"{m['origem']} #{m['referencia_id']}" if m["referencia_id"] else m["origem"],
                            "Qtd": int(m["quantidade"]),
                            "Saldo": f"{m['saldo_anterior']} → {m['saldo_posterior']}",
                            "Custo": float(m["custo_unitario_momento"]),
                            "Usuário": m["usuario_nome"],
                        }
                        for m in movs
                    ]
                ),
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Data": st.column_config.TextColumn("Data", width="medium"),
                    "SKU": st.column_config.TextColumn("SKU", width="small"),
                    "Produto": st.column_config.TextColumn("Produto", width="large"),
                    "Tipo": st.column_config.TextColumn("Tipo", width="small"),
                    "Origem": st.column_config.TextColumn("Origem", width="medium"),
                    "Qtd": st.column_config.NumberColumn("Qtd", width="small"),
                    "Saldo": st.column_config.TextColumn("Saldo", width="small"),
                    "Custo": st.column_config.NumberColumn("Custo", format="R$ %.2f", width="small"),
                    "Usuário": st.column_config.TextColumn("Usuário", width="small"),
                },
            )
