# Tucano Delivery — Produto 01 da Tucano Dev

## Objetivo
SaaS de gestão e PDV para pequenos estabelecimentos de alimentação, começando por uma pastelaria piloto, sem especializar o código nesse segmento.

## Operação
Canais: caixa, atendente, totem, tablet na mesa, cardápio web e futuramente WhatsApp. Modalidades independentes: mesa, entrega, retirada agendada e para levar. Uma comanda pode conter vários pedidos; a cozinha recebe apenas itens novos. Preparação, entrega e pagamento têm estados independentes. No consumo local, pagamento pode ocorrer no final, inclusive dividido ou misto.

## Escopo
1. Fundação: infraestrutura, autenticação, empresas, filiais, membros e permissões.
2. Catálogo: categorias, produtos, variações, adicionais, preços e disponibilidade.
3. Atendimento: mesas, comandas, pedidos, observações e cancelamentos.
4. Cozinha: fila por estação, impressão e estados de produção.
5. Caixa: pagamento registrado, troco, abertura, fechamento, sangria e suprimento.
6. Estoque: insumos, fichas técnicas, entradas, saídas, perdas, compras e fornecedores.
7. Financeiro: receitas, despesas, relatórios e auditoria.
8. Expansão: autoatendimento, cardápio digital, delivery, offline, integrações fiscais e pagamentos, assinaturas.

## Critérios transversais
Dados isolados por empresa e filial; perfis acumuláveis; módulos configuráveis; API versionada; valores Decimal; idempotência; auditoria; backups; proteção de dados. Não armazenar credenciais no Git. Validar obrigações fiscais antes da operação real. Não confundir comprovante gerencial com documento fiscal.

## Piloto
Validar fluxo mesa → atendente → cozinha → entrega → caixa com usuários reais, inclusive pedidos adicionais, cancelamentos, pagamento parcial e falhas de conexão. Testar fluxo de retirada e para levar. Não liberar produção sem testes de isolamento e recuperação de backup.

## Estratégia de reaproveitamento
Usar frameworks e componentes existentes, avaliar licença comercial, manutenção, segurança e aderência antes de incorporar projetos de terceiros. Não adotar ERP inteiro sem análise de custo e complexidade.
