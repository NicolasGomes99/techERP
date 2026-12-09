"""Fixtures do pytest para testes unitários e de integração transacional (com rollback)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Generator

import psycopg
import pytest
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if not os.getenv("DATABASE_URL"):
    secrets_path = ROOT / ".streamlit" / "secrets.toml"
    if secrets_path.exists():
        import tomllib

        with secrets_path.open("rb") as f:
            data = tomllib.load(f)
        db_url = data.get("database", {}).get("url")
        if db_url and "SEU_PROJECT_REF" not in db_url:
            os.environ["DATABASE_URL"] = db_url


@pytest.fixture()
def db_tx() -> Generator[psycopg.Connection, None, None]:
    """
    Fornece uma conexão transacional isolada contra o PostgreSQL real.
    Todo teste executa dentro de uma transação que sofre ROLLBACK ao final,
    não deixando nenhum resíduo na base.
    """
    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn:
        pytest.skip("DATABASE_URL não configurada — pulando teste de integração com PostgreSQL.")

    if "sslmode=" not in dsn and "localhost" not in dsn and "127.0.0.1" not in dsn:
        dsn = f"{dsn}{'&' if '?' in dsn else '?'}sslmode=require"

    conn = psycopg.connect(dsn, row_factory=dict_row, autocommit=False, prepare_threshold=None)
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()
