# AURUM — Inteligência Patrimonial e Gestão Financeira Pessoal

> **Projeto desenvolvido para o Hack Brasil** — Plataforma de controle financeiro, planejamento patrimonial e conciliação bancária construída com rigor contábil de partidas dobradas (*double-entry bookkeeping*), segurança por isolamento de dados e conformidade com a LGPD.

---

## 1. Visão Geral e Problema Resolvido

Aplicativos convencionais de finanças pessoais costumam tratar receitas, despesas, cartões, metas, dívidas e investimentos como registros soltos — o que provoca divergências entre saldo em conta, faturas abertas, reservas e patrimônio real.

O **AURUM** aborda esse problema estruturando a gestão financeira pessoal sobre um **Livro-Razão contábil** claro e confiável:
- **Partidas dobradas em todas as operações:** cada movimentação gera lançamentos balanceados ($\sum \text{Débitos} = \sum \text{Créditos}$) com aritmética decimal exata (`Decimal` com `ROUND_HALF_UP`), eliminando erros de arredondamento de ponto flutuante.
- **Visão patrimonial unificada em tempo real:** consolida liquidez em contas, carteira de investimentos, reservas em metas e passivos (faturas de cartão e saldo devedor de empréstimos).
- **Previsibilidade e controle:** combina lançamentos pendentes e regras recorrentes idempotentes para projetar o fluxo de caixa futuro e sinalizar riscos de déficit.

---

## 2. Principais Funcionalidades

### Gestão Financeira e Contábil
- **Contas e Carteiras (`apps/wallets`):** Gerenciamento de contas correntes, poupança, dinheiro físico e reservas com saldo auditável e histórico de movimentações.
- **Lançamentos e Livro-Razão (`apps/transactions`):** Registro de receitas, despesas e transferências entre carteiras com data de competência, vencimento, liquidação e validação contábil.
- **Cartões de Crédito e Faturas (`apps/credit_cards`):** Controle de limite total e disponível, melhor dia de compra, fechamento de faturas, compras parceladas e pagamento de fatura integrado às carteiras.
- **Categorias Hierárquicas (`apps/categories`):** Organização em categorias pai e subcategorias por fluxo (Receita e Despesa) com identificação visual.

### Planejamento, Passivos e Patrimônio
- **Orçamentos Mensais (`apps/budgets`):** Definição de tetos mensais por categoria com acompanhamento de consumo e alertas preventivos.
- **Metas Financeiras (`apps/goals`):** Acompanhamento de objetivos (reserva de emergência, viagens, educação, bens) com aportes, resgates e vínculo opcional com contas.
- **Dívidas e Empréstimos (`apps/debts`):** Controle de saldo devedor, taxa de juros mensal, parcelas pagas/restantes e separação entre amortização do principal e juros.
- **Carteira de Investimentos (`apps/investments`):** Consolidação por classe de ativo (Renda Fixa, Ações, FIIs, ETFs, Exterior, Cripto, Previdência), preço médio, atualização de posição e registro de proventos (dividendos/JCP).

### Inteligência, Conciliação e Privacidade
- **Recorrências e Projeção de Caixa (`apps/recurrences`):** Regras recorrentes (semanal, quinzenal, mensal, anual) com geração idempotente e simulação de fluxo de caixa para 3, 6 ou 12 meses.
- **Relatórios Analíticos e Importação CSV/OFX (`apps/reports`):** DRE por categoria, histórico comparativo, balanço patrimonial, auditoria contábil, exportação em CSV (UTF-8 com BOM para Excel) e importação de extratos **CSV e OFX** com deduplicação via hash **SHA-256**.
- **Segurança e Conformidade LGPD (`apps/accounts`, `apps/core`):**
  - Isolamento estrito de dados por usuário (`UserOwnedModel`).
  - Modo Privacidade (`Alt + H`) para desfocar valores sensíveis na tela.
  - Exportação de dados pessoais e exclusão definitiva de conta em conformidade com a **LGPD**.

---

## 3. Arquitetura e Stack Tecnológica

| Camada | Tecnologia / Padrão |
| :--- | :--- |
| **Backend** | Python 3.12 · Django 5.2 (Arquitetura modular com separação entre `services`, `selectors`, `forms` e `views`) |
| **Banco de Dados** | PostgreSQL 16 (Produção) · SQLite (Desenvolvimento e Testes) |
| **Frontend & UI** | HTML5 Semântico · Design System proprietário (Dark mode, superfícies em vidro fosco, acentos esmeralda e dourado, tipografia tabular) · JavaScript Vanilla |
| **Integrações & Dados** | Parsers nativos OFX/CSV · Deduplicação SHA-256 · Exportação CSV · Gráficos interativos responsivos |
| **Infraestrutura** | Gunicorn · Systemd · Nginx (Proxy Reverso) · Certbot / Let's Encrypt (HTTPS/TLS) |

### Estrutura Modular do Projeto

```text
aurum/
├── config/                  # Configurações de ambiente (base, local, test, production) e URLs
├── apps/
│   ├── core/                # Modelos base (UserOwnedModel), aritmética monetária, middlewares e Dashboard
│   ├── accounts/            # Autenticação, perfil, segurança e recursos LGPD
│   ├── wallets/             # Contas, carteiras e saldo consolidado
│   ├── categories/          # Categorias e subcategorias de receitas e despesas
│   ├── transactions/        # Lançamentos financeiros e Livro-Razão (LedgerEntry / LedgerLine)
│   ├── credit_cards/        # Cartões, limites, parcelamentos e ciclo de faturas
│   ├── budgets/             # Planejamento orçamentário mensal e alertas
│   ├── goals/               # Metas financeiras e movimentações de reserva
│   ├── debts/               # Dívidas, juros, parcelas e amortizações
│   ├── investments/         # Ativos financeiros, operações, proventos e alocação
│   ├── recurrences/         # Motor de recorrências e projeção de caixa
│   └── reports/             # Relatórios analíticos, auditoria e importação/exportação CSV/OFX
├── static/                  # Tokens, Design System CSS e scripts de interface (aurum.js)
└── templates/               # Base layout, sidebar recolhível, topbar, autenticação e páginas de erro
