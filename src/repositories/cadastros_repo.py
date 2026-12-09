"""Repositório dos Cadastros Base: Clientes, Equipamentos, Fornecedores, Produtos e Serviços."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import psycopg

from src.database import execute, fetch_all, fetch_one


# ============================================================================
# CLIENTES
# ============================================================================

def listar_clientes(
    apenas_ativos: bool = False,
    busca: str | None = None,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if apenas_ativos:
        clauses.append("ativo = TRUE")
    if busca and busca.strip():
        like = f"%{busca.strip()}%"
        clauses.append("(nome ILIKE %s OR cpf_cnpj ILIKE %s OR cidade ILIKE %s OR bairro ILIKE %s)")
        params.extend([like, like, like, like])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return fetch_all(
        f"""
        SELECT id, nome, tipo_cliente, cpf_cnpj, telefone, email, endereco, bairro,
               cidade, estado, origem_captacao, ativo, created_at, updated_at
        FROM public.clientes
        {where}
        ORDER BY nome ASC
        """,
        params,
        conn=conn,
    )


def buscar_cliente(cliente_id: int, conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one("SELECT * FROM public.clientes WHERE id = %s", (cliente_id,), conn=conn)


def criar_cliente(dados: dict[str, Any], conn: psycopg.Connection | None = None) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.clientes
            (nome, tipo_cliente, cpf_cnpj, telefone, email, endereco, bairro, cidade, estado, origem_captacao, ativo)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            dados["nome"],
            dados["tipo_cliente"],
            dados["cpf_cnpj"],
            dados["telefone"],
            dados.get("email") or None,
            dados.get("endereco") or None,
            dados.get("bairro") or None,
            dados.get("cidade") or None,
            dados.get("estado") or "PE",
            dados.get("origem_captacao") or "BALCAO",
            dados.get("ativo", True),
        ),
        conn=conn,
    )
    assert row is not None
    return row


def atualizar_cliente(cliente_id: int, dados: dict[str, Any], conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        UPDATE public.clientes
        SET nome = %s, tipo_cliente = %s, cpf_cnpj = %s, telefone = %s, email = %s,
            endereco = %s, bairro = %s, cidade = %s, estado = %s, origem_captacao = %s, ativo = %s
        WHERE id = %s
        RETURNING *
        """,
        (
            dados["nome"],
            dados["tipo_cliente"],
            dados["cpf_cnpj"],
            dados["telefone"],
            dados.get("email") or None,
            dados.get("endereco") or None,
            dados.get("bairro") or None,
            dados.get("cidade") or None,
            dados.get("estado") or "PE",
            dados.get("origem_captacao") or "BALCAO",
            dados.get("ativo", True),
            cliente_id,
        ),
        conn=conn,
    )


def remover_cliente(cliente_id: int, conn: psycopg.Connection | None = None) -> int:
    return execute("DELETE FROM public.clientes WHERE id = %s", (cliente_id,), conn=conn)


# ============================================================================
# EQUIPAMENTOS DOS CLIENTES
# ============================================================================

def listar_equipamentos(
    cliente_id: int | None = None,
    apenas_ativos: bool = False,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if cliente_id is not None:
        clauses.append("e.cliente_id = %s")
        params.append(cliente_id)
    if apenas_ativos:
        clauses.append("e.ativo = TRUE")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return fetch_all(
        f"""
        SELECT e.id, e.cliente_id, c.nome AS cliente_nome, e.tipo_equipamento,
               e.marca, e.modelo, e.numero_serie, e.especificacoes, e.ativo,
               e.created_at, e.updated_at
        FROM public.equipamentos_clientes e
        JOIN public.clientes c ON c.id = e.cliente_id
        {where}
        ORDER BY c.nome ASC, e.marca ASC, e.modelo ASC
        """,
        params,
        conn=conn,
    )


def criar_equipamento(dados: dict[str, Any], conn: psycopg.Connection | None = None) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.equipamentos_clientes
            (cliente_id, tipo_equipamento, marca, modelo, numero_serie, especificacoes, ativo)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            dados["cliente_id"],
            dados["tipo_equipamento"],
            dados["marca"],
            dados["modelo"],
            dados.get("numero_serie") or None,
            dados.get("especificacoes") or None,
            dados.get("ativo", True),
        ),
        conn=conn,
    )
    assert row is not None
    return row


def atualizar_equipamento(equip_id: int, dados: dict[str, Any], conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        UPDATE public.equipamentos_clientes
        SET cliente_id = %s, tipo_equipamento = %s, marca = %s, modelo = %s,
            numero_serie = %s, especificacoes = %s, ativo = %s
        WHERE id = %s
        RETURNING *
        """,
        (
            dados["cliente_id"],
            dados["tipo_equipamento"],
            dados["marca"],
            dados["modelo"],
            dados.get("numero_serie") or None,
            dados.get("especificacoes") or None,
            dados.get("ativo", True),
            equip_id,
        ),
        conn=conn,
    )


def remover_equipamento(equip_id: int, conn: psycopg.Connection | None = None) -> int:
    return execute("DELETE FROM public.equipamentos_clientes WHERE id = %s", (equip_id,), conn=conn)


# ============================================================================
# FORNECEDORES
# ============================================================================

def listar_fornecedores(
    apenas_ativos: bool = False,
    busca: str | None = None,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if apenas_ativos:
        clauses.append("ativo = TRUE")
    if busca and busca.strip():
        like = f"%{busca.strip()}%"
        clauses.append("(razao_social ILIKE %s OR nome_fantasia ILIKE %s OR cnpj ILIKE %s)")
        params.extend([like, like, like])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return fetch_all(
        f"""
        SELECT id, razao_social, nome_fantasia, cnpj, telefone, email, bairro,
               cidade, estado, prazo_medio_entrega_dias, ativo, created_at, updated_at
        FROM public.fornecedores
        {where}
        ORDER BY razao_social ASC
        """,
        params,
        conn=conn,
    )


def buscar_fornecedor(fornecedor_id: int, conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one("SELECT * FROM public.fornecedores WHERE id = %s", (fornecedor_id,), conn=conn)


def criar_fornecedor(dados: dict[str, Any], conn: psycopg.Connection | None = None) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.fornecedores
            (razao_social, nome_fantasia, cnpj, telefone, email, bairro, cidade, estado, prazo_medio_entrega_dias, ativo)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            dados["razao_social"],
            dados.get("nome_fantasia") or None,
            dados["cnpj"],
            dados.get("telefone") or None,
            dados.get("email") or None,
            dados.get("bairro") or None,
            dados.get("cidade") or None,
            dados.get("estado") or "PE",
            int(dados.get("prazo_medio_entrega_dias", 7)),
            dados.get("ativo", True),
        ),
        conn=conn,
    )
    assert row is not None
    return row


def atualizar_fornecedor(fornecedor_id: int, dados: dict[str, Any], conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        UPDATE public.fornecedores
        SET razao_social = %s, nome_fantasia = %s, cnpj = %s, telefone = %s, email = %s,
            bairro = %s, cidade = %s, estado = %s, prazo_medio_entrega_dias = %s, ativo = %s
        WHERE id = %s
        RETURNING *
        """,
        (
            dados["razao_social"],
            dados.get("nome_fantasia") or None,
            dados["cnpj"],
            dados.get("telefone") or None,
            dados.get("email") or None,
            dados.get("bairro") or None,
            dados.get("cidade") or None,
            dados.get("estado") or "PE",
            int(dados.get("prazo_medio_entrega_dias", 7)),
            dados.get("ativo", True),
            fornecedor_id,
        ),
        conn=conn,
    )


def remover_fornecedor(fornecedor_id: int, conn: psycopg.Connection | None = None) -> int:
    return execute("DELETE FROM public.fornecedores WHERE id = %s", (fornecedor_id,), conn=conn)


# ============================================================================
# PRODUTOS E PEÇAS
# ============================================================================

def listar_produtos(
    apenas_ativos: bool = False,
    categoria: str | None = None,
    busca: str | None = None,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if apenas_ativos:
        clauses.append("ativo = TRUE")
    if categoria and categoria != "TODAS":
        clauses.append("categoria = %s")
        params.append(categoria)
    if busca and busca.strip():
        like = f"%{busca.strip()}%"
        clauses.append("(sku ILIKE %s OR nome ILIKE %s OR marca ILIKE %s OR localizacao_estoque ILIKE %s)")
        params.extend([like, like, like, like])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return fetch_all(
        f"""
        SELECT id, sku, nome, categoria, marca, preco_custo, preco_venda,
               estoque_atual, estoque_minimo, localizacao_estoque, ativo,
               created_at, updated_at
        FROM public.produtos
        {where}
        ORDER BY nome ASC
        """,
        params,
        conn=conn,
    )


def buscar_produto(produto_id: int, conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one("SELECT * FROM public.produtos WHERE id = %s", (produto_id,), conn=conn)


def criar_produto(dados: dict[str, Any], conn: psycopg.Connection | None = None) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.produtos
            (sku, nome, categoria, marca, preco_custo, preco_venda, estoque_atual, estoque_minimo, localizacao_estoque, ativo)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            dados["sku"].upper(),
            dados["nome"],
            dados["categoria"],
            dados.get("marca") or None,
            Decimal(str(dados.get("preco_custo", 0))),
            Decimal(str(dados.get("preco_venda", 0))),
            int(dados.get("estoque_atual", 0)),
            int(dados.get("estoque_minimo", 5)),
            dados.get("localizacao_estoque") or None,
            dados.get("ativo", True),
        ),
        conn=conn,
    )
    assert row is not None
    return row


def atualizar_produto(produto_id: int, dados: dict[str, Any], conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    """Atualiza dados cadastrais do produto (saldo de estoque só muda por movimentação controlada)."""
    return fetch_one(
        """
        UPDATE public.produtos
        SET sku = %s, nome = %s, categoria = %s, marca = %s,
            preco_custo = %s, preco_venda = %s, estoque_minimo = %s,
            localizacao_estoque = %s, ativo = %s
        WHERE id = %s
        RETURNING *
        """,
        (
            dados["sku"].upper(),
            dados["nome"],
            dados["categoria"],
            dados.get("marca") or None,
            Decimal(str(dados.get("preco_custo", 0))),
            Decimal(str(dados.get("preco_venda", 0))),
            int(dados.get("estoque_minimo", 5)),
            dados.get("localizacao_estoque") or None,
            dados.get("ativo", True),
            produto_id,
        ),
        conn=conn,
    )


def remover_produto(produto_id: int, conn: psycopg.Connection | None = None) -> int:
    return execute("DELETE FROM public.produtos WHERE id = %s", (produto_id,), conn=conn)


# ============================================================================
# CATÁLOGO DE SERVIÇOS TÉCNICOS
# ============================================================================

def listar_servicos(
    apenas_ativos: bool = False,
    busca: str | None = None,
    conn: psycopg.Connection | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if apenas_ativos:
        clauses.append("ativo = TRUE")
    if busca and busca.strip():
        like = f"%{busca.strip()}%"
        clauses.append("(codigo ILIKE %s OR nome ILIKE %s OR categoria_servico ILIKE %s)")
        params.extend([like, like, like])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return fetch_all(
        f"""
        SELECT id, codigo, nome, categoria_servico, descricao, valor_base,
               tempo_estimado_horas, garantia_dias, ativo, created_at, updated_at
        FROM public.servicos
        {where}
        ORDER BY nome ASC
        """,
        params,
        conn=conn,
    )


def buscar_servico(servico_id: int, conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one("SELECT * FROM public.servicos WHERE id = %s", (servico_id,), conn=conn)


def criar_servico(dados: dict[str, Any], conn: psycopg.Connection | None = None) -> dict[str, Any]:
    row = fetch_one(
        """
        INSERT INTO public.servicos
            (codigo, nome, categoria_servico, descricao, valor_base, tempo_estimado_horas, garantia_dias, ativo)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            dados["codigo"].upper(),
            dados["nome"],
            dados["categoria_servico"],
            dados.get("descricao") or None,
            Decimal(str(dados["valor_base"])),
            Decimal(str(dados.get("tempo_estimado_horas", 1.0))),
            int(dados.get("garantia_dias", 90)),
            dados.get("ativo", True),
        ),
        conn=conn,
    )
    assert row is not None
    return row


def atualizar_servico(servico_id: int, dados: dict[str, Any], conn: psycopg.Connection | None = None) -> dict[str, Any] | None:
    return fetch_one(
        """
        UPDATE public.servicos
        SET codigo = %s, nome = %s, categoria_servico = %s, descricao = %s,
            valor_base = %s, tempo_estimado_horas = %s, garantia_dias = %s, ativo = %s
        WHERE id = %s
        RETURNING *
        """,
        (
            dados["codigo"].upper(),
            dados["nome"],
            dados["categoria_servico"],
            dados.get("descricao") or None,
            Decimal(str(dados["valor_base"])),
            Decimal(str(dados.get("tempo_estimado_horas", 1.0))),
            int(dados.get("garantia_dias", 90)),
            dados.get("ativo", True),
            servico_id,
        ),
        conn=conn,
    )


def remover_servico(servico_id: int, conn: psycopg.Connection | None = None) -> int:
    return execute("DELETE FROM public.servicos WHERE id = %s", (servico_id,), conn=conn)
