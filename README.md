# Rua do Céu — Sistema de Gestão Web (Flask + psycopg2 / PostgreSQL Aiven)

Aplicação web em **Python + Flask** conectada ao banco de dados **PostgreSQL hospedado no Aiven** pela biblioteca **psycopg2**. O acesso ao banco segue o padrão do exemplo da disciplina ([programaJavaBD](https://github.com/victoriocarvalho/programaJavaBD), versão `v2-persistenciaBD`): uma `ConexaoFactory` recebe a URL completa do banco na tela inicial (mantida apenas em memória, sem salvar credenciais em arquivo) e abre uma conexão nova a cada operação, e todo o SQL é escrito à mão em funções Python, separadas por assunto na pasta `database/`.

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
├── main.py                  # Ponto de entrada do servidor web (Flask)
├── iniciar.bat              # Atalho executável para Windows
├── requirements.txt         # Dependências Python (Flask + psycopg2-binary)
├── .env.example             # Modelo do arquivo .env (endereço do banco)
├── database/                # Camada de persistência: ÚNICO lugar com SQL
│   ├── conexao_factory.py   # Recebe a URL em memória e abre/fecha conexões (como o ConexaoFactory.java)
│   ├── erros.py             # Traduz erros do PostgreSQL para português
│   ├── enums.py             # Valores dos tipos ENUM do banco
│   ├── frentes.py           # SQL de Frentes, Relações, Categorias de Despesa e Imagens
│   ├── criancas.py          # SQL de Crianças, Membros Familiares e Família
│   ├── voluntarios.py       # SQL de Voluntários e Disponibilidades
│   ├── produtos.py          # SQL de Produtos, especializações e cálculo de saldo
│   ├── doacoes.py           # SQL de Doações (Dinheiro e Produtos)
│   ├── repasses.py          # SQL de Repasses e validação de saldo
│   ├── eventos.py           # SQL de Eventos, Escalação, Pauta e Despesas
│   ├── despesas.py          # SQL de Despesas e comprovantes
│   └── relatorios.py        # Editor SQL (somente leitura), contadores e consultas salvas
└── web/                     # Camada de interface (Flask + HTML/CSS/JS)
    ├── __init__.py          # Cria a aplicação Flask
    ├── routes.py            # Rotas: validam os dados da tela e chamam as funções de database/
    ├── templates/index.html
    └── static/              # CSS e JavaScript da interface
```

## Tecnologias Utilizadas
- **Python 3.10+**
- **Flask** (servidor web e rotas REST)
- **psycopg2** (biblioteca de acesso ao PostgreSQL indicada no material da disciplina)
- **PostgreSQL (Aiven Cloud)**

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
   A URL fica apenas na memória da sessão (não é salva em arquivo no projeto, garantindo segurança ao publicar no GitHub).
