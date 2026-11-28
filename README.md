# AURUM — Inteligência Patrimonial e Gestão Financeira Pessoal

> **Projeto desenvolvido para o Hack Brasil** — Plataforma de controle financeiro, planejamento patrimonial e conciliação bancária construída com rigor contábil de partidas dobradas (*double-entry bookkeeping*), segurança por isolamento de dados e conformidade com a LGPD.

---

## 1. Visão Geral e Problema Resolvido

A maioria dos aplicativos de finanças pessoais trata receitas e despesas como listas isoladas, gerando inconsistências entre saldo em conta, faturas de cartão de crédito, reservas em metas, amortização de dívidas e patrimônio investido.

O **AURUM** resolve esse problema aplicando a estrutura de um **Livro-Razão contábil** acessível ao usuário final:
- **Toda movimentação financeira gera lançamentos balanceados** ($\sum \text{Débitos} = \sum \text{Créditos}$) com precisão decimal exata (`Decimal` com arredondamento financeiro `ROUND_HALF_UP`).
- **Visão patrimonial consolidada em tempo real:** integra liquidez imediata (contas), patrimônio investido, reservas em metas e passivos (faturas abertas e saldo devedor de empréstimos).
- **Previsibilidade e inteligência:** projeta o fluxo de caixa futuro combinando lançamentos pendentes e regras recorrentes idempotentes.

---

## 2. Principais Funcionalidades

### Gestão Financeira e Contábil
- **Contas e Carteiras (`apps/wallets`):** Suporte a contas correntes, poupança, dinheiro físico e reservas com saldo auditável e histórico de movimentações.
- **Lançamentos e Livro-Razão (`apps/transactions`):** Receitas, despesas e transferências entre carteiras com competência, data de vencimento, liquidação e validação de integridade contábil.
- **Cartões de Crédito e Faturas (`apps/credit_cards`):** Controle de limite total/disponível, melhor dia de compra, fechamento automático de faturas, compras parceladas e pagamento de fatura integrado ao saldo da carteira.
- **Categorias Hierárquicas (`apps/categories`):** Estrutura de categorias pai e subcategorias personalizáveis por fluxo (Receita/Despesa) com cores identificadoras.

### Planejamento, Passivos e Patrimônio
- **Orçamentos Mensais (`apps/budgets`):** Definição de tetos por categoria com barras de consumo em tempo real e alertas preventivos configuráveis.
- **Metas Financeiras (`apps/goals`):** Acompanhamento de objetivos (reserva de emergência, viagens, educação, bens) com aportes, resgates e vínculo opcional com carteiras.
- **Dívidas e Empréstimos (`apps/debts`):** Controle de saldo devedor, taxa de juros mensal, parcelas pagas/restantes e registro separado de amortização de principal vs. juros.
- **Carteira de Investimentos (`apps/investments`):** Consolidação por classe de ativo (Renda Fixa, Ações, FIIs, ETFs, Exterior, Cripto, Previdência), preço médio, marcação a mercado e registro de dividendos/JCP.

### Inteligência, Conciliação e Privacidade
- **Recorrências e Projeção de Caixa (`apps/recurrences`):** Regras automáticas (semanal, quinzenal, mensal, anual) com geração idempotente e simulador de fluxo de caixa para 3, 6 ou 12 meses com detecção de risco de déficit.
- **Relatórios Analíticos e Importação CSV/OFX (`apps/reports`):** DRE por categoria, evolução semestral, balanço patrimonial, auditoria de partidas dobradas, exportação em CSV (UTF-8 com BOM para Excel) e importação de extratos bancários **CSV e OFX** com deduplicação criptográfica via hash **SHA-256**.
- **Segurança e Conformidade LGPD (`apps/accounts`, `apps/core`):**
  - Isolamento estrito multi-usuário em todas as camadas (`UserOwnedModel`).
  - Modo Privacidade instantâneo (`Alt + H`) para ocultar valores sensíveis em ambientes públicos.
  - Exportação integral dos dados pessoais e exclusão definitiva de conta em conformidade com a **LGPD**.

---

## 3. Arquitetura e Stack Tecnológica

| Camada | Tecnologia / Padrão |
| :--- | :--- |
| **Backend** | Python 3.12 · Django 5.2 (Arquitetura modular orientada a `services` e `selectors`) |
| **Banco de Dados** | PostgreSQL 16 (Produção) · SQLite (Desenvolvimento e Testes) |
| **Frontend & UI** | HTML5 Semântico · CSS Design System próprio (*Obsidian & Brushed Gold*) · JavaScript Vanilla (Zero dependências pesadas) |
| **Integrações & Dados** | Parsers nativos OFX/CSV · Exportação CSV · Relatórios e Gráficos interativos responsivos |
| **Infraestrutura** | Gunicorn · Systemd · Nginx (Proxy Reverso) · Certbot / Let's Encrypt (HTTPS/TLS) |

### Estrutura Modular do Projeto

```text
aurum/
├── config/                  # Configurações (base, local, test, production) e roteamento raiz
├── apps/
│   ├── core/                # Modelos base (UserOwnedModel), aritmética monetária, middlewares e Dashboard
│   ├── accounts/            # Autenticação, perfil, segurança e portabilidade/exclusão LGPD
│   ├── wallets/             # Contas bancárias, carteiras e saldo consolidado
│   ├── categories/          # Árvore de categorias de receitas e despesas
│   ├── transactions/        # Lançamentos financeiros e Livro-Razão (LedgerEntry / LedgerLine)
│   ├── credit_cards/        # Cartões, limites, parcelamentos e ciclo de faturas
│   ├── budgets/             # Planejamento orçamentário mensal e alertas
│   ├── goals/               # Metas financeiras e movimentações de reserva
│   ├── debts/               # Passivos, juros e amortização de dívidas
│   ├── investments/         # Ativos financeiros, operações, proventos e alocação
│   ├── recurrences/         # Motor de recorrências e projeção futura de caixa
│   └── reports/             # DRE analítico, auditoria contábil e importação/exportação CSV/OFX
├── static/                  # Design System (aurum.css) e microinterações (aurum.js)
└── templates/               # Layout base, sidebar recolhível, topbar e páginas de erro
```

---

## 4. Como Executar Localmente (Avaliação Hack Brasil)

### Pré-requisitos
- Python 3.11+
- `pip` e `venv`

### Passo a Passo

1. **Clone o repositório e acesse a pasta do projeto:**
   ```bash
   git clone <URL_DO_REPOSITORIO>
   cd aurum
   ```

2. **Crie e ative o ambiente virtual:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # Linux/macOS/WSL
   # No Windows PowerShell: .venv\Scripts\Activate.ps1
   ```

3. **Instale as dependências:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Aplique as migrações do banco de dados:**
   ```bash
   python manage.py migrate
   ```

5. **Popule o sistema com dados realistas de demonstração:**
   ```bash
   python manage.py seed_demo_data --reset
   ```
   > **Credenciais de Demonstração criadas automaticamente:**
   > - **E-mail:** `demo@aurum.local`
   > - **Senha:** `AurumDemo#2026`

6. **Inicie o servidor de desenvolvimento:**
   ```bash
   DJANGO_DEBUG=True python manage.py runserver
   ```
   Acesse **`http://127.0.0.1:8000`** no navegador.

---

## 5. Testes Automatizados e Auditoria

O projeto conta com suíte de testes cobrindo integridade do Livro-Razão (balanço débito/crédito), ciclo de faturas de cartão, idempotência de recorrências, deduplicação SHA-256 na importação CSV/OFX e isolamento de acesso entre usuários:

```bash
python manage.py test --settings=config.settings.test
```

---

## 6. Diferenciais Técnicos para o Hack Brasil

1. **Integridade Financeira Real:** Nenhum cálculo utiliza ponto flutuante (`float`). Todas as operações monetárias usam `Decimal` com validação de partidas dobradas no banco.
2. **Importação Bancária Idempotente:** Permite importar extratos reais (`CSV` e `OFX`) repetidas vezes sem duplicar lançamentos, utilizando assinatura criptográfica `SHA-256` por transação e `FITID`.
3. **UX de Fintech Moderna:** Interface responsiva com tema escuro de alto contraste (*Obsidian & Champagne Gold*), tipografia tabular (`tabular-nums`), barra lateral recolhível, navegação rápida por competência mensal e atalho de privacidade (`Alt + H`).
4. **Pronto para Produção:** Configurado com cabeçalhos de segurança HTTP, proteção CSRF, cookies `Secure/HttpOnly`, healthcheck (`/healthz/`) e suporte a PostgreSQL.
```

O `README.md` está pronto no painel ao lado para você editar ou exportar diretamente para o repositório do **Hack Brasil**. Se quiser adicionar os nomes dos integrantes da equipe, links de vídeo pitch ou instruções específicas da banca avaliadora, é só avisar!
