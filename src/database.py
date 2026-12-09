"""Camada de conexão transacional com PostgreSQL (Supabase) via psycopg_pool."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Generator, Iterable

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from src.config import load_settings

_POOL: ConnectionPool | None = None


def _ensure_sslmode(url: str) -> str:
    if not url:
        return url
    if "sslmode=" not in url and "localhost" not in url and "127.0.0.1" not in url:
        sep = "&" if "?" in url else "?"
        return f"{url}{sep}sslmode=require"
    return url


def get_pool(dsn: str | None = None) -> ConnectionPool:
    """Retorna o pool global de conexões PostgreSQL (compatível com Streamlit e scripts)."""
    global _POOL
    if _POOL is not None and not _POOL.closed:
        return _POOL

    conninfo = _ensure_sslmode(dsn or load_settings().database_url)
    if not conninfo:
        raise RuntimeError(
            "URL do banco de dados não configurada. Defina [database].url em "
            ".streamlit/secrets.toml ou a variável de ambiente DATABASE_URL."
        )

    _POOL = ConnectionPool(
        conninfo=conninfo,
        min_size=1,
        max_size=10,
        timeout=20.0,
        kwargs={
            "row_factory": dict_row,
            "autocommit": False,
            # prepare_threshold=None garante compatibilidade total com Transaction Pooler (PgBouncer/Supavisor)
            "prepare_threshold": None,
        },
        open=True,
    )
    return _POOL


def close_pool() -> None:
    global _POOL
    if _POOL is not None and not _POOL.closed:
        _POOL.close()
    _POOL = None


@contextmanager
def get_transaction(
    conn: psycopg.Connection | None = None,
) -> Generator[psycopg.Connection, None, None]:
    """
    Fornece uma transação atômica.
    Se uma conexão existente for passada (ex.: composição de serviços ou teste com rollback),
    reutiliza a conexão sem dar commit/close prematuro.
    """
    if conn is not None:
        yield conn
        return

    pool = get_pool()
    with pool.connection() as pooled_conn:
        try:
            yield pooled_conn
            pooled_conn.commit()
        except Exception:
            pooled_conn.rollback()
            raise


def fetch_all(
    query: str,
    params: Iterable[Any] | dict[str, Any] | None = None,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    with get_transaction(conn) as active_conn:
        with active_conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
            return [dict(r) for r in rows]


def fetch_one(
    query: str,
    params: Iterable[Any] | dict[str, Any] | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any] | None:
    with get_transaction(conn) as active_conn:
        with active_conn.cursor() as cur:
            cur.execute(query, params)
            row = cur.fetchone()
            return dict(row) if row is not None else None


def execute(
    query: str,
    params: Iterable[Any] | dict[str, Any] | None = None,
    conn: psycopg.Connection | None = None,
) -> int:
    with get_transaction(conn) as active_conn:
        with active_conn.cursor() as cur:
            cur.execute(query, params)
            return cur.rowcount
