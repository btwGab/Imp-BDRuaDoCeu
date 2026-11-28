# Rua do Céu — Sistema de Gestão Web (Flask + psycopg2 / PostgreSQL Aiven)

Aplicação web em **Python + Flask** conectada diretamente ao banco de dados **PostgreSQL hospedado no Aiven** via **psycopg2** (com pool de conexões thread-safe e SQLs explícitos organizados por domínio), desenvolvida para gerenciar as entidades do projeto **Rua do Céu**.

## Funcionalidades
- **Menu Principal (grade 3×3 responsiva)**: cards modernos com gradientes, ícones SVG e contadores em tempo real para **Crianças**, **Voluntários**, **Doações**, **Eventos**, **Despesas**, **Relatórios SQL**, **Frentes**, **Produtos** e **Repasses**.
- **Especializações de `Pessoa` integradas**: ao criar/editar **Criança**, **Voluntário** ou **Membro Familiar**, os dados pessoais e específicos são salvos em transação atômica.
  - No cadastro de **Criança**, é obrigatório informar pelo menos **1 Membro Familiar** (criando novos familiares na mesma tela ou vinculando existentes).
  - No cadastro separado de **Membro Familiar**, é obrigatório vincular pelo menos **1 Criança**.
- **Especializações de `Produto`**: cadastro integrado para **Alimento**, **Vestuário**, **Brinquedo**, **Limpeza** e categoria **Outro/Outros**, exibindo o saldo disponível calculado em tempo real.
- **Doações dinâmicas**: alterna automaticamente entre **Doação em Dinheiro** (`DoacaoDinheiro`) e **Doação de Produtos** (`DoacaoProduto` + `ComposicaoDoacaoProduto` com 1 ou mais itens).
- **Repasses com validação de saldo**: permite selecionar 1 ou mais produtos e valida a regra de negócio dentro da transação SQL:
  `quantidade <= COALESCE(Produto.qtd_estoque, 0) + SUM(ComposicaoDoacaoProduto.qtd) - SUM(ComposicaoRepasse.qtd)`.
- **Eventos integrados**: associa voluntários escalados (`EscalacaoEvento`), crianças na pauta (`Pauta` com ENUM `comportamento`), imagem (`Imagem` BYTEA) e despesas do evento (`Despesa`) na mesma tela.
- **Relatórios SQL**: editor SQL integrado no navegador (`Ctrl+Enter`), consultas salvas em `saved_queries.json` e exportação dos resultados para CSV.
- **Tema Claro / Escuro**: switch animado no cabeçalho salvo no navegador (`localStorage`), além de logo vetorial SVG **Rua do Céu** (com suporte opcional a `logo.png` na raiz do projeto).

## Estrutura do Projeto
```text
├── main.py                      # Ponto de entrada do servidor web (Flask)
├── iniciar.bat                  # Atalho executável para Windows
├── requirements.txt             # Dependências Python (Flask + psycopg2-binary)
├── .env.example                 # Modelo de configuração da conexão Aiven
├── database/                    # Camada de acesso ao PostgreSQL (SQL explícito por domínio)
│   ├── connection.py            # Pool thread-safe psycopg2, transações e leitura de ENUMs
│   ├── frentes.py               # SQL de Frentes, Relações, Categorias e Imagens
│   ├── criancas.py              # SQL de Crianças, Membros Familiares e Família
│   ├── voluntarios.py           # SQL de Voluntários e Disponibilidades
│   ├── produtos.py              # SQL de Produtos, especializações e cálculo de saldo
│   ├── doacoes.py               # SQL de Doações (Dinheiro e Produtos)
│   ├── repasses.py              # SQL de Repasses e validação de saldo
│   ├── eventos.py               # SQL de Eventos, Escalação, Pauta e Despesas
│   ├── despesas.py              # SQL de Despesas e comprovantes
│   └── relatorios.py            # Execução livre de SQL e persistência de consultas
└── web/                         # Camada Web (Flask + HTML/CSS/JS)
    ├── __init__.py              # Factory da aplicação Flask + serialização JSON
    ├── routes.py                # Rotas HTML, API REST JSON e download de arquivos BYTEA
    ├── templates/
    │   └── index.html           # Estrutura da interface e logo SVG Rua do Céu
    └── static/
        ├── css/style.css        # Tema Claro/Escuro, botões modernos e cards 3×3
        └── js/
            ├── api.js           # Client HTTP, toasts, modal e helpers de formulário
            ├── pages_core.js    # Frentes, Crianças (+Família) e Voluntários
            ├── pages_ops.js     # Produtos, Doações, Repasses, Eventos, Despesas e SQL
            └── app.js           # Navegação, tema e painel principal 3×3
```

## Tecnologias Utilizadas
- **Python 3.10+**
- **Flask** (servidor web e rotas REST)
- **psycopg2** (driver PostgreSQL com `ThreadedConnectionPool`)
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

3. **Execute o servidor web**:
   ```bash
   python main.py
   ```
   O navegador abrirá automaticamente em **http://127.0.0.1:5000** *(ou clique duas vezes em `iniciar.bat` no Windows)*.
