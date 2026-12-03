-- SQL de carga incial para o Banco de Dados
-- ATENÇÃO!!!
-- Ao rodar o SQL todos os registros atuais serão apagados e substituídos pelos novos
-- (Assistido por IA)

BEGIN;

-- =====================================================================
-- 1. LIMPEZA COMPLETA E RESET DOS CONTADORES (SEQUENCES)
-- =====================================================================

TRUNCATE TABLE
    Frente,
    Relacao,
    CategoriaDespesa,
    Imagem,
    Pessoa,
    Produto,
    Doacao,
    Repasse,
    Evento,
    Despesa,
    Disponibilidade
RESTART IDENTITY CASCADE;

-- =====================================================================
-- 2. TABELAS BASE (FRENTES, RELAÇÕES E CATEGORIAS DE DESPESA)
-- =====================================================================

-- 5 Frentes (Frente 5 intencionalmente sem líder para cenário de borda)
INSERT INTO Frente (id, nome, cidade, estado, bairro, agencia, numero_conta, nome_banco) VALUES
    (1, 'Frente Centro',     'São Paulo', 'SP', 'Sé',             '0124-0', '10452-8', 'Banco do Brasil'),
    (2, 'Frente Zona Leste', 'São Paulo', 'SP', 'Itaquera',       '1482-5', '22910-3', 'Caixa Econômica'),
    (3, 'Frente Zona Sul',   'São Paulo', 'SP', 'Capão Redondo',  '3390-1', '45018-9', 'Itaú'),
    (4, 'Frente Guarulhos',  'Guarulhos', 'SP', 'Pimentas',       '0871-2', '31820-4', 'Bradesco'),
    (5, 'Frente Osasco',     'Osasco',    'SP', 'Jardim Rochdale','2210-7', '59011-6', 'Santander');

-- 6 Relações Familiares
INSERT INTO Relacao (id, tipo_relacao) VALUES
    (1, 'Mãe'),
    (2, 'Pai'),
    (3, 'Avó'),
    (4, 'Avô'),
    (5, 'Tia'),
    (6, 'Responsável Legal');

-- 6 Categorias de Despesa
INSERT INTO CategoriaDespesa (id, categoria) VALUES
    (1, 'Alimentação'),
    (2, 'Transporte'),
    (3, 'Material Pedagógico'),
    (4, 'Infraestrutura'),
    (5, 'Brindes e Recreação'),
    (6, 'Higiene e Limpeza');

-- =====================================================================
-- 3. PESSOAS E VOLUNTÁRIOS (9 VOLUNTÁRIOS: 5 APROVADOS + 4 PENDENTES)
-- =====================================================================

INSERT INTO Pessoa (cpf, nome, data_nascimento, sexo, tipo_pessoa, cidade, estado, bairro, rua, numero, cep) VALUES
    ('100.100.100-01', 'Mariana Silva',            '1992-05-14', 'F', 'Voluntário', 'São Paulo', 'SP', 'Bela Vista',      'Rua Augusta',              410,  '01305-000'),
    ('100.100.100-02', 'Carlos Eduardo Mendes',    '1989-11-22', 'M', 'Voluntário', 'São Paulo', 'SP', 'Liberdade',       'Rua Galvão Bueno',         215,  '01506-000'),
    ('100.100.100-03', 'Fernanda Costa Oliveira',  '1995-02-08', 'F', 'Voluntário', 'São Paulo', 'SP', 'Itaquera',        'Av. José Pinheiro Borges', 880,  '08220-000'),
    ('100.100.100-04', 'Rafael Almeida Santos',    '1990-08-30', 'M', 'Voluntário', 'São Paulo', 'SP', 'Capão Redondo',   'Estrada de Itapecerica',   1520, '05835-000'),
    ('100.100.100-05', 'Juliana Pereira Lima',     '1994-07-17', 'F', 'Voluntário', 'Guarulhos', 'SP', 'Pimentas',        'Av. Juscelino Kubitschek', 640,  '07252-000'),
    ('100.100.100-06', 'Lucas Ferreira Rocha',     '1998-03-11', 'M', 'Voluntário', 'São Paulo', 'SP', 'Tatuapé',         'Rua Tuiuti',               930,  '03081-000'),
    ('100.100.100-07', 'Beatriz Nogueira Dias',    '1996-10-04', 'F', 'Voluntário', 'Osasco',    'SP', 'Jardim Rochdale', 'Rua Águas de Lindóia',     145,  '06223-000'),
    ('100.100.100-08', 'Thiago Martins Souza',     '1993-12-19', 'M', 'Voluntário', 'Osasco',    'SP', 'Centro',          'Av. dos Autonomistas',     1120, '06020-000'),
    ('100.100.100-09', 'Patrícia Gomes Ribeiro',   '1991-06-25', 'F', 'Voluntário', 'São Paulo', 'SP', 'Campo Limpo',     'Estrada do Campo Limpo',   785,  '05777-000');

INSERT INTO Voluntario (cpf_Pessoa, e_mail, telefone, lider, status_aprovacao, arquivo, data_emissao, id_Frente) VALUES
    ('100.100.100-01', 'mariana.silva@exemplo.org',   '(11) 99101-0001', TRUE,  'Aprovado',                        NULL, '2026-01-15', 1),
    ('100.100.100-02', 'carlos.mendes@exemplo.org',   '(11) 99101-0002', FALSE, 'Aprovado',                        NULL, '2026-01-20', 1),
    ('100.100.100-03', 'fernanda.costa@exemplo.org',  '(11) 99101-0003', TRUE,  'Aprovado',                        NULL, '2026-02-05', 2),
    ('100.100.100-04', 'rafael.santos@exemplo.org',   '(11) 99101-0004', TRUE,  'Aprovado',                        NULL, '2026-02-12', 3),
    ('100.100.100-05', 'juliana.lima@exemplo.org',    '(11) 99101-0005', TRUE,  'Aprovado',                        NULL, '2026-03-01', 4),
    ('100.100.100-06', 'lucas.rocha@exemplo.org',     '(11) 99101-0006', FALSE, 'Aguardando aprovação',            NULL, '2026-10-10', 2),
    ('100.100.100-07', 'beatriz.dias@exemplo.org',    '(11) 99101-0007', FALSE, 'Aguardando comprovante criminal', NULL, NULL,         5),
    ('100.100.100-08', 'thiago.souza@exemplo.org',    '(11) 99101-0008', FALSE, 'Aguardando aprovação',            NULL, '2026-11-02', 5),
    ('100.100.100-09', 'patricia.ribeiro@exemplo.org','(11) 99101-0009', FALSE, 'Rejeitado',                       NULL, '2026-08-18', 3);

-- 8 Disponibilidades (somente de voluntários Aprovados e com hora_f > hora_i)
INSERT INTO Disponibilidade (id, dia_semana, hora_i, hora_f, cpf_Pessoa) VALUES
    (1, 'Sábado',  '08:00', '12:00', '100.100.100-01'),
    (2, 'Domingo', '09:00', '13:00', '100.100.100-01'),
    (3, 'Sábado',  '13:30', '17:30', '100.100.100-02'),
    (4, 'Quarta',  '18:00', '20:30', '100.100.100-02'),
    (5, 'Sábado',  '08:30', '12:30', '100.100.100-03'),
    (6, 'Domingo', '14:00', '17:00', '100.100.100-04'),
    (7, 'Sábado',  '09:00', '13:00', '100.100.100-05'),
    (8, 'Sexta',   '15:00', '18:00', '100.100.100-05');

-- =====================================================================
-- 4. CRIANÇAS, MEMBROS FAMILIARES E VÍNCULOS DE FAMÍLIA
-- =====================================================================

-- 8 Crianças (incluindo 2 fora da faixa de 3 a 12 anos: Miguel ~14 e Davi ~2)
INSERT INTO Pessoa (cpf, nome, data_nascimento, sexo, tipo_pessoa, cidade, estado, bairro, rua, numero, cep) VALUES
    ('200.200.200-01', 'Pedro Henrique Alves',      '2018-04-12', 'M', 'Criança', 'São Paulo', 'SP', 'Sé',              'Rua da Glória',          112, '01510-000'),
    ('200.200.200-02', 'Sofia Rodrigues Lima',      '2020-09-05', 'F', 'Criança', 'São Paulo', 'SP', 'Sé',              'Rua da Glória',          112, '01510-000'),
    ('200.200.200-03', 'Miguel Barbosa Costa',      '2012-03-19', 'M', 'Criança', 'São Paulo', 'SP', 'Cambuci',         'Rua Lavapés',            305, '01519-000'),
    ('200.200.200-04', 'Laura Vitória Nascimento',  '2017-07-22', 'F', 'Criança', 'São Paulo', 'SP', 'Itaquera',        'Rua Sabbado D''Angelo',  490, '08210-000'),
    ('200.200.200-05', 'Davi Lucca Teixeira',       '2024-06-10', 'M', 'Criança', 'São Paulo', 'SP', 'Itaquera',        'Rua Flores do Piauí',    78,  '08210-200'),
    ('200.200.200-06', 'Alice Moreira Cardoso',     '2016-01-30', 'F', 'Criança', 'São Paulo', 'SP', 'Capão Redondo',   'Rua Cassiano dos Santos',220, '05882-000'),
    ('200.200.200-07', 'Enzo Gabriel Duarte',       '2019-11-15', 'M', 'Criança', 'Guarulhos', 'SP', 'Pimentas',        'Rua Centenário',         85,  '07270-000'),
    ('200.200.200-08', 'Helena Azevedo Pinto',      '2015-08-03', 'F', 'Criança', 'Osasco',    'SP', 'Jardim Rochdale', 'Rua Águas de São Pedro', 310, '06223-100');

INSERT INTO Crianca (
    cpf_Pessoa, grau_escolaridade, naturalidade, restricao_alimentar,
    tam_cima, tam_baixo, tam_calcado, escola,
    deficiencia_fisica_intelectual, programa_governamental, id_Frente
) VALUES
    ('200.200.200-01', '3º ano Fundamental',  'São Paulo - SP', NULL,                      'P',  10, 31, 'EMEF Presidente Campos Salles', NULL,          'Bolsa Família', 1),
    ('200.200.200-02', '1º ano Fundamental',  'São Paulo - SP', 'Intolerância à lactose',  'PP', 6,  27, 'EMEF Presidente Campos Salles', NULL,          'Bolsa Família', 1),
    ('200.200.200-03', '9º ano Fundamental',  'São Paulo - SP', NULL,                      'G',  16, 38, 'EE Rodrigues Alves',            NULL,          'Pé-de-Meia',    1),
    ('200.200.200-04', '4º ano Fundamental',  'São Paulo - SP', 'Alergia a amendoim',      'M',  12, 33, 'EMEF Itaquera III',             NULL,          'Bolsa Família', 2),
    ('200.200.200-05', 'Creche',              'São Paulo - SP', NULL,                      'PP', 4,  22, 'CEI Pequeno Príncipe',          NULL,          'Bolsa Família', 2),
    ('200.200.200-06', '5º ano Fundamental',  'Salvador - BA',  NULL,                      'M',  12, 34, 'EMEF Capão Redondo I',          'Baixa visão', 'BPC',           3),
    ('200.200.200-07', '2º ano Fundamental',  'Guarulhos - SP', NULL,                      'P',  8,  29, 'EPG Pimentas',                  NULL,          'Bolsa Família', 4),
    ('200.200.200-08', '6º ano Fundamental',  'Osasco - SP',    'Sem glúten',              'G',  14, 35, 'EMEF Marechal Bittencourt',     NULL,          NULL,            5);

-- 8 Membros Familiares (cada um vinculado a >= 1 criança; todas as crianças com >= 1 responsável)
INSERT INTO Pessoa (cpf, nome, data_nascimento, sexo, tipo_pessoa, cidade, estado, bairro, rua, numero, cep) VALUES
    ('300.300.300-01', 'Ana Paula Alves',          '1988-03-10', 'F', 'Membro Familiar', 'São Paulo', 'SP', 'Sé',              'Rua da Glória',          112, '01510-000'),
    ('300.300.300-02', 'Maria José Alves',         '1960-07-18', 'F', 'Membro Familiar', 'São Paulo', 'SP', 'Sé',              'Rua da Glória',          112, '01510-000'),
    ('300.300.300-03', 'Roberto Barbosa Costa',    '1982-09-25', 'M', 'Membro Familiar', 'São Paulo', 'SP', 'Cambuci',         'Rua Lavapés',            305, '01519-000'),
    ('300.300.300-04', 'Cláudia Nascimento',       '1986-11-04', 'F', 'Membro Familiar', 'São Paulo', 'SP', 'Itaquera',        'Rua Sabbado D''Angelo',  490, '08210-000'),
    ('300.300.300-05', 'Vanessa Teixeira',         '1994-02-28', 'F', 'Membro Familiar', 'São Paulo', 'SP', 'Itaquera',        'Rua Flores do Piauí',    78,  '08210-200'),
    ('300.300.300-06', 'Luciana Moreira Cardoso',  '1985-06-14', 'F', 'Membro Familiar', 'São Paulo', 'SP', 'Capão Redondo',   'Rua Cassiano dos Santos',220, '05882-000'),
    ('300.300.300-07', 'Marcos Antônio Duarte',    '1987-01-09', 'M', 'Membro Familiar', 'Guarulhos', 'SP', 'Pimentas',        'Rua Centenário',         85,  '07270-000'),
    ('300.300.300-08', 'Simone Azevedo Pinto',     '1984-10-21', 'F', 'Membro Familiar', 'Osasco',    'SP', 'Jardim Rochdale', 'Rua Águas de São Pedro', 310, '06223-100');

INSERT INTO MembroFamiliar (cpf_Pessoa, telefone, e_mail, profissao, escolaridade) VALUES 
    ('300.300.300-01', '(11) 98200-0001', 'ana.alves@exemplo.org',        'Diarista',                'Ensino Médio Completo'),
    ('300.300.300-02', '(11) 98200-0002', NULL,                           'Aposentada',              'Ensino Fundamental Completo'),
    ('300.300.300-03', '(11) 98200-0003', 'roberto.costa@exemplo.org',    'Motorista',               'Ensino Médio Completo'),
    ('300.300.300-04', '(11) 98200-0004', 'claudia.nasc@exemplo.org',     'Costureira',              'Ensino Médio Incompleto'),
    ('300.300.300-05', '(11) 98200-0005', 'vanessa.teixeira@exemplo.org', 'Auxiliar de Cozinha',     'Ensino Médio Completo'),
    ('300.300.300-06', '(11) 98200-0006', 'luciana.cardoso@exemplo.org',  'Atendente de Loja',       'Ensino Médio Completo'),
    ('300.300.300-07', '(11) 98200-0007', 'marcos.duarte@exemplo.org',    'Pedreiro',                'Ensino Fundamental Completo'),
    ('300.300.300-08', '(11) 98200-0008', 'simone.pinto@exemplo.org',     'Cabeleireira Autônoma',   'Ensino Médio Completo');

-- 10 Vínculos Familiares (irmãos Pedro e Sofia compartilham mãe e avó)
INSERT INTO Familia (cpf_MembroFamiliar, cpf_Crianca, relacao, responsavel) VALUES
    ('300.300.300-01', '200.200.200-01', 1, TRUE),
    ('300.300.300-02', '200.200.200-01', 3, FALSE),
    ('300.300.300-01', '200.200.200-02', 1, TRUE),
    ('300.300.300-02', '200.200.200-02', 3, FALSE),
    ('300.300.300-03', '200.200.200-03', 2, TRUE),
    ('300.300.300-04', '200.200.200-04', 1, TRUE),
    ('300.300.300-05', '200.200.200-05', 1, TRUE),
    ('300.300.300-06', '200.200.200-06', 1, TRUE),
    ('300.300.300-07', '200.200.200-07', 2, TRUE),
    ('300.300.300-08', '200.200.200-08', 1, TRUE);

-- =====================================================================
-- 5. PRODUTOS E ESPECIALIZAÇÕES (10 PRODUTOS COBRINDO OS 5 TIPOS)
-- =====================================================================

INSERT INTO Produto (id, descricao, qtd_estoque, tipo_produto) VALUES
    (1,  'Arroz Tipo 1 (Pacote 5kg)',       10, 'Alimento'),
    (2,  'Feijão Carioca (Pacote 1kg)',     15, 'Alimento'),
    (3,  'Leite Integral UHT (Caixa 1L)',   12, 'Alimento'),
    (4,  'Camiseta Infantil Algodão M',      6, 'Vestuario'),
    (5,  'Tênis Infantil nº 30',             2, 'Vestuario'), -- Ficará com saldo disponível = 0 após repasses
    (6,  'Agasalho Moletom Infantil P',      4, 'Vestuario'),
    (7,  'Jogo de Blocos de Montar',         5, 'Brinquedo'),
    (8,  'Bola de Futebol Infantil',         4, 'Brinquedo'),
    (9,  'Sabonete Líquido Neutro 500ml',    8, 'Limpeza'),
    (10, 'Kit Escolar (Caderno + Lápis)',   10, 'Outro');

INSERT INTO Alimento (id_Produto, unidade_medida, qtd_unitaria) VALUES
    (1, 'kg', 5),
    (2, 'kg', 1),
    (3, 'L',  1);

INSERT INTO Vestuario (id_Produto, tamanho, genero) VALUES
    (4, 'M',  'U'),
    (5, '30', 'U'),
    (6, 'P',  'F');

INSERT INTO Brinquedo (id_Produto, faixa_etaria) VALUES
    (7, '4 a 8 anos'),
    (8, '6 a 12 anos');

INSERT INTO Limpeza (id_Produto, unidade_medida, qtd_unitaria) VALUES
    (9, 'ml', 500);

-- =====================================================================
-- 6. DOAÇÕES (9 DOAÇÕES EM 2026: 5 EM DINHEIRO + 4 EM PRODUTO)
-- =====================================================================

INSERT INTO Doacao (id, data, tipo_doacao, id_Frente) VALUES
    (1, '2026-03-10 10:30:00', 'Dinheiro', 1),
    (2, '2026-06-18 15:00:00', 'Dinheiro', 2),
    (3, '2026-09-05 11:20:00', 'Dinheiro', 1),
    (4, '2026-11-12 09:45:00', 'Dinheiro', 3),
    (5, '2026-11-20 14:10:00', 'Dinheiro', 4),
    (6, '2026-05-14 14:00:00', 'Produto',  2),
    (7, '2026-08-22 16:30:00', 'Produto',  3),
    (8, '2026-11-08 10:15:00', 'Produto',  1),
    (9, '2026-11-21 11:00:00', 'Produto',  1);

INSERT INTO DoacaoDinheiro (id_Doacao, valor) VALUES
    (1, 1500.00),
    (2, 1200.00),
    (3, 1800.00),
    (4,  950.00),
    (5, 1100.00);

INSERT INTO DoacaoProduto (id_Doacao) VALUES
    (6),
    (7),
    (8),
    (9);

INSERT INTO ComposicaoDoacaoProduto (id_Produto, id_Doacao, qtd) VALUES
    (1,  6, 10),
    (2,  6, 12),
    (9,  6,  6),
    (4,  7,  8),
    (7,  7,  5),
    (10, 7,  8),
    (1,  8, 15),
    (3,  8, 20),
    (5,  8,  3),
    (6,  9,  6),
    (8,  9,  6),
    (9,  9, 10);

-- =====================================================================
-- 7. REPASSES (6 REPASSES RESPEITANDO O SALDO DISPONÍVEL >= 0)
-- =====================================================================

INSERT INTO Repasse (id, data, cpf_Pessoa) VALUES
    (1, '2026-06-02 10:00:00', '200.200.200-01'),
    (2, '2026-07-15 14:30:00', '200.200.200-02'),
    (3, '2026-09-10 11:00:00', '200.200.200-04'),
    (4, '2026-10-05 15:20:00', '200.200.200-06'),
    (5, '2026-11-14 09:30:00', '200.200.200-01'),
    (6, '2026-11-24 16:00:00', '200.200.200-07');

INSERT INTO ComposicaoRepasse (id_Produto, id_Repasse, qtd) VALUES
    (1,  1, 4),
    (2,  1, 4),
    (10, 1, 2),
    (6,  2, 2),
    (7,  2, 2),
    (9,  2, 3),
    (1,  3, 5),
    (4,  3, 3),
    (5,  3, 3),
    (2,  4, 5),
    (3,  4, 6),
    (10, 4, 3),
    (3,  5, 6),
    (5,  5, 2), -- Produto 5: base 2 + doado 3 - repassado 5 = saldo 0
    (8,  5, 2),
    (1,  6, 4),
    (4,  6, 2),
    (7,  6, 1),
    (9,  6, 4);

-- =====================================================================
-- 8. EVENTOS, ESCALAÇÃO (SOMENTE APROVADOS) E PAUTA DE CRIANÇAS
-- =====================================================================

INSERT INTO Evento (id, data_hora, nome, especial, programacao, id_Imagem, id_Frente, cidade, estado, bairro, rua, numero) VALUES
    (1, '2026-04-04 09:00:00', 'Páscoa Solidária',               TRUE,  'Café comunitário, caça aos ovos e entrega de kits.',            NULL, 1, 'São Paulo', 'SP', 'Sé',            'Praça da Sé',              100),
    (2, '2026-06-20 14:00:00', 'Oficina de Leitura e Arte',      FALSE, 'Contação de histórias, pintura e lanche da tarde.',             NULL, 2, 'São Paulo', 'SP', 'Itaquera',      'Rua Sabbado D''Angelo',    500),
    (3, '2026-07-11 15:00:00', 'Festa Junina Comunitária',       TRUE,  'Quadrilha infantil, brincadeiras típicas e comidas juninas.',   NULL, 1, 'São Paulo', 'SP', 'Sé',            'Rua da Glória',            250),
    (4, '2026-10-12 10:00:00', 'Dia das Crianças Rua do Céu',    TRUE,  'Brinquedos infláveis, recreação e distribuição de presentes.',  NULL, 3, 'São Paulo', 'SP', 'Capão Redondo', 'Estrada de Itapecerica',   1600),
    (5, '2026-11-07 09:30:00', 'Sábado Esportivo na Quadra',     FALSE, 'Futebol infantil, gincanas e frutas para as crianças.',         NULL, 4, 'Guarulhos', 'SP', 'Pimentas',      'Av. Juscelino Kubitschek', 700),
    (6, '2026-11-28 14:00:00', 'Encerramento e Natal Antecipado',TRUE,  'Apresentação cultural, almoço especial e entrega de cestas.',   NULL, 1, 'São Paulo', 'SP', 'Sé',            'Praça da Sé',              100);

-- Escalação contendo apenas voluntários com status 'Aprovado'
INSERT INTO EscalacaoEvento (id_Evento, cpf_Pessoa) VALUES
    (1, '100.100.100-01'),
    (1, '100.100.100-02'),
    (2, '100.100.100-03'),
    (2, '100.100.100-01'),
    (3, '100.100.100-01'),
    (3, '100.100.100-02'),
    (3, '100.100.100-03'),
    (4, '100.100.100-04'),
    (4, '100.100.100-01'),
    (5, '100.100.100-05'),
    (5, '100.100.100-02'),
    (6, '100.100.100-01'),
    (6, '100.100.100-02'),
    (6, '100.100.100-04');

-- Pauta cobrindo os 3 comportamentos (Bom, Ruim e Péssimo)
INSERT INTO Pauta (id_Evento, cpf_Pessoa, comportamento) VALUES
    (1, '200.200.200-01', 'Bom'),
    (1, '200.200.200-02', 'Bom'),
    (1, '200.200.200-03', 'Ruim'),
    (2, '200.200.200-04', 'Bom'),
    (2, '200.200.200-05', 'Bom'),
    (3, '200.200.200-01', 'Bom'),
    (3, '200.200.200-02', 'Ruim'),
    (3, '200.200.200-03', 'Péssimo'),
    (4, '200.200.200-06', 'Bom'),
    (4, '200.200.200-01', 'Bom'),
    (4, '200.200.200-04', 'Bom'),
    (5, '200.200.200-07', 'Bom'),
    (5, '200.200.200-08', 'Ruim'),
    (6, '200.200.200-01', 'Bom'),
    (6, '200.200.200-02', 'Bom'),
    (6, '200.200.200-03', 'Bom'),
    (6, '200.200.200-06', 'Bom');

-- =====================================================================
-- 9. DESPESAS (8 DESPESAS EM 2026: VINCULADAS A EVENTOS E AVULSAS)
-- =====================================================================

INSERT INTO Despesa (id, data, valor, comprovante, descricao, id_CategoriaDespesa, id_Evento, id_Frente) VALUES
    (1, '2026-04-03 16:00:00', 420.50, NULL, 'Compra de ingredientes para café da Páscoa',       1, 1,    1),
    (2, '2026-04-04 08:30:00', 180.00, NULL, 'Ovos de chocolate e lembrancinhas',                5, 1,    1),
    (3, '2026-06-19 11:15:00', 265.00, NULL, 'Livros infantis, tintas e cartolinas',             3, 2,    2),
    (4, '2026-07-10 14:40:00', 530.00, NULL, 'Aluguel de som e barraca para Festa Junina',       4, 3,    1),
    (5, '2026-08-15 10:00:00', 195.80, NULL, 'Materiais de limpeza da sede (despesa avulsa)',    6, NULL, 2),
    (6, '2026-10-11 17:00:00', 340.00, NULL, 'Brinquedos e pintura facial do Dia das Crianças',  5, 4,    3),
    (7, '2026-11-06 13:20:00', 210.00, NULL, 'Fretamento de van para transporte das crianças',   2, 5,    4),
    (8, '2026-11-26 15:30:00', 490.00, NULL, 'Almoço comunitário do Encerramento',               1, 6,    1);

-- =====================================================================
-- 10. SINCRONIZAÇÃO DE TODAS AS SEQUENCES (EVITA CONFLITO DE IDs)
-- =====================================================================

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'frente',
        'relacao',
        'categoriadespesa',
        'imagem',
        'disponibilidade',
        'produto',
        'doacao',
        'repasse',
        'evento',
        'despesa'
    ]
    LOOP
        EXECUTE format(
            'SELECT setval(pg_get_serial_sequence(%L, ''id''), COALESCE((SELECT MAX(id) FROM %I), 1), (SELECT COUNT(*) > 0 FROM %I));',
            tbl, tbl, tbl
        );
    END LOOP;
END $$;

COMMIT;
