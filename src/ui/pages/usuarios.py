"""Gestão de Usuários e Permissões (RBAC) — tabela compacta com edição em modal."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.domain.enums import CARGOS, LABELS_CARGO
from src.domain.validators import BusinessRuleError
from src.repositories import usuarios_repo
from src.services import cadastros_service
from src.ui.components import ativo_badge, get_current_user, render_top_bar
from src.utils.formatters import format_datetime


@st.dialog("Autorizar Nova Conta Google")
def _dialog_novo_usuario() -> None:
    with st.form("form_dlg_novo_user"):
        email = st.text_input("E-mail Google *", placeholder="usuario@ufape.edu.br")
        nome = st.text_input("Nome Completo *")
        cargo = st.selectbox("Perfil de Acesso *", CARGOS, format_func=lambda c: f"{LABELS_CARGO[c]} ({c})")
        if st.form_submit_button("Autorizar Usuário", type="primary", use_container_width=True):
            try:
                cadastros_service.criar_usuario(email=email, nome=nome, cargo=cargo, ativo=True)
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


@st.dialog("Editar Usuário & Permissões")
def _dialog_editar_usuario(u: dict, usuario_logado_id: int) -> None:
    st.caption(f"Conta Google: **{u['email']}**")
    with st.form(f"form_dlg_ed_user_{u['id']}"):
        nome = st.text_input("Nome Completo *", value=u["nome"])
        cargo = st.selectbox("Perfil de Acesso *", CARGOS, index=CARGOS.index(u["cargo"]), format_func=lambda c: f"{LABELS_CARGO[c]} ({c})")
        ativo = st.checkbox("Conta Ativa", value=bool(u["ativo"]))
        if st.form_submit_button("Salvar Alterações", type="primary", use_container_width=True):
            try:
                cadastros_service.atualizar_usuario(
                    usuario_id=u["id"],
                    nome=nome,
                    cargo=cargo,
                    ativo=ativo,
                    usuario_logado_id=usuario_logado_id,
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


def render() -> None:
    usuario = get_current_user()
    if usuario["cargo"] != "ADMIN":
        st.error("Acesso restrito a Administradores.")
        return

    render_top_bar(
        "Usuários & Permissões",
        "Controle de acesso corporativo por conta Google pré-autorizada e perfis RBAC",
    )

    h1, h2 = st.columns([4.2, 1.3], vertical_alignment="center")
    h1.markdown('<div class="techerp-selection-hint">Clique em um usuário na tabela para editar perfil ou ativar/inativar acesso.</div>', unsafe_allow_html=True)
    if h2.button("+ Novo Usuário", type="primary", use_container_width=True):
        _dialog_novo_usuario()

    usuarios = usuarios_repo.listar_usuarios()
    df = pd.DataFrame(
        [
            {
                "Nome": u["nome"],
                "E-mail Google": u["email"],
                "Perfil": LABELS_CARGO.get(u["cargo"], u["cargo"]),
                "Status": ativo_badge(bool(u["ativo"])),
                "Último Acesso": format_datetime(u["ultimo_acesso"]),
            }
            for u in usuarios
        ]
    )
    ev = st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "Nome": st.column_config.TextColumn("Nome", width="medium"),
            "E-mail Google": st.column_config.TextColumn("E-mail Google", width="large"),
            "Perfil": st.column_config.TextColumn("Perfil", width="medium"),
            "Status": st.column_config.TextColumn("Status", width="small"),
            "Último Acesso": st.column_config.TextColumn("Último Acesso", width="small"),
        },
    )

    if ev.selection.rows:
        u_sel = usuarios[ev.selection.rows[0]]
        with st.container(border=True):
            c1, c2 = st.columns([4, 1.3], vertical_alignment="center")
            c1.write(f"**{u_sel['nome']}** ({u_sel['email']}) • {LABELS_CARGO.get(u_sel['cargo'], u_sel['cargo'])}")
            if c2.button("Editar Usuário", type="primary", use_container_width=True):
                _dialog_editar_usuario(u_sel, usuario["id"])

    with st.expander("Matriz de Permissões por Perfil (RBAC)", expanded=False):
        st.markdown(
            """
            - **Administrador:** Acesso total a todos os módulos, cadastros e gestão de usuários.
            - **Técnico de Bancada:** Painel Operacional, Ordens de Serviço, consulta de Estoque, Clientes/Equipamentos e consulta de Serviços.
            - **Vendedor / Balcão:** Painel Operacional, Vendas & Orçamentos, abertura/consulta de OS, consulta de Estoque e Clientes/Equipamentos.
            - **Financeiro / Compras:** Painel Operacional, Financeiro completo (baixas, conciliação e despesas), Compras, Estoque & Produtos, Fornecedores e consulta de Vendas/OS.
            """
        )
