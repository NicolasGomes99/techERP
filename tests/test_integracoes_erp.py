"""Testes unitários e de integração ponta-a-ponta das regras de negócio do TechERP."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from src.auth import usuario_tem_permissao
from src.domain.validators import (
    BusinessRuleError,
    calculate_weighted_average_cost,
    validate_cpf_cnpj,
)
from src.repositories import cadastros_repo, estoque_repo, financeiro_repo, usuarios_repo
from src.services import (
    cadastros_service,
    compras_service,
    estoque_service,
    financeiro_service,
    os_service,
    vendas_service,
)
from src.utils.pdf_generator import gerar_comprovante_os_pdf, gerar_comprovante_venda_pdf


# ============================================================================
# TESTES UNITÁRIOS (RODAM SEM BANCO DE DADOS)
# ============================================================================

def test_custo_medio_ponderado():
    # Estoque zerado assume o custo de entrada
    assert calculate_weighted_average_cost(0, Decimal("0.00"), 10, Decimal("200.00")) == Decimal("200.00")
    # 10 un a R$ 200 + 10 un a R$ 240 = 20 un a R$ 220
    assert calculate_weighted_average_cost(10, Decimal("200.00"), 10, Decimal("240.00")) == Decimal("220.00")
    # 4 un a R$ 100 + 2 un a R$ 130 = 660 / 6 = R$ 110
    assert calculate_weighted_average_cost(4, Decimal("100.00"), 2, Decimal("130.00")) == Decimal("110.00")


def test_validacao_cpf_cnpj():
    assert validate_cpf_cnpj("123.456.789-01", "PF") == "123.456.789-01"
    assert validate_cpf_cnpj("11.222.333/0001-81", "PJ") == "11.222.333/0001-81"
    with pytest.raises(BusinessRuleError):
        validate_cpf_cnpj("12345", "PF")
    with pytest.raises(BusinessRuleError):
        validate_cpf_cnpj("123.456.789-01", "PJ")


def test_matriz_rbac():
    assert usuario_tem_permissao({"cargo": "ADMIN"}, "usuarios") is True
    assert usuario_tem_permissao({"cargo": "TECNICO"}, "usuarios") is False
    assert usuario_tem_permissao({"cargo": "TECNICO"}, "ordens_servico") is True
    assert usuario_tem_permissao({"cargo": "TECNICO"}, "financeiro") is False
    assert usuario_tem_permissao({"cargo": "VENDEDOR"}, "vendas") is True
    assert usuario_tem_permissao({"cargo": "VENDEDOR"}, "compras") is False
    assert usuario_tem_permissao({"cargo": "FINANCEIRO"}, "financeiro") is True
    assert usuario_tem_permissao({"cargo": "FINANCEIRO"}, "compras") is True


def test_geracao_comprovantes_pdf():
    venda = {
        "id": 99,
        "status": "CONCLUIDA",
        "cliente_nome": "João da Silva",
        "cliente_cpf_cnpj": "123.456.789-01",
        "data_venda": date.today(),
        "forma_pagamento": "PIX",
        "usuario_nome": "Rafael",
        "valor_bruto": Decimal("350.00"),
        "desconto": Decimal("20.00"),
        "valor_total": Decimal("330.00"),
        "observacoes": "Garantia de 90 dias.",
    }
    itens = [{"sku": "SSD-500", "produto_nome": "SSD NVMe 500GB", "quantidade": 1, "preco_unitario": Decimal("350.00"), "subtotal": Decimal("350.00")}]
    pdf_v = gerar_comprovante_venda_pdf(venda, itens)
    assert pdf_v.startswith(b"%PDF")
    assert len(pdf_v) > 800

    os_data = {
        "id": 42,
        "status": "CONCLUIDA",
        "prioridade": "ALTA",
        "cliente_nome": "Maria Souza",
        "cliente_telefone": "(87) 99999-0000",
        "tipo_equipamento": "NOTEBOOK",
        "marca": "Dell",
        "modelo": "Inspiron 15",
        "numero_serie": "SN123",
        "tecnico_nome": "Lucas",
        "data_abertura": date.today(),
        "data_prevista_entrega": date.today() + timedelta(days=3),
        "is_garantia": False,
        "defeito_relatado": "Não liga",
        "diagnostico_tecnico": "Curto na fonte",
        "solucao_aplicada": "Reparo concluído",
        "valor_pecas": Decimal("200.00"),
        "valor_servicos": Decimal("150.00"),
        "desconto": Decimal("0.00"),
        "valor_total": Decimal("350.00"),
        "forma_pagamento": "PIX",
    }
    pdf_os = gerar_comprovante_os_pdf(
        os_data,
        [{"sku": "BAT-01", "produto_nome": "Bateria Dell", "quantidade": 1, "preco_unitario": Decimal("200.00"), "subtotal": Decimal("200.00")}],
        [{"codigo": "SRV-01", "servico_nome": "Reparo de Fonte", "garantia_dias": 90, "valor_cobrado": Decimal("150.00")}],
    )
    assert pdf_os.startswith(b"%PDF")
    assert len(pdf_os) > 800


# ============================================================================
# TESTES DE INTEGRAÇÃO PONTA-A-PONTA (COM ROLLBACK AUTOMÁTICO NO POSTGRESQL)
# ============================================================================

def _setup_entidades_teste(tx):
    user = usuarios_repo.criar_usuario("teste.erp@ufape.edu.br", "Operador Teste", "ADMIN", True, conn=tx)
    forn = cadastros_service.salvar_fornecedor(
        {"razao_social": "Fornecedor Teste SA", "cnpj": "99.888.777/0001-66", "prazo_medio_entrega_dias": 5},
        conn=tx,
    )
    cli1 = cadastros_service.salvar_cliente(
        {"nome": "Cliente Um", "tipo_cliente": "PF", "cpf_cnpj": "911.222.333-44", "telefone": "87999990001"},
        conn=tx,
    )
    cli2 = cadastros_service.salvar_cliente(
        {"nome": "Cliente Dois", "tipo_cliente": "PF", "cpf_cnpj": "922.333.444-55", "telefone": "87999990002"},
        conn=tx,
    )
    eq1 = cadastros_service.salvar_equipamento(
        {"cliente_id": cli1["id"], "tipo_equipamento": "NOTEBOOK", "marca": "Dell", "modelo": "XPS 13"},
        conn=tx,
    )
    eq2 = cadastros_service.salvar_equipamento(
        {"cliente_id": cli2["id"], "tipo_equipamento": "SMARTPHONE", "marca": "Apple", "modelo": "iPhone 14"},
        conn=tx,
    )
    prod = cadastros_service.salvar_produto(
        {
            "sku": "TST-SSD-999",
            "nome": "SSD Teste 1TB",
            "categoria": "HARDWARE",
            "preco_custo": Decimal("200.00"),
            "preco_venda": Decimal("350.00"),
            "estoque_atual": 0,
            "estoque_minimo": 2,
        },
        usuario_id=user["id"],
        conn=tx,
    )
    srv = cadastros_service.salvar_servico(
        {
            "codigo": "TST-SRV-01",
            "nome": "Instalação Teste",
            "categoria_servico": "UPGRADE_MONTAGEM",
            "valor_base": Decimal("120.00"),
            "tempo_estimado_horas": Decimal("1.5"),
            "garantia_dias": 90,
        },
        conn=tx,
    )
    return user, forn, cli1, cli2, eq1, eq2, prod, srv


def test_fluxo_compra_cmp_estoque_financeiro(db_tx):
    user, forn, _, _, _, _, prod, _ = _setup_entidades_teste(db_tx)

    # Compra 1: 4 un a R$ 200 + R$ 50 frete = R$ 850
    c1 = compras_service.criar_compra(
        fornecedor_id=forn["id"],
        usuario_id=user["id"],
        itens=[{"produto_id": prod["id"], "quantidade": 4, "custo_unitario": Decimal("200.00")}],
        valor_frete=Decimal("50.00"),
        conn=db_tx,
    )
    assert c1["valor_total"] == Decimal("850.00")
    compras_service.receber_compra(compra_id=c1["id"], usuario_id=user["id"], conn=db_tx)

    p_atual = cadastros_repo.buscar_produto(prod["id"], conn=db_tx)
    assert p_atual["estoque_atual"] == 4
    assert p_atual["preco_custo"] == Decimal("200.00")

    # Compra 2: 4 un a R$ 240 -> CMP esperado: R$ 220,00
    c2 = compras_service.criar_compra(
        fornecedor_id=forn["id"],
        usuario_id=user["id"],
        itens=[{"produto_id": prod["id"], "quantidade": 4, "custo_unitario": Decimal("240.00")}],
        conn=db_tx,
    )
    compras_service.receber_compra(compra_id=c2["id"], usuario_id=user["id"], conn=db_tx)

    p_atual = cadastros_repo.buscar_produto(prod["id"], conn=db_tx)
    assert p_atual["estoque_atual"] == 8
    assert p_atual["preco_custo"] == Decimal("220.00")

    # Título financeiro gerado como PAGAR / PENDENTE
    titulo = financeiro_repo.buscar_ativo_por_origem("COMPRA", c1["id"], conn=db_tx)
    assert titulo is not None
    assert titulo["tipo"] == "PAGAR"
    assert titulo["status"] == "PENDENTE"
    assert titulo["valor"] == Decimal("850.00")


def test_fluxo_venda_orcamento_bloqueio_saldo_e_estorno(db_tx):
    user, forn, cli1, _, _, _, prod, _ = _setup_entidades_teste(db_tx)

    # Alimenta 3 unidades no estoque
    comp = compras_service.criar_compra(
        fornecedor_id=forn["id"],
        usuario_id=user["id"],
        itens=[{"produto_id": prod["id"], "quantidade": 3, "custo_unitario": Decimal("200.00")}],
        conn=db_tx,
    )
    compras_service.receber_compra(compra_id=comp["id"], usuario_id=user["id"], conn=db_tx)

    # Orçamento não deve baixar estoque nem gerar título
    orc = vendas_service.criar_venda(
        usuario_id=user["id"],
        itens=[{"produto_id": prod["id"], "quantidade": 2, "preco_unitario": Decimal("350.00")}],
        forma_pagamento="PIX",
        cliente_id=cli1["id"],
        salvar_como_orcamento=True,
        conn=db_tx,
    )
    assert cadastros_repo.buscar_produto(prod["id"], conn=db_tx)["estoque_atual"] == 3
    assert financeiro_repo.buscar_ativo_por_origem("VENDA_BALCAO", orc["id"], conn=db_tx) is None

    # Converter orçamento em venda concluída (PIX -> nasce PAGO, não conciliado)
    vendas_service.converter_orcamento_em_venda(venda_id=orc["id"], usuario_id=user["id"], conn=db_tx)
    assert cadastros_repo.buscar_produto(prod["id"], conn=db_tx)["estoque_atual"] == 1
    titulo = financeiro_repo.buscar_ativo_por_origem("VENDA_BALCAO", orc["id"], conn=db_tx)
    assert titulo is not None and titulo["status"] == "PAGO" and titulo["conciliado"] is False

    # Bloqueia venda acima do saldo disponível (restam 1, tenta vender 2)
    with pytest.raises(BusinessRuleError, match="Estoque insuficiente"):
        vendas_service.criar_venda(
            usuario_id=user["id"],
            itens=[{"produto_id": prod["id"], "quantidade": 2, "preco_unitario": Decimal("350.00")}],
            forma_pagamento="DINHEIRO",
            conn=db_tx,
        )

    # Cancelar venda devolve estoque (1 -> 3) e lança estorno financeiro
    vendas_service.cancelar_venda(venda_id=orc["id"], usuario_id=user["id"], motivo="Teste estorno", conn=db_tx)
    assert cadastros_repo.buscar_produto(prod["id"], conn=db_tx)["estoque_atual"] == 3


def test_fluxo_os_integridade_baixa_na_aprovacao_garantia_e_estorno(db_tx):
    user, forn, cli1, _, eq1, eq2, prod, srv = _setup_entidades_teste(db_tx)

    # Alimenta 5 unidades no estoque
    comp = compras_service.criar_compra(
        fornecedor_id=forn["id"],
        usuario_id=user["id"],
        itens=[{"produto_id": prod["id"], "quantidade": 5, "custo_unitario": Decimal("200.00")}],
        conn=db_tx,
    )
    compras_service.receber_compra(compra_id=comp["id"], usuario_id=user["id"], conn=db_tx)

    # Deve impedir abrir OS do cli1 com equipamento do cli2!
    with pytest.raises(BusinessRuleError, match="não pertence ao cliente"):
        os_service.abrir_os(
            cliente_id=cli1["id"],
            equipamento_id=eq2["id"],
            tecnico_id=user["id"],
            prioridade="NORMAL",
            categoria_defeito="HARDWARE",
            defeito_relatado="Teste vínculo cruzado",
            data_prevista_entrega=date.today() + timedelta(days=2),
            conn=db_tx,
        )

    # Abre OS válida + adiciona 2 peças (antes de aprovar NÃO baixa estoque)
    o = os_service.abrir_os(
        cliente_id=cli1["id"],
        equipamento_id=eq1["id"],
        tecnico_id=user["id"],
        prioridade="ALTA",
        categoria_defeito="HARDWARE",
        defeito_relatado="Upgrade SSD",
        data_prevista_entrega=date.today() + timedelta(days=2),
        conn=db_tx,
    )
    os_service.adicionar_peca_os(os_id=o["id"], produto_id=prod["id"], quantidade=2, usuario_id=user["id"], conn=db_tx)
    os_service.adicionar_servico_os(os_id=o["id"], servico_id=srv["id"], conn=db_tx)
    assert cadastros_repo.buscar_produto(prod["id"], conn=db_tx)["estoque_atual"] == 5

    # Ao aprovar e iniciar reparo -> baixa imediata das 2 peças (5 -> 3)
    os_service.alterar_status_os(os_id=o["id"], novo_status="APROVADA_EM_REPARO", usuario_id=user["id"], conn=db_tx)
    assert cadastros_repo.buscar_produto(prod["id"], conn=db_tx)["estoque_atual"] == 3

    # Concluir OS normal -> gera título RECEBER (2*350 + 120 = 820)
    os_service.alterar_status_os(
        os_id=o["id"],
        novo_status="CONCLUIDA",
        usuario_id=user["id"],
        forma_pagamento="BOLETO",
        liquidar_no_ato=False,
        conn=db_tx,
    )
    titulo = financeiro_repo.buscar_ativo_por_origem("ORDEM_SERVICO", o["id"], conn=db_tx)
    assert titulo is not None
    assert titulo["valor"] == Decimal("820.00")
    assert titulo["status"] == "PENDENTE"

    # OS em Garantia sem custo -> conclui sem gerar título financeiro
    o_gar = os_service.abrir_os(
        cliente_id=cli1["id"],
        equipamento_id=eq1["id"],
        tecnico_id=user["id"],
        prioridade="URGENTE",
        categoria_defeito="HARDWARE",
        defeito_relatado="Retorno garantia",
        data_prevista_entrega=date.today() + timedelta(days=1),
        is_garantia=True,
        os_origem_garantia_id=o["id"],
        conn=db_tx,
    )
    os_service.alterar_status_os(os_id=o_gar["id"], novo_status="APROVADA_EM_REPARO", usuario_id=user["id"], conn=db_tx)
    os_service.alterar_status_os(os_id=o_gar["id"], novo_status="CONCLUIDA", usuario_id=user["id"], conn=db_tx)
    assert financeiro_repo.buscar_ativo_por_origem("ORDEM_SERVICO", o_gar["id"], conn=db_tx) is None

    # Cancelamento de OS em reparo estorna peça baixada
    o_canc = os_service.abrir_os(
        cliente_id=cli1["id"],
        equipamento_id=eq1["id"],
        tecnico_id=user["id"],
        prioridade="NORMAL",
        categoria_defeito="HARDWARE",
        defeito_relatado="Cancelamento teste",
        data_prevista_entrega=date.today() + timedelta(days=2),
        conn=db_tx,
    )
    os_service.adicionar_peca_os(os_id=o_canc["id"], produto_id=prod["id"], quantidade=1, usuario_id=user["id"], conn=db_tx)
    os_service.alterar_status_os(os_id=o_canc["id"], novo_status="APROVADA_EM_REPARO", usuario_id=user["id"], conn=db_tx)
    assert cadastros_repo.buscar_produto(prod["id"], conn=db_tx)["estoque_atual"] == 2
    os_service.alterar_status_os(
        os_id=o_canc["id"],
        novo_status="CANCELADA",
        usuario_id=user["id"],
        motivo_rejeicao_cancelamento="Cliente cancelou reparo",
        conn=db_tx,
    )
    assert cadastros_repo.buscar_produto(prod["id"], conn=db_tx)["estoque_atual"] == 3


def test_fluxo_financeiro_atraso_dinamico_baixa_e_conciliacao(db_tx):
    user, _, _, _, _, _, _, _ = _setup_entidades_teste(db_tx)

    # Título vencido há 5 dias deve aparecer automaticamente como ATRASADO na view!
    venc_passado = date.today() - timedelta(days=5)
    t = financeiro_service.criar_lancamento_manual(
        usuario_id=user["id"],
        tipo="PAGAR",
        categoria_financeira="DESPESA_FIXA",
        descricao="Energia Teste Vencida",
        valor=Decimal("400.00"),
        data_competencia=venc_passado,
        data_vencimento=venc_passado,
        ja_pago=False,
        conn=db_tx,
    )
    view_row = financeiro_repo.buscar_por_id(t["id"], conn=db_tx)
    assert view_row is not None
    assert view_row["status_efetivo"] == "ATRASADO"
    assert view_row["dias_atraso"] == 5

    # Baixa + Conciliação
    financeiro_service.baixar_titulo(lancamento_id=t["id"], forma_pagamento="PIX", conn=db_tx)
    financeiro_service.conciliar_titulo(lancamento_id=t["id"], usuario_id=user["id"], conciliado=True, conn=db_tx)
    view_after = financeiro_repo.buscar_por_id(t["id"], conn=db_tx)
    assert view_after["status_efetivo"] == "PAGO"
    assert view_after["conciliado"] is True

    # Ajuste manual de inventário também exige motivo e bloqueia saldo negativo
    p = cadastros_service.salvar_produto(
        {"sku": "TST-INV-01", "nome": "Cabo Teste", "categoria": "ACESSORIO", "estoque_atual": 1},
        usuario_id=user["id"],
        conn=db_tx,
    )
    with pytest.raises(BusinessRuleError, match="maior que o saldo atual"):
        estoque_service.ajustar_inventario(
            produto_id=p["id"],
            tipo_ajuste="AJUSTE_NEGATIVO",
            quantidade=5,
            usuario_id=user["id"],
            observacao="Teste negativo",
            conn=db_tx,
        )
    movs = estoque_repo.listar_movimentacoes(produto_id=p["id"], conn=db_tx)
    assert len(movs) == 1
