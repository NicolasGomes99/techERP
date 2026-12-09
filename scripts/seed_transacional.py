"""
Carga inicial transacional (Seed) do TechERP.

Executa os próprios serviços do ERP (compras, estoque, vendas, ordens de serviço
e financeiro) ao longo dos últimos 5 meses, garantindo 100% de consistência matemática
entre saldo de estoque, movimentações imutáveis, custo médio ponderado e títulos financeiros.

Uso:
    python scripts/seed_transacional.py
"""

from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Carrega [database].url de .streamlit/secrets.toml caso DATABASE_URL não esteja no ambiente
if not os.getenv("DATABASE_URL"):
    secrets_path = ROOT / ".streamlit" / "secrets.toml"
    if secrets_path.exists():
        import tomllib

        with secrets_path.open("rb") as f:
            data = tomllib.load(f)
        db_url = data.get("database", {}).get("url")
        if db_url:
            os.environ["DATABASE_URL"] = db_url

from src.database import close_pool, fetch_one, get_transaction
from src.repositories import cadastros_repo, usuarios_repo
from src.services import (
    cadastros_service,
    compras_service,
    estoque_service,
    financeiro_service,
    os_service,
    vendas_service,
)


def _dt(days_ago: int, hour: int = 10) -> datetime:
    d = date.today() - timedelta(days=days_ago)
    return datetime(d.year, d.month, d.day, hour, 0, tzinfo=timezone.utc)


def run_seed() -> None:
    existing_prod = fetch_one("SELECT COUNT(*) AS total FROM public.produtos")
    if existing_prod and int(existing_prod["total"]) > 0:
        print("Banco já possui produtos cadastrados. Seed ignorado para preservar dados existentes.")
        return

    print("Iniciando carga transacional realista (últimos 5 meses)...")

    # 1. Garantir admins + cadastrar equipe operacional
    usuarios_repo.garantir_admins_bootstrap(
        ("nicolas.gomes@ufape.edu.br", "assuero.ximenes@ufape.edu.br")
    )
    admin = usuarios_repo.buscar_por_email("nicolas.gomes@ufape.edu.br")
    assert admin is not None

    def _get_or_create_user(email: str, nome: str, cargo: str) -> dict:
        u = usuarios_repo.buscar_por_email(email)
        return u or cadastros_service.criar_usuario(email=email, nome=nome, cargo=cargo, ativo=True)

    tec_lucas = _get_or_create_user("lucas.tecnico@techerp.local", "Lucas Almeida", "TECNICO")
    tec_mariana = _get_or_create_user("mariana.tecnica@techerp.local", "Mariana Costa", "TECNICO")
    vend_rafael = _get_or_create_user("rafael.vendas@techerp.local", "Rafael Moura", "VENDEDOR")
    fin_carla = _get_or_create_user("carla.financeiro@techerp.local", "Carla Nogueira", "FINANCEIRO")

    # 2. Fornecedores
    fornecedores_data = [
        {"razao_social": "Nordeste Hardware Distribuidora Ltda", "nome_fantasia": "Nordeste Tech", "cnpj": "11.222.333/0001-81", "telefone": "(81) 3221-4400", "email": "vendas@nordestetech.com.br", "bairro": "Boa Viagem", "cidade": "Recife", "estado": "PE", "prazo_medio_entrega_dias": 4},
        {"razao_social": "Agreste Peças e Componentes ME", "nome_fantasia": "Agreste Parts", "cnpj": "22.333.444/0001-92", "telefone": "(87) 3761-2100", "email": "pedidos@agresteparts.com.br", "bairro": "Heliópolis", "cidade": "Garanhuns", "estado": "PE", "prazo_medio_entrega_dias": 2},
        {"razao_social": "Brasil Mobile Displays Importadora SA", "nome_fantasia": "BR Displays", "cnpj": "33.444.555/0001-03", "telefone": "(11) 4002-8899", "email": "comercial@brdisplays.com.br", "bairro": "Santa Ifigênia", "cidade": "São Paulo", "estado": "SP", "prazo_medio_entrega_dias": 8},
        {"razao_social": "Caruaru Periféricos e Redes Ltda", "nome_fantasia": "Caruaru Net", "cnpj": "44.555.666/0001-14", "telefone": "(81) 3721-9090", "email": "contato@caruarunet.com.br", "bairro": "Maurício de Nassau", "cidade": "Caruaru", "estado": "PE", "prazo_medio_entrega_dias": 3},
    ]
    fornecedores = [cadastros_service.salvar_fornecedor(f) for f in fornecedores_data]

    # 3. Clientes PF e PJ (bairros e origens variados p/ BI)
    clientes_data = [
        {"nome": "João Pedro Silva", "tipo_cliente": "PF", "cpf_cnpj": "123.456.789-01", "telefone": "(87) 99911-2233", "email": "joao.silva@email.com", "endereco": "Av. Santo Antônio, 412", "bairro": "Centro", "cidade": "Garanhuns", "estado": "PE", "origem_captacao": "GOOGLE"},
        {"nome": "Beatriz Ferreira Lima", "tipo_cliente": "PF", "cpf_cnpj": "234.567.890-12", "telefone": "(87) 99822-3344", "email": "beatriz.lima@email.com", "endereco": "Rua Dr. José Mariano, 88", "bairro": "Heliópolis", "cidade": "Garanhuns", "estado": "PE", "origem_captacao": "INSTAGRAM"},
        {"nome": "Clínica Vida Agreste Ltda", "tipo_cliente": "PJ", "cpf_cnpj": "55.666.777/0001-25", "telefone": "(87) 3762-1122", "email": "ti@clinicavidaagreste.com.br", "endereco": "Av. Rui Barbosa, 950", "bairro": "Heliópolis", "cidade": "Garanhuns", "estado": "PE", "origem_captacao": "INDICACAO"},
        {"nome": "Carlos Eduardo Cavalcanti", "tipo_cliente": "PF", "cpf_cnpj": "345.678.901-23", "telefone": "(87) 99733-4455", "email": "carlos.edu@email.com", "endereco": "Rua Ernesto Dourado, 205", "bairro": "Aloísio Pinto", "cidade": "Garanhuns", "estado": "PE", "origem_captacao": "BALCAO"},
        {"nome": "Escritório Contábil Melo & Associados", "tipo_cliente": "PJ", "cpf_cnpj": "66.777.888/0001-36", "telefone": "(87) 3761-8800", "email": "suporte@melocontabil.com.br", "endereco": "Praça Souto Filho, 45", "bairro": "Centro", "cidade": "Garanhuns", "estado": "PE", "origem_captacao": "INDICACAO"},
        {"nome": "Amanda Oliveira Santos", "tipo_cliente": "PF", "cpf_cnpj": "456.789.012-34", "telefone": "(87) 99644-5566", "email": "amanda.santos@email.com", "endereco": "Rua São Vicente, 120", "bairro": "Boa Vista", "cidade": "Garanhuns", "estado": "PE", "origem_captacao": "INSTAGRAM"},
        {"nome": "Thiago Henrique Barros", "tipo_cliente": "PF", "cpf_cnpj": "567.890.123-45", "telefone": "(81) 99555-6677", "email": "thiago.barros@email.com", "endereco": "Av. Agamenon Magalhães, 300", "bairro": "Maurício de Nassau", "cidade": "Caruaru", "estado": "PE", "origem_captacao": "GOOGLE"},
        {"nome": "Colégio Saber do Agreste S/S", "tipo_cliente": "PJ", "cpf_cnpj": "77.888.999/0001-47", "telefone": "(87) 3762-5599", "email": "secretaria@colegiosaber.edu.br", "endereco": "Rua Manoel Clemente, 70", "bairro": "São José", "cidade": "Garanhuns", "estado": "PE", "origem_captacao": "INDICACAO"},
        {"nome": "Fernanda Rodrigues Melo", "tipo_cliente": "PF", "cpf_cnpj": "678.901.234-56", "telefone": "(87) 99466-7788", "email": "fernanda.melo@email.com", "endereco": "Rua Cleto Campelo, 18", "bairro": "Magano", "cidade": "Garanhuns", "estado": "PE", "origem_captacao": "BALCAO"},
        {"nome": "Mateus Vinicius Rocha", "tipo_cliente": "PF", "cpf_cnpj": "789.012.345-67", "telefone": "(87) 99377-8899", "email": "mateus.rocha@email.com", "endereco": "Rua Dom José, 64", "bairro": "Severiano Moraes Filho", "cidade": "Garanhuns", "estado": "PE", "origem_captacao": "OUTROS"},
    ]
    clientes = [cadastros_service.salvar_cliente(c) for c in clientes_data]

    # 4. Equipamentos dos Clientes
    equips_data = [
        (0, "NOTEBOOK", "Dell", "Inspiron 15 3520", "DL-3520-901", "Core i5-1235U, 8GB, SSD 256GB"),
        (1, "SMARTPHONE", "Apple", "iPhone 13 128GB", "AP-IP13-442", "Tela OLED, Midnight"),
        (2, "PC_DESKTOP", "HP", "ProDesk 400 G7", "HP-400G7-110", "Core i5, 16GB RAM, Recepção 01"),
        (2, "MONITOR", "LG", "24MK430H IPS 24\"", "LG-24MK-205", "HDMI/VGA Full HD"),
        (3, "NOTEBOOK", "Lenovo", "IdeaPad 3 15ALC6", "LN-IP3-778", "Ryzen 5 5500U, 8GB RAM"),
        (4, "PC_DESKTOP", "Dell", "OptiPlex 3090", "DL-3090-550", "Core i7, 16GB, Setor Fiscal"),
        (4, "NOTEBOOK", "Acer", "Aspire 5 A515", "AC-A515-312", "Core i5, SSD 512GB"),
        (5, "SMARTPHONE", "Samsung", "Galaxy S23 256GB", "SM-S23-889", "Preto Phantom"),
        (6, "NOTEBOOK", "Apple", "MacBook Air M1", "AP-MBA-102", "8GB, SSD 256GB Cinza Espacial"),
        (7, "PC_DESKTOP", "Positivo", "Master D3400", "PS-D34-001", "Laboratório Informática #04"),
        (7, "IMPRESSORA", "Epson", "EcoTank L3250", "EP-L3250-99", "Tanque de Tinta Wi-Fi"),
        (8, "SMARTPHONE", "Motorola", "Moto G84 5G", "MT-G84-412", "256GB Azul"),
        (9, "CONSOLE", "Sony", "PlayStation 5 Slim", "SN-PS5-777", "Edição Disco 1TB"),
    ]
    equips = [
        cadastros_service.salvar_equipamento(
            {
                "cliente_id": clientes[c_idx]["id"],
                "tipo_equipamento": tipo,
                "marca": marca,
                "modelo": modelo,
                "numero_serie": ns,
                "especificacoes": esp,
            }
        )
        for c_idx, tipo, marca, modelo, ns, esp in equips_data
    ]

    # 5. Produtos e Peças (nascem com saldo 0 — o estoque entra 100% pelas Compras reais!)
    produtos_data = [
        {"sku": "SSD-NVME-500", "nome": "SSD NVMe M.2 500GB Kingston NV2", "categoria": "HARDWARE", "marca": "Kingston", "preco_custo": 195.00, "preco_venda": 319.90, "estoque_atual": 0, "estoque_minimo": 5, "localizacao_estoque": "Prat. A1"},
        {"sku": "SSD-SATA-480", "nome": "SSD SATA III 480GB Kingston A400", "categoria": "HARDWARE", "marca": "Kingston", "preco_custo": 165.00, "preco_venda": 269.90, "estoque_atual": 0, "estoque_minimo": 5, "localizacao_estoque": "Prat. A2"},
        {"sku": "RAM-DDR4-8NB", "nome": "Memória Notebook DDR4 8GB 3200MHz", "categoria": "HARDWARE", "marca": "Crucial", "preco_custo": 115.00, "preco_venda": 199.90, "estoque_atual": 0, "estoque_minimo": 6, "localizacao_estoque": "Prat. A3"},
        {"sku": "RAM-DDR4-16DT", "nome": "Memória Desktop DDR4 16GB 3200MHz", "categoria": "HARDWARE", "marca": "Corsair", "preco_custo": 210.00, "preco_venda": 349.90, "estoque_atual": 0, "estoque_minimo": 4, "localizacao_estoque": "Prat. A4"},
        {"sku": "TELA-IP13-OL", "nome": "Tela Frontal OLED iPhone 13 Premium", "categoria": "PECA_REPOSICAO", "marca": "OEM Premium", "preco_custo": 420.00, "preco_venda": 690.00, "estoque_atual": 0, "estoque_minimo": 3, "localizacao_estoque": "Gaveta B1"},
        {"sku": "TELA-S23-AM", "nome": "Display AMOLED Samsung Galaxy S23", "categoria": "PECA_REPOSICAO", "marca": "Samsung Service", "preco_custo": 560.00, "preco_venda": 890.00, "estoque_atual": 0, "estoque_minimo": 2, "localizacao_estoque": "Gaveta B2"},
        {"sku": "BAT-NB-DELL", "nome": "Bateria Notebook Dell 3 Células 41Wh", "categoria": "PECA_REPOSICAO", "marca": "Dell Compatível", "preco_custo": 180.00, "preco_venda": 320.00, "estoque_atual": 0, "estoque_minimo": 3, "localizacao_estoque": "Prat. B3"},
        {"sku": "FONTE-ATX-500", "nome": "Fonte ATX 500W 80 Plus Bronze", "categoria": "HARDWARE", "marca": "Corsair", "preco_custo": 230.00, "preco_venda": 389.90, "estoque_atual": 0, "estoque_minimo": 3, "localizacao_estoque": "Prat. C1"},
        {"sku": "PASTA-TERM-GD", "nome": "Pasta Térmica Alta Condutividade 4g", "categoria": "INSUMO_BANCADA", "marca": "Arctic MX-4", "preco_custo": 32.00, "preco_venda": 65.00, "estoque_atual": 0, "estoque_minimo": 6, "localizacao_estoque": "Bancada 01"},
        {"sku": "MOUSE-LOG-M170", "nome": "Mouse Sem Fio Logitech M170", "categoria": "PERIFERICO", "marca": "Logitech", "preco_custo": 48.00, "preco_venda": 89.90, "estoque_atual": 0, "estoque_minimo": 8, "localizacao_estoque": "Vitrine V1"},
        {"sku": "TECL-USB-LOG", "nome": "Teclado USB ABNT2 Logitech K120", "categoria": "PERIFERICO", "marca": "Logitech", "preco_custo": 58.00, "preco_venda": 109.90, "estoque_atual": 0, "estoque_minimo": 6, "localizacao_estoque": "Vitrine V2"},
        {"sku": "CABO-HDMI-2M", "nome": "Cabo HDMI 2.0 4K 2 Metros", "categoria": "ACESSORIO", "marca": "Ugreen", "preco_custo": 18.00, "preco_venda": 45.00, "estoque_atual": 0, "estoque_minimo": 10, "localizacao_estoque": "Gôndola G1"},
        {"sku": "CARREG-USBC-65", "nome": "Carregador GaN USB-C 65W Turbo", "categoria": "ACESSORIO", "marca": "Baseus", "preco_custo": 95.00, "preco_venda": 179.90, "estoque_atual": 0, "estoque_minimo": 4, "localizacao_estoque": "Vitrine V3"},
        {"sku": "ROTEADOR-AX18", "nome": "Roteador Wi-Fi 6 Dual Band AX1800", "categoria": "REDE", "marca": "TP-Link", "preco_custo": 215.00, "preco_venda": 369.90, "estoque_atual": 0, "estoque_minimo": 3, "localizacao_estoque": "Prat. D1"},
    ]
    prods = [cadastros_service.salvar_produto(p, usuario_id=admin["id"]) for p in produtos_data]
    p_by_sku = {p["sku"]: p for p in prods}

    # 6. Catálogo de Serviços Técnicos
    servicos_data = [
        {"codigo": "SRV-FORM", "nome": "Formatação + Backup + Instalação de Drivers", "categoria_servico": "SOFTWARE_FORMATACAO", "valor_base": 140.00, "tempo_estimado_horas": 1.5, "garantia_dias": 30},
        {"codigo": "SRV-LIMP-NB", "nome": "Limpeza Interna + Troca de Pasta Térmica (Notebook)", "categoria_servico": "MANUTENCAO_PREVENTIVA", "valor_base": 160.00, "tempo_estimado_horas": 1.5, "garantia_dias": 90},
        {"codigo": "SRV-LIMP-CON", "nome": "Limpeza Preventiva + Metal Líquido (Console)", "categoria_servico": "MANUTENCAO_PREVENTIVA", "valor_base": 240.00, "tempo_estimado_horas": 2.0, "garantia_dias": 90},
        {"codigo": "SRV-TROCA-TELA", "nome": "Substituição de Tela / Display Smartphone", "categoria_servico": "REPARO_HARDWARE", "valor_base": 180.00, "tempo_estimado_horas": 1.0, "garantia_dias": 90},
        {"codigo": "SRV-REPARO-PL", "nome": "Reparo Eletrônico em Placa-Mãe (Microsolda)", "categoria_servico": "REPARO_PLACA", "valor_base": 380.00, "tempo_estimado_horas": 3.5, "garantia_dias": 90},
        {"codigo": "SRV-UPG-SSD", "nome": "Instalação de SSD/RAM + Clonagem de Sistema", "categoria_servico": "UPGRADE_MONTAGEM", "valor_base": 120.00, "tempo_estimado_horas": 1.0, "garantia_dias": 90},
        {"codigo": "SRV-TROCA-FNT", "nome": "Diagnóstico Elétrico e Substituição de Fonte ATX", "categoria_servico": "REPARO_HARDWARE", "valor_base": 110.00, "tempo_estimado_horas": 1.0, "garantia_dias": 90},
    ]
    srvs = [cadastros_service.salvar_servico(s) for s in servicos_data]
    s_by_cod = {s["codigo"]: s for s in srvs}

    # 7. Compras (ao longo de 130 dias -> alimentam estoque com CMP real + Contas a Pagar!)
    compras_lotes = [
        (135, 0, "NF-10412", 85.00, 3, True, [
            ("SSD-NVME-500", 12, 190.00), ("SSD-SATA-480", 10, 160.00),
            ("RAM-DDR4-8NB", 14, 112.00), ("RAM-DDR4-16DT", 8, 205.00),
            ("FONTE-ATX-500", 6, 225.00),
        ]),
        (128, 2, "NF-88201", 110.00, 9, True, [
            ("TELA-IP13-OL", 5, 410.00), ("TELA-S23-AM", 4, 550.00), ("BAT-NB-DELL", 6, 175.00),
        ]),
        (120, 3, "NF-55310", 45.00, 3, True, [
            ("MOUSE-LOG-M170", 20, 46.00), ("TECL-USB-LOG", 15, 56.00),
            ("CABO-HDMI-2M", 30, 17.50), ("CARREG-USBC-65", 10, 92.00), ("ROTEADOR-AX18", 6, 210.00),
        ]),
        (115, 1, "NF-20261", 25.00, 2, True, [
            ("PASTA-TERM-GD", 18, 31.00),
        ]),
        # Reposição com variação de custo (testa CMP + BI Variação de Custo!)
        (65, 0, "NF-10988", 95.00, 5, True, [
            ("SSD-NVME-500", 10, 208.00), ("RAM-DDR4-8NB", 10, 122.00), ("FONTE-ATX-500", 4, 240.00),
        ]),
        (40, 2, "NF-90455", 120.00, 10, True, [
            ("TELA-IP13-OL", 4, 435.00), ("BAT-NB-DELL", 4, 188.00),
        ]),
        # Compra recente PENDENTE (para testar recebimento na demonstração!)
        (3, 3, "NF-58990", 50.00, 0, False, [
            ("MOUSE-LOG-M170", 10, 49.00), ("CABO-HDMI-2M", 15, 19.00), ("ROTEADOR-AX18", 4, 220.00),
        ]),
    ]
    for days_ago, f_idx, nf, frete, dias_entrega_real, receber, itens in compras_lotes:
        dt_c = _dt(days_ago, 9)
        comp = compras_service.criar_compra(
            fornecedor_id=fornecedores[f_idx]["id"],
            usuario_id=fin_carla["id"],
            itens=[{"produto_id": p_by_sku[sku]["id"], "quantidade": q, "custo_unitario": c} for sku, q, c in itens],
            numero_nota=nf,
            valor_frete=Decimal(str(frete)),
            data_compra=dt_c,
            data_prevista_entrega=dt_c.date() + timedelta(days=fornecedores[f_idx]["prazo_medio_entrega_dias"]),
            data_prevista_vencimento=dt_c.date() + timedelta(days=30),
        )
        if receber:
            dt_rec = dt_c + timedelta(days=dias_entrega_real)
            compras_service.receber_compra(
                compra_id=comp["id"],
                usuario_id=fin_carla["id"],
                data_recebimento=dt_rec,
                data_vencimento_titulo=dt_rec.date() + timedelta(days=28),
                forma_pagamento_prevista="BOLETO",
            )

    # 8. Vendas de Balcão (concluídas ao longo dos últimos 4 meses, orçamentos e 1 cancelada c/ estorno)
    vendas_specs = [
        (110, 0, vend_rafael["id"], "PIX", 0.0, False, [("MOUSE-LOG-M170", 2), ("CABO-HDMI-2M", 2)]),
        (98, 2, vend_rafael["id"], "BOLETO", 30.0, False, [("TECL-USB-LOG", 3), ("MOUSE-LOG-M170", 3), ("ROTEADOR-AX18", 1)]),
        (85, None, vend_rafael["id"], "DINHEIRO", 0.0, False, [("CABO-HDMI-2M", 3), ("CARREG-USBC-65", 1)]),
        (74, 4, vend_rafael["id"], "CARTAO_CREDITO", 25.0, False, [("SSD-NVME-500", 2), ("RAM-DDR4-16DT", 1)]),
        (60, 1, admin["id"], "PIX", 10.0, False, [("CARREG-USBC-65", 1), ("MOUSE-LOG-M170", 1)]),
        (52, 7, vend_rafael["id"], "BOLETO", 50.0, False, [("SSD-SATA-480", 4), ("TECL-USB-LOG", 4)]),
        (38, 6, vend_rafael["id"], "CARTAO_DEBITO", 0.0, False, [("ROTEADOR-AX18", 1), ("CABO-HDMI-2M", 2)]),
        (25, 3, vend_rafael["id"], "PIX", 15.0, False, [("SSD-NVME-500", 1), ("RAM-DDR4-8NB", 1)]),
        (16, 5, admin["id"], "CARTAO_CREDITO", 0.0, False, [("CARREG-USBC-65", 2)]),
        (9, 8, vend_rafael["id"], "DINHEIRO", 5.0, False, [("MOUSE-LOG-M170", 1), ("CABO-HDMI-2M", 2)]),
        (4, 0, vend_rafael["id"], "BOLETO", 0.0, False, [("FONTE-ATX-500", 1), ("RAM-DDR4-16DT", 1)]),
        # Orçamento pendente no balcão (para demonstração de conversão)
        (2, 4, vend_rafael["id"], "PIX", 20.0, True, [("SSD-NVME-500", 2), ("TECL-USB-LOG", 2)]),
    ]
    for days_ago, c_idx, u_id, fp, desc, is_orc, itens in vendas_specs:
        dt_v = _dt(days_ago, 14)
        vendas_service.criar_venda(
            usuario_id=u_id,
            itens=[
                {
                    "produto_id": p_by_sku[sku]["id"],
                    "quantidade": q,
                    "preco_unitario": p_by_sku[sku]["preco_venda"],
                }
                for sku, q in itens
            ],
            forma_pagamento=fp,
            cliente_id=clientes[c_idx]["id"] if c_idx is not None else None,
            desconto=Decimal(str(desc)),
            salvar_como_orcamento=is_orc,
            data_venda=dt_v,
            data_vencimento=dt_v.date() + (timedelta(days=0) if fp in ("PIX", "DINHEIRO", "CARTAO_DEBITO") else timedelta(days=20)),
        )

    # 1 venda cancelada com estorno real (alimenta indicador de estornos)
    v_canc = vendas_service.criar_venda(
        usuario_id=vend_rafael["id"],
        itens=[{"produto_id": p_by_sku["ROTEADOR-AX18"]["id"], "quantidade": 1, "preco_unitario": p_by_sku["ROTEADOR-AX18"]["preco_venda"]}],
        forma_pagamento="PIX",
        cliente_id=clientes[9]["id"],
        data_venda=_dt(30, 11),
    )
    vendas_service.cancelar_venda(
        venda_id=v_canc["id"],
        usuario_id=admin["id"],
        motivo="Cliente desistiu da compra no mesmo dia",
        data_cancelamento=_dt(30, 15),
    )

    # 9. Ordens de Serviço (ciclo completo: entregues, concluídas, em reparo, aguardando, rejeitadas e garantia!)
    def _criar_os_completa(
        *,
        days_ago: int,
        eq_idx: int,
        tec_id: int,
        prio: str,
        cat_def: str,
        defeito: str,
        diag: str,
        sol: str,
        prazo_dias: int,
        dias_conclusao: int | None,
        pecas_list: list[tuple[str, int]],
        servicos_list: list[tuple[str, float]],
        status_final: str,
        fp: str = "PIX",
        desconto: float = 0.0,
        is_garantia: bool = False,
        os_origem_id: int | None = None,
        motivo_rej: str | None = None,
    ) -> dict:
        eq = equips[eq_idx]
        dt_ab = _dt(days_ago, 9)
        o = os_service.abrir_os(
            cliente_id=eq["cliente_id"],
            equipamento_id=eq["id"],
            tecnico_id=tec_id,
            prioridade=prio,
            categoria_defeito=cat_def,
            defeito_relatado=defeito,
            data_prevista_entrega=dt_ab.date() + timedelta(days=prazo_dias),
            is_garantia=is_garantia,
            os_origem_garantia_id=os_origem_id,
            data_abertura=dt_ab,
        )
        os_service.atualizar_dados_tecnicos_os(os_id=o["id"], diagnostico_tecnico=diag)
        for sku, q in pecas_list:
            os_service.adicionar_peca_os(
                os_id=o["id"],
                produto_id=p_by_sku[sku]["id"],
                quantidade=q,
                usuario_id=tec_id,
                preco_unitario=Decimal("0.00") if is_garantia else None,
            )
        for cod, horas_reais in servicos_list:
            os_service.adicionar_servico_os(
                os_id=o["id"],
                servico_id=s_by_cod[cod]["id"],
                tecnico_execucao_id=tec_id,
                valor_cobrado=Decimal("0.00") if is_garantia else None,
                horas_reais_gastas=Decimal(str(horas_reais)),
            )
        if desconto > 0 and not is_garantia:
            os_service.atualizar_dados_tecnicos_os(os_id=o["id"], desconto=Decimal(str(desconto)))

        if status_final == "ABERTA":
            return o

        os_service.alterar_status_os(os_id=o["id"], novo_status="AGUARDANDO_APROVACAO", usuario_id=tec_id, timestamp_evento=dt_ab + timedelta(hours=3))
        if status_final == "AGUARDANDO_APROVACAO":
            return o
        if status_final == "REJEITADA":
            os_service.alterar_status_os(
                os_id=o["id"],
                novo_status="REJEITADA",
                usuario_id=tec_id,
                motivo_rejeicao_cancelamento=motivo_rej or "Orçamento acima do esperado pelo cliente",
                timestamp_evento=dt_ab + timedelta(days=1),
            )
            return o

        dt_aprov = dt_ab + timedelta(hours=6)
        os_service.alterar_status_os(os_id=o["id"], novo_status="APROVADA_EM_REPARO", usuario_id=tec_id, timestamp_evento=dt_aprov)
        if status_final == "APROVADA_EM_REPARO":
            return o

        dt_conc = dt_ab + timedelta(days=dias_conclusao if dias_conclusao is not None else 2)
        os_service.alterar_status_os(
            os_id=o["id"],
            novo_status="CONCLUIDA",
            usuario_id=tec_id,
            forma_pagamento=None if is_garantia else fp,
            liquidar_no_ato=fp in ("PIX", "DINHEIRO", "CARTAO_DEBITO"),
            data_vencimento=dt_conc.date() + (timedelta(days=0) if fp in ("PIX", "DINHEIRO", "CARTAO_DEBITO") else timedelta(days=15)),
            solucao_aplicada=sol,
            timestamp_evento=dt_conc,
        )
        if status_final == "ENTREGUE":
            os_service.alterar_status_os(
                os_id=o["id"],
                novo_status="ENTREGUE",
                usuario_id=tec_id,
                timestamp_evento=dt_conc + timedelta(hours=5),
            )
        return o

    os_1 = _criar_os_completa(
        days_ago=105, eq_idx=0, tec_id=tec_lucas["id"], prio="ALTA", cat_def="HARDWARE",
        defeito="Notebook muito lento e travando ao iniciar o Windows.",
        diag="HD mecânico com setores defeituosos; recomendado upgrade para SSD NVMe + RAM.",
        sol="Instalado SSD NVMe 500GB + RAM 8GB com clonagem e otimização do sistema.",
        prazo_dias=3, dias_conclusao=2,
        pecas_list=[("SSD-NVME-500", 1), ("RAM-DDR4-8NB", 1)],
        servicos_list=[("SRV-UPG-SSD", 1.1), ("SRV-FORM", 1.4)],
        status_final="ENTREGUE", fp="PIX", desconto=20.0,
    )
    os_2 = _criar_os_completa(
        days_ago=92, eq_idx=1, tec_id=tec_mariana["id"], prio="URGENTE", cat_def="TELA_CARCACA",
        defeito="Tela trincada após queda, touch falhando na parte inferior.",
        diag="Display OLED danificado; placa-mãe íntegra.",
        sol="Substituição completa do módulo frontal OLED com vedação e teste TrueTone.",
        prazo_dias=2, dias_conclusao=1,
        pecas_list=[("TELA-IP13-OL", 1)],
        servicos_list=[("SRV-TROCA-TELA", 0.9)],
        status_final="ENTREGUE", fp="CARTAO_CREDITO",
    )
    _criar_os_completa(
        days_ago=80, eq_idx=2, tec_id=tec_lucas["id"], prio="ALTA", cat_def="ELETRICO_PLACA",
        defeito="Desktop da recepção não liga após queda de energia.",
        diag="Fonte ATX queimada no estágio primário.",
        sol="Substituída fonte ATX 500W 80 Plus e realizado teste de estresse.",
        prazo_dias=2, dias_conclusao=2,
        pecas_list=[("FONTE-ATX-500", 1)],
        servicos_list=[("SRV-TROCA-FNT", 1.0)],
        status_final="ENTREGUE", fp="BOLETO",
    )
    _criar_os_completa(
        days_ago=68, eq_idx=4, tec_id=tec_mariana["id"], prio="NORMAL", cat_def="SUPERAQUECIMENTO",
        defeito="Notebook desliga sozinho durante reuniões em vídeo.",
        diag="Cooler obstruído por poeira e pasta térmica ressecada.",
        sol="Limpeza completa do sistema de arrefecimento e aplicação de pasta Arctic MX-4.",
        prazo_dias=3, dias_conclusao=4,  # fora do SLA p/ gerar variação real no BI!
        pecas_list=[("PASTA-TERM-GD", 1)],
        servicos_list=[("SRV-LIMP-NB", 1.8)],
        status_final="ENTREGUE", fp="PIX",
    )
    # OS em garantia vinculada à OS #2 (acionamento de retrabalho para BI!)
    _criar_os_completa(
        days_ago=60, eq_idx=1, tec_id=tec_mariana["id"], prio="URGENTE", cat_def="TELA_CARCACA",
        defeito="Descolamento leve na borda superior da tela trocada recentemente.",
        diag="Adesivo de vedação cedeu parcialmente na lateral superior.",
        sol="Reaplicação de cola óptica e prensa térmica em garantia sem custo.",
        prazo_dias=1, dias_conclusao=1,
        pecas_list=[],
        servicos_list=[("SRV-TROCA-TELA", 0.6)],
        status_final="ENTREGUE", is_garantia=True, os_origem_id=os_2["id"],
    )
    _criar_os_completa(
        days_ago=50, eq_idx=7, tec_id=tec_mariana["id"], prio="ALTA", cat_def="TELA_CARCACA",
        defeito="Display Samsung S23 com manchas roxas após impacto.",
        diag="Necessária troca do conjunto frontal AMOLED original.",
        sol="Troca da tela AMOLED + calibração biométrica.",
        prazo_dias=2, dias_conclusao=2,
        pecas_list=[("TELA-S23-AM", 1)],
        servicos_list=[("SRV-TROCA-TELA", 1.2)],
        status_final="ENTREGUE", fp="CARTAO_DEBITO",
    )
    _criar_os_completa(
        days_ago=42, eq_idx=5, tec_id=tec_lucas["id"], prio="NORMAL", cat_def="ELETRICO_PLACA",
        defeito="Computador fiscal apresenta tela azul recorrente e não dá vídeo.",
        diag="Curto na linha VRM da placa-mãe e módulo de memória degradado.",
        sol="Reparo em placa com microsolda + substituição de memória 16GB.",
        prazo_dias=5, dias_conclusao=4,
        pecas_list=[("RAM-DDR4-16DT", 1)],
        servicos_list=[("SRV-REPARO-PL", 3.2)],
        status_final="ENTREGUE", fp="BOLETO", desconto=30.0,
    )
    # OS rejeitada (para Taxa de Conversão de Orçamentos)
    _criar_os_completa(
        days_ago=35, eq_idx=8, tec_id=tec_lucas["id"], prio="NORMAL", cat_def="ELETRICO_PLACA",
        defeito="MacBook não carrega após derramamento de líquido.",
        diag="Oxidação severa no circuito de carga USB-C.",
        sol="",
        prazo_dias=5, dias_conclusao=None,
        pecas_list=[],
        servicos_list=[("SRV-REPARO-PL", 3.5)],
        status_final="REJEITADA", motivo_rej="Valor do reparo de placa elevado; cliente optou por aparelho novo",
    )
    _criar_os_completa(
        days_ago=22, eq_idx=12, tec_id=tec_lucas["id"], prio="ALTA", cat_def="SUPERAQUECIMENTO",
        defeito="PS5 desligando em jogos pesados com aviso de temperatura.",
        diag="Acúmulo de poeira no dissipador interno.",
        sol="Limpeza preventiva completa e redistribuição do metal líquido.",
        prazo_dias=3, dias_conclusao=2,
        pecas_list=[("PASTA-TERM-GD", 1)],
        servicos_list=[("SRV-LIMP-CON", 1.75)],
        status_final="ENTREGUE", fp="PIX",
    )
    _criar_os_completa(
        days_ago=12, eq_idx=6, tec_id=tec_mariana["id"], prio="NORMAL", cat_def="HARDWARE",
        defeito="Bateria não segura carga e notebook lento.",
        diag="Bateria com 18% de saúde e SSD lotado.",
        sol="Troca de bateria + upgrade SSD 500GB.",
        prazo_dias=3, dias_conclusao=3,
        pecas_list=[("BAT-NB-DELL", 1), ("SSD-NVME-500", 1)],
        servicos_list=[("SRV-UPG-SSD", 1.0)],
        status_final="CONCLUIDA", fp="BOLETO",
    )
    # OS ativas na bancada agora (para demonstração ao vivo!)
    _criar_os_completa(
        days_ago=3, eq_idx=9, tec_id=tec_lucas["id"], prio="ALTA", cat_def="SOFTWARE_OS",
        defeito="Computador do laboratório com erro de boot e lentidão extrema.",
        diag="Sistema corrompido; recomendado SSD SATA + formatação.",
        sol="",
        prazo_dias=4, dias_conclusao=None,
        pecas_list=[("SSD-SATA-480", 1)],
        servicos_list=[("SRV-FORM", 1.5)],
        status_final="APROVADA_EM_REPARO",
    )
    _criar_os_completa(
        days_ago=1, eq_idx=11, tec_id=tec_mariana["id"], prio="NORMAL", cat_def="HARDWARE",
        defeito="Smartphone reiniciando sozinho e aquecendo na carga.",
        diag="Aguardando aprovação do cliente para troca de conector e revisão.",
        sol="",
        prazo_dias=3, dias_conclusao=None,
        pecas_list=[("CARREG-USBC-65", 1)],
        servicos_list=[("SRV-REPARO-PL", 2.0)],
        status_final="AGUARDANDO_APROVACAO",
    )

    # 10. Ajustes de Inventário (1 perda real para BI de Ajustes e Perdas)
    estoque_service.ajustar_inventario(
        produto_id=p_by_sku["CABO-HDMI-2M"]["id"],
        tipo_ajuste="AJUSTE_NEGATIVO",
        quantidade=2,
        usuario_id=fin_carla["id"],
        observacao="Inventário mensal — 2 cabos com conector amassado descartados",
        data_movimentacao=_dt(28, 17),
    )

    # 11. Despesas Fixas e Operacionais Mensais (últimos 4 meses — essenciais para Break-Even!)
    for m_ago in (3, 2, 1, 0):
        base_day = date.today().replace(day=10) - timedelta(days=30 * m_ago)
        pago = m_ago > 0
        despesas_mes = [
            ("DESPESA_FIXA", f"Aluguel da Loja — ref. {base_day.strftime('%m/%Y')}", Decimal("2400.00"), "TRANSFERENCIA"),
            ("DESPESA_FIXA", f"Energia Elétrica (Neoenergia) — ref. {base_day.strftime('%m/%Y')}", Decimal("485.00"), "BOLETO"),
            ("DESPESA_FIXA", f"Internet Fibra Corporativa — ref. {base_day.strftime('%m/%Y')}", Decimal("189.90"), "PIX"),
            ("DESPESA_OPERACIONAL", f"Tráfego Pago Instagram/Google — ref. {base_day.strftime('%m/%Y')}", Decimal("350.00"), "CARTAO_CREDITO"),
        ]
        for cat, desc, val, fp in despesas_mes:
            financeiro_service.criar_lancamento_manual(
                usuario_id=fin_carla["id"],
                tipo="PAGAR",
                categoria_financeira=cat,
                descricao=desc,
                valor=val,
                data_competencia=base_day,
                data_vencimento=base_day + timedelta(days=5),
                ja_pago=pago,
                forma_pagamento=fp,
                data_pagamento=datetime(base_day.year, base_day.month, min(base_day.day + 4, 28), 14, 0, tzinfo=timezone.utc) if pago else None,
            )

    # 12. Baixar títulos antigos (deixando alguns pendentes/atrasados e alguns para conciliar!)
    from src.repositories import financeiro_repo

    todos = financeiro_repo.listar_lancamentos(limite=500)
    for t in todos:
        # Baixa títulos com vencimento há mais de 25 dias (exceto 1 boleto a receber para mostrar inadimplência)
        if t["status_armazenado"] == "PENDENTE" and t["data_vencimento"] < (date.today() - timedelta(days=25)):
            if t["tipo"] == "RECEBER" and "Colégio Saber" in t["descricao"]:
                continue  # Mantém 1 atrasado real para demonstração de Aging List / alerta!
            financeiro_service.baixar_titulo(
                lancamento_id=t["id"],
                forma_pagamento=t["forma_pagamento"] or "BOLETO",
                data_pagamento=datetime(t["data_vencimento"].year, t["data_vencimento"].month, t["data_vencimento"].day, 15, 0, tzinfo=timezone.utc),
            )

    # Concilia títulos pagos mais antigos (> 15 dias), deixando os recentes na fila de conciliação!
    pagos = financeiro_repo.listar_lancamentos(status_efetivo="PAGO", conciliado=False, limite=500)
    for t in pagos:
        if t["data_pagamento"] and t["data_pagamento"].date() < (date.today() - timedelta(days=15)):
            financeiro_service.conciliar_titulo(
                lancamento_id=t["id"],
                usuario_id=fin_carla["id"],
                conciliado=True,
            )

    print("Seed transacional concluído com sucesso! Banco pronto para uso e demonstração.")


if __name__ == "__main__":
    try:
        run_seed()
    finally:
        close_pool()
