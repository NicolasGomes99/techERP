"""Repositório de usuários e controle de acesso."""

from __future__ import annotations

from typing import Any

import psycopg

from src.database import execute, fetch_all, fetch_one


def listar_usuarios(apenas_ativos: bool = False, conn: psycopg.Connection | None = None) -> list[dict[str, Any]]:
    where = "WHERE ativo = TRUE" if apenas_ativos else ""
    return fetch_all(
        f"""
        SELECT id, email, nome, cargo, ativo, ultimo_acesso, created_at, updated_at
        FROM public.usuarios
        {where}
        ORDER BY nome ASC
        """,
        conn=conn,
    )


def listar_tecnicos(conn: psycopg.Connection | None = None) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT id, email, nome, cargo
        FROM public.usuarios
        WHERE ativo = TRUE AND cargo IN ('TECNICO', 'ADMIN')
        ORDER BY nome ASC
        """,
        conn=conn,
    )


def buscar_por_email(email: str, conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT id, email, nome, cargo, ativo, ultimo_acesso, created_at, updated_at
        FROM public.usuarios
        WHERE LOWER(email) = LOWER(%s)
        """,
        (email.strip(),),
        conn=conn,
    )


def buscar_por_id(usuario_id: int, conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT id, email, nome, cargo, ativo, ultimo_acesso, created_at, updated_at
        FROM public.usuarios
        WHERE id = %s
        """,
        (usuario_id,),
        conn=conn,
    )


def criar_usuario(
    email: str,
    nome: str,
    cargo: str,
    ativo: bool = True,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.usuarios (email, nome, cargo, ativo)
        VALUES (LOWER(%s), %s, %s, %s)
        RETURNING id, email, nome, cargo, ativo, ultimo_acesso, created_at, updated_at
        """,
        (email.strip(), nome.strip(), cargo, ativo),
        conn=conn,
    )
    assert row is not None
    return row


def atualizar_usuario(
    usuario_id: int,
    nome: str,
    cargo: str,
    ativo: bool,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any] | None:
    return fetch_one(
        """
        UPDATE public.usuarios
        SET nome = %s, cargo = %s, ativo = %s
        WHERE id = %s
        RETURNING id, email, nome, cargo, ativo, ultimo_acesso, created_at, updated_at
        """,
        (nome.strip(), cargo, ativo, usuario_id),
        conn=conn,
    )


def registrar_ultimo_acesso(usuario_id: int, conn: psycopg.Connection | None = None) -> None:
    execute(
        "UPDATE public.usuarios SET ultimo_acesso = NOW() WHERE id = %s",
        (usuario_id,),
        conn=conn,
    )


def garantir_admins_bootstrap(emails: tuple[str, ...], conn: psycopg.Connection | None = None) -> None:
    for email in emails:
        clean = email.strip().lower()
        if not clean:
            continue
        default_name = clean.split("@")[0].replace(".", " ").title()
        execute(
            """
            INSERT INTO public.usuarios (email, nome, cargo, ativo)
            VALUES (%s, %s, 'ADMIN', TRUE)
            ON CONFLICT (email) DO UPDATE
            SET cargo = 'ADMIN', ativo = TRUE
            """,
            (clean, default_name),
            conn=conn,
        )
