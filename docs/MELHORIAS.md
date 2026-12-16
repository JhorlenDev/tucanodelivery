# Relatório de melhorias — Tucano Delivery

**Autor:** Melky Lopes
**Início do registro:** 16/12/2026
**Para:** time de desenvolvimento

Registro das melhorias feitas a partir de 16/12/2026. Cada entrada informa o problema, o que mudou, como foi verificado e o que fazer para atualizar o ambiente.

## Resumo

| Data | Entrega | Situação |
| --- | --- | --- |
| 16/12/2026 | Correções de uso e segurança | Commit `fix: harden login and cash payments, readable errors and quantities` no branch `melhorias/operacao` |
| 16/12/2026 | Cancelamento de pedido e estorno | Commit `feat: cancel orders and reverse payments` no mesmo branch |
| 16/12/2026 | Aviso de cancelamento na cozinha | Commit `feat: warn the kitchen about cancelled orders` no mesmo branch |
| 16/12/2026 | Tela de Pedidos mais leve | Commit `perf: paginate and filter the orders screen on the server` no mesmo branch |
| 16/12/2026 | Adicionais pela Gestão | Commit `feat: manage product add-ons on the management screen` no mesmo branch |
| 16/12/2026 | Uma área por vez na tela completa | Commit `feat: show one area at a time on the full station` no mesmo branch |
| 16/12/2026 | Adicionais e observação no carrinho | Commit `feat: show add-ons and notes in the cart` no mesmo branch |
| 16/12/2026 | Troco no pagamento em dinheiro | Commit `feat: calculate change for cash payments` no mesmo branch |
| 16/12/2026 | Gestão da equipe | Commit `feat: edit, reset passwords and disable team members` no mesmo branch |
| 16/12/2026 | Relatório de vendas do dia | Commit `feat: add daily sales report` no mesmo branch |
| 16/12/2026 | A receber no relatório | Commit `feat: show outstanding balances on the sales report` no mesmo branch |
| 16/12/2026 | Edição e desativação de mesas e terminais | Commit `feat: edit and disable tables and cash terminals` no mesmo branch |
| 16/12/2026 | Edição e arquivamento de categorias | Commit `feat: rename and archive product categories` no mesmo branch |
| 16/12/2026 | Mudança de categoria do produto | Commit `feat: move products between categories` no mesmo branch |
| 16/12/2026 | Junção com o novo layout da Gestão | Commit `merge: combine the compact management layout with the operation features` no mesmo branch |

## 16/12/2026 — Correções de uso e segurança

Problemas encontrados na revisão do código. Os de quantidade, erro, senha, login e dinheiro sem caixa foram reproduzidos na API em execução antes da correção.

### 1. Quantidade nos pedidos

- **Antes:** ticket da cozinha, detalhes do pedido e carrinho usavam o valor cru. A API devolve `1.000`, que em português se lê como mil.
- **Agora:** `1 × Pastel`, `1,5 × Suco`.
- **Onde:** `frontend/modules/domain.js` (`formatQuantity`), `order-ticket.js` e `station-runtime.js`.

### 2. Mensagens de erro

- **Antes:** a tela mostrava o JSON da resposta, como `["Pagamento excede o saldo."]`.
- **Agora:** frase simples, com o nome do campo quando se aplica.
- **Onde:** `frontend/modules/api.js` (`errorMessage`).

### 3. Senhas fracas

- **Antes:** `1234567890` era aceita ao cadastrar um funcionário, porque não havia `AUTH_PASSWORD_VALIDATORS`.
- **Agora:** são recusadas senhas com menos de 10 caracteres, comuns, só numéricas ou parecidas com o usuário ou o nome. Senhas já cadastradas continuam valendo.
- **Onde:** `backend/config/settings.py`.

### 4. Limite de tentativas de login

- **Antes:** 50 senhas erradas seguidas, sem nenhum bloqueio.
- **Agora:** 10 tentativas por minuto de um endereço na mesma conta e 60 por endereço no total. Acima disso, a API responde 429. Acessos corretos também contam.
- **Onde:** `backend/accounts/throttles.py`, `accounts/views.py` e `config/urls.py`.
- **Atenção para produção:** a contagem fica na memória do processo. Com vários processos é preciso um cache compartilhado. Atrás de proxy reverso, definir `DJANGO_NUM_PROXIES` (padrão `0`, que ignora o `X-Forwarded-For`).

### 5. Dinheiro sem caixa aberto

- **Antes:** a API aceitava pagamento em dinheiro sem `cash_session_id`, e o valor ficava fora da conferência do caixa.
- **Agora:** é recusado. Pix e cartão não mudam. O reenvio idempotente de um pagamento antigo continua aceito.
- **Mudança de contrato:** quem enviar dinheiro sem sessão de caixa passa a receber 400.
- **Onde:** `backend/orders/services.py`.

### Verificação

- 93 testes automatizados passando (87 anteriores e 6 novos). Dois testes antigos de pagamento dividido passaram a abrir um caixa antes.
- Roteiro automatizado no Firefox, em ambiente temporário: carrinho, detalhes, ticket, erro de pagamento, senha fraca e bloqueio de login, sem erros de JavaScript.

### Para atualizar

`docker compose up -d --build`. Não há migração de banco.

## 16/12/2026 — Cancelamento de pedido e estorno

Antes não havia como cancelar um pedido: um lançamento errado ficava na fila da cozinha e, em mesa, impedia o fechamento da conta até ser marcado como entregue e pago. Também não havia como desfazer um pagamento.

### Regras

| Situação | Quem pode |
| --- | --- |
| Cancelar pedido aguardando preparo | Proprietário, gerente, atendente ou caixa |
| Cancelar pedido em preparo ou pronto | Proprietário ou gerente |
| Cancelar pedido entregue | Ninguém |
| Estornar pagamento | Proprietário ou gerente (**confirmar com a equipe**) |

- O cancelamento exige motivo. O pedido não é apagado.
- Pedido pago precisa de estorno antes. Na comanda, só o valor que passaria a sobrar.
- O estorno pode ser parcial e não altera o pagamento original.
- Estorno em dinheiro sai de um caixa aberto. Caixas fechados não são reescritos.
- Pix e cartão são apenas registrados: o sistema não devolve o dinheiro.
- Conta de mesa já encerrada não aceita estorno.

### Na tela

- Detalhes do pedido: botão **Cancelar pedido**, com campo de motivo. Mostra quem cancelou, quando e por quê.
- Pagamentos: lista de recebimentos com o botão **Estornar**.
- Conferência do caixa: nova seção **Estornos**.
- Ticket de pedido cancelado: sai marcado como **PEDIDO CANCELADO**.

### Para a equipe técnica

- Migração `orders/0008_cancellation_and_reversal`: três campos em `Order` e o modelo `PaymentReversal`.
- `POST /api/v1/service/<filial>/orders/<pedido>/cancel/` (`reason`).
- `POST /api/v1/service/<filial>/payments/<pagamento>/reversals/` (`key`, `amount`, `reason`, `cash_session_id`).
- A listagem de pagamentos ganhou `reversals` e `reversible_amount`; o resumo do caixa, `reversed_by_method`; o pedido, `cancelled_at`, `cancelled_by_name` e `cancellation_reason`.
- O saldo de pedidos e contas e o dinheiro esperado no caixa passam a descontar os estornos.

### Verificação

- 110 testes automatizados passando (17 novos).
- Roteiro automatizado no Firefox: pagar, tentar cancelar, estornar, cancelar, conferir o caixa e validar o que o atendente pode fazer, em tela de computador e de celular.

### Para atualizar

```bash
docker compose up -d --build
docker compose exec api python manage.py migrate
```

## 16/12/2026 — Aviso de cancelamento na cozinha

Antes, um pedido cancelado simplesmente sumia da fila, e a cozinha podia continuar preparando.

### O que mudou

- Faixa vermelha no topo da tela: **Pedido cancelado: não preparar**, com número, mesa, etapa em que estava e itens. Aparece com qualquer filtro selecionado.
- A ficha continua na etapa em que estava, destacada, com itens riscados, motivo, quem cancelou e sem botões de ação. O cronômetro de preparo para.
- O aviso dura 15 minutos (`CANCELLED_NOTICE` em `backend/orders/views.py`). Pedidos que já saíram para entrega não aparecem.
- Tentar iniciar o preparo de um pedido recém-cancelado agora responde que ele foi cancelado.

### Correção feita junto

A atualização automática da cozinha **parava** depois de um clique num botão de filtro, porque o botão ficava focado. Foi reproduzido antes da correção: um pedido novo não apareceu em 12 segundos. Agora só pausa enquanto se preenche um campo ou se navega pelo teclado. As buscas também passaram a ser feitas antes de desenhar a tela, para duas atualizações simultâneas não duplicarem o quadro.

### Verificação

- 114 testes automatizados passando (4 novos).
- Roteiro automatizado no Firefox em `/cozinha/`, em tela de computador e de celular: pedido novo e cancelamento aparecem sozinhos depois de um clique num filtro.
- A pausa para quem navega pelo teclado foi testada apenas simulando o foco, porque o navegador sem tela não o reproduz.

### Para atualizar

`docker compose up -d --build`. Não há migração de banco.

## 16/12/2026 — Tela de Pedidos mais leve

Antes, a tela baixava o histórico inteiro de pedidos ao abrir e de novo a cada 15 segundos, e as contas abertas vinham junto com todas as já encerradas. O custo crescia a cada dia de uso.

### O que mudou

- A tela busca só a página exibida (30 pedidos), com os pedidos em aberto primeiro, e tem os botões **Mais recentes** e **Mais antigos**.
- Filtro por etapa, busca e contadores passaram para o servidor. A busca continua alcançando todo o histórico.
- Contas abertas: a API devolve só as abertas.
- A busca deixou de casar com o código interno dos pedidos que têm número, o que trazia resultados sem relação.

### Medição

Cópia temporária com 2.000 pedidos, no mesmo computador. Cada atualização da tela de Pedidos:

| | Requisições | Dados | Tempo |
| --- | --- | --- | --- |
| Antes | 40 | 1.478 kB | cerca de 4,6 s |
| Agora | 2 | 22 kB | cerca de 0,15 s |

Com 400 contas já encerradas, a lista de contas passou de 9 requisições (66 kB) para 1.

### Para a equipe técnica

- Novos parâmetros em `orders/` (`status`, `search`, `ordering=open_first`) e em `tabs/` (`status`). Sem eles, as respostas não mudam.
- Novo `GET /api/v1/service/<filial>/orders/summary/`.
- Busca em `backend/orders/search.py`. Ela não usa índice de texto: com um histórico muito grande, vale medir de novo.

### Verificação

- 123 testes automatizados passando (9 novos), incluindo um que garante que a quantidade de consultas ao banco não cresce com o número de pedidos.
- Roteiro automatizado no Firefox com 2.000 pedidos: contadores, páginas, busca, filtro, atualização automática, contas abertas e tela de celular. Os roteiros de cancelamento e estorno foram repetidos.

### Para atualizar

`docker compose up -d --build`. Não há migração de banco.

## 16/12/2026 — Adicionais pela Gestão

Antes, grupos e opções (molhos, extras, tamanhos) só podiam ser cadastrados chamando a API. O dono do estabelecimento não tinha como criar, mudar preço ou tirar um item que acabou.

### O que mudou

- Em **Gestão → Cardápio**, cada produto ganhou o botão **Adicionais**, com a quantidade de grupos ativos.
- A tela do produto cria, edita, arquiva e reativa grupos e opções. Nada é apagado.
- A regra de cada grupo aparece por extenso: "Opcional, até 2" ou "Obrigatório, de 1 a 3". A janela de venda passou a usar o mesmo texto no lugar de "(0–2)".
- Aviso quando um grupo obrigatório não tem opções suficientes, porque nesse caso o produto não pode ser vendido.
- Na venda, um grupo opcional sem opções ativas deixa de aparecer como um quadro vazio.

### Correções feitas junto

- Nome repetido respondia "Os campos product, name devem criar um set único". Agora diz qual nome já existe e onde.
- Mensagens de erro agora aparecem na tela mesmo com a página rolada. Vale para todas as telas.

### Para a equipe técnica

- Novo módulo `frontend/modules/operations/product-options.js`, incluído na lista de arquivos liberados em `backend/config/urls.py`.
- Os endpoints `option-groups/` e `options/` já existiam e não mudaram de formato. Só mudaram os textos de erro (`backend/catalog/serializers.py`).

### Verificação

- 129 testes automatizados passando (6 novos), cobrindo edição, arquivamento, acesso entre empresas e perfil sem permissão.
- Roteiro automatizado no Firefox: cadastrar na Gestão, vender o item com o adicional, conferir o total e o ticket da cozinha, em `/gestao/` e `/pdv/`, em tela de computador e de celular. Os roteiros de cancelamento foram repetidos.

### Para atualizar

`docker compose up -d --build`. Não há migração de banco.

## 16/12/2026 — Uma área por vez na tela completa (`/pdv/`)

Antes, ao clicar em Pedidos, Cozinha, Caixa ou Cadastros, os produtos e o pedido atual continuavam no topo, e a área escolhida aparecia lá embaixo.

### O que mudou

- Só a área escolhida aparece. O menu ganhou o item **Venda** para voltar aos produtos.
- O carrinho é mantido ao passar por outras áreas.
- A saudação aparece apenas na Venda. O seletor de filial continua em todas as áreas.
- Quem vende começa na Venda. Quem é só da cozinha entra direto na Cozinha, sem ver a venda.
- As telas `/atendimento/`, `/cozinha/`, `/caixa/` e `/gestao/` não mudaram.

### Correções feitas junto

- No celular, o `/pdv/` era mais largo que a tela (257 px num aparelho de 390 px) e cortava o conteúdo à direita. O menu agora mostra todas as áreas em grade.
- A Cozinha dentro do `/pdv/` aparecia com os filtros sem estilo. Agora é igual à de `/cozinha/`, inclusive a visão por etapa no celular. Os seletores desses componentes passaram de `body.kitchen-page` para `body.kitchen-view`.

### Verificação

- Roteiro automatizado no Firefox com proprietário, atendente e cozinha, em 390, 800 e 1280 px. Todos os roteiros anteriores foram repetidos.
- Não há mudança no backend.

### Para atualizar

Recarregar a página.

## 16/12/2026 — Adicionais e observação no carrinho

Antes, o carrinho mostrava só quantidade, nome e preço. Os adicionais e a observação só apareciam depois de registrar o pedido, então não dava para conferir com o cliente.

### O que mudou

- Cada item do carrinho lista os adicionais escolhidos, com o preço quando há cobrança ("/ un." se a quantidade não for 1), e a observação.
- Vale para todas as telas de venda, inclusive `/atendimento/` no celular.
- O que é enviado ao servidor não mudou.

### Verificação

- Roteiro automatizado no Firefox em `/pdv/` e em `/atendimento/` no celular: conteúdo das linhas, remoção de item e total do carrinho igual ao calculado pelo servidor.

### Para atualizar

Recarregar a página.

## 16/12/2026 — Troco no pagamento em dinheiro

Antes, o caixa não calculava troco, e digitar o dinheiro entregue pelo cliente dava "Pagamento excede o saldo".

### O que mudou

- O campo "Valor recebido" passou a se chamar **Valor a pagar**, e o botão, **Registrar pagamento**.
- Em dinheiro há o campo opcional **Cliente entregou**, com o troco (ou quanto falta) calculado na hora.
- Depois de registrar, o troco a devolver continua na tela.
- Dinheiro a menos que o valor a pagar não é registrado. Para receber só uma parte, altera-se o valor a pagar.
- **Decisão:** o sistema registra apenas o valor da venda, como antes. Quanto o cliente entregou e o troco não são guardados, então não aparecem no histórico.

### Verificação

- Roteiro automatizado no Firefox: troco exato, a mais e a menos, pagamento parcial, centavos, Pix, conferência do caixa e tela de celular. Os roteiros de pagamento anteriores foram repetidos.
- Não há mudança no backend.

### Para atualizar

Recarregar a página.

## 16/12/2026 — Gestão da equipe

Antes, a Gestão só cadastrava. Não havia como corrigir um nome ou função, trocar uma senha esquecida nem bloquear quem saiu da empresa.

### O que mudou

Em **Gestão → Equipe**, cada pessoa ganhou **Editar** (nome e função), **Trocar senha** e **Desativar**/**Reativar**.

| Quem | Pode alterar |
| --- | --- |
| Proprietário | Gerentes e funcionários |
| Gerente | Apenas funcionários |
| Qualquer um dos dois | O próprio nome e a própria senha (informando a atual) |
| Ninguém | Outro proprietário, nem a própria função ou o próprio acesso |

- Desativar vale na próxima ação da pessoa. Nada é apagado.
- Quando alguém tem acesso a uma filial que você não administra, o nome e a senha ficam bloqueados. Sem isso, a gestão de uma empresa poderia trocar a senha e entrar nos dados de outra. A função e o acesso na sua filial continuam editáveis.
- Trocar a senha encerra as sessões da pessoa em até 10 minutos. Para cortar na hora, desative o acesso.
- Quando a sessão termina, a tela diz "Sua sessão terminou. Saia e entre novamente." em vez de um erro técnico.

### Para a equipe técnica

- `PATCH /api/v1/branches/<filial>/team/<vínculo>/` (`name`, `role`, `active`).
- `POST /api/v1/branches/<filial>/team/<vínculo>/password/` (`password` e, para a própria conta, `current_password`, que devolve tokens novos). Limite de 10 chamadas por minuto.
- A listagem da equipe ganhou `is_self`, `can_edit_account` e `can_manage_access`.
- Regras em `backend/tenants/team.py`; tela em `frontend/modules/operations/team.js`.
- Os tokens de renovação são invalidados pela lista de bloqueio do `simplejwt`. O token de acesso em uso expira sozinho.

### Verificação

- 145 testes automatizados passando (16 novos), sobretudo do que não pode ser feito: hierarquia, outra filial, outra empresa, própria conta e sessões.
- Roteiro automatizado no Firefox com proprietário, gerente e funcionário desativado, em `/gestao/` (computador e celular) e `/pdv/`.

### Para atualizar

`docker compose up -d --build`. Não há migração de banco.

## 16/12/2026 — Relatório de vendas do dia

Antes, só dava para ver números caixa por caixa. Não havia total do dia, nem a soma por forma de pagamento.

### O que mudou

Novo item **Relatório** no menu de `/pdv/` e de `/gestao/`, só para proprietário e gerente. Abre em hoje, e o campo **Dia** mostra qualquer dia anterior.

| Bloco | O que mostra |
| --- | --- |
| Totais | Total vendido, pedidos, ticket médio, recebido líquido, estornado e cancelado |
| Formas de pagamento | Pix, dinheiro, crédito, débito e outro, já descontados os estornos |
| Produtos | Os 10 mais vendidos em quantidade, com o valor |
| Cancelamentos | Pedido, hora, quem cancelou, motivo e valor |
| Estornos | Forma, hora, quem registrou, motivo e valor |

O menu **Cadastros** passou a se chamar **Gestão**, o mesmo nome do endereço `/gestao/`.

### Como ler os números

- **Vendido** conta os pedidos feitos no dia. **Recebido** conta o dinheiro que entrou no dia. Uma conta paga no dia seguinte aparece em dias diferentes.
- Pedido cancelado sai do vendido do dia em que foi **feito** e aparece nos cancelamentos do dia em que foi **cancelado**. Cancelar hoje um pedido de ontem reduz o total de ontem.
- O estorno é descontado no dia em que foi registrado.

### Para a equipe técnica

- `GET /api/v1/service/<filial>/reports/sales/?start=<ISO>&end=<ISO>`, com período de até 31 dias. O navegador envia o começo e o fim do dia no seu fuso.
- Regras em `backend/orders/reports.py`; tela em `frontend/modules/operations/report.js`.
- O número de consultas ao banco não cresce com a quantidade de vendas.

### Verificação

- 154 testes automatizados passando (9 novos): contas, datas, limites do período, permissões e isolamento entre empresas.
- Roteiro automatizado no Firefox em `/pdv/` e `/gestao/`, no computador e no celular, comparando os valores da tela com vendas, pagamentos, um estorno e um cancelamento criados pelo próprio teste.

### Para atualizar

`docker compose up -d --build`. Não há migração de banco.

## 16/12/2026 — A receber no relatório

O relatório mostrava o que foi vendido e o que entrou, mas não quem ainda está devendo.

### O que mudou

| Bloco | O que mostra |
| --- | --- |
| A receber deste dia | Contas dos pedidos do dia que ainda têm saldo |
| Em aberto de dias anteriores | O que ficou para trás, das mais antigas para as mais novas. Só aparece quando existe |

Cada linha mostra a mesa, a comanda ou o pedido, desde quando está em aberto, quanto já foi recebido e quanto falta.

### Como ler os números

- É a situação **de agora**. Ao consultar um dia passado, o que já foi pago depois não aparece mais.
- Um estorno faz o valor voltar a ficar em aberto.
- Na comanda, o pagamento é da conta e quita primeiro os pedidos mais antigos.
- Pedido sem pagamento registrado aparece como em aberto, mesmo que o dinheiro tenha sido recebido fora do sistema.

### Para a equipe técnica

- A resposta de `reports/sales/` ganhou `open.period` e `open.before`, cada um com `count`, `total` e até 50 `items`.
- Pedidos sem comanda quitados são descartados no banco. Das comandas, só as abertas são lidas, porque nenhuma fecha com saldo.

### Verificação

- 159 testes automatizados passando (5 novos): pagamento parcial, estorno, mesa que passa de um dia para o outro, arredondamento e isolamento entre empresas.
- Roteiro do relatório no Firefox ampliado com conta de mesa, pedido antigo sem pagamento e recebimento posterior.

### Para atualizar

`docker compose up -d --build`. Não há migração de banco.

## 16/12/2026 — Edição e desativação de mesas e terminais

Em Gestão → Estrutura só era possível criar. Não havia lista, e um nome errado ou uma mesa que deixou de existir ficavam para sempre.

### O que mudou

A aba **Estrutura** agora tem uma lista de mesas e outra de terminais, cada item com **Editar** (nome) e **Desativar**/**Reativar**.

| Regra | Motivo |
| --- | --- |
| Mesa com conta aberta não é desativada | A conta sumiria do atendimento |
| Terminal com caixa aberto não é desativado | Deixaria de aceitar recebimento e estorno |
| Nada é apagado | Pedidos e sessões antigas continuam íntegros |
| Só proprietário e gerente alteram | Mesma regra da criação |

- A lista avisa quando há **Conta aberta** ou **Caixa aberto**.
- Renomear vale também para o histórico: pedidos e sessões antigas passam a mostrar o nome novo.
- Com todos os terminais desativados, a tela de Caixa explica o que fazer.

### Para a equipe técnica

- `PATCH /api/v1/service/<filial>/tables/<mesa>/` e `.../cash/terminals/<terminal>/`, com `name` e `active`.
- As listagens ganharam `in_use`.
- Regras em `update_table` e `update_terminal`, com o mesmo bloqueio de filial usado ao abrir conta ou caixa.
- Tela em `frontend/modules/operations/named-list.js`.

### Verificação

- 168 testes automatizados passando (9 novos): nome repetido, uso em aberto, permissões, isolamento entre empresas e nada apagado.
- Roteiro automatizado no Firefox em `/gestao/` (computador e celular) e `/pdv/`, conferindo o que o atendimento e o caixa passam a mostrar.

### Para atualizar

`docker compose up -d --build`. Não há migração de banco.

## 16/12/2026 — Edição e arquivamento de categorias

As categorias só podiam ser criadas. A API já aceitava alterar, mas a tela não oferecia.

### O que mudou

Em **Gestão → Cardápio**, cada categoria aparece com a quantidade de produtos e os botões **Editar** (nome) e **Arquivar**/**Reativar**. Nada é apagado.

- Arquivar tira da venda todos os produtos da categoria. A tela pergunta antes e diz quantos são.
- Os produtos não são alterados: ao reativar a categoria, voltam como estavam.
- Na lista de produtos, os afetados aparecem como **Fora da venda: categoria arquivada**.
- Categoria arquivada não recebe produto novo.
- O contador no topo da Gestão considera só as categorias ativas.

### Correção feita junto

No `/pdv/`, a **Venda** continuava com o cardápio antigo depois de uma alteração na Gestão, até clicar em Atualizar. Agora o cardápio é recarregado ao voltar para a Venda. O carrinho é mantido, e um item que saiu da venda é recusado ao registrar o pedido.

### Para a equipe técnica

- Usa o `PATCH /api/v1/catalog/<filial>/categories/<categoria>/` que já existia.
- Categorias, mesas e terminais usam o mesmo componente, `frontend/modules/operations/named-list.js`.

### Verificação

- 175 testes automatizados passando (7 novos): nome repetido, produtos fora da venda, permissões, isolamento entre empresas e nada apagado.
- Roteiro automatizado no Firefox em `/gestao/` (computador e celular) e `/pdv/`, conferindo a venda antes e depois de arquivar e reativar.

### Para atualizar

`docker compose up -d --build`. Não há migração de banco.

## 16/12/2026 — Mudança de categoria do produto

Um produto cadastrado na categoria errada não podia ser movido pela tela.

### O que mudou

- **Editar** um produto agora tem o campo **Categoria**, com as categorias ativas.
- Se a categoria atual está arquivada, ela aparece marcada e a tela avisa que o produto está fora da venda. Mover para uma ativa o coloca de volta.
- Vendas anteriores não mudam.
- O formulário de edição passou a ter duas colunas no computador: com o novo campo, ficava tudo espremido numa linha.

### Verificação

- 178 testes automatizados passando (3 novos): troca de categoria, destino arquivado ou de outra empresa e saída de uma categoria arquivada.
- Roteiro automatizado no Firefox em `/gestao/` (computador e celular) e `/pdv/`, incluindo a troca junto com o envio de uma foto.

### Para atualizar

Basta recarregar a página: só a tela mudou. Não há migração de banco.

## 16/12/2026 — Junção com o novo layout da Gestão

O branch `feat/gestao-layout-compacto` (Jhorlen Dev) reorganizou a Gestão enquanto as melhorias acima eram feitas. Os dois foram juntados em `melhorias/operacao`, até o commit `86ae77f` daquele branch.

### O que ficou

- **Do outro branch:** abas (Produtos, Categorias, Mesas, Terminais, Equipe, Filial), cadastro e edição em janela, busca, filtro por categoria, botões com ícone e ícones de categoria (na Gestão, na venda e no atendimento).
- **Deste branch:** adicionais, arquivamento de categorias, mudança de categoria do produto, edição e desativação de mesas e terminais e gestão da equipe, agora dentro do novo layout.

### Decisões na junção

- O botão **Adicionais** continua por escrito, com a quantidade de grupos.
- Categorias: a janela de editar (nome e ícone) é a do outro branch; arquivar, reativar e a contagem de produtos são deste.
- Mesas e terminais continuam com edição na própria linha.
- A busca considera o nome e os detalhes de cada linha, não o texto dos botões.

### Ajustes necessários

- A janela de editar produto ficava sem margem interna (o mesmo acontece no branch original).
- No celular, o botão Adicionais somado aos ícones cortava o nome do produto. Sem espaço, os botões agora descem para a linha de baixo.

### Verificação

- 182 testes automatizados passando (178 deste branch e 4 do outro), sem migração pendente.
- Roteiros automatizados no Firefox em `/gestao/`, `/pdv/`, `/atendimento/` e `/cozinha/`, no computador e no celular.

### Para atualizar

```bash
docker compose up -d --build api
docker compose exec api python manage.py migrate
```

Há duas migrações novas (`catalog.0004` e `catalog.0005`, campo `icon` da categoria) e um arquivo novo na lista de arquivos servidos, por isso a API precisa ser reconstruída.

## Pendências observadas

- No celular, depois de salvar algo na Gestão, a faixa de abas volta ao começo e a aba atual pode ficar fora da vista.
- O aviso de cancelamento é só visual, sem som.
- A atualização automática existe apenas em `/cozinha/`; a aba Cozinha de `/pdv/` precisa do botão Atualizar.
- A tela de Caixa ainda carrega e lista todas as sessões já fechadas.
- O histórico de pedidos não tem filtro por data.
- Os adicionais são por produto: para repetir os mesmos molhos em vários itens, é preciso cadastrar em cada um.
- Para produção: o ambiente usa o servidor de desenvolvimento do Django, e as imagens enviadas não são servidas com `DEBUG` desligado.
- Alterações na equipe não ficam registradas (quem desativou ou trocou uma senha, e quando).
- Quem não é da gestão não troca a própria senha.
- O relatório mostra um dia por vez, sem exportar ou imprimir.
- Para receber uma conta listada no relatório, é preciso ir até Pedidos.
