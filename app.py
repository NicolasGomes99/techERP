"""Entrypoint principal do TechERP — navegação modular com barra lateral limpa e barra superior contrastante."""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="TechERP — Gestão de Assistência Técnica",
    page_icon=":material/memory:",
    layout="wide",
    initial_sidebar_state="expanded",
)

from src.auth import autenticar_usuario, usuario_tem_permissao
from src.ui.components import inject_custom_css
from src.ui.pages import (
    clientes,
    compras,
    estoque,
    financeiro,
    fornecedores,
    inicio,
    ordens_servico,
    servicos,
    usuarios,
    vendas,
)


def main() -> None:
    inject_custom_css()

    try:
        usuario = autenticar_usuario()
    except RuntimeError as exc:
        st.error(f"Erro de configuração do banco de dados: {exc}")
        st.stop()
    except Exception as exc:
        st.error(f"Falha ao conectar ao banco de dados: {exc}")
        st.stop()

    if usuario is None:
        return

    st.session_state["current_user"] = usuario

    nav_groups: dict[str, list[st.Page]] = {}
    pages_map: dict[str, st.Page] = {}

    if usuario_tem_permissao(usuario, "inicio"):
        p_ini = st.Page(inicio.render, title="Início", icon=":material/space_dashboard:", url_path="inicio", default=True)
        nav_groups["Visão Geral"] = [p_ini]
        pages_map["inicio"] = p_ini

    operacao: list[st.Page] = []
    if usuario_tem_permissao(usuario, "ordens_servico"):
        p_os = st.Page(ordens_servico.render, title="Ordens de Serviço", icon=":material/build:", url_path="os")
        operacao.append(p_os)
        pages_map["ordens_servico"] = p_os
    if usuario_tem_permissao(usuario, "vendas"):
        p_vendas = st.Page(vendas.render, title="Vendas & Orçamentos", icon=":material/point_of_sale:", url_path="vendas")
        operacao.append(p_vendas)
        pages_map["vendas"] = p_vendas
    if usuario_tem_permissao(usuario, "compras"):
        p_compras = st.Page(compras.render, title="Compras", icon=":material/shopping_cart:", url_path="compras")
        operacao.append(p_compras)
        pages_map["compras"] = p_compras
    if operacao:
        nav_groups["Operações"] = operacao

    controle: list[st.Page] = []
    if usuario_tem_permissao(usuario, "estoque"):
        p_est = st.Page(estoque.render, title="Estoque & Produtos", icon=":material/inventory_2:", url_path="estoque")
        controle.append(p_est)
        pages_map["estoque"] = p_est
    if usuario_tem_permissao(usuario, "financeiro"):
        p_fin = st.Page(financeiro.render, title="Financeiro", icon=":material/account_balance:", url_path="financeiro")
        controle.append(p_fin)
        pages_map["financeiro"] = p_fin
    if controle:
        nav_groups["Estoque & Financeiro"] = controle

    cadastros_pages: list[st.Page] = []
    if usuario_tem_permissao(usuario, "clientes"):
        p_cli = st.Page(clientes.render, title="Clientes & Equipamentos", icon=":material/groups:", url_path="clientes")
        cadastros_pages.append(p_cli)
        pages_map["clientes"] = p_cli
    if usuario_tem_permissao(usuario, "fornecedores"):
        p_forn = st.Page(fornecedores.render, title="Fornecedores", icon=":material/local_shipping:", url_path="fornecedores")
        cadastros_pages.append(p_forn)
        pages_map["fornecedores"] = p_forn
    if usuario_tem_permissao(usuario, "servicos"):
        p_srv = st.Page(servicos.render, title="Serviços Técnicos", icon=":material/handyman:", url_path="servicos")
        cadastros_pages.append(p_srv)
        pages_map["servicos"] = p_srv
    if cadastros_pages:
        nav_groups["Cadastros"] = cadastros_pages

    if usuario_tem_permissao(usuario, "usuarios"):
        p_usr = st.Page(usuarios.render, title="Usuários & Permissões", icon=":material/admin_panel_settings:", url_path="usuarios")
        nav_groups["Administração"] = [p_usr]
        pages_map["usuarios"] = p_usr

    st.session_state["_nav_pages"] = pages_map

    pg = st.navigation(nav_groups)
    pg.run()


if __name__ == "__main__":
    main()
