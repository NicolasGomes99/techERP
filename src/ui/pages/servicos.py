"""Catálogo de Serviços Técnicos — tabela estilizada com seleção por linha e modais."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.domain.enums import CATEGORIAS_SERVICO
from src.domain.validators import BusinessRuleError
from src.repositories import cadastros_repo
from src.services import cadastros_service
from src.ui.components import ativo_badge, get_current_user, render_top_bar


@st.dialog("Novo Serviço Técnico", width="large")
def _dialog_novo_servico() -> None:
    with st.form("form_dlg_novo_srv"):
        a1, a2, a3 = st.columns([1.2, 2.3, 1.5])
        cod = a1.text_input("Código *", placeholder="SRV-FORM")
        nome = a2.text_input("Nome do Serviço *")
        cat = a3.selectbox("Categoria *", CATEGORIAS_SERVICO)
        b1, b2, b3 = st.columns(3)
        val = b1.number_input("Valor Base (R$) *", min_value=0.0, value=120.0, step=10.0)
        hrs = b2.number_input("Tempo Estimado (h) *", min_value=0.25, value=1.5, step=0.25)
        gar = b3.number_input("Garantia (dias) *", min_value=0, value=90, step=15)
        desc = st.text_area("Descrição Técnica")
        if st.form_submit_button("Cadastrar Serviço", type="primary", use_container_width=True):
            try:
                cadastros_service.salvar_servico(
                    {
                        "codigo": cod, "nome": nome, "categoria_servico": cat, "descricao": desc,
                        "valor_base": val, "tempo_estimado_horas": hrs, "garantia_dias": int(gar), "ativo": True,
                    }
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


@st.dialog("Editar Serviço Técnico", width="large")
def _dialog_editar_servico(s: dict) -> None:
    with st.form(f"form_dlg_ed_srv_{s['id']}"):
        a1, a2, a3 = st.columns([1.2, 2.3, 1.5])
        cod = a1.text_input("Código *", value=s["codigo"])
        nome = a2.text_input("Nome *", value=s["nome"])
        cat = a3.selectbox("Categoria *", CATEGORIAS_SERVICO, index=CATEGORIAS_SERVICO.index(s["categoria_servico"]))
        b1, b2, b3 = st.columns(3)
        val = b1.number_input("Valor Base (R$) *", min_value=0.0, value=float(s["valor_base"]), step=10.0)
        hrs = b2.number_input("Tempo Estimado (h) *", min_value=0.25, value=float(s["tempo_estimado_horas"]), step=0.25)
        gar = b3.number_input("Garantia (dias) *", min_value=0, value=int(s["garantia_dias"]), step=15)
        desc = st.text_area("Descrição", value=s["descricao"] or "")
        ativo = st.checkbox("Serviço Ativo", value=bool(s["ativo"]))
        b_save, b_del = st.columns([2, 1])
        if b_save.form_submit_button("Salvar Alterações", type="primary", use_container_width=True):
            try:
                cadastros_service.salvar_servico(
                    {
                        "codigo": cod, "nome": nome, "categoria_servico": cat, "descricao": desc,
                        "valor_base": val, "tempo_estimado_horas": hrs, "garantia_dias": int(gar), "ativo": ativo,
                    },
                    servico_id=s["id"],
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))
        if b_del.form_submit_button("Excluir", use_container_width=True):
            try:
                cadastros_service.excluir_servico(s["id"])
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


def render() -> None:
    usuario = get_current_user()
    pode_editar = usuario["cargo"] == "ADMIN"

    render_top_bar(
        "Serviços Técnicos",
        "Catálogo de mão de obra, tempo padrão estimado e prazos de garantia aplicados às OS",
    )

    f1, f2, f3 = st.columns([3, 1.2, 1.3], vertical_alignment="bottom")
    busca = f1.text_input("Buscar por código, nome ou categoria", placeholder="Digite para filtrar...")
    so_ativos = f2.checkbox("Somente ativos", value=True)
    if pode_editar and f3.button("+ Novo Serviço", type="primary", use_container_width=True):
        _dialog_novo_servico()

    srvs = cadastros_repo.listar_servicos(apenas_ativos=so_ativos, busca=busca)
    if not srvs:
        st.info("Nenhum serviço técnico encontrado.")
        return

    st.markdown('<div class="techerp-selection-hint">Clique em um serviço para editar valor base, tempo estimado ou garantia.</div>', unsafe_allow_html=True)

    df = pd.DataFrame(
        [
            {
                "Código": s["codigo"],
                "Serviço": s["nome"],
                "Categoria": s["categoria_servico"],
                "Valor Base": float(s["valor_base"]),
                "Tempo": f"{float(s['tempo_estimado_horas']):.1f}h",
                "Garantia": f"{s['garantia_dias']}d",
                "Status": ativo_badge(bool(s["ativo"])),
            }
            for s in srvs
        ]
    )
    ev = st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "Código": st.column_config.TextColumn("Código", width="small"),
            "Serviço": st.column_config.TextColumn("Serviço", width="large"),
            "Categoria": st.column_config.TextColumn("Categoria", width="medium"),
            "Valor Base": st.column_config.NumberColumn("Valor Base", format="R$ %.2f", width="small"),
            "Tempo": st.column_config.TextColumn("Tempo", width="small"),
            "Garantia": st.column_config.TextColumn("Garantia", width="small"),
            "Status": st.column_config.TextColumn("Status", width="small"),
        },
    )

    if ev.selection.rows and pode_editar:
        s_sel = srvs[ev.selection.rows[0]]
        with st.container(border=True):
            c1, c2 = st.columns([4, 1.3], vertical_alignment="center")
            c1.write(f"**{s_sel['codigo']} — {s_sel['nome']}**")
            if c2.button("Editar Serviço", type="primary", use_container_width=True):
                _dialog_editar_servico(s_sel)
