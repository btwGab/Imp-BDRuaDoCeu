# Rua do Céu — Sistema de Gestão Web (Flask + psycopg2 / PostgreSQL Aiven)

Aplicação web em **Python + Flask** conectada ao banco de dados **PostgreSQL hospedado no Aiven** pela biblioteca **psycopg2**. O acesso ao banco segue o padrão do exemplo da disciplina ([programaJavaBD](https://github.com/victoriocarvalho/programaJavaBD), versão `v2-persistenciaBD`): uma `ConexaoFactory` recebe a URL completa do banco na tela inicial (mantida apenas em memória, sem salvar credenciais em arquivo), abre uma conexão nova por operação e todo o SQL da aplicação é escrito explicitamente na pasta `database/`.

---

## Como Iniciar o App

### Pré-requisitos
- **Python 3.10+** instalado ([python.org/downloads](https://www.python.org/downloads/) — no Windows, marque **"Add python.exe to PATH"**).
- Acesso a um banco **PostgreSQL** (como o **Aiven Cloud**) com as tabelas criadas a partir de `arquivos/CriacaoSQL.sql`.

### Opção 1 — Windows (recomendado, via `iniciar.bat`)
1. Dê dois cliques em **`iniciar.bat`** na pasta raiz do projeto.
2. O script funciona mesmo que você mova ou renomeie a pasta do aplicativo:
   - localiza automaticamente uma instalação válida de Python 3;
   - se `Flask` ou `psycopg2` ainda não estiverem instalados, cria um ambiente virtual local (`.venv`) e instala `requirements.txt` automaticamente;
   - inicia o servidor e abre o navegador em **`http://127.0.0.1:5000`**.

> Se quiser um atalho na Área de Trabalho, crie um atalho apontando para o `iniciar.bat` dentro da pasta do projeto (mantendo o `iniciar.bat` junto ao `main.py`).

### Opção 2 — Pelo terminal (Windows, Linux ou macOS)
1. Instale as dependências:
   ```bash
   pip install -r requirements.txt
   ```
2. Inicie o servidor web:
   ```bash
   python main.py
   ```
3. Acesse **`http://127.0.0.1:5000`** no navegador (abre automaticamente por padrão).
4. **Conecte ao banco de dados do grupo**: na tela inicial, cole a **Service URI** do PostgreSQL (Aiven). Por segurança, a URL não fica salva no repositório — **o código/URL de acesso ao banco de dados do grupo está disponível no documento de envio do trabalho**.

> Variáveis de ambiente opcionais ao rodar via terminal: `HOST` (padrão `127.0.0.1`), `PORT` (padrão `5000`) e `OPEN_BROWSER=0` (para não abrir o navegador automaticamente).

---

## Como Funciona a Conexão com o Banco de Dados

1. **Entrada da URL na tela inicial (sem credenciais no repositório)**:
   - Ao abrir o sistema (seja pelo `iniciar.bat` ou pelo terminal), é exibida uma tela solicitando a **Service URI** completa do PostgreSQL no Aiven:
     ```text
     postgres://USUARIO:SENHA@SEU-SERVICO.aivencloud.com:PORTA/defaultdb?sslmode=require
     ```
   - **Onde encontrar a URL do grupo**: a URL de conexão do banco de dados do grupo está informada no **documento de envio do trabalho** (o mesmo documento com todos os modelos e documentação da entrega).
   - Por segurança, a URL **não é salva em nenhum arquivo** do projeto (nem no `.env`); ela permanece apenas em memória na instância de `ConexaoFactory` (`database/conexao_factory.py`) enquanto o servidor estiver rodando.
2. **Validação e gerenciamento de conexões (`ConexaoFactory`)**:
   - Ao clicar em **Conectar ao Banco**, o backend valida o formato da URI (`postgres://` ou `postgresql://`) e testa a conexão real via `psycopg2.connect(url, connect_timeout=10)`.
   - A cada operação de leitura ou escrita, `conexao_factory.cursor()` abre uma conexão nova com `RealDictCursor`, executa o bloco dentro de **uma única transação atômica** (fazendo `COMMIT` automático ao concluir ou `ROLLBACK` em caso de erro) e fecha a conexão no bloco `finally`.
   - Erros do PostgreSQL (chaves duplicadas, violações de chave estrangeira, `NOT NULL`, etc.) são traduzidos para mensagens amigáveis em português por `database/erros.py`.
3. **Desconexão e segurança nas consultas livres**:
   - É possível encerrar ou trocar a conexão a qualquer momento pelo botão **Desconectar** no cabeçalho (que limpa a URL da memória).
   - Na tela **Relatórios SQL**, o editor executa as consultas em uma transação explicitamente somente leitura (`SET TRANSACTION READ ONLY`), impedindo alterações acidentais (`DELETE`/`UPDATE`/`DROP`) pelo editor.

---

## Onde Estão os SQLs e Arquivos do Projeto

Os arquivos SQL estão organizados em dois lugares com papéis distintos:

### 1. Scripts SQL do Banco — pasta `arquivos/`
Destinados à criação, população e consultas diretas no PostgreSQL (via DBeaver, pgAdmin ou `psql`):
- **`arquivos/CriacaoSQL.sql`**: script DDL completo que cria os 7 tipos `ENUM`, as 25 tabelas e todas as restrições (`PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`). **Execute primeiro** em um banco vazio.
- **`arquivos/CargaInicialSQL.sql`**: script de carga inicial em transação (`BEGIN ... COMMIT`). Limpa os registros existentes com `TRUNCATE ... RESTART IDENTITY CASCADE`, insere dados fictícios consistentes com todas as regras de negócio do sistema e ressincroniza automaticamente todas as sequences `SERIAL` ao final (evitando conflito de IDs ao cadastrar novos registros pelo app).
- **`arquivos/ConsultasSQL.sql`**: conjunto de consultas SQL analíticas do trabalho (idade das crianças por frente, frequência e comportamento em eventos, doações por mês/frente, voluntários por frente, despesas por categoria, fluxo de caixa anual e produtos repassados).

### 2. SQL executado pelo Aplicativo — pasta `database/`
Única camada do código Python onde existe SQL (todo acesso ao banco feito pelas rotas em `web/routes.py` passa por aqui):
- `database/conexao_factory.py` — fábrica de conexões (`psycopg2`) e controle de transação.
- `database/frentes.py` — SQL de Frentes, Relações Familiares, Categorias de Despesa e Imagens (`BYTEA`).
- `database/criancas.py` — SQL de Crianças, Membros Familiares e vínculos de `Familia`.
- `database/voluntarios.py` — SQL de Voluntários (incluindo anexos `BYTEA`) e Disponibilidades.
- `database/produtos.py` — SQL de Produtos, especializações (`Alimento`, `Vestuario`, `Brinquedo`, `Limpeza`) e cálculo de saldo disponível.
- `database/doacoes.py` — SQL de Doações (`Dinheiro` e `Produto` + composição).
- `database/repasses.py` — SQL de Repasses com validação transacional de saldo em estoque.
- `database/eventos.py` — SQL de Eventos, `EscalacaoEvento`, `Pauta` e despesas vinculadas.
- `database/despesas.py` — SQL de Despesas e comprovantes (`BYTEA`).
- `database/relatorios.py` — executor SQL somente leitura, contadores do menu e persistência de consultas salvas.
- `database/enums.py` e `database/erros.py` — valores dos `ENUM`s do banco e tradução de erros do PostgreSQL.

### 3. Consultas Salvas na Interface — `saved_queries.json`
- Fica na raiz do projeto e guarda as consultas favoritas exibidas na barra lateral da tela **Relatórios SQL** dentro do aplicativo (podem ser criadas, editadas e excluídas pela própria interface).

---

## Funcionalidades
<<<<<<< HEAD
- **Menu Principal (grade 3×3 responsiva)**: cards com contadores em tempo real para **Crianças**, **Voluntários**, **Doações**, **Eventos**, **Despesas**, **Relatórios SQL**, **Frentes**, **Produtos** e **Repasses**.
- **Visualização somente leitura em todos os CRUDs**: clicar na área de qualquer registro abre uma ficha completa de visualização (sem campos de edição), mantendo os botões **Editar** e **Excluir** na listagem.
- **Gestão de Voluntários por aprovação**: aba **Voluntários** exibindo apenas voluntários aprovados, aba **Pendentes** reunindo todos os não aprovados (*Aguardando aprovação*, *Aguardando comprovante criminal* e *Rejeitado*) e aba **Disponibilidades** (com seleção restrita a voluntários aprovados em Disponibilidades e Escalação de Eventos).
- **Especializações de `Pessoa` integradas**: cadastro transacional para **Criança** (obrigatório vincular ao menos 1 Membro Familiar), **Membro Familiar** (obrigatório vincular ao menos 1 Criança) e **Voluntário**.
- **Especializações de `Produto` e saldo em tempo real**: suporte a **Alimento**, **Vestuário**, **Brinquedo**, **Limpeza** e **Outro**, com validação de saldo nos **Repasses**:
  `quantidade <= COALESCE(Produto.qtd_estoque, 0) + SUM(ComposicaoDoacaoProduto.qtd) - SUM(ComposicaoRepasse.qtd)`.
- **Doações, Eventos e Despesas integrados**: doações dinâmicas (dinheiro/produtos), eventos com escalação, pauta, imagem e despesas vinculadas, além de anexos `BYTEA` com download.
- **Relatórios SQL e Tema Claro/Escuro**: editor SQL com `Ctrl+Enter`, exportação para CSV e alternância de tema salva no navegador (`localStorage`).

---
=======
- **Menu Principal**: cards modernos com gradientes, ícones SVG e contadores em tempo real para **Crianças**, **Voluntários**, **Doações**, **Eventos**, **Despesas**, **Relatórios SQL**, **Frentes**, **Produtos** e **Repasses**.
- **Especializações de `Pessoa` integradas**: ao criar/editar **Criança**, **Voluntário** ou **Membro Familiar**, os dados pessoais e específicos são salvos em transação atômica.
  - No cadastro de **Criança**, é obrigatório informar pelo menos **um Membro Familiar** (criando novos familiares na mesma tela ou vinculando existentes).
  - No cadastro separado de **Membro Familiar**, é obrigatório vincular pelo menos **uma Criança**.
- **Especializações de `Produto`**: cadastro integrado para **Alimento**, **Vestuário**, **Brinquedo**, **Limpeza** e categoria **Outro/Outros**, exibindo o saldo disponível calculado.
- **Doações dinâmicas**: alterna automaticamente entre **Doação em Dinheiro** (`DoacaoDinheiro`) e **Doação de Produtos** (`DoacaoProduto` + `ComposicaoDoacaoProduto` com um ou mais itens).
- **Repasses com validação de saldo**: permite selecionar um ou mais produtos e valida a regra de negócio dentro da transação SQL:
  `quantidade <= COALESCE(Produto.qtd_estoque, 0) + SUM(ComposicaoDoacaoProduto.qtd) - SUM(ComposicaoRepasse.qtd)`.
- **Eventos integrados**: associa voluntários escalados (`EscalacaoEvento`), crianças na pauta (`Pauta` com ENUM `comportamento`), imagem (`Imagem` BYTEA) e despesas do evento (`Despesa`) na mesma tela.
- **Relatórios SQL**: editor SQL integrado no navegador (`Ctrl+Enter`), consultas salvas em `saved_queries.json` e exportação dos resultados para CSV.
- **Tema Claro / Escuro**: switch animado no cabeçalho salvo no navegador (`localStorage`), além de logo vetorial SVG **Rua do Céu**.
>>>>>>> 8b2d0bd46365fc6442cf985ad5ceee806e60b474

## Estrutura do Projeto
```text
├── main.py                      # Ponto de entrada do servidor web (Flask)
├── iniciar.bat                  # Inicializador portátil para Windows
├── requirements.txt             # Dependências Python (Flask + psycopg2-binary)
├── saved_queries.json           # Consultas salvas na tela Relatórios SQL
├── .env.example                 # Modelo de referência da Service URI
├── arquivos/                    # Scripts SQL do banco de dados
│   ├── CriacaoSQL.sql           # DDL: ENUMs, tabelas e constraints
│   ├── CargaInicialSQL.sql      # Limpeza, carga inicial e sincronização de sequences
│   └── ConsultasSQL.sql         # Consultas SQL analíticas do projeto
├── database/                    # Camada de persistência (único lugar com SQL no app)
│   ├── conexao_factory.py
│   ├── enums.py
│   ├── erros.py
│   ├── frentes.py
│   ├── criancas.py
│   ├── voluntarios.py
│   ├── produtos.py
│   ├── doacoes.py
│   ├── repasses.py
│   ├── eventos.py
│   ├── despesas.py
│   └── relatorios.py
└── web/                         # Camada de interface (Flask + HTML/CSS/JS)
    ├── __init__.py
    ├── routes.py
    ├── templates/index.html
    └── static/                  # CSS e JavaScript da interface
```

## Tecnologias Utilizadas
- **Python 3.10+**
- **Flask** (servidor web e rotas REST)
- **psycopg2** (driver de conexão direta com o PostgreSQL)
- **PostgreSQL (Aiven Cloud)**
<<<<<<< HEAD
- **HTML, CSS e JavaScript** (interface web responsiva)
=======

## Como Rodar

1. **Instale as dependências**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Execute o servidor web**:
   ```bash
   python main.py
   ```
   O navegador abrirá automaticamente em **http://127.0.0.1:5000** *(ou clique duas vezes em `iniciar.bat` no Windows)*.

3. **Conecte ao Aiven**:
   Na tela inicial, cole a **Service URI** completa do seu PostgreSQL no Aiven:
   ```text
   postgres://USUARIO:SENHA@SEU-SERVICO.aivencloud.com:PORTA/defaultdb?sslmode=require
   ```
>>>>>>> 8b2d0bd46365fc6442cf985ad5ceee806e60b474
