"""Serviço de Cadastros Base com validações de domínio e proteção de integridade referencial."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import psycopg

from src.database import get_transaction
from src.domain.enums import (
    CARGOS,
    CATEGORIAS_PRODUTO,
    CATEGORIAS_SERVICO,
    ORIGENS_CAPTACAO,
    TIPOS_CLIENTE,
    TIPOS_EQUIPAMENTO,
)
from src.domain.validators import (
    BusinessRuleError,
    to_money,
    validate_cnpj,
    validate_cpf_cnpj,
    validate_email,
    validate_non_empty,
)
from src.repositories import cadastros_repo, estoque_repo, usuarios_repo


def _handle_db_error(exc: Exception, entidade: str) -> None:
    if isinstance(exc, psycopg.errors.UniqueViolation):
        raise BusinessRuleError(f"Já existe um registro de {entidade} com este identificador único (CPF/CNPJ, SKU, código ou e-mail).") from exc
    if isinstance(exc, psycopg.errors.ForeignKeyViolation):
        raise BusinessRuleError(
            f"Não é possível excluir este registro de {entidade} pois ele já possui histórico operacional vinculado. "
            "Para preservar a integridade dos dados e do BI, desative o registro (Ativo = Não)."
        ) from exc
    raise exc


# ============================================================================
# USUÁRIOS
# ============================================================================

def criar_usuario(email: str, nome: str, cargo: str, ativo: bool = True, conn: psycopg.Connection | None = None) -> dict[str, Any]:
    clean_email = validate_email(email)
    clean_nome = validate_non_empty(nome, "Nome")
    if cargo not in CARGOS:
        raise BusinessRuleError(f"Cargo inválido: {cargo}.")
    try:
        return usuarios_repo.criar_usuario(clean_email, clean_nome, cargo, ativo, conn=conn)
    except Exception as exc:
        _handle_db_error(exc, "Usuário")
        raise


def atualizar_usuario(
    usuario_id: int,
    nome: str,
    cargo: str,
    ativo: bool,
    usuario_logado_id: int | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    clean_nome = validate_non_empty(nome, "Nome")
    if cargo not in CARGOS:
        raise BusinessRuleError(f"Cargo inválido: {cargo}.")
    if usuario_logado_id is not None and usuario_id == usuario_logado_id and (not ativo or cargo != "ADMIN"):
        raise BusinessRuleError("Você não pode desativar ou remover o perfil ADMIN da própria conta em uso.")
    updated = usuarios_repo.atualizar_usuario(usuario_id, clean_nome, cargo, ativo, conn=conn)
    if not updated:
        raise BusinessRuleError("Usuário não encontrado.")
    return updated


# ============================================================================
# CLIENTES
# ============================================================================

def salvar_cliente(dados: dict[str, Any], cliente_id: int | None = None, conn: psycopg.Connection | None = None) -> dict[str, Any]:
    nome = validate_non_empty(dados.get("nome", ""), "Nome")
    tipo = dados.get("tipo_cliente", "PF")
    if tipo not in TIPOS_CLIENTE:
        raise BusinessRuleError("Tipo de cliente deve ser PF ou PJ.")
    cpf_cnpj = validate_cpf_cnpj(dados.get("cpf_cnpj", ""), tipo)
    telefone = validate_non_empty(dados.get("telefone", ""), "Telefone")
    origem = dados.get("origem_captacao", "BALCAO")
    if origem not in ORIGENS_CAPTACAO:
        raise BusinessRuleError("Origem de captação inválida.")

    payload = {
        **dados,
        "nome": nome,
        "tipo_cliente": tipo,
        "cpf_cnpj": cpf_cnpj,
        "telefone": telefone,
        "origem_captacao": origem,
    }
    try:
        if cliente_id is None:
            return cadastros_repo.criar_cliente(payload, conn=conn)
        updated = cadastros_repo.atualizar_cliente(cliente_id, payload, conn=conn)
        if not updated:
            raise BusinessRuleError("Cliente não encontrado.")
        return updated
    except Exception as exc:
        _handle_db_error(exc, "Cliente")
        raise


def excluir_cliente(cliente_id: int, conn: psycopg.Connection | None = None) -> None:
    try:
        cadastros_repo.remover_cliente(cliente_id, conn=conn)
    except Exception as exc:
        _handle_db_error(exc, "Cliente")


# ============================================================================
# EQUIPAMENTOS
# ============================================================================

def salvar_equipamento(dados: dict[str, Any], equip_id: int | None = None, conn: psycopg.Connection | None = None) -> dict[str, Any]:
    if not dados.get("cliente_id"):
        raise BusinessRuleError("Selecione o cliente proprietário do equipamento.")
    tipo = dados.get("tipo_equipamento", "")
    if tipo not in TIPOS_EQUIPAMENTO:
        raise BusinessRuleError("Tipo de equipamento inválido.")
    marca = validate_non_empty(dados.get("marca", ""), "Marca")
    modelo = validate_non_empty(dados.get("modelo", ""), "Modelo")

    payload = {**dados, "tipo_equipamento": tipo, "marca": marca, "modelo": modelo}
    try:
        if equip_id is None:
            return cadastros_repo.criar_equipamento(payload, conn=conn)
        updated = cadastros_repo.atualizar_equipamento(equip_id, payload, conn=conn)
        if not updated:
            raise BusinessRuleError("Equipamento não encontrado.")
        return updated
    except Exception as exc:
        _handle_db_error(exc, "Equipamento")
        raise


def excluir_equipamento(equip_id: int, conn: psycopg.Connection | None = None) -> None:
    try:
        cadastros_repo.remover_equipamento(equip_id, conn=conn)
    except Exception as exc:
        _handle_db_error(exc, "Equipamento")


# ============================================================================
# FORNECEDORES
# ============================================================================

def salvar_fornecedor(dados: dict[str, Any], fornecedor_id: int | None = None, conn: psycopg.Connection | None = None) -> dict[str, Any]:
    razao = validate_non_empty(dados.get("razao_social", ""), "Razão Social")
    cnpj = validate_cnpj(dados.get("cnpj", ""))
    prazo = int(dados.get("prazo_medio_entrega_dias", 7))
    if prazo < 0:
        raise BusinessRuleError("Prazo médio de entrega não pode ser negativo.")
    payload = {**dados, "razao_social": razao, "cnpj": cnpj, "prazo_medio_entrega_dias": prazo}
    try:
        if fornecedor_id is None:
            return cadastros_repo.criar_fornecedor(payload, conn=conn)
        updated = cadastros_repo.atualizar_fornecedor(fornecedor_id, payload, conn=conn)
        if not updated:
            raise BusinessRuleError("Fornecedor não encontrado.")
        return updated
    except Exception as exc:
        _handle_db_error(exc, "Fornecedor")
        raise


def excluir_fornecedor(fornecedor_id: int, conn: psycopg.Connection | None = None) -> None:
    try:
        cadastros_repo.remover_fornecedor(fornecedor_id, conn=conn)
    except Exception as exc:
        _handle_db_error(exc, "Fornecedor")


# ============================================================================
# PRODUTOS E PEÇAS
# ============================================================================

def salvar_produto(
    dados: dict[str, Any],
    usuario_id: int,
    produto_id: int | None = None,
    conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    sku = validate_non_empty(dados.get("sku", ""), "SKU").upper()
    nome = validate_non_empty(dados.get("nome", ""), "Nome do Produto")
    categoria = dados.get("categoria", "")
    if categoria not in CATEGORIAS_PRODUTO:
        raise BusinessRuleError("Categoria de produto inválida.")
    custo = to_money(dados.get("preco_custo", 0))
    venda = to_money(dados.get("preco_venda", 0))
    if custo < Decimal("0.00") or venda < Decimal("0.00"):
        raise BusinessRuleError("Preços de custo e venda não podem ser negativos.")
    est_min = int(dados.get("estoque_minimo", 5))
    est_inicial = int(dados.get("estoque_atual", 0))
    if est_min < 0 or est_inicial < 0:
        raise BusinessRuleError("Estoque inicial e estoque mínimo não podem ser negativos.")

    payload = {
        **dados,
        "sku": sku,
        "nome": nome,
        "categoria": categoria,
        "preco_custo": custo,
        "preco_venda": venda,
        "estoque_atual": est_inicial,
        "estoque_minimo": est_min,
    }
    try:
        with get_transaction(conn) as tx:
            if produto_id is None:
                produto = cadastros_repo.criar_produto(payload, conn=tx)
                # Rastreabilidade: se cadastrado já com saldo inicial > 0, registra no log imutável
                if est_inicial > 0:
                    estoque_repo.inserir_movimentacao(
                        produto_id=produto["id"],
                        usuario_id=usuario_id,
                        tipo_movimentacao="AJUSTE_POSITIVO",
                        origem="INVENTARIO_MANUAL",
                        referencia_id=None,
                        quantidade=est_inicial,
                        custo_unitario_momento=custo,
                        saldo_anterior=0,
                        saldo_posterior=est_inicial,
                        observacao="Saldo inicial no cadastro do produto",
                        data_movimentacao=None,
                        conn=tx,
                    )
                return produto
            updated = cadastros_repo.atualizar_produto(produto_id, payload, conn=tx)
            if not updated:
                raise BusinessRuleError("Produto não encontrado.")
            return updated
    except Exception as exc:
        _handle_db_error(exc, "Produto")
        raise


def excluir_produto(produto_id: int, conn: psycopg.Connection | None = None) -> None:
    try:
        cadastros_repo.remover_produto(produto_id, conn=conn)
    except Exception as exc:
        _handle_db_error(exc, "Produto")


# ============================================================================
# SERVIÇOS TÉCNICOS
# ============================================================================

def salvar_servico(dados: dict[str, Any], servico_id: int | None = None, conn: psycopg.Connection | None = None) -> dict[str, Any]:
    codigo = validate_non_empty(dados.get("codigo", ""), "Código do Serviço").upper()
    nome = validate_non_empty(dados.get("nome", ""), "Nome do Serviço")
    categoria = dados.get("categoria_servico", "")
    if categoria not in CATEGORIAS_SERVICO:
        raise BusinessRuleError("Categoria de serviço inválida.")
    valor_base = to_money(dados.get("valor_base", 0))
    tempo_horas = Decimal(str(dados.get("tempo_estimado_horas", 1.0)))
    garantia = int(dados.get("garantia_dias", 90))
    if valor_base < Decimal("0.00"):
        raise BusinessRuleError("Valor base não pode ser negativo.")
    if tempo_horas <= Decimal("0.00"):
        raise BusinessRuleError("Tempo estimado deve ser maior que zero.")
    if garantia < 0:
        raise BusinessRuleError("Garantia em dias não pode ser negativa.")

    payload = {
        **dados,
        "codigo": codigo,
        "nome": nome,
        "categoria_servico": categoria,
        "valor_base": valor_base,
        "tempo_estimado_horas": tempo_horas,
        "garantia_dias": garantia,
    }
    try:
        if servico_id is None:
            return cadastros_repo.criar_servico(payload, conn=conn)
        updated = cadastros_repo.atualizar_servico(servico_id, payload, conn=conn)
        if not updated:
            raise BusinessRuleError("Serviço não encontrado.")
        return updated
    except Exception as exc:
        _handle_db_error(exc, "Serviço")
        raise


def excluir_servico(servico_id: int, conn: psycopg.Connection | None = None) -> None:
    try:
        cadastros_repo.remover_servico(servico_id, conn=conn)
    except Exception as exc:
        _handle_db_error(exc, "Serviço")
