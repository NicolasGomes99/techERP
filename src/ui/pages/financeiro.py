"""Módulo Financeiro — Fluxo de Caixa, Títulos com Baixa em Modal, Despesas Manuais e Conciliação."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pandas as pd
import streamlit as st

from src.domain.enums import (
    CATEGORIAS_DESPESA_MANUAL,
    CATEGORIAS_FINANCEIRAS,
    FORMAS_PAGAMENTO_FINANCEIRO,
    STATUS_FINANCEIRO,
)
from src.domain.validators import BusinessRuleError
from src.repositories import financeiro_repo
from src.services import financeiro_service
from src.ui.components import get_current_user, render_top_bar, sim_nao_badge, status_badge
from src.utils.formatters import format_brl, format_date, format_datetime, format_status


@st.dialog("Novo Lançamento Manual (Despesa / Receita)")
def _dialog_novo_lancamento(usuario_id: int) -> None:
    tipo = st.selectbox("Tipo *", ("PAGAR", "RECEBER"), key="dlg_fin_tipo")
    with st.form("form_dlg_fin_man"):
        c1, c2 = st.columns([1.8, 1.2])
        cat = c1.selectbox(
            "Categoria *",
            CATEGORIAS_DESPESA_MANUAL if tipo == "PAGAR" else ("RECEITA_VENDA", "RECEITA_OS"),
        )
        valor = c2.number_input("Valor (R$) *", min_value=0.01, value=100.0, step=10.0)
        desc = st.text_input("Descrição *", placeholder="Ex.: Energia Elétrica — mês atual")
        d1, d2 = st.columns(2)
        dt_comp = d1.date_input("Competência *", value=date.today())
        dt_venc = d2.date_input("Vencimento *", value=date.today() + timedelta(days=5))
        e1, e2 = st.columns([1.5, 1])
        forma = e1.selectbox("Forma de Pagamento", FORMAS_PAGAMENTO_FINANCEIRO)
        ja_pago = e2.checkbox("Já liquidado (Pago)?")
        obs = st.text_input("Observações")
        if st.form_submit_button("Salvar Lançamento", type="primary", use_container_width=True):
            try:
                financeiro_service.criar_lancamento_manual(
                    usuario_id=usuario_id,
                    tipo=tipo,
                    categoria_financeira=cat,
                    descricao=desc,
                    valor=Decimal(str(valor)),
                    data_competencia=dt_comp,
                    data_vencimento=dt_venc,
                    ja_pago=ja_pago,
                    forma_pagamento=forma,
                    observacoes=obs or None,
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


@st.dialog("Efetuar Baixa de Título")
def _dialog_baixar_titulo(titulo: dict) -> None:
    st.write(f"**#{titulo['id']} ({titulo['tipo']})** — {titulo['descricao']}")
    st.caption(f"Valor: **{format_brl(titulo['valor'])}** • Vencimento: {format_date(titulo['data_vencimento'])}")
    with st.form(f"form_dlg_baixa_{titulo['id']}"):
        fp = st.selectbox("Forma de Pagamento *", FORMAS_PAGAMENTO_FINANCEIRO)
        dt_pg = st.date_input("Data do Pagamento *", value=date.today())
        obs = st.text_input("Observação (opcional)")
        if st.form_submit_button("Confirmar Baixa (PAGO)", type="primary", use_container_width=True):
            try:
                dt_ts = datetime(dt_pg.year, dt_pg.month, dt_pg.day, 12, 0, tzinfo=timezone.utc)
                financeiro_service.baixar_titulo(
                    lancamento_id=titulo["id"],
                    forma_pagamento=fp,
                    data_pagamento=dt_ts,
                    observacoes=obs or None,
                )
                st.rerun()
            except BusinessRuleError as exc:
                st.error(str(exc))


def _render_cards_caixa() -> None:
    res = financeiro_repo.resumo_fluxo_caixa()
    ent_real = float(res["entradas_realizadas"])
    sai_real = float(res["saidas_realizadas"])
    saldo_real = ent_real - sai_real
    ent_prev = float(res["entradas_previstas"])
    sai_prev = float(res["saidas_previstas"])
    saldo_proj = saldo_real + ent_prev - sai_prev

    r1c1, r1c2, r1c3 = st.columns(3, gap="medium")
    r1c1.metric("Entradas Realizadas", format_brl(ent_real))
    r1c2.metric("Saídas Realizadas", format_brl(sai_real))
    r1c3.metric("Saldo Realizado (Caixa)", format_brl(saldo_real))

    r2c1, r2c2, r2c3 = st.columns(3, gap="medium")
    r2c1.metric(
        "A Receber em Aberto",
        format_brl(ent_prev),
        delta=f"Atrasado: {format_brl(res['receber_atrasado'])}" if float(res["receber_atrasado"]) > 0 else "Em dia",
        delta_color="inverse" if float(res["receber_atrasado"]) > 0 else "normal",
    )
    r2c2.metric(
        "A Pagar em Aberto",
        format_brl(sai_prev),
        delta=f"Atrasado: {format_brl(res['pagar_atrasado'])}" if float(res["pagar_atrasado"]) > 0 else "Em dia",
        delta_color="inverse" if float(res["pagar_atrasado"]) > 0 else "normal",
    )
    r2c3.metric(
        "Saldo Projetado (Previsto)",
        format_brl(saldo_proj),
        delta=f"{res['pendentes_conciliacao']} aguardando conciliação",
        delta_color="off",
    )


def render() -> None:
    usuario = get_current_user()
    render_top_bar(
        "Financeiro",
        "Contas a pagar, contas a receber, fluxo de caixa (realizado vs. previsto) e conciliação bancária",
    )

    _render_cards_caixa()
    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)

    t_tit, t_conc = st.tabs(["Contas a Pagar & Receber", "Conciliação de Caixa"])

    with t_tit:
        f1, f2, f3, f4, f5 = st.columns([1, 1.2, 1.5, 1.2, 1.4], vertical_alignment="bottom")
        tipo = f1.selectbox("Tipo", ("TODOS", "RECEBER", "PAGAR"))
        status = f2.selectbox("Status", ("TODOS",) + STATUS_FINANCEIRO, format_func=lambda s: "Todos" if s == "TODOS" else format_status(s))
        cat = f3.selectbox("Categoria", ("TODAS",) + CATEGORIAS_FINANCEIRAS)
        so_abertos = f4.checkbox("Só em aberto")
        if f5.button("+ Nova Despesa / Receita", type="primary", use_container_width=True):
            _dialog_novo_lancamento(usuario["id"])

        titulos = financeiro_repo.listar_lancamentos(tipo=tipo, status_efetivo=status, categoria=cat, limite=300)
        if so_abertos:
            titulos = [t for t in titulos if t["status_efetivo"] in ("PENDENTE", "ATRASADO")]

        if not titulos:
            st.info("Nenhum lançamento encontrado com os filtros aplicados.")
        else:
            st.markdown('<div class="techerp-selection-hint">Clique em qualquer título para efetuar baixa ou conciliar diretamente.</div>', unsafe_allow_html=True)
            df = pd.DataFrame(
                [
                    {
                        "ID": f"#{t['id']}",
                        "Tipo": "🟢 Receber" if t["tipo"] == "RECEBER" else "🔴 Pagar",
                        "Status": status_badge(t["status_efetivo"]),
                        "Descrição": t["descricao"],
                        "Categoria": t["categoria_financeira"],
                        "Valor": float(t["valor"]),
                        "Vencimento": format_date(t["data_vencimento"]),
                        "Forma": t["forma_pagamento"] or "—",
                        "Concil.": sim_nao_badge(bool(t["conciliado"])),
                    }
                    for t in titulos
                ]
            )
            ev = st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                column_config={
                    "ID": st.column_config.TextColumn("ID", width="small"),
                    "Tipo": st.column_config.TextColumn("Tipo", width="small"),
                    "Status": st.column_config.TextColumn("Status", width="small"),
                    "Descrição": st.column_config.TextColumn("Descrição", width="large"),
                    "Categoria": st.column_config.TextColumn("Categoria", width="small"),
                    "Valor": st.column_config.NumberColumn("Valor", format="R$ %.2f", width="small"),
                    "Vencimento": st.column_config.TextColumn("Vencimento", width="small"),
                    "Forma": st.column_config.TextColumn("Forma", width="small"),
                    "Concil.": st.column_config.TextColumn("Concil.", width="small"),
                },
            )

            if ev.selection.rows:
                t_sel = titulos[ev.selection.rows[0]]
                with st.container(border=True):
                    a1, a2, a3 = st.columns([3.2, 1.3, 1.3], vertical_alignment="center")
                    a1.markdown(
                        f"**Título #{t_sel['id']}** &nbsp; {status_badge(t_sel['status_efetivo'])} &nbsp; • &nbsp; {t_sel['descricao']} (**{format_brl(t_sel['valor'])}**)"
                    )
                    if t_sel["status_efetivo"] in ("PENDENTE", "ATRASADO"):
                        if a2.button("Efetuar Baixa (Pagar)", type="primary", use_container_width=True):
                            _dialog_baixar_titulo(t_sel)
                    elif t_sel["status_efetivo"] == "PAGO" and not t_sel["conciliado"]:
                        if a2.button("Conciliar Título", type="primary", use_container_width=True):
                            financeiro_service.conciliar_titulo(lancamento_id=t_sel["id"], usuario_id=usuario["id"], conciliado=True)
                            st.rerun()
                    elif t_sel["conciliado"]:
                        a2.caption(f"Conciliado em {format_datetime(t_sel['conciliado_em'])}")

    with t_conc:
        nao_conc = financeiro_repo.listar_lancamentos(status_efetivo="PAGO", conciliado=False, limite=150)
        with st.container(border=True):
            st.markdown('<div class="techerp-section-title">Pendentes de Conciliação Bancária / Caixa</div>', unsafe_allow_html=True)
            st.markdown(
                '<div class="techerp-section-sub">Confira contra o extrato bancário ou caixa físico e confirme com um clique.</div>',
                unsafe_allow_html=True,
            )
            if nao_conc:
                for t in nao_conc[:25]:
                    c1, c2, c3, c4, c5 = st.columns([0.8, 3.1, 1.2, 1.2, 1.4], vertical_alignment="center")
                    c1.write(f"**#{t['id']}**")
                    c2.write(f"{t['descricao']} *(Pgto: {format_datetime(t['data_pagamento'])})*")
                    c3.write(f"**{format_brl(t['valor'])}**")
                    c4.write(t["forma_pagamento"] or "—")
                    if c5.button("Conciliar", key=f"conc_btn_{t['id']}", type="primary", use_container_width=True):
                        financeiro_service.conciliar_titulo(lancamento_id=t["id"], usuario_id=usuario["id"], conciliado=True)
                        st.rerun()
            else:
                st.success("Todos os títulos pagos já foram conciliados.")

        st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
        conc = financeiro_repo.listar_lancamentos(status_efetivo="PAGO", conciliado=True, limite=50)
        if conc:
            with st.container(border=True):
                st.markdown('<div class="techerp-section-title">Últimos Lançamentos Conciliados</div>', unsafe_allow_html=True)
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "ID": f"#{t['id']}",
                                "Tipo": "🟢 Receber" if t["tipo"] == "RECEBER" else "🔴 Pagar",
                                "Descrição": t["descricao"],
                                "Valor": float(t["valor"]),
                                "Forma": t["forma_pagamento"] or "—",
                                "Conciliado Em": format_datetime(t["conciliado_em"]),
                                "Conferido Por": t["conciliado_por_nome"] or "—",
                            }
                            for t in conc
                        ]
                    ),
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "ID": st.column_config.TextColumn("ID", width="small"),
                        "Tipo": st.column_config.TextColumn("Tipo", width="small"),
                        "Descrição": st.column_config.TextColumn("Descrição", width="large"),
                        "Valor": st.column_config.NumberColumn("Valor", format="R$ %.2f", width="small"),
                        "Forma": st.column_config.TextColumn("Forma", width="small"),
                        "Conciliado Em": st.column_config.TextColumn("Conciliado Em", width="medium"),
                        "Conferido Por": st.column_config.TextColumn("Conferido Por", width="small"),
                    },
                )
