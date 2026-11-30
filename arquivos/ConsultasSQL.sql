-- Consultas do Banco de Dados via SQL



--1 - Idade das crianças por frente
--Qual a idade média, mínima e máxima em cada frente, e quantas crianças estão fora da faixa de 3 a 12 anos? - RN05 -
--LEFT JOIN, AVG, MIN, MAX, GROUP BY

SELECT frente.id,
       frente.nome,
       ROUND(AVG(EXTRACT(YEAR FROM AGE(pessoa.data_nascimento)))) AS idade_media,
       MIN(EXTRACT(YEAR FROM AGE(pessoa.data_nascimento))) AS idade_minima,
       MAX(EXTRACT(YEAR FROM AGE(pessoa.data_nascimento))) AS idade_maxima,
       COUNT(CASE
       WHEN EXTRACT(YEAR FROM AGE(pessoa.data_nascimento)) NOT BETWEEN 3 AND 12
       THEN 1
       END) AS fora_da_faixa
FROM frente
LEFT JOIN crianca ON crianca.id_frente = frente.id
LEFT JOIN pessoa ON crianca.cpf_pessoa = pessoa.cpf
GROUP BY frente.id
ORDER BY frente.id



--2 - Frequência e comportamento
--Em quantos eventos cada criança esteve e quantas vezes teve bom comportamento? - RF14, RN04 
--LEFT JOIN, COUNT, SUM com CASE, GROUP BY, ORDER BY

SELECT 
    pessoa.cpf,
    pessoa.nome,
    COUNT(pauta.id_evento) AS total_eventos,
    SUM(CASE 
        WHEN pauta.comportamento = 'Bom'
        THEN 1 
        ELSE 0 
    END) AS vezes_bom_comportamento
FROM crianca
JOIN pessoa ON crianca.cpf_pessoa = pessoa.cpf
LEFT JOIN pauta ON pauta.cpf_pessoa = crianca.cpf_pessoa
GROUP BY pessoa.cpf
ORDER BY total_eventos DESC, pessoa.nome;



--3 - Doações por mês de uma frente
--Quais produtos uma frente recebeu em um mês? - RF11

SELECT doacao.data,
       produto.descricao,
       composicaodoacaoproduto.qtd
FROM doacao
JOIN doacaoproduto ON doacao.id = doacaoproduto.id_doacao
JOIN composicaodoacaoproduto ON doacaoproduto.id_doacao = composicaodoacaoproduto.id_doacao
JOIN produto ON composicaodoacaoproduto.id_produto = produto.id
WHERE doacao.id_frente = 1 AND EXTRACT(MONTH FROM doacao.data) = 11 AND EXTRACT(YEAR FROM doacao.data) = 2026
ORDER BY produto.tipo_produto



--4 - Voluntários por frente
--Quantos voluntários cada frente tem, quantos estão aprovados ou pendentes, e quem é o líder? - RF04, RF07, RF20
--LEFT JOIN, COUNT, SUM com CASE, STRING_AGG, GROUP BY

SELECT frente.id,
       frente.nome AS frente,

       COALESCE(
       STRING_AGG(CASE
       WHEN voluntario.lider = TRUE
       THEN pessoa.nome
       END, ', '),
       'Sem lider') as lider,

       COUNT(voluntario.cpf_pessoa) AS qtd_voluntarios,

       SUM(CASE
       WHEN voluntario.status_aprovacao = 'Aprovado'
       THEN 1
       ELSE 0
       END) AS aprovados,

       SUM(CASE
       WHEN voluntario.status_aprovacao = 'Aguardando comprovante criminal'
       OR voluntario.status_aprovacao = 'Aguardando aprovação'
       THEN 1
       ELSE 0
       END) AS pendente
       
FROM frente
LEFT JOIN voluntario ON frente.id = voluntario.id_frente
JOIN pessoa ON voluntario.cpf_pessoa = pessoa.cpf
GROUP BY frente.id
ORDER BY frente.id



--5 - Doações em dinheiro por mês
--Quanto uma frente recebeu em dinheiro em cada mês do ano? - RF11
--JOIN, COUNT, SUM, GROUP BY, ORDER BY

SELECT frente.id,
       frente.nome AS frente,
       EXTRACT(YEAR FROM doacao.data)::INT AS ano,
       EXTRACT(MONTH FROM doacao.data)::INT AS mes,
       COUNT(doacaodinheiro.id_doacao) AS qtd_doacoes_dinheiro,
       SUM(doacaodinheiro.valor) AS valor_total
FROM frente
JOIN doacao ON doacao.id_frente = frente.id
JOIN doacaodinheiro ON doacaodinheiro.id_doacao = doacao.id
WHERE frente.id = 1 AND EXTRACT(YEAR FROM doacao.data) = 2026
GROUP BY frente.id,
         EXTRACT(YEAR FROM doacao.data), 
         EXTRACT(MONTH FROM doacao.data)
ORDER BY mes



--6 - Despesas por categoria
--Quanto foi gasto no ano em cada categoria, e quantas despesas foram de eventos? - RF12
--LEFT JOIN, COUNT, SUM, GROUP BY, ORDER BY

SELECT categoriadespesa.categoria,
       COUNT(despesa.id) AS total_despesas,
       COUNT(evento.id) AS qtd_despesas_eventos,
       COALESCE(SUM(despesa.valor), 0) AS total_gasto
FROM categoriadespesa
LEFT JOIN despesa ON despesa.id_categoriadespesa = categoriadespesa.id AND EXTRACT(YEAR FROM despesa.data) = 2026
LEFT JOIN evento ON despesa.id_evento = evento.id
GROUP BY categoriadespesa.id
ORDER BY total_gasto DESC



--7 - Fluxo de caixa de cada frente no ano
--Quanto cada frente recebeu, gastou e qual o saldo no ano? - RF11, RF12
--LEFT JOIN com subconsultas, SUM, GROUP BY, ORDER BY

SELECT frente.id,
       frente.nome AS frente,
       COALESCE(SUM(recebimentos.total_recebido), 0) AS total_recebido,
       COALESCE(SUM(gastos.total_gasto), 0) AS total_gasto,
       COALESCE(SUM(recebimentos.total_recebido), 0) - COALESCE(SUM(gastos.total_gasto), 0) AS saldo
FROM frente
LEFT JOIN (
SELECT doacao.id_frente,
       SUM(doacaodinheiro.valor) AS total_recebido
FROM doacao
INNER JOIN doacaodinheiro ON doacaodinheiro.id_doacao = doacao.id
WHERE EXTRACT(YEAR FROM doacao.data) = 2026
GROUP BY doacao.id_frente
) AS recebimentos ON recebimentos.id_frente = frente.id
LEFT JOIN (
SELECT COALESCE(despesa.id_frente, evento.id_frente) AS id_frente,
       SUM(despesa.valor) AS total_gasto
FROM despesa
LEFT JOIN evento ON despesa.id_evento = evento.id
WHERE EXTRACT(YEAR FROM despesa.data) = 2026
GROUP BY COALESCE(despesa.id_frente, evento.id_frente)
) AS gastos ON gastos.id_frente = frente.id
GROUP BY frente.id
ORDER BY saldo DESC, frente.nome;



--8 - Produtos repassados a uma criança
--Que produtos uma criança recebeu, e quando? - RF18
--JOIN entre 3 tabelas, filtro com WHERE

SELECT crianca.cpf_pessoa AS cpf_crianca,
       produto.descricao AS produto,
       composicaorepasse.qtd,
       repasse.data
FROM crianca
JOIN repasse ON repasse.cpf_pessoa = crianca.cpf_pessoa
JOIN composicaorepasse ON repasse.id = composicaorepasse.id_repasse
JOIN produto ON composicaorepasse.id_produto = produto.id
WHERE crianca.cpf_pessoa = '062.013.914-52'
ORDER BY repasse.data DESC;