-- Código de criação SQL atualizado para AIVEN
-- Código original do brModelo obteve problema ao criar o Banco
-- (Assistido por IA)

-- =====================================================================
-- 1. CRIAÇÃO DOS TIPOS ENUM
-- =====================================================================

CREATE TYPE tipo_doacao_enum AS ENUM (
    'Dinheiro',
    'Produto'
);

CREATE TYPE tipo_produto_enum AS ENUM (
    'Alimento',
    'Vestuario',
    'Brinquedo',
    'Limpeza',
    'Outro'
);

CREATE TYPE tipo_pessoa_enum AS ENUM (
    'Voluntário',
    'Criança',
    'Membro Familiar'
);

CREATE TYPE status_aprovacao_enum AS ENUM (
    'Aprovado',
    'Aguardando aprovação',
    'Aguardando comprovante criminal',
    'Rejeitado'
);

CREATE TYPE dia_semana_enum AS ENUM (
    'Domingo',
    'Segunda',
    'Terça',
    'Quarta',
    'Quinta',
    'Sexta',
    'Sábado'
);

CREATE TYPE tam_cima_enum AS ENUM (
    'GG',
    'G',
    'M',
    'P',
    'PP'
);

CREATE TYPE comportamento_enum AS ENUM (
    'Bom',
    'Ruim',
    'Péssimo'
);

-- =====================================================================
-- 2. TABELAS BASE (SEM DEPENDÊNCIAS EXTERNAS)
-- =====================================================================

CREATE TABLE Frente (
    id SERIAL PRIMARY KEY,
    nome VARCHAR NOT NULL,
    cidade VARCHAR,
    estado VARCHAR,
    bairro VARCHAR,
    agencia VARCHAR,
    numero_conta VARCHAR,
    nome_banco VARCHAR
);

CREATE TABLE Imagem (
    id SERIAL PRIMARY KEY,
    imagem BYTEA
);

CREATE TABLE CategoriaDespesa (
    id SERIAL PRIMARY KEY,
    categoria VARCHAR UNIQUE NOT NULL
);

CREATE TABLE Relacao (
    id SERIAL PRIMARY KEY,
    tipo_relacao VARCHAR UNIQUE NOT NULL
);

CREATE TABLE Pessoa (
    cpf VARCHAR PRIMARY KEY,
    nome VARCHAR NOT NULL,
    data_nascimento DATE,
    sexo CHAR(1),
    tipo_pessoa tipo_pessoa_enum NOT NULL,
    cidade VARCHAR,
    estado VARCHAR,
    bairro VARCHAR,
    rua VARCHAR,
    numero INT,
    cep VARCHAR
);

CREATE TABLE Produto (
    id SERIAL PRIMARY KEY,
    descricao VARCHAR NOT NULL,
    qtd_estoque INT DEFAULT 0,
    tipo_produto tipo_produto_enum NOT NULL
);

-- =====================================================================
-- 3. ESPECIALIZAÇÕES DE PESSOA E VÍNCULOS FAMILIARES
-- =====================================================================

CREATE TABLE Voluntario (
    cpf_Pessoa VARCHAR PRIMARY KEY,
    e_mail VARCHAR,
    telefone VARCHAR,
    lider BOOLEAN DEFAULT FALSE,
    status_aprovacao status_aprovacao_enum DEFAULT 'Aguardando aprovação',
    arquivo BYTEA,
    data_emissao DATE,
    id_Frente INT,
    CONSTRAINT FK_Voluntario_1 FOREIGN KEY (id_Frente)
        REFERENCES Frente (id) ON DELETE CASCADE,
    CONSTRAINT FK_Voluntario_2 FOREIGN KEY (cpf_Pessoa)
        REFERENCES Pessoa (cpf) ON UPDATE CASCADE ON DELETE CASCADE
);

CREATE TABLE Crianca (
    cpf_Pessoa VARCHAR PRIMARY KEY,
    grau_escolaridade VARCHAR,
    naturalidade VARCHAR,
    restricao_alimentar VARCHAR,
    tam_cima tam_cima_enum,
    tam_baixo INT,
    tam_calcado INT,
    escola VARCHAR,
    deficiencia_fisica_intelectual VARCHAR,
    programa_governamental VARCHAR,
    id_Frente INT,
    CONSTRAINT FK_Crianca_1 FOREIGN KEY (id_Frente)
        REFERENCES Frente (id) ON DELETE CASCADE,
    CONSTRAINT FK_Crianca_2 FOREIGN KEY (cpf_Pessoa)
        REFERENCES Pessoa (cpf) ON UPDATE CASCADE ON DELETE CASCADE
);

CREATE TABLE MembroFamiliar (
    cpf_Pessoa VARCHAR PRIMARY KEY,
    telefone VARCHAR,
    e_mail VARCHAR,
    profissao VARCHAR,
    escolaridade VARCHAR,
    CONSTRAINT FK_MembroFamiliar_1 FOREIGN KEY (cpf_Pessoa)
        REFERENCES Pessoa (cpf) ON UPDATE CASCADE ON DELETE CASCADE
);

CREATE TABLE Disponibilidade (
    id SERIAL PRIMARY KEY,
    dia_semana dia_semana_enum NOT NULL,
    hora_i TIME NOT NULL,
    hora_f TIME NOT NULL,
    cpf_Pessoa VARCHAR NOT NULL,
    CONSTRAINT FK_Disponibilidade_2 FOREIGN KEY (cpf_Pessoa)
        REFERENCES Voluntario (cpf_Pessoa) ON UPDATE CASCADE ON DELETE CASCADE
);

CREATE TABLE Familia (
    cpf_MembroFamiliar VARCHAR,
    cpf_Crianca VARCHAR,
    relacao INT NOT NULL,
    responsavel BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (cpf_MembroFamiliar, cpf_Crianca),
    CONSTRAINT FK_Familia_1 FOREIGN KEY (cpf_MembroFamiliar)
        REFERENCES MembroFamiliar (cpf_Pessoa) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT FK_Familia_2 FOREIGN KEY (cpf_Crianca)
        REFERENCES Crianca (cpf_Pessoa) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT FK_Familia_3 FOREIGN KEY (relacao)
        REFERENCES Relacao (id) ON DELETE RESTRICT
);

-- =====================================================================
-- 4. ESPECIALIZAÇÕES DE PRODUTO
-- =====================================================================

CREATE TABLE Alimento (
    id_Produto INT PRIMARY KEY,
    unidade_medida VARCHAR,
    qtd_unitaria INT,
    CONSTRAINT FK_Alimento_1 FOREIGN KEY (id_Produto)
        REFERENCES Produto (id) ON DELETE CASCADE
);

CREATE TABLE Vestuario (
    id_Produto INT PRIMARY KEY,
    tamanho VARCHAR,
    genero CHAR(1),
    CONSTRAINT FK_Vestuario_1 FOREIGN KEY (id_Produto)
        REFERENCES Produto (id) ON DELETE CASCADE
);

CREATE TABLE Brinquedo (
    id_Produto INT PRIMARY KEY,
    faixa_etaria VARCHAR,
    CONSTRAINT FK_Brinquedo_1 FOREIGN KEY (id_Produto)
        REFERENCES Produto (id) ON DELETE CASCADE
);

CREATE TABLE Limpeza (
    id_Produto INT PRIMARY KEY,
    unidade_medida VARCHAR,
    qtd_unitaria INT,
    CONSTRAINT FK_Limpeza_1 FOREIGN KEY (id_Produto)
        REFERENCES Produto (id) ON DELETE CASCADE
);

-- =====================================================================
-- 5. EVENTOS, PAUTA E ESCALAÇÃO
-- =====================================================================

CREATE TABLE Evento (
    id SERIAL PRIMARY KEY,
    data_hora TIMESTAMP,
    nome VARCHAR NOT NULL,
    especial BOOLEAN DEFAULT FALSE,
    programacao VARCHAR,
    id_Imagem INT,
    id_Frente INT,
    cidade VARCHAR,
    estado VARCHAR,
    bairro VARCHAR,
    rua VARCHAR,
    numero INT,
    CONSTRAINT FK_Evento_1 FOREIGN KEY (id_Imagem)
        REFERENCES Imagem (id) ON DELETE NO ACTION,
    CONSTRAINT FK_Evento_2 FOREIGN KEY (id_Frente)
        REFERENCES Frente (id) ON DELETE CASCADE
);

CREATE TABLE Pauta (
    id_Evento INT,
    cpf_Pessoa VARCHAR,
    comportamento comportamento_enum,
    PRIMARY KEY (id_Evento, cpf_Pessoa),
    CONSTRAINT FK_Pauta_1 FOREIGN KEY (id_Evento)
        REFERENCES Evento (id) ON DELETE CASCADE,
    CONSTRAINT FK_Pauta_2 FOREIGN KEY (cpf_Pessoa)
        REFERENCES Crianca (cpf_Pessoa) ON UPDATE CASCADE ON DELETE CASCADE
);

CREATE TABLE EscalacaoEvento (
    id_Evento INT,
    cpf_Pessoa VARCHAR,
    PRIMARY KEY (id_Evento, cpf_Pessoa),
    CONSTRAINT FK_EscalacaoEvento_1 FOREIGN KEY (id_Evento)
        REFERENCES Evento (id) ON DELETE CASCADE,
    CONSTRAINT FK_EscalacaoEvento_2 FOREIGN KEY (cpf_Pessoa)
        REFERENCES Voluntario (cpf_Pessoa) ON UPDATE CASCADE ON DELETE CASCADE
);

-- =====================================================================
-- 6. DOAÇÕES, REPASSES E DESPESAS
-- =====================================================================

CREATE TABLE Doacao (
    id SERIAL PRIMARY KEY,
    data TIMESTAMP NOT NULL,
    tipo_doacao tipo_doacao_enum NOT NULL,
    id_Frente INT,
    CONSTRAINT FK_Doacao_2 FOREIGN KEY (id_Frente)
        REFERENCES Frente (id) ON DELETE CASCADE
);

CREATE TABLE DoacaoDinheiro (
    id_Doacao INT PRIMARY KEY,
    valor NUMERIC(10, 2) NOT NULL,
    CONSTRAINT FK_DoacaoDinheiro_1 FOREIGN KEY (id_Doacao)
        REFERENCES Doacao (id) ON DELETE CASCADE
);

CREATE TABLE DoacaoProduto (
    id_Doacao INT PRIMARY KEY,
    CONSTRAINT FK_DoacaoProduto_1 FOREIGN KEY (id_Doacao)
        REFERENCES Doacao (id) ON DELETE CASCADE
);

CREATE TABLE ComposicaoDoacaoProduto (
    id_Produto INT,
    id_Doacao INT,
    qtd INT NOT NULL,
    PRIMARY KEY (id_Produto, id_Doacao),
    CONSTRAINT FK_ComposicaoDoacaoProduto_1 FOREIGN KEY (id_Produto)
        REFERENCES Produto (id) ON DELETE RESTRICT,
    CONSTRAINT FK_ComposicaoDoacaoProduto_2 FOREIGN KEY (id_Doacao)
        REFERENCES DoacaoProduto (id_Doacao) ON DELETE CASCADE
);

CREATE TABLE Repasse (
    id SERIAL PRIMARY KEY,
    data TIMESTAMP NOT NULL,
    cpf_Pessoa VARCHAR,
    CONSTRAINT FK_Repasse_2 FOREIGN KEY (cpf_Pessoa)
        REFERENCES Crianca (cpf_Pessoa) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE ComposicaoRepasse (
    id_Produto INT,
    id_Repasse INT,
    qtd INT NOT NULL,
    PRIMARY KEY (id_Produto, id_Repasse),
    CONSTRAINT FK_ComposicaoRepasse_1 FOREIGN KEY (id_Produto)
        REFERENCES Produto (id) ON DELETE RESTRICT,
    CONSTRAINT FK_ComposicaoRepasse_2 FOREIGN KEY (id_Repasse)
        REFERENCES Repasse (id) ON DELETE CASCADE
);

CREATE TABLE Despesa (
    id SERIAL PRIMARY KEY,
    data TIMESTAMP NOT NULL,
    valor NUMERIC(10, 2) NOT NULL,
    comprovante BYTEA,
    descricao VARCHAR,
    id_CategoriaDespesa INT,
    id_Evento INT,
    id_Frente INT,
    CONSTRAINT FK_Despesa_2 FOREIGN KEY (id_CategoriaDespesa)
        REFERENCES CategoriaDespesa (id) ON DELETE RESTRICT,
    CONSTRAINT FK_Despesa_3 FOREIGN KEY (id_Evento)
        REFERENCES Evento (id) ON DELETE SET NULL,
    CONSTRAINT FK_Despesa_4 FOREIGN KEY (id_Frente)
        REFERENCES Frente (id) ON DELETE SET NULL
);



Listagem de itens dos ENUMs

Produto
tipo_produto [Dinheiro, Produto] -> isso porque caso alguém faça uma busca pela doação, o programa sabe em qual tabela procurar as outras informações, se é na DoacaoDinheiro ou DoacaoProduto (pode ser inútil, mas já q está aqui, coloque)

Pessoa
tipo pessoa [Voluntário, Criança, Membro Familiar] -> isso porque caso alguém faça uma busca pela pessoa, o programa sabe em qual tabela procurar as outras informações (pode ser inútil, mas já q está aqui, coloque)

Voluntario
status_aprovacao [Aprovado, Aguardando aprovação, Aguardando comprovante criminal, Rejeitado]

Disponibilidade [Domingo, Segunda, Terça, Quarta, Quinta, Sexta, Sábado]

Crianca
tam_cima [GG, G, M, P, PP]

Pauta
comportamento [Bom, Ruim, Péssimo]





