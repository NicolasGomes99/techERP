"""Cadastro de Fornecedores — tabela limpa com seleção por linha e modais."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.domain.enums import ESTADOS_BR
from src.domain.validators import BusinessRuleError
from src.repositories import cadastros_repo
from src.services import cadastros_service
from src.ui.components import ativo_badge, get_current_user, render_top_bar


@st.dialog("Novo Fornecedor", width="large")
def _dialog_novo_fornecedor() -> None:
    with st.form("form_dlg_novo_forn"):
        a1, a2, a3 = st.columns([2, 1.5, 1.5])
        razao = a1.text_input("Razão Social *")
        fant = a2.text_input("Nome Fantasia")
        cnpj = a3.text_input("CNPJ (14 dígitos) *")
        b1, b2, b3 = st.columns(3)
        tel = b1.text_input("Telefone")
        email = b2.text_input("E-mail")
        prazo = b3.number_input("Prazo Entrega (dias)", min_value=0, value=7, step=1)
        c1, c2, c3 = st.columns([1.4, 1.4, 0.8])
        bairro = c1.text_input("Bairro")
        cidade = c2.text_input("Cidade", value="Recife")
        uf = c3.selectbox("UF", ESTADOS_BR, index=ESTADOS_BR.index("PE"))
        if st.form_submit_button("Cadastrar Fornecedor", type="primary", use_container_width=True):
            try:
                cadastros_service.salvar_fornecedor(
                    {
                        "razao_social": razao, "nome_fantasia": fant, "cnpj": cnpj,
                        "telefone": tel, "email": email, "bairro": bairro, "cidade": cidade,
                        "estado": uf, "prazo_medio_entrega_dias": int(prazo), "ativo": True,
                    }
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


@st.dialog("Editar Fornecedor", width="large")
def _dialog_editar_fornecedor(f: dict) -> None:
    with st.form(f"form_dlg_ed_forn_{f['id']}"):
        a1, a2, a3 = st.columns([2, 1.5, 1.5])
        razao = a1.text_input("Razão Social *", value=f["razao_social"])
        fant = a2.text_input("Nome Fantasia", value=f["nome_fantasia"] or "")
        cnpj = a3.text_input("CNPJ *", value=f["cnpj"])
        b1, b2, b3 = st.columns(3)
        tel = b1.text_input("Telefone", value=f["telefone"] or "")
        email = b2.text_input("E-mail", value=f["email"] or "")
        prazo = b3.number_input("Prazo Entrega (dias)", min_value=0, value=int(f["prazo_medio_entrega_dias"]), step=1)
        c1, c2, c3 = st.columns([1.4, 1.4, 0.8])
        bairro = c1.text_input("Bairro", value=f["bairro"] or "")
        cidade = c2.text_input("Cidade", value=f["cidade"] or "")
        uf_val = f["estado"] if f["estado"] in ESTADOS_BR else "PE"
        uf = c3.selectbox("UF", ESTADOS_BR, index=ESTADOS_BR.index(uf_val))
        ativo = st.checkbox("Fornecedor Ativo", value=bool(f["ativo"]))
        b_save, b_del = st.columns([2, 1])
        if b_save.form_submit_button("Salvar Alterações", type="primary", use_container_width=True):
            try:
                cadastros_service.salvar_fornecedor(
                    {
                        "razao_social": razao, "nome_fantasia": fant, "cnpj": cnpj,
                        "telefone": tel, "email": email, "bairro": bairro, "cidade": cidade,
                        "estado": uf, "prazo_medio_entrega_dias": int(prazo), "ativo": ativo,
                    },
                    fornecedor_id=f["id"],
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))
        if b_del.form_submit_button("Excluir", use_container_width=True):
            try:
                cadastros_service.excluir_fornecedor(f["id"])
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


def render() -> None:
    usuario = get_current_user()
    pode_editar = usuario["cargo"] in ("ADMIN", "FINANCEIRO")

    render_top_bar(
        "Fornecedores",
        "Distribuidoras de hardware, peças de reposição e prazos médios de entrega",
    )

    f1, f2, f3 = st.columns([3, 1.2, 1.3], vertical_alignment="bottom")
    busca = f1.text_input("Buscar por razão social, fantasia ou CNPJ", placeholder="Digite para filtrar...")
    so_ativos = f2.checkbox("Somente ativos", value=True)
    if pode_editar and f3.button("+ Novo Fornecedor", type="primary", use_container_width=True):
        _dialog_novo_fornecedor()

    forns = cadastros_repo.listar_fornecedores(apenas_ativos=so_ativos, busca=busca)
    if not forns:
        st.info("Nenhum fornecedor encontrado.")
        return

    st.markdown('<div class="techerp-selection-hint">Clique em um fornecedor para editar seus dados cadastrais.</div>', unsafe_allow_html=True)

    df = pd.DataFrame(
        [
            {
                "Fantasia / Razão": f["nome_fantasia"] or f["razao_social"],
                "Razão Social": f["razao_social"],
                "CNPJ": f["cnpj"],
                "Telefone": f["telefone"] or "—",
                "Cidade/UF": f"{f['cidade'] or '—'}/{f['estado'] or 'PE'}",
                "Prazo": f"{f['prazo_medio_entrega_dias']}d",
                "Status": ativo_badge(bool(f["ativo"])),
            }
            for f in forns
        ]
    )
    ev = st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "Fantasia / Razão": st.column_config.TextColumn("Fornecedor", width="medium"),
            "Razão Social": st.column_config.TextColumn("Razão Social", width="large"),
            "CNPJ": st.column_config.TextColumn("CNPJ", width="medium"),
            "Telefone": st.column_config.TextColumn("Telefone", width="small"),
            "Cidade/UF": st.column_config.TextColumn("Cidade/UF", width="small"),
            "Prazo": st.column_config.TextColumn("Prazo", width="small"),
            "Status": st.column_config.TextColumn("Status", width="small"),
        },
    )

    if ev.selection.rows and pode_editar:
        f_sel = forns[ev.selection.rows[0]]
        with st.container(border=True):
            c1, c2 = st.columns([4, 1.3], vertical_alignment="center")
            c1.write(f"**{f_sel['razao_social']}** ({f_sel['cnpj']}) • {f_sel['email'] or 'sem e-mail'}")
            if c2.button("Editar Fornecedor", type="primary", use_container_width=True):
                _dialog_editar_fornecedor(f_sel)
