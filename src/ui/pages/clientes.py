"""Cadastro de Clientes & Equipamentos — clique no cliente para editar ou gerenciar seus equipamentos."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.domain.enums import ESTADOS_BR, ORIGENS_CAPTACAO, TIPOS_CLIENTE, TIPOS_EQUIPAMENTO
from src.domain.validators import BusinessRuleError
from src.repositories import cadastros_repo
from src.services import cadastros_service
from src.ui.components import ativo_badge, get_current_user, render_top_bar


@st.dialog("Novo Cliente", width="large")
def _dialog_novo_cliente() -> None:
    with st.form("form_dlg_novo_cli"):
        a1, a2, a3 = st.columns([2.2, 0.8, 1.5])
        nome = a1.text_input("Nome / Razão Social *")
        tipo = a2.selectbox("Tipo *", TIPOS_CLIENTE)
        doc = a3.text_input("CPF ou CNPJ *")
        b1, b2, b3 = st.columns(3)
        tel = b1.text_input("Telefone / WhatsApp *")
        email = b2.text_input("E-mail")
        origem = b3.selectbox("Origem de Captação *", ORIGENS_CAPTACAO)
        d1, d2, d3, d4 = st.columns([2.2, 1.3, 1.3, 0.7])
        end = d1.text_input("Endereço")
        bairro = d2.text_input("Bairro")
        cidade = d3.text_input("Cidade", value="Garanhuns")
        uf = d4.selectbox("UF", ESTADOS_BR, index=ESTADOS_BR.index("PE"))
        if st.form_submit_button("Cadastrar Cliente", type="primary", use_container_width=True):
            try:
                cli = cadastros_service.salvar_cliente(
                    {
                        "nome": nome, "tipo_cliente": tipo, "cpf_cnpj": doc, "telefone": tel,
                        "email": email, "endereco": end, "bairro": bairro, "cidade": cidade,
                        "estado": uf, "origem_captacao": origem, "ativo": True,
                    }
                )
                st.session_state["selected_cliente_id"] = cli["id"]
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


@st.dialog("Editar Cliente", width="large")
def _dialog_editar_cliente(c: dict) -> None:
    with st.form(f"form_dlg_ed_cli_{c['id']}"):
        a1, a2, a3 = st.columns([2.2, 0.8, 1.5])
        nome = a1.text_input("Nome *", value=c["nome"])
        tipo = a2.selectbox("Tipo *", TIPOS_CLIENTE, index=TIPOS_CLIENTE.index(c["tipo_cliente"]))
        doc = a3.text_input("CPF/CNPJ *", value=c["cpf_cnpj"])
        b1, b2, b3 = st.columns(3)
        tel = b1.text_input("Telefone *", value=c["telefone"])
        email = b2.text_input("E-mail", value=c["email"] or "")
        origem = b3.selectbox("Origem *", ORIGENS_CAPTACAO, index=ORIGENS_CAPTACAO.index(c["origem_captacao"]))
        d1, d2, d3, d4 = st.columns([2.2, 1.3, 1.3, 0.7])
        end = d1.text_input("Endereço", value=c["endereco"] or "")
        bairro = d2.text_input("Bairro", value=c["bairro"] or "")
        cidade = d3.text_input("Cidade", value=c["cidade"] or "")
        uf_val = c["estado"] if c["estado"] in ESTADOS_BR else "PE"
        uf = d4.selectbox("UF", ESTADOS_BR, index=ESTADOS_BR.index(uf_val))
        ativo = st.checkbox("Cadastro Ativo", value=bool(c["ativo"]))

        b_save, b_del = st.columns([2, 1])
        if b_save.form_submit_button("Salvar Alterações", type="primary", use_container_width=True):
            try:
                cadastros_service.salvar_cliente(
                    {
                        "nome": nome, "tipo_cliente": tipo, "cpf_cnpj": doc, "telefone": tel,
                        "email": email, "endereco": end, "bairro": bairro, "cidade": cidade,
                        "estado": uf, "origem_captacao": origem, "ativo": ativo,
                    },
                    cliente_id=c["id"],
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))
        if b_del.form_submit_button("Excluir", use_container_width=True):
            try:
                cadastros_service.excluir_cliente(c["id"])
                st.session_state.pop("selected_cliente_id", None)
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


@st.dialog("Novo Equipamento do Cliente")
def _dialog_novo_equipamento(cliente: dict) -> None:
    st.caption(f"Proprietário: **{cliente['nome']}**")
    with st.form(f"form_dlg_novo_eq_{cliente['id']}"):
        tipo = st.selectbox("Tipo de Equipamento *", TIPOS_EQUIPAMENTO)
        c1, c2 = st.columns(2)
        marca = c1.text_input("Marca *", placeholder="Dell, Apple, Lenovo...")
        modelo = c2.text_input("Modelo *", placeholder="Inspiron 15 3520")
        ns = st.text_input("Número de Série")
        esp = st.text_area("Especificações Técnicas", placeholder="Processador, RAM, armazenamento...")
        if st.form_submit_button("Cadastrar Equipamento", type="primary", use_container_width=True):
            try:
                cadastros_service.salvar_equipamento(
                    {
                        "cliente_id": cliente["id"], "tipo_equipamento": tipo, "marca": marca,
                        "modelo": modelo, "numero_serie": ns, "especificacoes": esp, "ativo": True,
                    }
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


@st.dialog("Editar Equipamento")
def _dialog_editar_equipamento(eq: dict) -> None:
    with st.form(f"form_dlg_ed_eq_{eq['id']}"):
        tipo = st.selectbox("Tipo *", TIPOS_EQUIPAMENTO, index=TIPOS_EQUIPAMENTO.index(eq["tipo_equipamento"]))
        c1, c2 = st.columns(2)
        marca = c1.text_input("Marca *", value=eq["marca"])
        modelo = c2.text_input("Modelo *", value=eq["modelo"])
        ns = st.text_input("Nº Série", value=eq["numero_serie"] or "")
        esp = st.text_area("Especificações", value=eq["especificacoes"] or "")
        ativo = st.checkbox("Ativo", value=bool(eq["ativo"]))
        b_save, b_del = st.columns([2, 1])
        if b_save.form_submit_button("Salvar Alterações", type="primary", use_container_width=True):
            try:
                cadastros_service.salvar_equipamento(
                    {
                        "cliente_id": eq["cliente_id"], "tipo_equipamento": tipo, "marca": marca,
                        "modelo": modelo, "numero_serie": ns, "especificacoes": esp, "ativo": ativo,
                    },
                    equip_id=eq["id"],
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))
        if b_del.form_submit_button("Excluir", use_container_width=True):
            try:
                cadastros_service.excluir_equipamento(eq["id"])
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


def render() -> None:
    usuario = get_current_user()
    pode_editar = usuario["cargo"] in ("ADMIN", "TECNICO", "VENDEDOR")

    render_top_bar(
        "Clientes & Equipamentos",
        "Base de clientes PF/PJ e equipamentos vinculados para histórico de manutenção",
    )

    f1, f2, f3 = st.columns([3, 1.2, 1.3], vertical_alignment="bottom")
    busca = f1.text_input("Buscar por nome, CPF/CNPJ, bairro ou cidade", placeholder="Digite para filtrar...")
    so_ativos = f2.checkbox("Somente ativos", value=True)
    if pode_editar and f3.button("+ Novo Cliente", type="primary", use_container_width=True):
        _dialog_novo_cliente()

    clientes = cadastros_repo.listar_clientes(apenas_ativos=so_ativos, busca=busca)
    if not clientes:
        st.info("Nenhum cliente encontrado.")
        return

    st.markdown('<div class="techerp-selection-hint">Clique em um cliente para editar seus dados ou gerenciar seus equipamentos vinculados.</div>', unsafe_allow_html=True)

    df = pd.DataFrame(
        [
            {
                "Nome": c["nome"],
                "Tipo": c["tipo_cliente"],
                "CPF/CNPJ": c["cpf_cnpj"],
                "Telefone": c["telefone"],
                "Bairro / Cidade": f"{c['bairro'] or '—'}, {c['cidade'] or '—'}/{c['estado'] or 'PE'}",
                "Origem": c["origem_captacao"],
                "Status": ativo_badge(bool(c["ativo"])),
            }
            for c in clientes
        ]
    )
    ev = st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "Nome": st.column_config.TextColumn("Nome", width="large"),
            "Tipo": st.column_config.TextColumn("Tipo", width="small"),
            "CPF/CNPJ": st.column_config.TextColumn("CPF/CNPJ", width="medium"),
            "Telefone": st.column_config.TextColumn("Telefone", width="small"),
            "Bairro / Cidade": st.column_config.TextColumn("Localização", width="medium"),
            "Origem": st.column_config.TextColumn("Origem", width="small"),
            "Status": st.column_config.TextColumn("Status", width="small"),
        },
    )

    cli_sel = None
    if ev.selection.rows:
        cli_sel = clientes[ev.selection.rows[0]]
        st.session_state["selected_cliente_id"] = cli_sel["id"]
    elif st.session_state.get("selected_cliente_id"):
        cid_s = st.session_state["selected_cliente_id"]
        cli_sel = next((c for c in clientes if int(c["id"]) == int(cid_s)), None)

    if cli_sel:
        with st.container(border=True):
            h1, h2, h3 = st.columns([3.2, 1.3, 1.5], vertical_alignment="center")
            h1.markdown(f"**{cli_sel['nome']}** &nbsp; ({cli_sel['cpf_cnpj']}) &nbsp; • &nbsp; {cli_sel['telefone']}")
            if pode_editar and h2.button("Editar Cliente", use_container_width=True):
                _dialog_editar_cliente(cli_sel)
            if pode_editar and h3.button("+ Novo Equipamento", type="primary", use_container_width=True):
                _dialog_novo_equipamento(cli_sel)

            equips = cadastros_repo.listar_equipamentos(cliente_id=cli_sel["id"])
            if equips:
                st.caption("Equipamentos deste cliente (clique em uma linha para editar):")
                ev_eq = st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Tipo": e["tipo_equipamento"],
                                "Marca": e["marca"],
                                "Modelo": e["modelo"],
                                "Nº Série": e["numero_serie"] or "—",
                                "Especificações": e["especificacoes"] or "—",
                                "Status": ativo_badge(bool(e["ativo"])),
                            }
                            for e in equips
                        ]
                    ),
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    column_config={
                        "Tipo": st.column_config.TextColumn("Tipo", width="small"),
                        "Marca": st.column_config.TextColumn("Marca", width="small"),
                        "Modelo": st.column_config.TextColumn("Modelo", width="medium"),
                        "Nº Série": st.column_config.TextColumn("Nº Série", width="small"),
                        "Especificações": st.column_config.TextColumn("Especificações", width="large"),
                        "Status": st.column_config.TextColumn("Status", width="small"),
                    },
                )
                if ev_eq.selection.rows and pode_editar:
                    eq_sel = equips[ev_eq.selection.rows[0]]
                    if st.button(f"Editar {eq_sel['marca']} {eq_sel['modelo']}", key=f"btn_ed_eq_{eq_sel['id']}"):
                        _dialog_editar_equipamento(eq_sel)
            else:
                st.info("Este cliente ainda não possui equipamentos cadastrados.")
