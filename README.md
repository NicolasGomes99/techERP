# TechERP — ERP para Loja de Informática e Assistência Técnica (`v1.0`)

Projeto prático da disciplina **Sistemas de Informação e Tecnologias (UFAPE — 2026.2)**, ministrada pelo **Prof. Dr. Assuero Fonseca Ximenes**.

- **Aplicação publicada (Streamlit Community Cloud):** https://techerp-sit-ufape.streamlit.app/
- **Repositório oficial:** https://github.com/NicolasGomes99/techERP

> **Acesso para Avaliação (Login Google):** O controle de acesso segue política corporativa estrita (RBAC — apenas contas pré-cadastradas em `public.usuarios` têm acesso). A conta institucional do professor (**`assuero.ximenes@ufape.edu.br`**) já encontra-se previamente cadastrada com perfil **`ADMIN`** no ambiente publicado, permitindo testar livremente todos os módulos, criar novos usuários e simular os demais perfis (`TECNICO`, `VENDEDOR`, `FINANCEIRO`).

O **TechERP** implementa a camada operacional (1ª VA — release `v1.0`) de uma **Loja de Informática e Assistência Técnica Especializada (PCs, Notebooks e Smartphones)**, com módulos integrados, persistência transacional em PostgreSQL (Supabase), autenticação corporativa via conta Google (`st.login()` / OIDC) com controle de acesso por perfil (RBAC) e geração de base histórica estruturada para a camada de Business Intelligence da 2ª VA (`v2.0`).

---

## Módulos Implementados (`v1.0`)

1. **Autenticação & RBAC (`src/auth.py`, `usuarios.py`):** Login com Google OIDC nativo do Streamlit + controle estrito contra a tabela `usuarios` (`ADMIN`, `TECNICO`, `VENDEDOR`, `FINANCEIRO`), registrando `ultimo_acesso` e rastreabilidade de usuário em todas as operações.
2. **Cadastros Base (`clientes.py`, `fornecedores.py`, `servicos.py` e `estoque.py`):** CRUD completo em páginas dedicadas com edição em modais para Clientes (PF/PJ, bairro/cidade, origem de captação), Equipamentos dos Clientes, Fornecedores, Produtos/Peças e Catálogo de Serviços Técnicos.
3. **Compras (`compras.py`):** Pedidos junto a fornecedores. Ao confirmar o recebimento (`PENDENTE → RECEBIDA`), atualiza o saldo com **Custo Médio Ponderado (CMP)**, grava movimentação `ENTRADA` no estoque e gera automaticamente o título `PAGAR` (`FORNECEDOR_COMPRA`) no Financeiro.
4. **Vendas & Orçamentos (`vendas.py`):** Orçamentos de balcão (sem impacto em estoque) conversíveis em vendas concluídas, vendas diretas com validação transacional de saldo (`SELECT ... FOR UPDATE`), congelamento de custo histórico (`custo_unitario_historico`), geração automática de `RECEBER`, estorno automático em cancelamentos e **emissão de comprovante em PDF**.
5. **Operacional — Ordens de Serviço (`ordens_servico.py`):** Ciclo completo de bancada (`ABERTA → EM_ORCAMENTO → AGUARDANDO_APROVACAO → APROVADA_EM_REPARO → CONCLUIDA → ENTREGUE`), suporte a acionamento de **Garantia** com vínculo à OS de origem, baixa automática de peças na aprovação do reparo (com estorno em remoções/cancelamentos), consolidação de Peças + Mão de Obra no Financeiro e **emissão de comprovante técnico em PDF**.
6. **Estoque (`estoque.py`):** Posição em tempo real, alertas de ruptura (`ZERADO` / `CRITICO`), localização física, capital imobilizado, ajustes manuais de inventário e extrato imutável de movimentações (`saldo_anterior → saldo_posterior`).
7. **Financeiro (`financeiro.py`):** Contas a Pagar e a Receber com detecção dinâmica de atraso (`vw_lancamentos_financeiros`), liquidação híbrida realista + **Conciliação de Caixa/Extrato**, lançamento manual de despesas fixas/operacionais e resumo de Fluxo de Caixa (Realizado vs. Previsto).

---

## Arquitetura do Projeto

```text
projeto/
├── app.py                              # Entrypoint Streamlit, autenticação e navegação RBAC
├── requirements.txt                    # Dependências Python
├── .streamlit/
│   ├── config.toml                     # Tema visual do TechERP
│   └── secrets.toml.example            # Modelo de configuração (SEM credenciais)
├── sql/
│   ├── 001_initial_schema.sql          # DDL completo (15 tabelas, constraints, índices, triggers, RLS)
│   └── 002_views_operacionais.sql      # Views operacionais e pré-cadastro de admins
├── scripts/
│   ├── seed_transacional.py            # Carga inicial coerente via serviços reais do ERP
│   └── build_submission_zip.py         # Gera pacote ZIP limpo para entrega (sem segredos)
├── src/
│   ├── config.py / database.py / auth.py
│   ├── domain/                         # Enums, matriz RBAC e validações de negócio
│   ├── repositories/                   # SQL parametrizado puro
│   ├── services/                       # Transações atômicas e integração entre módulos
│   ├── utils/                          # Formatação BR e gerador de comprovantes PDF (fpdf2)
│   └── ui/                             # Componentes visuais e páginas Streamlit
└── tests/                              # Testes automatizados (pytest)
```

---

## Como Executar Localmente

### 1. Pré-requisitos
- **Python 3.12** (recomendado para espelhar o Streamlit Community Cloud)
- Banco **PostgreSQL no Supabase** com os scripts da pasta `sql/` executados em ordem (`001_initial_schema.sql` e `002_views_operacionais.sql`).
- Credenciais **Google OAuth 2.0** criadas no Google Cloud Console com redirect URI `http://localhost:8501/oauth2callback`.

### 2. Instalar dependências
```bash
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Configurar credenciais locais (NÃO versionadas)
Copie `.streamlit/secrets.toml.example` para `.streamlit/secrets.toml` e preencha:
- `[database].url`: string de conexão **Session/Transaction Pooler (IPv4)** do Supabase (`sslmode=require`).
- `[auth]` e `[auth.google]`: `redirect_uri`, `cookie_secret`, `client_id` e `client_secret` do Google Cloud Console.

> **Segurança:** `.streamlit/secrets.toml` está listado no `.gitignore` e nunca deve ser enviado ao GitHub ou no arquivo `.zip` de entrega.

### 4. (Opcional) Popular dados iniciais transacionais
```bash
python scripts/seed_transacional.py
```

### 5. Executar a aplicação
```bash
streamlit run app.py
```

### 6. Executar testes automatizados
```bash
pytest -v
```

---

## Publicação no Streamlit Community Cloud

1. Conecte o repositório GitHub (`NicolasGomes99/techERP`) em [share.streamlit.io](https://share.streamlit.io) selecionando `app.py` e Python `3.12`.
2. Em **App Settings → Secrets**, cole o conteúdo de `.streamlit/secrets.toml` ajustando `redirect_uri` para `https://<sua-url>.streamlit.app/oauth2callback` (e adicione essa mesma URI autorizada no Google Cloud Console).
3. Garanta que `dev_bypass_auth = false` esteja definido em produção.
