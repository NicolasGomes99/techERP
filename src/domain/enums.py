"""Enumerações oficiais alinhadas às constraints CHECK do banco PostgreSQL e matriz RBAC."""

from __future__ import annotations

CARGOS = ("ADMIN", "TECNICO", "VENDEDOR", "FINANCEIRO")

TIPOS_CLIENTE = ("PF", "PJ")

ORIGENS_CAPTACAO = ("BALCAO", "INDICACAO", "INSTAGRAM", "GOOGLE", "OUTROS")

TIPOS_EQUIPAMENTO = (
    "NOTEBOOK",
    "PC_DESKTOP",
    "SMARTPHONE",
    "CONSOLE",
    "MONITOR",
    "IMPRESSORA",
    "OUTROS",
)

CATEGORIAS_PRODUTO = (
    "HARDWARE",
    "PECA_REPOSICAO",
    "PERIFERICO",
    "ACESSORIO",
    "INSUMO_BANCADA",
    "REDE",
)

CATEGORIAS_SERVICO = (
    "MANUTENCAO_PREVENTIVA",
    "REPARO_HARDWARE",
    "REPARO_PLACA",
    "SOFTWARE_FORMATACAO",
    "UPGRADE_MONTAGEM",
)

STATUS_COMPRA = ("PENDENTE", "RECEBIDA", "CANCELADA")

STATUS_VENDA = ("ORCAMENTO", "ABERTA", "CONCLUIDA", "CANCELADA")

FORMAS_PAGAMENTO_VENDA = (
    "PIX",
    "CARTAO_CREDITO",
    "CARTAO_DEBITO",
    "DINHEIRO",
    "BOLETO",
)

FORMAS_PAGAMENTO_OS = FORMAS_PAGAMENTO_VENDA + ("GARANTIA_SEM_CUSTO",)

FORMAS_PAGAMENTO_FINANCEIRO = FORMAS_PAGAMENTO_VENDA + ("TRANSFERENCIA",)

FORMAS_PAGAMENTO_A_VISTA = frozenset({"PIX", "DINHEIRO", "CARTAO_DEBITO"})

STATUS_OS = (
    "ABERTA",
    "EM_ORCAMENTO",
    "AGUARDANDO_APROVACAO",
    "APROVADA_EM_REPARO",
    "REJEITADA",
    "CONCLUIDA",
    "ENTREGUE",
    "CANCELADA",
)

PRIORIDADES_OS = ("BAIXA", "NORMAL", "ALTA", "URGENTE")

CATEGORIAS_DEFEITO = (
    "HARDWARE",
    "SOFTWARE_OS",
    "TELA_CARCACA",
    "ELETRICO_PLACA",
    "SUPERAQUECIMENTO",
    "OUTROS",
)

TIPOS_MOVIMENTACAO_ESTOQUE = (
    "ENTRADA",
    "SAIDA",
    "AJUSTE_POSITIVO",
    "AJUSTE_NEGATIVO",
    "ESTORNO",
)

ORIGENS_ESTOQUE = (
    "COMPRA",
    "VENDA_BALCAO",
    "ORDEM_SERVICO",
    "INVENTARIO_MANUAL",
    "CANCELAMENTO",
)

TIPOS_FINANCEIRO = ("PAGAR", "RECEBER")

CATEGORIAS_FINANCEIRAS = (
    "RECEITA_VENDA",
    "RECEITA_OS",
    "FORNECEDOR_COMPRA",
    "DESPESA_FIXA",
    "DESPESA_OPERACIONAL",
    "ESTORNO",
)

CATEGORIAS_DESPESA_MANUAL = ("DESPESA_FIXA", "DESPESA_OPERACIONAL")

STATUS_FINANCEIRO = ("PENDENTE", "PAGO", "ATRASADO", "CANCELADO")

ESTADOS_BR = (
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
    "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
    "SP", "SE", "TO",
)

# Transições válidas do ciclo de vida da Ordem de Serviço
OS_TRANSICOES_VALIDAS: dict[str, tuple[str, ...]] = {
    "ABERTA": ("EM_ORCAMENTO", "AGUARDANDO_APROVACAO", "APROVADA_EM_REPARO", "CANCELADA"),
    "EM_ORCAMENTO": ("AGUARDANDO_APROVACAO", "APROVADA_EM_REPARO", "REJEITADA", "CANCELADA"),
    "AGUARDANDO_APROVACAO": ("APROVADA_EM_REPARO", "REJEITADA", "CANCELADA"),
    "APROVADA_EM_REPARO": ("CONCLUIDA", "CANCELADA"),
    "CONCLUIDA": ("ENTREGUE", "CANCELADA"),
    "ENTREGUE": (),
    "REJEITADA": (),
    "CANCELADA": (),
}

# Matriz de acesso por módulo (RBAC)
PERMISSOES_MODULOS: dict[str, set[str]] = {
    "inicio": {"ADMIN", "TECNICO", "VENDEDOR", "FINANCEIRO"},
    "ordens_servico": {"ADMIN", "TECNICO", "VENDEDOR", "FINANCEIRO"},
    "vendas": {"ADMIN", "VENDEDOR", "FINANCEIRO"},
    "compras": {"ADMIN", "FINANCEIRO"},
    "estoque": {"ADMIN", "TECNICO", "VENDEDOR", "FINANCEIRO"},
    "financeiro": {"ADMIN", "FINANCEIRO"},
    "cadastros": {"ADMIN", "TECNICO", "VENDEDOR", "FINANCEIRO"},
    "clientes": {"ADMIN", "TECNICO", "VENDEDOR", "FINANCEIRO"},
    "fornecedores": {"ADMIN", "FINANCEIRO"},
    "servicos": {"ADMIN", "TECNICO"},
    "usuarios": {"ADMIN"},
}

LABELS_STATUS: dict[str, str] = {
    "ABERTA": "Aberta",
    "EM_ORCAMENTO": "Em Orçamento",
    "AGUARDANDO_APROVACAO": "Aguardando Aprovação",
    "APROVADA_EM_REPARO": "Aprovada / Em Reparo",
    "REJEITADA": "Rejeitada",
    "CONCLUIDA": "Concluída",
    "ENTREGUE": "Entregue",
    "CANCELADA": "Cancelada",
    "ORCAMENTO": "Orçamento",
    "PENDENTE": "Pendente",
    "RECEBIDA": "Recebida",
    "PAGO": "Pago",
    "ATRASADO": "Atrasado",
    "CANCELADO": "Cancelado",
}

LABELS_CARGO: dict[str, str] = {
    "ADMIN": "Administrador",
    "TECNICO": "Técnico de Bancada",
    "VENDEDOR": "Vendedor / Balcão",
    "FINANCEIRO": "Financeiro / Compras",
}
