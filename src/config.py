"""Carregamento seguro de configurações via st.secrets ou variáveis de ambiente."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass


def _get_streamlit_secrets() -> dict:
    try:
        import streamlit as st

        if hasattr(st.secrets, "to_dict"):
            return st.secrets.to_dict()
        return dict(st.secrets)
    except Exception:
        return {}


@dataclass(frozen=True)
class AppSettings:
    database_url: str
    bootstrap_admin_emails: tuple[str, ...]
    dev_bypass_auth: bool
    dev_user_email: str


def load_settings() -> AppSettings:
    secrets = _get_streamlit_secrets()

    raw_db = secrets.get("database", {})
    raw_app = secrets.get("app", {})
    db_section = dict(raw_db) if isinstance(raw_db, Mapping) else {}
    app_section = dict(raw_app) if isinstance(raw_app, Mapping) else {}

    database_url = (
        os.getenv("DATABASE_URL")
        or db_section.get("url")
        or ""
    ).strip()

    raw_admins = (
        os.getenv("BOOTSTRAP_ADMIN_EMAILS")
        or app_section.get("bootstrap_admin_emails")
        or "nicolas.gomes@ufape.edu.br,assuero.ximenes@ufape.edu.br"
    )
    bootstrap_admins = tuple(
        email.strip().lower() for email in str(raw_admins).split(",") if email.strip()
    )

    env_bypass = os.getenv("TECHERP_DEV_BYPASS_AUTH")
    if env_bypass is not None:
        dev_bypass = env_bypass.strip().lower() in {"1", "true", "yes"}
    else:
        dev_bypass = bool(app_section.get("dev_bypass_auth", False))

    dev_user_email = (
        os.getenv("TECHERP_DEV_USER_EMAIL")
        or app_section.get("dev_user_email")
        or "nicolas.gomes@ufape.edu.br"
    ).strip().lower()

    return AppSettings(
        database_url=database_url,
        bootstrap_admin_emails=bootstrap_admins,
        dev_bypass_auth=dev_bypass,
        dev_user_email=dev_user_email,
    )
