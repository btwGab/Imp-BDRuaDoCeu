# Rua do Céu — Sistema de Gestão (PyQt5 + PostgreSQL / Aiven)

Aplicação desktop em **Python + PyQt5** conectada a um banco de dados **PostgreSQL hospedado no Aiven**, desenvolvida para gerenciar as entidades do projeto **Rua do Céu** com interface amigável, regras de negócio integradas e editor de relatórios SQL.

## Funcionalidades
- **Menu Principal (grade 3×3)**: acesso direto a **Crianças**, **Voluntários**, **Doações**, **Eventos**, **Despesas**, **Relatórios SQL**, **Frentes**, **Produtos** e **Repasses**.
- **Especializações de `Pessoa` integradas**: não é necessário cadastrar `Pessoa` separadamente; ao criar/editar **Criança**, **Voluntário** ou **Membro Familiar**, os dados pessoais e específicos são salvos em transação atômica.
  - No cadastro de **Criança**, é obrigatório informar pelo menos **1 Membro Familiar** (podendo criar novos familiares na mesma tela ou vincular existentes).
  - No cadastro separado de **Membro Familiar**, é obrigatório vincular pelo menos **1 Criança**.
- **Especializações de `Produto`**: cadastro integrado para **Alimento**, **Vestuário**, **Brinquedo**, **Limpeza** e categoria **Outro/Outros**, exibindo o saldo disponível calculado em tempo real.
- **Doações dinâmicas**: alterna automaticamente entre **Doação em Dinheiro** (`DoacaoDinheiro`) e **Doação de Produtos** (`DoacaoProduto` + `ComposicaoDoacaoProduto` com 1 ou mais itens).
- **Repasses com validação de saldo**: permite selecionar 1 ou mais produtos e valida a regra de negócio:
  `quantidade <= COALESCE(Produto.qtd_estoque, 0) + SUM(ComposicaoDoacaoProduto.qtd) - SUM(ComposicaoRepasse.qtd)`.
- **Eventos integrados**: associa voluntários escalados (`EscalacaoEvento`), crianças na pauta (`Pauta` com ENUM `comportamento`) e despesas do evento (`Despesa`) na mesma tela.
- **Relatórios SQL**: editor SQL integrado para escrever, executar e salvar consultas personalizadas (armazenadas em `saved_queries.json`).
- **Tema Claro / Escuro**: switch animado no cabeçalho com preferência salva localmente.

## Estrutura do Projeto
```text
├── main.py                  # Ponto de entrada da aplicação
├── iniciar.bat              # Atalho executável para Windows
├── requirements.txt         # Dependências Python
├── .env.example             # Modelo de configuração da conexão Aiven
├── database/                # Camada de acesso ao PostgreSQL (SQL explícito por domínio)
│   ├── connection.py        # Conexão persistente, transações e leitura de ENUMs
│   ├── frentes.py           # SQL de Frentes, Relações, Categorias e Imagens
│   ├── criancas.py          # SQL de Crianças, Membros Familiares e Família
│   ├── voluntarios.py       # SQL de Voluntários e Disponibilidades
│   ├── produtos.py          # SQL de Produtos, especializações e cálculo de saldo
│   ├── doacoes.py           # SQL de Doações (Dinheiro e Produtos)
│   ├── repasses.py          # SQL de Repasses e validação de saldo
│   ├── eventos.py           # SQL de Eventos, Escalação, Pauta e Despesas
│   ├── despesas.py          # SQL de Despesas e comprovantes
│   └── relatorios.py        # Execução livre de SQL e persistência de consultas
└── ui/                      # Interface gráfica PyQt5 (estilo Rua do Céu)
    ├── theme.py             # Tema Claro/Escuro e ThemeSwitch
    ├── widgets.py           # Logo, DashboardTile, EntityCard e campos reutilizáveis
    ├── home_page.py         # Menu inicial colorido 3×3
    ├── app_window.py        # Janela principal e navegação
    └── *_page.py            # Telas de listagem em cards e formulários full-page
```

## Tecnologias Utilizadas
- **Python 3.10+**
- **PyQt5** (interface desktop)
- **psycopg2** (driver PostgreSQL)
- **PostgreSQL (Aiven Cloud)**

## Como Rodar

1. **Instale as dependências**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure o arquivo `.env`**:
   Copie `.env.example` para `.env` na raiz do projeto e informe sua `DATABASE_URL` do Aiven:
   ```env
   DATABASE_URL=postgres://USUARIO:SENHA@SEU-SERVICO.aivencloud.com:PORTA/defaultdb?sslmode=require
   ```

3. **Execute o programa**:
   ```bash
   python main.py
   ```
   *(No Windows, você também pode abrir diretamente com duplo clique em `iniciar.bat`.)*
