# Tucano Delivery

Sistema web de ponto de venda (PDV) e gestão de pedidos para estabelecimentos de alimentação, com suporte a múltiplas empresas e filiais.

## Funcionalidades

- Autenticação JWT e controle de acesso por empresa, filial e operador.
- Catálogo de produtos, categorias e adicionais.
- PDV responsivo com carrinho, observações e modalidades de atendimento.
- Mesas, comandas, pedidos e fila de produção da cozinha.
- Pagamentos e controle de caixa: abertura, sangria, suprimento, fechamento e conferência.

## Tecnologias

Python 3.13, Django 5.2, Django REST Framework, PostgreSQL 17, Simple JWT e frontend HTML/CSS/JavaScript.

## Execução local

Pré-requisitos: Git, Docker e Docker Compose v2.

```bash
git clone https://github.com/JhorlenDev/tucanodelivery.git
cd tucanodelivery
cp .env.example .env
docker compose up -d --build
docker compose exec api python manage.py migrate
docker compose exec api python manage.py check
```

- PDV: http://localhost:8000/pdv/
- Saúde da API: http://localhost:8000/api/v1/health/

O arquivo .env.example contém valores exclusivos de desenvolvimento. Não publique o arquivo .env nem utilize suas senhas e chaves de exemplo em produção.

Para autenticar no PDV, é necessário provisionar uma conta com acesso à empresa e à filial, além de cadastrar produtos. A migração do banco, por si só, não cria esses dados operacionais.

## Estrutura

- backend/: API Django, modelos, migrações, serviços e testes.
- frontend/: interface web do PDV.
- compose.yaml: ambiente local com API e banco PostgreSQL.

## API

Prefixos principais:

| Prefixo | Finalidade |
| --- | --- |
| /api/v1/auth/ | Autenticação e sessão JWT |
| /api/v1/branches/ | Filiais |
| /api/v1/catalog/ | Catálogo |
| /api/v1/service/ | Pedidos, comandas, produção, pagamentos e caixa |

As operações protegidas exigem autenticação Bearer e acesso à filial correspondente.

## Testes

```bash
docker compose exec api python manage.py test
```

Consulte a aba Actions do GitHub para verificar os resultados do commit atual. Os testes do backend não substituem a validação da interface em navegador.

## Roteiro de validação do PDV

1. Entrar com um operador de teste e selecionar a filial.
2. Abrir o caixa e informar o saldo inicial.
3. Selecionar produtos e adicionais, montar o carrinho e registrar um pedido.
4. Conferir o pedido na fila de produção e atualizar seu estado.
5. Registrar o pagamento e conferir o saldo correspondente.
6. Fechar o caixa, comparando o saldo esperado com o valor contado.
7. Verificar que operadores sem acesso não conseguem movimentar outras filiais.

## Situação e publicação

Projeto em desenvolvimento. A validação ponta a ponta no navegador e a configuração de produção ainda precisam ser concluídas. O Docker Compose atual usa o servidor de desenvolvimento do Django e expõe a porta somente no localhost. Para produção, configurar servidor WSGI/ASGI adequado, HTTPS, segredos próprios, DEBUG desativado, hosts permitidos, backups e monitoramento.

