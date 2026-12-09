-- ============================================================================
-- TechERP — Migration 002: Views Operacionais (PostgreSQL 15+ security_invoker)
-- ============================================================================

-- 1. Lançamentos Financeiros com Status Efetivo Dinâmico (ATRASADO automático)
CREATE OR REPLACE VIEW public.vw_lancamentos_financeiros
WITH (security_invoker = true) AS
SELECT
    lf.id,
    lf.usuario_id,
    u.nome AS usuario_nome,
    lf.tipo,
    lf.categoria_financeira,
    lf.origem,
    lf.referencia_id,
    lf.descricao,
    lf.valor,
    lf.data_competencia,
    lf.data_vencimento,
    lf.data_pagamento,
    lf.status AS status_armazenado,
    CASE
        WHEN lf.status = 'PENDENTE' AND lf.data_vencimento < (NOW() AT TIME ZONE 'America/Recife')::date THEN 'ATRASADO'
        ELSE lf.status
    END AS status_efetivo,
    CASE
        WHEN lf.status = 'PENDENTE' AND lf.data_vencimento < (NOW() AT TIME ZONE 'America/Recife')::date
            THEN ((NOW() AT TIME ZONE 'America/Recife')::date - lf.data_vencimento)
        ELSE 0
    END AS dias_atraso,
    lf.forma_pagamento,
    lf.conciliado,
    lf.conciliado_em,
    lf.conciliado_por,
    uc.nome AS conciliado_por_nome,
    lf.observacoes,
    lf.created_at,
    lf.updated_at
FROM public.lancamentos_financeiros lf
JOIN public.usuarios u ON u.id = lf.usuario_id
LEFT JOIN public.usuarios uc ON uc.id = lf.conciliado_por;

-- 2. Posição Atual de Estoque e Alertas de Ruptura
CREATE OR REPLACE VIEW public.vw_estoque_posicao
WITH (security_invoker = true) AS
SELECT
    p.id,
    p.sku,
    p.nome,
    p.categoria,
    p.marca,
    p.preco_custo,
    p.preco_venda,
    p.estoque_atual,
    p.estoque_minimo,
    p.localizacao_estoque,
    p.ativo,
    ROUND(p.estoque_atual * p.preco_custo, 2) AS capital_imobilizado,
    CASE
        WHEN p.estoque_atual = 0 THEN 'ZERADO'
        WHEN p.estoque_atual <= p.estoque_minimo THEN 'CRITICO'
        ELSE 'OK'
    END AS status_estoque
FROM public.produtos p;

-- 3. Pré-cadastro inicial de Administradores institucionais (idempotente)
INSERT INTO public.usuarios (email, nome, cargo, ativo)
VALUES
    ('nicolas.gomes@ufape.edu.br', 'Nícolas Gabriel Gomes', 'ADMIN', TRUE),
    ('assuero.ximenes@ufape.edu.br', 'Prof. Dr. Assuero Fonseca Ximenes', 'ADMIN', TRUE)
ON CONFLICT (email) DO UPDATE
SET cargo = 'ADMIN', ativo = TRUE;
