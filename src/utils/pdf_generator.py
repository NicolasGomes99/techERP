"""Emissão de comprovantes profissionais em PDF (Vendas de Balcão e Ordens de Serviço)."""

from __future__ import annotations

from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from src.utils.formatters import format_brl, format_date, format_datetime, format_status


def _safe_latin1(text: Any) -> str:
    """Garante compatibilidade segura com fontes padrão Latin-1 do FPDF."""
    if text is None:
        return "-"
    s = str(text)
    replacements = {
        "—": "-",
        "–": "-",
        "•": "*",
        "“": '"',
        "”": '"',
        "’": "'",
        "‘": "'",
        "…": "...",
    }
    for src, dst in replacements.items():
        s = s.replace(src, dst)
    return s.encode("latin-1", errors="replace").decode("latin-1")


class _TechERPPDF(FPDF):
    def __init__(self, doc_title: str) -> None:
        super().__init__()
        self._doc_title = doc_title
        self.set_auto_page_break(auto=True, margin=16)

    def header(self) -> None:
        self.set_fill_color(29, 78, 216)
        self.rect(0, 0, 210, 26, "F")
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 15)
        self.set_xy(12, 6)
        self.cell(120, 7, _safe_latin1("TechERP - Assistencia Tecnica & Informatica"))
        self.set_font("Helvetica", "", 9)
        self.set_xy(12, 14)
        self.cell(120, 5, _safe_latin1("PCs, Notebooks e Smartphones | Sistema Integrado de Gestao"))
        self.set_xy(132, 9)
        self.set_font("Helvetica", "B", 11)
        self.cell(66, 7, _safe_latin1(self._doc_title), align="R")
        self.set_text_color(15, 23, 42)
        self.ln(18)

    def footer(self) -> None:
        self.set_y(-13)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(
            0,
            6,
            _safe_latin1(
                f"Documento emitido eletronicamente pelo TechERP | Pagina {self.page_no()}"
            ),
            align="C",
        )


def gerar_comprovante_venda_pdf(venda: dict[str, Any], itens: list[dict[str, Any]]) -> bytes:
    """Gera o comprovante ou orçamento de Venda de Balcão em bytes PDF."""
    is_orc = venda.get("status") == "ORCAMENTO"
    titulo = f"ORCAMENTO #{venda['id']}" if is_orc else f"COMPROVANTE DE VENDA #{venda['id']}"
    pdf = _TechERPPDF(titulo)
    pdf.add_page()

    # Dados principais
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, _safe_latin1("Dados da Operacao"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_draw_color(203, 213, 225)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(3)

    pdf.set_font("Helvetica", "", 10)
    cliente_nome = venda.get("cliente_nome") or "Consumidor Final (Balcao)"
    cliente_doc = venda.get("cliente_cpf_cnpj") or "Nao informado"
    pdf.cell(95, 6, _safe_latin1(f"Cliente: {cliente_nome}"))
    pdf.cell(95, 6, _safe_latin1(f"CPF/CNPJ: {cliente_doc}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(95, 6, _safe_latin1(f"Data: {format_datetime(venda.get('data_venda'))}"))
    pdf.cell(95, 6, _safe_latin1(f"Status: {format_status(venda.get('status'))}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(95, 6, _safe_latin1(f"Forma de Pagamento: {venda.get('forma_pagamento')}"))
    pdf.cell(95, 6, _safe_latin1(f"Atendente: {venda.get('usuario_nome') or '-'}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(5)

    # Tabela de itens
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_fill_color(239, 244, 251)
    pdf.cell(28, 8, "SKU", border=1, fill=True)
    pdf.cell(82, 8, "Produto", border=1, fill=True)
    pdf.cell(16, 8, "Qtd", border=1, align="C", fill=True)
    pdf.cell(32, 8, "Unitario", border=1, align="R", fill=True)
    pdf.cell(32, 8, "Subtotal", border=1, align="R", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("Helvetica", "", 9.5)
    for item in itens:
        pdf.cell(28, 7, _safe_latin1(item.get("sku") or "-"), border=1)
        nome_prod = _safe_latin1(item.get("produto_nome") or "-")[:42]
        pdf.cell(82, 7, nome_prod, border=1)
        pdf.cell(16, 7, str(item.get("quantidade", 0)), border=1, align="C")
        pdf.cell(32, 7, _safe_latin1(format_brl(item.get("preco_unitario"))), border=1, align="R")
        pdf.cell(32, 7, _safe_latin1(format_brl(item.get("subtotal"))), border=1, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.ln(5)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(158, 6, "Valor Bruto:", align="R")
    pdf.cell(32, 6, _safe_latin1(format_brl(venda.get("valor_bruto"))), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(158, 6, "Desconto:", align="R")
    pdf.cell(32, 6, _safe_latin1(f"- {format_brl(venda.get('desconto'))}"), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(158, 8, "TOTAL:", align="R")
    pdf.cell(32, 8, _safe_latin1(format_brl(venda.get("valor_total"))), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if venda.get("observacoes"):
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.cell(0, 6, "Observacoes:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.multi_cell(0, 5.5, _safe_latin1(venda["observacoes"]))

    return bytes(pdf.output())


def gerar_comprovante_os_pdf(
    os_data: dict[str, Any],
    pecas: list[dict[str, Any]],
    servicos: list[dict[str, Any]],
) -> bytes:
    """Gera o comprovante / orçamento técnico de Ordem de Serviço em bytes PDF."""
    pdf = _TechERPPDF(f"ORDEM DE SERVICO #{os_data['id']}")
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, _safe_latin1("Dados do Cliente e Equipamento"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_draw_color(203, 213, 225)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(3)

    pdf.set_font("Helvetica", "", 10)
    pdf.cell(100, 6, _safe_latin1(f"Cliente: {os_data.get('cliente_nome') or '-'}"))
    pdf.cell(90, 6, _safe_latin1(f"Telefone: {os_data.get('cliente_telefone') or '-'}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    equip = f"{os_data.get('tipo_equipamento', '')} - {os_data.get('marca', '')} {os_data.get('modelo', '')}".strip()
    pdf.cell(100, 6, _safe_latin1(f"Equipamento: {equip}"))
    pdf.cell(90, 6, _safe_latin1(f"N/S: {os_data.get('numero_serie') or '-'}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(100, 6, _safe_latin1(f"Status: {format_status(os_data.get('status'))} | Prioridade: {os_data.get('prioridade')}"))
    pdf.cell(90, 6, _safe_latin1(f"Tecnico: {os_data.get('tecnico_nome') or '-'}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(100, 6, _safe_latin1(f"Abertura: {format_datetime(os_data.get('data_abertura'))}"))
    pdf.cell(90, 6, _safe_latin1(f"Previsao Entrega: {format_date(os_data.get('data_prevista_entrega'))}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    if os_data.get("is_garantia"):
        origem = os_data.get("os_origem_garantia_id") or "-"
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 6, _safe_latin1(f"ATENDIMENTO EM GARANTIA (OS de Origem: #{origem})"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 10)
    pdf.ln(3)

    # Relato / Diagnóstico / Solução
    for label, key in (
        ("Defeito Relatado", "defeito_relatado"),
        ("Diagnostico Tecnico", "diagnostico_tecnico"),
        ("Solucao Aplicada", "solucao_aplicada"),
    ):
        val = os_data.get(key)
        if val:
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.cell(0, 6, _safe_latin1(f"{label}:"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font("Helvetica", "", 9.5)
            pdf.multi_cell(0, 5.2, _safe_latin1(val))
            pdf.ln(1.5)

    # Peças
    if pecas:
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 6, _safe_latin1("Pecas Utilizadas / Orcadas"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_fill_color(239, 244, 251)
        pdf.cell(28, 7, "SKU", border=1, fill=True)
        pdf.cell(82, 7, "Peca / Produto", border=1, fill=True)
        pdf.cell(16, 7, "Qtd", border=1, align="C", fill=True)
        pdf.cell(32, 7, "Unitario", border=1, align="R", fill=True)
        pdf.cell(32, 7, "Subtotal", border=1, align="R", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 9.5)
        for p in pecas:
            pdf.cell(28, 6.5, _safe_latin1(p.get("sku") or "-"), border=1)
            pdf.cell(82, 6.5, _safe_latin1(p.get("produto_nome") or "-")[:42], border=1)
            pdf.cell(16, 6.5, str(p.get("quantidade", 0)), border=1, align="C")
            pdf.cell(32, 6.5, _safe_latin1(format_brl(p.get("preco_unitario"))), border=1, align="R")
            pdf.cell(32, 6.5, _safe_latin1(format_brl(p.get("subtotal"))), border=1, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Serviços
    if servicos:
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 6, _safe_latin1("Servicos Tecnicos (Mao de Obra)"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_fill_color(239, 244, 251)
        pdf.cell(28, 7, "Codigo", border=1, fill=True)
        pdf.cell(92, 7, "Servico", border=1, fill=True)
        pdf.cell(38, 7, "Garantia (dias)", border=1, align="C", fill=True)
        pdf.cell(32, 7, "Valor", border=1, align="R", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 9.5)
        for s in servicos:
            pdf.cell(28, 6.5, _safe_latin1(s.get("codigo") or "-"), border=1)
            pdf.cell(92, 6.5, _safe_latin1(s.get("servico_nome") or "-")[:46], border=1)
            pdf.cell(38, 6.5, str(s.get("garantia_dias", 90)), border=1, align="C")
            pdf.cell(32, 6.5, _safe_latin1(format_brl(s.get("valor_cobrado"))), border=1, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Totais
    pdf.ln(5)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(158, 6, "Subtotal Pecas:", align="R")
    pdf.cell(32, 6, _safe_latin1(format_brl(os_data.get("valor_pecas"))), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(158, 6, "Subtotal Servicos:", align="R")
    pdf.cell(32, 6, _safe_latin1(format_brl(os_data.get("valor_servicos"))), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(158, 6, "Desconto:", align="R")
    pdf.cell(32, 6, _safe_latin1(f"- {format_brl(os_data.get('desconto'))}"), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(158, 8, "TOTAL DA OS:", align="R")
    pdf.cell(32, 8, _safe_latin1(format_brl(os_data.get("valor_total"))), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if os_data.get("forma_pagamento"):
        pdf.set_font("Helvetica", "", 9.5)
        pdf.cell(190, 6, _safe_latin1(f"Forma de Pagamento: {os_data['forma_pagamento']}"), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Assinaturas
    pdf.ln(14)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(85, 5, "________________________________________", align="C")
    pdf.cell(20, 5, "")
    pdf.cell(85, 5, "________________________________________", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(85, 5, "Assinatura do Cliente", align="C")
    pdf.cell(20, 5, "")
    pdf.cell(85, 5, "Responsavel Tecnico", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    return bytes(pdf.output())
