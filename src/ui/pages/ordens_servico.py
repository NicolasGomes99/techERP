"""Módulo Operacional — Ordens de Serviço com sub-visão focada, seleção direta na linha e modal de abertura."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pandas as pd
import streamlit as st

from src.domain.enums import (
    CATEGORIAS_DEFEITO,
    FORMAS_PAGAMENTO_VENDA,
    OS_TRANSICOES_VALIDAS,
    PRIORIDADES_OS,
    STATUS_OS,
)
from src.domain.validators import BusinessRuleError
from src.repositories import cadastros_repo, os_repo, usuarios_repo
from src.services import os_service
from src.ui.components import (
    get_current_user,
    navigate_to,
    prioridade_badge,
    render_top_bar,
    sim_nao_badge,
    status_badge,
)
from src.utils.formatters import format_brl, format_date, format_datetime, format_status
from src.utils.pdf_generator import gerar_comprovante_os_pdf


@st.dialog("Abrir Nova Ordem de Serviço", width="large")
def _dialog_nova_os() -> None:
    clientes = cadastros_repo.listar_clientes(apenas_ativos=True)
    tecnicos = usuarios_repo.listar_tecnicos()
    if not clientes or not tecnicos:
        st.warning("Cadastre ao menos um cliente e um técnico ativos antes de abrir uma OS.")
        return

    cli_map = {c["id"]: f"{c['nome']} ({c['cpf_cnpj']})" for c in clientes}
    cliente_id = st.selectbox("Cliente *", list(cli_map.keys()), format_func=lambda i: cli_map[i], key="dlg_os_cli")

    equips = cadastros_repo.listar_equipamentos(cliente_id=cliente_id, apenas_ativos=True)
    if not equips:
        st.warning("Este cliente não possui equipamentos cadastrados.")
        if st.button("Ir para Clientes & Equipamentos →", type="primary"):
            navigate_to("clientes", selected_cliente_id=cliente_id)
        return

    is_garantia = st.checkbox("Atendimento em garantia?", key="dlg_os_gar")
    os_origem_id = None
    if is_garantia:
        anteriores = [
            o for o in os_repo.listar_os(limite=200)
            if int(o["cliente_id"]) == int(cliente_id) and o["status"] in ("CONCLUIDA", "ENTREGUE")
        ]
        if anteriores:
            opts = [(None, "Sem vínculo específico")] + [
                (o["id"], f"OS #{o['id']} — {o['marca']} {o['modelo']} ({format_date(o['data_conclusao_reparo'])})")
                for o in anteriores
            ]
            os_origem_id = st.selectbox("OS de Origem da Garantia", opts, format_func=lambda x: x[1])[0]

    with st.form("form_dlg_nova_os"):
        c1, c2 = st.columns(2)
        eq_map = {e["id"]: f"{e['tipo_equipamento']} — {e['marca']} {e['modelo']}" for e in equips}
        equip_id = c1.selectbox("Equipamento *", list(eq_map.keys()), format_func=lambda i: eq_map[i])
        tec_map = {t["id"]: t["nome"] for t in tecnicos}
        tec_id = c2.selectbox("Técnico Responsável *", list(tec_map.keys()), format_func=lambda i: tec_map[i])

        c3, c4, c5 = st.columns(3)
        prio = c3.selectbox("Prioridade", PRIORIDADES_OS, index=1)
        cat_def = c4.selectbox("Categoria do Defeito", CATEGORIAS_DEFEITO)
        prazo = c5.date_input("Previsão de Entrega *", value=date.today() + timedelta(days=3))

        defeito = st.text_area("Defeito Relatado *", placeholder="Descreva os sintomas relatados pelo cliente...")
        if st.form_submit_button("Confirmar Abertura de OS", type="primary", use_container_width=True):
            try:
                nova = os_service.abrir_os(
                    cliente_id=cliente_id,
                    equipamento_id=equip_id,
                    tecnico_id=tec_id,
                    prioridade=prio,
                    categoria_defeito=cat_def,
                    defeito_relatado=defeito,
                    data_prevista_entrega=prazo,
                    is_garantia=is_garantia,
                    os_origem_garantia_id=os_origem_id,
                )
                st.session_state["selected_os_id"] = nova["id"]
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


def _render_detalhe_os(os_id: int, usuario: dict) -> None:
    os_data = os_repo.buscar_os(os_id)
    if not os_data:
        st.session_state.pop("selected_os_id", None)
        st.rerun()
        return

    pecas = os_repo.listar_pecas_os(os_id)
    servicos = os_repo.listar_servicos_os(os_id)
    tecnicos = usuarios_repo.listar_tecnicos()
    pode_editar = usuario["cargo"] in ("ADMIN", "TECNICO")

    # Barra superior da sub-tela de detalhe da OS
    b_back, b_title, b_pdf = st.columns([1.2, 3.6, 1.5], vertical_alignment="center")
    if b_back.button("← Voltar à Lista", use_container_width=True):
        st.session_state.pop("selected_os_id", None)
        st.rerun()

    b_title.markdown(
        f"### OS #{os_id} &nbsp; {status_badge(os_data['status'])} &nbsp; "
        f"<span style='font-size:0.9rem; color:#64748B;'>{os_data['cliente_nome']} — {os_data['marca']} {os_data['modelo']}</span>",
        unsafe_allow_html=True,
    )
    pdf_bytes = gerar_comprovante_os_pdf(os_data, pecas, servicos)
    b_pdf.download_button(
        "Comprovante PDF",
        data=pdf_bytes,
        file_name=f"OS_{os_id}_TechERP.pdf",
        mime="application/pdf",
        use_container_width=True,
        icon=":material/picture_as_pdf:",
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Peças", format_brl(os_data["valor_pecas"]))
    k2.metric("Serviços", format_brl(os_data["valor_servicos"]))
    k3.metric("Desconto", format_brl(os_data["desconto"]))
    k4.metric("Total Líquido", format_brl(os_data["valor_total"]))

    if os_data["is_garantia"]:
        st.info(f"Atendimento em **GARANTIA** (OS de origem: #{os_data['os_origem_garantia_id'] or 'não vinculada'}).")

    with st.container(border=True):
        t_dados, t_pecas, t_servs, t_status = st.tabs(
            ["Diagnóstico & Prazos", f"Peças ({len(pecas)})", f"Serviços ({len(servicos)})", "Avançar Status / Faturar"]
        )

        with t_dados:
            c_l, c_r = st.columns(2)
            c_l.write(f"**Cliente:** {os_data['cliente_nome']} ({os_data['cliente_telefone']})")
            c_l.write(f"**Equipamento:** {os_data['tipo_equipamento']} — {os_data['marca']} {os_data['modelo']} (S/N: {os_data['numero_serie'] or '—'})")
            c_r.write(f"**Técnico:** {os_data['tecnico_nome']} | **Prioridade:** {prioridade_badge(os_data['prioridade'])}")
            c_r.write(f"**Abertura:** {format_datetime(os_data['data_abertura'])} | **Previsão:** {format_date(os_data['data_prevista_entrega'])}")
            st.write(f"**Defeito Relatado:** {os_data['defeito_relatado']}")
            if os_data.get("motivo_rejeicao_cancelamento"):
                st.warning(f"Motivo de rejeição/cancelamento: {os_data['motivo_rejeicao_cancelamento']}")

            encerrada = os_data["status"] in ("ENTREGUE", "REJEITADA", "CANCELADA")
            if pode_editar and not encerrada:
                st.divider()
                with st.form(f"form_os_diag_{os_id}"):
                    f1, f2, f3 = st.columns(3)
                    nova_prio = f1.selectbox("Prioridade", PRIORIDADES_OS, index=PRIORIDADES_OS.index(os_data["prioridade"]))
                    novo_prazo = f2.date_input("Previsão de Entrega", value=os_data["data_prevista_entrega"])
                    novo_desc = f3.number_input("Desconto (R$)", min_value=0.0, value=float(os_data["desconto"]), step=5.0)
                    diag = st.text_area("Diagnóstico Técnico", value=os_data.get("diagnostico_tecnico") or "")
                    sol = st.text_area("Solução Aplicada", value=os_data.get("solucao_aplicada") or "")
                    if st.form_submit_button("Salvar Alterações", type="primary"):
                        try:
                            os_service.atualizar_dados_tecnicos_os(
                                os_id=os_id,
                                diagnostico_tecnico=diag,
                                solucao_aplicada=sol,
                                desconto=Decimal(str(novo_desc)),
                                prioridade=nova_prio,
                                data_prevista_entrega=novo_prazo,
                            )
                            st.success("Dados da OS salvos!")
                            st.rerun()
                        except BusinessRuleError as exc:
                            st.error(str(exc))

        with t_pecas:
            pode_itens = pode_editar and os_data["status"] not in ("CONCLUIDA", "ENTREGUE", "REJEITADA", "CANCELADA")
            if os_data["pecas_baixadas"]:
                st.caption("As peças desta OS já estão baixadas no estoque. Inclusões ou remoções ajustam o estoque automaticamente.")
            if pecas:
                for p in pecas:
                    c1, c2, c3, c4 = st.columns([3.5, 1, 1.3, 1], vertical_alignment="center")
                    c1.write(f"**{p['sku']}** — {p['produto_nome']} *(saldo: {p['estoque_atual']})*")
                    c2.write(f"Qtd: **{p['quantidade']}**")
                    c3.write(f"**{format_brl(p['subtotal'])}**")
                    if pode_itens and c4.button("Remover", key=f"rm_p_{p['id']}", use_container_width=True):
                        try:
                            os_service.remover_peca_os(os_id=os_id, os_peca_id=p["id"], usuario_id=usuario["id"])
                            st.rerun()
                        except BusinessRuleError as exc:
                            st.error(str(exc))
            else:
                st.info("Nenhuma peça vinculada a esta OS.")

            if pode_itens:
                st.divider()
                prods = cadastros_repo.listar_produtos(apenas_ativos=True)
                if prods:
                    p_map = {p["id"]: p for p in prods}
                    with st.form(f"form_add_p_{os_id}"):
                        a1, a2, a3 = st.columns([3, 1, 1.2])
                        pid = a1.selectbox(
                            "Adicionar Peça do Estoque",
                            list(p_map.keys()),
                            format_func=lambda i: f"{p_map[i]['sku']} — {p_map[i]['nome']} (Saldo: {p_map[i]['estoque_atual']})",
                        )
                        qtd = a2.number_input("Qtd", min_value=1, value=1, step=1)
                        preco_def = 0.0 if os_data["is_garantia"] else float(p_map[pid]["preco_venda"])
                        preco = a3.number_input("Unitário (R$)", min_value=0.0, value=preco_def, step=5.0)
                        if st.form_submit_button("Incluir Peça", type="primary"):
                            try:
                                os_service.adicionar_peca_os(
                                    os_id=os_id,
                                    produto_id=pid,
                                    quantidade=int(qtd),
                                    usuario_id=usuario["id"],
                                    preco_unitario=Decimal(str(preco)),
                                )
                                st.rerun()
                            except BusinessRuleError as exc:
                                st.error(str(exc))

        with t_servs:
            pode_itens = pode_editar and os_data["status"] not in ("CONCLUIDA", "ENTREGUE", "REJEITADA", "CANCELADA")
            if servicos:
                for s in servicos:
                    c1, c2, c3, c4 = st.columns([3.5, 1.4, 1.2, 1], vertical_alignment="center")
                    c1.write(f"**{s['codigo']}** — {s['servico_nome']}")
                    c2.write(f"{s['horas_reais_gastas']}h *(est. {s['horas_estimadas_historico']}h)*")
                    c3.write(f"**{format_brl(s['valor_cobrado'])}**")
                    if pode_itens and c4.button("Remover", key=f"rm_s_{s['id']}", use_container_width=True):
                        try:
                            os_service.remover_servico_os(os_id=os_id, os_servico_id=s["id"])
                            st.rerun()
                        except BusinessRuleError as exc:
                            st.error(str(exc))
            else:
                st.info("Nenhum serviço adicionado.")

            if pode_itens:
                st.divider()
                catalogo = cadastros_repo.listar_servicos(apenas_ativos=True)
                if catalogo:
                    s_map = {s["id"]: s for s in catalogo}
                    with st.form(f"form_add_s_{os_id}"):
                        s1, s2, s3, s4 = st.columns([2.6, 1.4, 1.1, 1.1])
                        sid = s1.selectbox("Serviço", list(s_map.keys()), format_func=lambda i: f"{s_map[i]['codigo']} — {s_map[i]['nome']}")
                        tid = s2.selectbox("Executor", [t["id"] for t in tecnicos], format_func=lambda i: next(t["nome"] for t in tecnicos if t["id"] == i))
                        val_def = 0.0 if os_data["is_garantia"] else float(s_map[sid]["valor_base"])
                        val = s3.number_input("Valor (R$)", min_value=0.0, value=val_def, step=10.0)
                        hrs = s4.number_input("Horas Reais", min_value=0.0, value=float(s_map[sid]["tempo_estimado_horas"]), step=0.25)
                        if st.form_submit_button("Incluir Serviço", type="primary"):
                            try:
                                os_service.adicionar_servico_os(
                                    os_id=os_id,
                                    servico_id=sid,
                                    tecnico_execucao_id=tid,
                                    valor_cobrado=Decimal(str(val)),
                                    horas_reais_gastas=Decimal(str(hrs)),
                                )
                                st.rerun()
                            except BusinessRuleError as exc:
                                st.error(str(exc))

        with t_status:
            proximos = OS_TRANSICOES_VALIDAS.get(os_data["status"], ())
            if not proximos:
                st.info(f"OS encerrada no status **{format_status(os_data['status'])}**.")
            elif not pode_editar:
                st.info("Seu perfil não permite alterar o status da OS.")
            else:
                novo_st = st.selectbox("Próximo Status", proximos, format_func=format_status, key=f"ns_{os_id}")
                forma_pg = liquidar_ato = dt_venc = motivo = sol_final = None

                if novo_st == "APROVADA_EM_REPARO":
                    st.info("Ao iniciar o reparo, todas as peças orçadas serão baixadas automaticamente no estoque.")
                elif novo_st == "CONCLUIDA":
                    sol_final = st.text_area("Solução Aplicada", value=os_data.get("solucao_aplicada") or "", key=f"sf_{os_id}")
                    if float(os_data["valor_total"]) > 0:
                        p1, p2, p3 = st.columns(3)
                        forma_pg = p1.selectbox("Forma de Pagamento", FORMAS_PAGAMENTO_VENDA, key=f"fpg_{os_id}")
                        liquidar_ato = p2.checkbox("Recebido no ato?", value=forma_pg in ("PIX", "DINHEIRO", "CARTAO_DEBITO"), key=f"liq_{os_id}")
                        dt_venc = p3.date_input("Vencimento", value=date.today() if liquidar_ato else date.today() + timedelta(days=30), key=f"dv_{os_id}")
                    else:
                        st.info("Valor R$ 0,00 (Garantia) — concluirá sem gerar título financeiro.")
                elif novo_st in ("REJEITADA", "CANCELADA"):
                    motivo = st.text_input("Motivo *", key=f"mot_{os_id}")
                    if os_data["pecas_baixadas"] or os_data["status"] == "CONCLUIDA":
                        st.warning("Cancelamento executará estorno automático de peças no estoque e cancelamento/estorno financeiro.")

                if st.button("Confirmar Alteração de Status", type="primary"):
                    try:
                        os_service.alterar_status_os(
                            os_id=os_id,
                            novo_status=novo_st,
                            usuario_id=usuario["id"],
                            forma_pagamento=forma_pg,
                            liquidar_no_ato=liquidar_ato,
                            data_vencimento=dt_venc,
                            motivo_rejeicao_cancelamento=motivo,
                            solucao_aplicada=sol_final,
                        )
                        st.success(f"OS #{os_id} atualizada para {format_status(novo_st)}!")
                        st.rerun()
                    except BusinessRuleError as exc:
                        st.error(str(exc))


def render() -> None:
    usuario = get_current_user()
    render_top_bar(
        "Ordens de Serviço",
        "Acompanhamento de bancada, peças utilizadas, serviços técnicos e faturamento integrado",
    )

    if st.session_state.pop("os_open_new_dialog", False):
        _dialog_nova_os()

    # Se uma OS estiver aberta em modo detalhe, renderiza sub-tela focada
    selected_id = st.session_state.get("selected_os_id")
    if selected_id is not None:
        _render_detalhe_os(int(selected_id), usuario)
        return

    # Barra de filtros + botão "+ Nova OS"
    f1, f2, f3, f4 = st.columns([1.4, 1.2, 1.5, 1.3], vertical_alignment="bottom")
    filtro_st = f1.selectbox("Status", ("TODOS",) + STATUS_OS, format_func=lambda s: "Todos" if s == "TODOS" else format_status(s))
    filtro_pr = f2.selectbox("Prioridade", ("TODAS",) + PRIORIDADES_OS)
    tecnicos = usuarios_repo.listar_tecnicos()
    tec_opts = [(None, "Todos os Técnicos")] + [(t["id"], t["nome"]) for t in tecnicos]
    filtro_tec = f3.selectbox("Técnico", tec_opts, format_func=lambda x: x[1])[0]
    if f4.button("+ Nova OS", type="primary", use_container_width=True):
        _dialog_nova_os()

    ordens = os_repo.listar_os(status=filtro_st, prioridade=filtro_pr, tecnico_id=filtro_tec)
    if not ordens:
        st.info("Nenhuma Ordem de Serviço encontrada com os filtros selecionados.")
        return

    st.markdown('<div class="techerp-selection-hint">Clique em qualquer linha da tabela para abrir e gerenciar a Ordem de Serviço.</div>', unsafe_allow_html=True)

    df = pd.DataFrame(
        [
            {
                "OS": f"#{o['id']}",
                "Status": status_badge(o["status"]),
                "Prioridade": prioridade_badge(o["prioridade"]),
                "Cliente": o["cliente_nome"],
                "Equipamento": f"{o['marca']} {o['modelo']}",
                "Técnico": o["tecnico_nome"],
                "Garantia": sim_nao_badge(bool(o["is_garantia"])),
                "Previsão": format_date(o["data_prevista_entrega"]),
                "Total": float(o["valor_total"]),
            }
            for o in ordens
        ]
    )
    ev = st.dataframe(
        df,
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
            "Garantia": st.column_config.TextColumn("Garantia", width="small"),
            "Previsão": st.column_config.TextColumn("Previsão", width="small"),
            "Total": st.column_config.NumberColumn("Total", format="R$ %.2f", width="small"),
        },
    )

    if ev.selection.rows:
        os_sel = ordens[ev.selection.rows[0]]
        with st.container(border=True):
            a1, a2, a3 = st.columns([3, 1.3, 1.3], vertical_alignment="center")
            a1.write(f"**OS #{os_sel['id']}** — {os_sel['cliente_nome']} • {os_sel['marca']} {os_sel['modelo']} ({status_badge(os_sel['status'])})")
            if a2.button("Abrir OS na Bancada →", type="primary", use_container_width=True):
                st.session_state["selected_os_id"] = os_sel["id"]
                st.rerun()
            pecas_sel = os_repo.listar_pecas_os(os_sel["id"])
            servs_sel = os_repo.listar_servicos_os(os_sel["id"])
            a3.download_button(
                "Baixar PDF",
                data=gerar_comprovante_os_pdf(os_sel, pecas_sel, servs_sel),
                file_name=f"OS_{os_sel['id']}_TechERP.pdf",
                mime="application/pdf",
                use_container_width=True,
                icon=":material/picture_as_pdf:",
            )
