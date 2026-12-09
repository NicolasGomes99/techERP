"""Design System e componentes visuais modernos do TechERP."""

from __future__ import annotations

from typing import Any

import streamlit as st

from src.domain.enums import LABELS_CARGO, LABELS_STATUS


def inject_custom_css() -> None:
    st.markdown(
        """
        <style>
            /* Oculta cabeçalho padrão transparente do Streamlit mantendo o botão da sidebar acessível */
            header[data-testid="stHeader"] {
                background: transparent;
                height: 2.2rem;
            }
            .block-container,
            section[data-testid="stMain"] .block-container {
                padding-top: 1.6rem;
                padding-bottom: 3rem;
                padding-left: 2.2rem;
                padding-right: 2.2rem;
                max-width: 100%;
            }

            /* Sidebar limpa e corporativa */
            section[data-testid="stSidebar"] {
                background-color: #FFFFFF;
                border-right: 1px solid #E2E8F0;
            }
            section[data-testid="stSidebar"] .stSidebarNavSeparator,
            section[data-testid="stSidebar"] [data-testid="stSidebarNav"] {
                padding-top: 0.4rem;
            }

            /* Barra superior contrastante (Top Navbar) */
            .techerp-topbar {
                background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 100%);
                color: #FFFFFF;
                border-radius: 14px;
                padding: 0.95rem 1.4rem;
                margin-bottom: 1.4rem;
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 1rem;
                box-shadow: 0 4px 14px rgba(15, 23, 42, 0.14);
            }
            .techerp-topbar-left {
                display: flex;
                align-items: center;
                gap: 1rem;
                min-width: 0;
            }
            .techerp-brand-mark {
                background: rgba(255, 255, 255, 0.14);
                border: 1px solid rgba(255, 255, 255, 0.22);
                border-radius: 10px;
                padding: 0.4rem 0.75rem;
                font-weight: 800;
                font-size: 1rem;
                letter-spacing: 0.02em;
                color: #FFFFFF;
                white-space: nowrap;
            }
            .techerp-topbar-divider {
                width: 1px;
                height: 28px;
                background: rgba(255, 255, 255, 0.22);
            }
            .techerp-page-title {
                font-size: 1.15rem;
                font-weight: 700;
                color: #FFFFFF;
                line-height: 1.2;
                margin: 0;
            }
            .techerp-page-sub {
                font-size: 0.82rem;
                color: #CBD5E1;
                margin: 0.12rem 0 0 0;
            }
            .techerp-topbar-right {
                display: flex;
                align-items: center;
                gap: 0.75rem;
                flex-shrink: 0;
            }
            .techerp-user-info {
                text-align: right;
                line-height: 1.25;
            }
            .techerp-user-name {
                font-weight: 600;
                font-size: 0.9rem;
                color: #FFFFFF;
            }
            .techerp-user-meta {
                font-size: 0.75rem;
                color: #BFDBFE;
            }
            .techerp-avatar {
                width: 38px;
                height: 38px;
                border-radius: 50%;
                background: #2563EB;
                border: 2px solid rgba(255, 255, 255, 0.35);
                color: #FFFFFF;
                font-weight: 700;
                font-size: 0.88rem;
                display: flex;
                align-items: center;
                justify-content: center;
            }

            /* Cards KPI modernos */
            div[data-testid="stMetric"] {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-top: 3px solid #2563EB;
                border-radius: 12px;
                padding: 1rem 1.15rem;
                box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
            }
            div[data-testid="stMetricLabel"] {
                white-space: normal !important;
                overflow: visible !important;
            }
            div[data-testid="stMetricLabel"] p {
                font-size: 0.83rem !important;
                font-weight: 600 !important;
                color: #475569 !important;
                line-height: 1.3 !important;
                white-space: normal !important;
            }
            div[data-testid="stMetricValue"] {
                font-size: 1.55rem !important;
                font-weight: 700 !important;
                color: #0F172A !important;
            }

            /* Containers com borda suaves (Cards de seção) */
            div[data-testid="stVerticalBlockBorderWrapper"] {
                background-color: #FFFFFF;
                border-radius: 12px !important;
                border-color: #E2E8F0 !important;
                box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
            }

            /* Tabelas (st.dataframe) com acabamento clean */
            div[data-testid="stDataFrame"] {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 12px;
                overflow: hidden;
                box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
            }

            /* Abas mais limpas */
            button[data-baseweb="tab"] {
                font-weight: 600 !important;
                padding-left: 1rem !important;
                padding-right: 1rem !important;
            }

            /* Barra contextual de ação ao selecionar linha */
            .techerp-selection-hint {
                font-size: 0.82rem;
                color: #64748B;
                margin-bottom: 0.35rem;
            }
            .techerp-section-title {
                font-size: 1.05rem;
                font-weight: 700;
                color: #0F172A;
                margin: 0 0 0.25rem 0;
            }
            .techerp-section-sub {
                font-size: 0.83rem;
                color: #64748B;
                margin: 0 0 0.8rem 0;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _iniciais(nome: str) -> str:
    parts = [p for p in (nome or "U").strip().split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    return parts[0][:2].upper() if parts else "U"


def get_current_user() -> dict[str, Any]:
    usuario = st.session_state.get("current_user")
    if not usuario:
        st.error("Sessão expirada. Recarregue a página para autenticar novamente.")
        st.stop()
    return usuario


def render_top_bar(title: str, subtitle: str) -> None:
    """Renderiza a barra superior contrastante com marca TechERP e perfil no canto superior direito."""
    usuario = get_current_user()
    cargo_label = LABELS_CARGO.get(usuario["cargo"], usuario["cargo"])
    iniciais = _iniciais(usuario["nome"])

    topbar_html = f"""
    <div class="techerp-topbar">
        <div class="techerp-topbar-left">
            <div class="techerp-brand-mark">TechERP</div>
            <div class="techerp-topbar-divider"></div>
            <div>
                <div class="techerp-page-title">{title}</div>
                <div class="techerp-page-sub">{subtitle}</div>
            </div>
        </div>
        <div class="techerp-topbar-right">
            <div class="techerp-user-info">
                <div class="techerp-user-name">{usuario['nome']}</div>
                <div class="techerp-user-meta">{cargo_label} &bull; {usuario['email']}</div>
            </div>
            <div class="techerp-avatar">{iniciais}</div>
        </div>
    </div>
    """

    if not usuario.get("via_dev_bypass"):
        col_bar, col_out = st.columns([11, 1], vertical_alignment="center")
        with col_bar:
            st.markdown(topbar_html, unsafe_allow_html=True)
        with col_out:
            if st.button("Sair", key="top_logout_btn", use_container_width=True, icon=":material/logout:"):
                st.logout()
    else:
        st.markdown(topbar_html, unsafe_allow_html=True)


def navigate_to(page_key: str, **state_params: Any) -> None:
    """Navega programaticamente para outra página pré-carregando estado opcional (ex.: item selecionado)."""
    for k, v in state_params.items():
        st.session_state[k] = v
    pages_map: dict[str, Any] = st.session_state.get("_nav_pages", {})
    target = pages_map.get(page_key)
    if target is not None:
        st.switch_page(target)


# ============================================================================
# BADGES VISUAIS PARA TABELAS (SUBSTITUEM TEXTO CRU ESTILO EXCEL)
# ============================================================================

def status_badge(status: str | None) -> str:
    if not status:
        return "—"
    label = LABELS_STATUS.get(status, status)
    icons = {
        "CONCLUIDA": "🟢",
        "ENTREGUE": "🟢",
        "RECEBIDA": "🟢",
        "PAGO": "🟢",
        "OK": "🟢",
        "APROVADA_EM_REPARO": "🔵",
        "EM_ORCAMENTO": "🔵",
        "ABERTA": "🔵",
        "ORCAMENTO": "🟣",
        "AGUARDANDO_APROVACAO": "🟡",
        "PENDENTE": "🟡",
        "CRITICO": "🟡",
        "ATRASADO": "🔴",
        "ZERADO": "🔴",
        "CANCELADA": "⚫",
        "CANCELADO": "⚫",
        "REJEITADA": "🔴",
    }
    dot = icons.get(status, "⚪")
    return f"{dot} {label}"


def prioridade_badge(prioridade: str | None) -> str:
    icons = {
        "URGENTE": "🔴 Urgente",
        "ALTA": "🟠 Alta",
        "NORMAL": "🔵 Normal",
        "BAIXA": "⚪ Baixa",
    }
    return icons.get(prioridade or "", prioridade or "—")


def ativo_badge(ativo: bool) -> str:
    return "🟢 Ativo" if ativo else "⚪ Inativo"


def sim_nao_badge(valor: bool) -> str:
    return "✅ Sim" if valor else "—"


def tipo_mov_badge(tipo: str) -> str:
    mapa = {
        "ENTRADA": "🟢 Entrada",
        "SAIDA": "🔴 Saída",
        "AJUSTE_POSITIVO": "🔵 Ajuste (+)",
        "AJUSTE_NEGATIVO": "🟠 Ajuste (-)",
        "ESTORNO": "🟣 Estorno",
    }
    return mapa.get(tipo, tipo)
