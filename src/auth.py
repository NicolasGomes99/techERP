"""Autenticação Google OIDC (st.login) + RBAC estrito contra public.usuarios."""

from __future__ import annotations

from typing import Any

import streamlit as st

from src.config import load_settings
from src.domain.enums import PERMISSOES_MODULOS
from src.repositories import usuarios_repo


def _oauth_google_configurado() -> bool:
    try:
        auth_cfg = st.secrets.get("auth", {})
        google_cfg = auth_cfg.get("google", {}) if hasattr(auth_cfg, "get") else {}
        client_id = str(google_cfg.get("client_id", "") or "")
        return bool(client_id and "SEU_CLIENT_ID" not in client_id)
    except Exception:
        return False


def usuario_tem_permissao(usuario: dict[str, Any], modulo: str) -> bool:
    cargo = usuario.get("cargo", "")
    permitidos = PERMISSOES_MODULOS.get(modulo, set())
    return cargo in permitidos


def garantir_bootstrap_admins() -> None:
    if st.session_state.get("_admins_bootstrapped"):
        return
    settings = load_settings()
    if settings.bootstrap_admin_emails:
        usuarios_repo.garantir_admins_bootstrap(settings.bootstrap_admin_emails)
    st.session_state["_admins_bootstrapped"] = True


def _resolver_email_autenticado() -> tuple[str | None, str | None, str | None, bool]:
    """
    Retorna (email, nome_google, foto_google, via_dev_bypass).
    Em produção usa exclusivamente st.user (Google OIDC via st.login).
    """
    settings = load_settings()
    if settings.dev_bypass_auth:
        return settings.dev_user_email, None, None, True

    user_obj = getattr(st, "user", None)
    if user_obj is not None and getattr(user_obj, "is_logged_in", False):
        email = getattr(user_obj, "email", None)
        name = getattr(user_obj, "name", None)
        picture = getattr(user_obj, "picture", None)
        return (str(email).strip().lower() if email else None), name, picture, False

    return None, None, None, False


def _render_tela_login() -> None:
    oauth_ok = _oauth_google_configurado()
    _, col, _ = st.columns([1, 1.6, 1])
    with col:
        st.markdown(
            """
            <div style="text-align:center; padding: 2.2rem 1rem 1rem 1rem;">
                <h1 style="margin-bottom:0.2rem; color:#1D4ED8;">TechERP</h1>
                <p style="color:#475569; font-size:1.05rem;">
                    Sistema Integrado de Gestão — Loja de Informática & Assistência Técnica
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.container(border=True):
            st.subheader("Acesso Corporativo")
            st.write(
                "Utilize sua **conta Google institucional** previamente autorizada por um "
                "Administrador para acessar os módulos do ERP."
            )
            if oauth_ok:
                if st.button(
                    "Entrar com Google",
                    type="primary",
                    use_container_width=True,
                    icon=":material/login:",
                ):
                    st.login("google")
            else:
                st.warning(
                    "As credenciais do provedor **Google OAuth 2.0** ainda não foram configuradas "
                    "em `.streamlit/secrets.toml` (seção `[auth.google]`). "
                    "Consulte o `README.md` para concluir a configuração em 2 minutos."
                )
            st.caption("UFAPE — Sistemas de Informação e Tecnologias (2026.2)")


def _render_acesso_negado(email: str, motivo: str, via_dev_bypass: bool) -> None:
    _, col, _ = st.columns([1, 1.6, 1])
    with col:
        with st.container(border=True):
            st.error("Acesso não autorizado")
            st.write(f"A conta **{email}** foi autenticada pelo Google, mas {motivo}.")
            st.info(
                "No TechERP o controle de acesso segue política corporativa estrita (RBAC): "
                "solicite a um **Administrador** o pré-cadastro ou reativação do seu e-mail."
            )
            if not via_dev_bypass:
                if st.button("Sair e trocar de conta Google", type="primary", use_container_width=True):
                    st.logout()


def autenticar_usuario() -> dict[str, Any] | None:
    """
    Executa o fluxo completo de autenticação e autorização.
    Retorna o registro de `public.usuarios` se autorizado, ou None (renderizando tela de login/bloqueio).
    """
    garantir_bootstrap_admins()
    email, nome_google, foto_google, via_dev_bypass = _resolver_email_autenticado()

    if not email:
        _render_tela_login()
        return None

    usuario = usuarios_repo.buscar_por_email(email)
    if usuario is None:
        _render_acesso_negado(email, "não está cadastrada na base de usuários do ERP", via_dev_bypass)
        return None

    if not usuario.get("ativo", False):
        _render_acesso_negado(email, "encontra-se inativa no sistema", via_dev_bypass)
        return None

    # Atualiza ultimo_acesso uma vez por sessão
    if st.session_state.get("_ultimo_acesso_registrado_id") != usuario["id"]:
        usuarios_repo.registrar_ultimo_acesso(usuario["id"])
        st.session_state["_ultimo_acesso_registrado_id"] = usuario["id"]

    usuario["foto_google"] = foto_google
    usuario["nome_google"] = nome_google
    usuario["via_dev_bypass"] = via_dev_bypass
    return usuario
