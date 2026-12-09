-- ============================================================================
-- TechERP — ERP: Loja de Informática e Assistência Técnica Especializada
-- Migration 001: Schema Relacional Completo (PostgreSQL / Supabase)
-- Disciplina: Sistemas de Informação e Tecnologias (UFAPE 2026.2)
-- ============================================================================

-- 1. FUNÇÃO E TRIGGER AUTOMÁTICA PARA UPDATED_AT (search_path travado p/ segurança)
CREATE OR REPLACE FUNCTION public.trigger_set_timestamp()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$;

-- ============================================================================
-- MÓDULO DE AUTENTICAÇÃO E CONTROLE DE ACESSO (RBAC)
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.usuarios (
    id SERIAL PRIMARY KEY,
    email VARCHAR(150) UNIQUE NOT NULL,
    nome VARCHAR(120) NOT NULL,
    cargo VARCHAR(30) NOT NULL DEFAULT 'TECNICO'
        CHECK (cargo IN ('ADMIN', 'TECNICO', 'VENDEDOR', 'FINANCEIRO')),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    ultimo_acesso TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER set_timestamp_usuarios
BEFORE UPDATE ON public.usuarios
FOR EACH ROW EXECUTE FUNCTION public.trigger_set_timestamp();

-- ============================================================================
-- MÓDULO DE CADASTROS BASE
-- ============================================================================

-- 2. FORNECEDORES
CREATE TABLE IF NOT EXISTS public.fornecedores (
    id SERIAL PRIMARY KEY,
    razao_social VARCHAR(150) NOT NULL,
    nome_fantasia VARCHAR(150),
    cnpj VARCHAR(20) UNIQUE NOT NULL,
    telefone VARCHAR(30),
    email VARCHAR(120),
    bairro VARCHAR(80),
    cidade VARCHAR(80),
    estado CHAR(2) DEFAULT 'PE',
    prazo_medio_entrega_dias INTEGER NOT NULL DEFAULT 7 CHECK (prazo_medio_entrega_dias >= 0),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER set_timestamp_fornecedores
BEFORE UPDATE ON public.fornecedores
FOR EACH ROW EXECUTE FUNCTION public.trigger_set_timestamp();

-- 3. CLIENTES
CREATE TABLE IF NOT EXISTS public.clientes (
    id SERIAL PRIMARY KEY,
    nome VARCHAR(150) NOT NULL,
    tipo_cliente CHAR(2) NOT NULL DEFAULT 'PF' CHECK (tipo_cliente IN ('PF', 'PJ')),
    cpf_cnpj VARCHAR(20) UNIQUE NOT NULL,
    telefone VARCHAR(30) NOT NULL,
    email VARCHAR(120),
    endereco VARCHAR(200),
    bairro VARCHAR(80),
    cidade VARCHAR(80),
    estado CHAR(2) DEFAULT 'PE',
    origem_captacao VARCHAR(40) NOT NULL DEFAULT 'BALCAO'
        CHECK (origem_captacao IN ('BALCAO', 'INDICACAO', 'INSTAGRAM', 'GOOGLE', 'OUTROS')),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER set_timestamp_clientes
BEFORE UPDATE ON public.clientes
FOR EACH ROW EXECUTE FUNCTION public.trigger_set_timestamp();

-- 4. EQUIPAMENTOS DOS CLIENTES (Rastreabilidade de OS e BI)
CREATE TABLE IF NOT EXISTS public.equipamentos_clientes (
    id SERIAL PRIMARY KEY,
    cliente_id INTEGER NOT NULL REFERENCES public.clientes(id) ON DELETE RESTRICT,
    tipo_equipamento VARCHAR(40) NOT NULL
        CHECK (tipo_equipamento IN ('NOTEBOOK', 'PC_DESKTOP', 'SMARTPHONE', 'CONSOLE', 'MONITOR', 'IMPRESSORA', 'OUTROS')),
    marca VARCHAR(60) NOT NULL,
    modelo VARCHAR(100) NOT NULL,
    numero_serie VARCHAR(80),
    especificacoes TEXT,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- Garante integridade composta: uma OS só pode apontar para equipamento do próprio cliente
    CONSTRAINT uq_equipamento_cliente UNIQUE (id, cliente_id)
);

CREATE TRIGGER set_timestamp_equipamentos
BEFORE UPDATE ON public.equipamentos_clientes
FOR EACH ROW EXECUTE FUNCTION public.trigger_set_timestamp();

-- 5. PRODUTOS E PEÇAS (Estoque controlado em unidades inteiras + CMP)
CREATE TABLE IF NOT EXISTS public.produtos (
    id SERIAL PRIMARY KEY,
    sku VARCHAR(40) UNIQUE NOT NULL,
    nome VARCHAR(150) NOT NULL,
    categoria VARCHAR(50) NOT NULL
        CHECK (categoria IN ('HARDWARE', 'PECA_REPOSICAO', 'PERIFERICO', 'ACESSORIO', 'INSUMO_BANCADA', 'REDE')),
    marca VARCHAR(60),
    preco_custo NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (preco_custo >= 0),
    preco_venda NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (preco_venda >= 0),
    estoque_atual INTEGER NOT NULL DEFAULT 0 CHECK (estoque_atual >= 0),
    estoque_minimo INTEGER NOT NULL DEFAULT 5 CHECK (estoque_minimo >= 0),
    localizacao_estoque VARCHAR(50),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER set_timestamp_produtos
BEFORE UPDATE ON public.produtos
FOR EACH ROW EXECUTE FUNCTION public.trigger_set_timestamp();

-- 6. CATÁLOGO DE SERVIÇOS TÉCNICOS (Mão de Obra)
CREATE TABLE IF NOT EXISTS public.servicos (
    id SERIAL PRIMARY KEY,
    codigo VARCHAR(30) UNIQUE NOT NULL,
    nome VARCHAR(120) NOT NULL,
    categoria_servico VARCHAR(50) NOT NULL
        CHECK (categoria_servico IN ('MANUTENCAO_PREVENTIVA', 'REPARO_HARDWARE', 'REPARO_PLACA', 'SOFTWARE_FORMATACAO', 'UPGRADE_MONTAGEM')),
    descricao TEXT,
    valor_base NUMERIC(10, 2) NOT NULL CHECK (valor_base >= 0),
    tempo_estimado_horas NUMERIC(5, 2) NOT NULL DEFAULT 1.00 CHECK (tempo_estimado_horas > 0),
    garantia_dias INTEGER NOT NULL DEFAULT 90 CHECK (garantia_dias >= 0),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER set_timestamp_servicos
BEFORE UPDATE ON public.servicos
FOR EACH ROW EXECUTE FUNCTION public.trigger_set_timestamp();

-- ============================================================================
-- MÓDULO DE COMPRAS
-- ============================================================================

-- 7. CABEÇALHO DE COMPRAS
CREATE TABLE IF NOT EXISTS public.compras (
    id SERIAL PRIMARY KEY,
    fornecedor_id INTEGER NOT NULL REFERENCES public.fornecedores(id) ON DELETE RESTRICT,
    usuario_id INTEGER NOT NULL REFERENCES public.usuarios(id) ON DELETE RESTRICT,
    numero_nota VARCHAR(50),
    status VARCHAR(25) NOT NULL DEFAULT 'PENDENTE'
        CHECK (status IN ('PENDENTE', 'RECEBIDA', 'CANCELADA')),
    valor_frete NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (valor_frete >= 0),
    valor_total NUMERIC(12, 2) NOT NULL DEFAULT 0.00 CHECK (valor_total >= 0),
    data_compra TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    data_prevista_entrega DATE,
    data_prevista_vencimento DATE,
    data_recebimento TIMESTAMPTZ,
    observacoes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER set_timestamp_compras
BEFORE UPDATE ON public.compras
FOR EACH ROW EXECUTE FUNCTION public.trigger_set_timestamp();

-- 8. ITENS DE COMPRA
CREATE TABLE IF NOT EXISTS public.itens_compra (
    id SERIAL PRIMARY KEY,
    compra_id INTEGER NOT NULL REFERENCES public.compras(id) ON DELETE CASCADE,
    produto_id INTEGER NOT NULL REFERENCES public.produtos(id) ON DELETE RESTRICT,
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    custo_unitario NUMERIC(10, 2) NOT NULL CHECK (custo_unitario >= 0),
    subtotal NUMERIC(12, 2) GENERATED ALWAYS AS (quantidade * custo_unitario) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- MÓDULO DE VENDAS (BALCÃO & ORÇAMENTOS)
-- ============================================================================

-- 9. CABEÇALHO DE VENDAS DE BALCÃO
CREATE TABLE IF NOT EXISTS public.vendas (
    id SERIAL PRIMARY KEY,
    cliente_id INTEGER REFERENCES public.clientes(id) ON DELETE RESTRICT,
    usuario_id INTEGER NOT NULL REFERENCES public.usuarios(id) ON DELETE RESTRICT,
    status VARCHAR(25) NOT NULL DEFAULT 'CONCLUIDA'
        CHECK (status IN ('ORCAMENTO', 'ABERTA', 'CONCLUIDA', 'CANCELADA')),
    valor_bruto NUMERIC(12, 2) NOT NULL DEFAULT 0.00 CHECK (valor_bruto >= 0),
    desconto NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (desconto >= 0),
    valor_total NUMERIC(12, 2) NOT NULL DEFAULT 0.00 CHECK (valor_total >= 0),
    forma_pagamento VARCHAR(30) NOT NULL
        CHECK (forma_pagamento IN ('PIX', 'CARTAO_CREDITO', 'CARTAO_DEBITO', 'DINHEIRO', 'BOLETO')),
    data_venda TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    observacoes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_vendas_desconto CHECK (desconto <= valor_bruto),
    CONSTRAINT chk_vendas_total CHECK (valor_total = ROUND(valor_bruto - desconto, 2))
);

CREATE TRIGGER set_timestamp_vendas
BEFORE UPDATE ON public.vendas
FOR EACH ROW EXECUTE FUNCTION public.trigger_set_timestamp();

-- 10. ITENS DE VENDA (Congela preço e custo da época para cálculo de Margem/CMV no BI)
CREATE TABLE IF NOT EXISTS public.itens_venda (
    id SERIAL PRIMARY KEY,
    venda_id INTEGER NOT NULL REFERENCES public.vendas(id) ON DELETE CASCADE,
    produto_id INTEGER NOT NULL REFERENCES public.produtos(id) ON DELETE RESTRICT,
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario NUMERIC(10, 2) NOT NULL CHECK (preco_unitario >= 0),
    custo_unitario_historico NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (custo_unitario_historico >= 0),
    subtotal NUMERIC(12, 2) GENERATED ALWAYS AS (quantidade * preco_unitario) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- MÓDULO OPERACIONAL (ORDEM DE SERVIÇO — ASSISTÊNCIA TÉCNICA)
-- ============================================================================

-- 11. CABEÇALHO DA ORDEM DE SERVIÇO (OS)
CREATE TABLE IF NOT EXISTS public.ordens_servico (
    id SERIAL PRIMARY KEY,
    cliente_id INTEGER NOT NULL REFERENCES public.clientes(id) ON DELETE RESTRICT,
    equipamento_id INTEGER NOT NULL,
    tecnico_id INTEGER NOT NULL REFERENCES public.usuarios(id) ON DELETE RESTRICT,
    status VARCHAR(30) NOT NULL DEFAULT 'ABERTA'
        CHECK (status IN ('ABERTA', 'EM_ORCAMENTO', 'AGUARDANDO_APROVACAO', 'APROVADA_EM_REPARO', 'REJEITADA', 'CONCLUIDA', 'ENTREGUE', 'CANCELADA')),
    prioridade VARCHAR(20) NOT NULL DEFAULT 'NORMAL'
        CHECK (prioridade IN ('BAIXA', 'NORMAL', 'ALTA', 'URGENTE')),
    categoria_defeito VARCHAR(40) NOT NULL
        CHECK (categoria_defeito IN ('HARDWARE', 'SOFTWARE_OS', 'TELA_CARCACA', 'ELETRICO_PLACA', 'SUPERAQUECIMENTO', 'OUTROS')),
    defeito_relatado TEXT NOT NULL,
    diagnostico_tecnico TEXT,
    solucao_aplicada TEXT,
    is_garantia BOOLEAN NOT NULL DEFAULT FALSE,
    os_origem_garantia_id INTEGER REFERENCES public.ordens_servico(id) ON DELETE SET NULL,
    pecas_baixadas BOOLEAN NOT NULL DEFAULT FALSE,
    motivo_rejeicao_cancelamento VARCHAR(150),
    valor_pecas NUMERIC(12, 2) NOT NULL DEFAULT 0.00 CHECK (valor_pecas >= 0),
    valor_servicos NUMERIC(12, 2) NOT NULL DEFAULT 0.00 CHECK (valor_servicos >= 0),
    desconto NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (desconto >= 0),
    valor_total NUMERIC(12, 2) NOT NULL DEFAULT 0.00 CHECK (valor_total >= 0),
    forma_pagamento VARCHAR(30)
        CHECK (forma_pagamento IN ('PIX', 'CARTAO_CREDITO', 'CARTAO_DEBITO', 'DINHEIRO', 'BOLETO', 'GARANTIA_SEM_CUSTO')),
    data_abertura TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    data_prevista_entrega DATE NOT NULL,
    data_aprovacao_orcamento TIMESTAMPTZ,
    data_conclusao_reparo TIMESTAMPTZ,
    data_entrega_cliente TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_os_equipamento_do_cliente
        FOREIGN KEY (equipamento_id, cliente_id)
        REFERENCES public.equipamentos_clientes(id, cliente_id) ON DELETE RESTRICT,
    CONSTRAINT chk_os_desconto CHECK (desconto <= (valor_pecas + valor_servicos)),
    CONSTRAINT chk_os_total CHECK (valor_total = ROUND(valor_pecas + valor_servicos - desconto, 2)),
    CONSTRAINT chk_os_garantia_origem CHECK (os_origem_garantia_id IS NULL OR os_origem_garantia_id <> id)
);

CREATE TRIGGER set_timestamp_ordens_servico
BEFORE UPDATE ON public.ordens_servico
FOR EACH ROW EXECUTE FUNCTION public.trigger_set_timestamp();

-- 12. PEÇAS UTILIZADAS NA ORDEM DE SERVIÇO
CREATE TABLE IF NOT EXISTS public.os_pecas (
    id SERIAL PRIMARY KEY,
    os_id INTEGER NOT NULL REFERENCES public.ordens_servico(id) ON DELETE CASCADE,
    produto_id INTEGER NOT NULL REFERENCES public.produtos(id) ON DELETE RESTRICT,
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario NUMERIC(10, 2) NOT NULL CHECK (preco_unitario >= 0),
    custo_unitario_historico NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (custo_unitario_historico >= 0),
    subtotal NUMERIC(12, 2) GENERATED ALWAYS AS (quantidade * preco_unitario) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 13. SERVIÇOS (MÃO DE OBRA) EXECUTADOS NA ORDEM DE SERVIÇO
CREATE TABLE IF NOT EXISTS public.os_servicos (
    id SERIAL PRIMARY KEY,
    os_id INTEGER NOT NULL REFERENCES public.ordens_servico(id) ON DELETE CASCADE,
    servico_id INTEGER NOT NULL REFERENCES public.servicos(id) ON DELETE RESTRICT,
    tecnico_execucao_id INTEGER REFERENCES public.usuarios(id) ON DELETE RESTRICT,
    valor_cobrado NUMERIC(10, 2) NOT NULL CHECK (valor_cobrado >= 0),
    horas_estimadas_historico NUMERIC(5, 2) NOT NULL DEFAULT 1.00 CHECK (horas_estimadas_historico > 0),
    horas_reais_gastas NUMERIC(5, 2) NOT NULL DEFAULT 1.00 CHECK (horas_reais_gastas >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- MÓDULO DE ESTOQUE (HISTÓRICO IMUTÁVEL DE MOVIMENTAÇÕES)
-- ============================================================================

-- 14. LOG DE MOVIMENTAÇÕES DE ESTOQUE
CREATE TABLE IF NOT EXISTS public.movimentacoes_estoque (
    id SERIAL PRIMARY KEY,
    produto_id INTEGER NOT NULL REFERENCES public.produtos(id) ON DELETE RESTRICT,
    usuario_id INTEGER NOT NULL REFERENCES public.usuarios(id) ON DELETE RESTRICT,
    tipo_movimentacao VARCHAR(20) NOT NULL
        CHECK (tipo_movimentacao IN ('ENTRADA', 'SAIDA', 'AJUSTE_POSITIVO', 'AJUSTE_NEGATIVO', 'ESTORNO')),
    origem VARCHAR(30) NOT NULL
        CHECK (origem IN ('COMPRA', 'VENDA_BALCAO', 'ORDEM_SERVICO', 'INVENTARIO_MANUAL', 'CANCELAMENTO')),
    referencia_id INTEGER,
    quantidade INTEGER NOT NULL CHECK (quantidade > 0),
    custo_unitario_momento NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (custo_unitario_momento >= 0),
    saldo_anterior INTEGER NOT NULL CHECK (saldo_anterior >= 0),
    saldo_posterior INTEGER NOT NULL CHECK (saldo_posterior >= 0),
    observacao VARCHAR(255),
    data_movimentacao TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- MÓDULO FINANCEIRO (CONTAS A PAGAR, RECEBER, FLUXO DE CAIXA E CONCILIAÇÃO)
-- ============================================================================

-- 15. LANÇAMENTOS FINANCEIROS
CREATE TABLE IF NOT EXISTS public.lancamentos_financeiros (
    id SERIAL PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES public.usuarios(id) ON DELETE RESTRICT,
    tipo VARCHAR(15) NOT NULL CHECK (tipo IN ('PAGAR', 'RECEBER')),
    categoria_financeira VARCHAR(40) NOT NULL
        CHECK (categoria_financeira IN ('RECEITA_VENDA', 'RECEITA_OS', 'FORNECEDOR_COMPRA', 'DESPESA_FIXA', 'DESPESA_OPERACIONAL', 'ESTORNO')),
    origem VARCHAR(30) NOT NULL
        CHECK (origem IN ('COMPRA', 'VENDA_BALCAO', 'ORDEM_SERVICO', 'LANCAMENTO_MANUAL')),
    referencia_id INTEGER,
    descricao VARCHAR(200) NOT NULL,
    valor NUMERIC(12, 2) NOT NULL CHECK (valor > 0),
    data_competencia DATE NOT NULL DEFAULT CURRENT_DATE,
    data_vencimento DATE NOT NULL,
    data_pagamento TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDENTE'
        CHECK (status IN ('PENDENTE', 'PAGO', 'ATRASADO', 'CANCELADO')),
    forma_pagamento VARCHAR(30)
        CHECK (forma_pagamento IN ('PIX', 'CARTAO_CREDITO', 'CARTAO_DEBITO', 'DINHEIRO', 'BOLETO', 'TRANSFERENCIA')),
    conciliado BOOLEAN NOT NULL DEFAULT FALSE,
    conciliado_em TIMESTAMPTZ,
    conciliado_por INTEGER REFERENCES public.usuarios(id) ON DELETE SET NULL,
    observacoes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER set_timestamp_lancamentos_financeiros
BEFORE UPDATE ON public.lancamentos_financeiros
FOR EACH ROW EXECUTE FUNCTION public.trigger_set_timestamp();

-- ============================================================================
-- ÍNDICES DE PERFORMANCE, INTEGRIDADE E BI
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_equipamentos_cliente ON public.equipamentos_clientes(cliente_id);
CREATE INDEX IF NOT EXISTS idx_compras_fornecedor_data ON public.compras(fornecedor_id, data_compra);
CREATE INDEX IF NOT EXISTS idx_compras_usuario ON public.compras(usuario_id);
CREATE INDEX IF NOT EXISTS idx_itens_compra_compra ON public.itens_compra(compra_id);
CREATE INDEX IF NOT EXISTS idx_itens_compra_produto ON public.itens_compra(produto_id);
CREATE INDEX IF NOT EXISTS idx_vendas_cliente_data ON public.vendas(cliente_id, data_venda);
CREATE INDEX IF NOT EXISTS idx_vendas_usuario ON public.vendas(usuario_id);
CREATE INDEX IF NOT EXISTS idx_itens_venda_venda ON public.itens_venda(venda_id);
CREATE INDEX IF NOT EXISTS idx_itens_venda_produto ON public.itens_venda(produto_id);
CREATE INDEX IF NOT EXISTS idx_os_status_datas ON public.ordens_servico(status, data_abertura, data_conclusao_reparo);
CREATE INDEX IF NOT EXISTS idx_os_cliente ON public.ordens_servico(cliente_id);
CREATE INDEX IF NOT EXISTS idx_os_equipamento ON public.ordens_servico(equipamento_id);
CREATE INDEX IF NOT EXISTS idx_os_tecnico ON public.ordens_servico(tecnico_id);
CREATE INDEX IF NOT EXISTS idx_os_garantia_origem ON public.ordens_servico(os_origem_garantia_id);
CREATE INDEX IF NOT EXISTS idx_os_pecas_os ON public.os_pecas(os_id);
CREATE INDEX IF NOT EXISTS idx_os_pecas_produto ON public.os_pecas(produto_id);
CREATE INDEX IF NOT EXISTS idx_os_servicos_os ON public.os_servicos(os_id);
CREATE INDEX IF NOT EXISTS idx_os_servicos_servico ON public.os_servicos(servico_id);
CREATE INDEX IF NOT EXISTS idx_os_servicos_tecnico ON public.os_servicos(tecnico_execucao_id);
CREATE INDEX IF NOT EXISTS idx_mov_estoque_produto_data ON public.movimentacoes_estoque(produto_id, data_movimentacao);
CREATE INDEX IF NOT EXISTS idx_mov_estoque_usuario ON public.movimentacoes_estoque(usuario_id);
CREATE INDEX IF NOT EXISTS idx_mov_estoque_origem_ref ON public.movimentacoes_estoque(origem, referencia_id);
CREATE INDEX IF NOT EXISTS idx_fin_tipo_status_venc ON public.lancamentos_financeiros(tipo, status, data_vencimento);
CREATE INDEX IF NOT EXISTS idx_fin_usuario ON public.lancamentos_financeiros(usuario_id);
CREATE INDEX IF NOT EXISTS idx_fin_conciliado_por ON public.lancamentos_financeiros(conciliado_por);
CREATE INDEX IF NOT EXISTS idx_fin_origem_ref ON public.lancamentos_financeiros(origem, referencia_id);

-- Impede faturamento/obrigação financeira duplicada para a mesma operação ativa
CREATE UNIQUE INDEX IF NOT EXISTS uq_fin_operacao_ativa
ON public.lancamentos_financeiros(origem, referencia_id)
WHERE origem IN ('COMPRA', 'VENDA_BALCAO', 'ORDEM_SERVICO')
  AND categoria_financeira <> 'ESTORNO'
  AND status <> 'CANCELADO';

-- ============================================================================
-- SEGURANÇA SUPABASE: ROW LEVEL SECURITY (BLOQUEIO DA API PÚBLICA ANON)
-- O backend Streamlit conecta via Postgres Pooler autenticado (role postgres).
-- ============================================================================

ALTER TABLE public.usuarios ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.fornecedores ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.clientes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.equipamentos_clientes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.produtos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.servicos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.compras ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.itens_compra ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vendas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.itens_venda ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ordens_servico ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.os_pecas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.os_servicos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.movimentacoes_estoque ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lancamentos_financeiros ENABLE ROW LEVEL SECURITY;
