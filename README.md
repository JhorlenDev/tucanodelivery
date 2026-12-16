# Tucano Delivery

Sistema web de ponto de venda (PDV) e gestão de pedidos para estabelecimentos de alimentação, com suporte a múltiplas empresas e filiais.

## Funcionalidades

- Autenticação JWT e controle de acesso por empresa, filial e operador.
- Catálogo de produtos, categorias e adicionais.
- PDV responsivo com carrinho, observações e modalidades de atendimento.
- Mesas, comandas, pedidos e fila de produção da cozinha.
- Pagamentos e controle de caixa: abertura, sangria, suprimento, fechamento e conferência.
- Relatório de vendas do dia para proprietário e gerente: total vendido, recebido por forma de pagamento, contas a receber, produtos mais vendidos, cancelamentos e estornos.
- Cancelamento de pedidos com motivo e estorno de pagamentos, sem apagar o histórico ([regras](docs/ORDERS.md)).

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
- Atendimento: http://localhost:8000/atendimento/
- Cozinha: http://localhost:8000/cozinha/
- Caixa: http://localhost:8000/caixa/
- Gestão: http://localhost:8000/gestao/
- Saúde da API: http://localhost:8000/api/v1/health/

O arquivo .env.example contém valores exclusivos de desenvolvimento. Não publique o arquivo .env nem utilize suas senhas e chaves de exemplo em produção.

Para autenticar no PDV, é necessário provisionar uma conta com acesso à empresa e à filial, além de cadastrar produtos. A migração do banco, por si só, não cria esses dados operacionais.

### Identificação da equipe

Na estação **Gestão**, um proprietário ou gerente pode cadastrar um funcionário com nome, usuário, senha inicial (mínimo de 10 caracteres; senhas comuns, só com números ou parecidas com o usuário são recusadas) e função para a filial selecionada. Somente o proprietário pode cadastrar gerentes. Use uma credencial individual por pessoa: o pedido fica associado ao usuário autenticado, e seu nome aparece na lista, nos detalhes, na cozinha e no ticket. Quando o usuário não tem nome cadastrado, aparece o nome de usuário.

Em **Gestão → Filial**, o proprietário ou gerente pode informar a cidade e a UF da filial. Essa informação é opcional e aparece junto ao nome do estabelecimento no atendimento.

Na mesma tela é possível mudar o nome e a função, trocar a senha e desativar ou reativar o acesso à filial. O proprietário administra gerentes e funcionários; o gerente, apenas funcionários; ninguém altera um proprietário nem desativa a si mesmo. Quem também tem acesso a uma filial que você não administra não pode ter nome ou senha alterados por você. Desativar vale na hora. Após uma troca de senha, as sessões abertas da pessoa terminam em até 10 minutos.

A associação de uma conta existente a outras filiais e a recuperação de senha pela própria pessoa ainda não estão disponíveis. O nome exibido é o nome atual do usuário, não uma cópia histórica do nome no momento da venda.

Na estação **Caixa**, escolha **Pedidos** para consultar vendas e contas de mesa e registrar valores já recebidos. Operadores de caixa só consultam e movimentam as próprias sessões; gerentes e proprietários podem acessar sessões da filial.

### Limite de tentativas de login

A API aceita até 10 tentativas por minuto de um mesmo endereço para uma mesma conta, e 60 por minuto de um mesmo endereço no total. Acima disso, responde 429. A contagem fica na memória do processo: ela zera ao reiniciar a API e, com vários processos, exige um cache compartilhado (por exemplo, Redis). Atrás de um proxy reverso, informe em `DJANGO_NUM_PROXIES` quantos proxies confiáveis existem, para que o limite use o endereço real do cliente.

Recebimentos em dinheiro precisam estar ligados a um caixa aberto.

### Acesso pela rede local

Para testar em outros dispositivos da mesma rede, descubra o IP local do computador que executa o Docker e ajuste o `.env`:

```dotenv
APP_BIND_ADDRESS=0.0.0.0
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,IP_LOCAL_DO_COMPUTADOR
```

Substitua `IP_LOCAL_DO_COMPUTADOR` pelo IP real, recrie a API com `docker compose up -d`, e abra `http://IP_LOCAL_DO_COMPUTADOR:8000/atendimento/` no outro dispositivo. A porta 8000 precisa estar liberada no firewall da rede local. A conexão HTTP não é criptografada; use apenas em rede confiável de testes.

## Estrutura

- backend/: API Django, modelos, migrações, serviços e testes.
- frontend/: interface web do PDV.
  - `app.js`: ponto de entrada mínimo, carregando o runtime.
  - `modules/runtime.js`: bootstrap mínimo da aplicação.
  - `modules/station-runtime.js`: comportamento das estações e operações, isolado do bootstrap.
  - `modules/`: autenticação persistente, cliente API com renovação JWT, domínio de pedidos, ícones, impressão e feedback.
  - `styles.css` e `styles/`: composição dos estilos base e por estação; `styles/legacy.css` mantém regras legadas isoladas durante a migração.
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

Projeto em desenvolvimento. A validação ponta a ponta no navegador e a configuração de produção ainda precisam ser concluídas. O Docker Compose atual usa o servidor de desenvolvimento do Django e, por padrão, expõe a porta somente no localhost. Para produção, configurar servidor WSGI/ASGI adequado, HTTPS, segredos próprios, DEBUG desativado, hosts permitidos, backups e monitoramento.

