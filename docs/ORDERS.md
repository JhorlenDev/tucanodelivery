# Atendimento e pedidos

- Cada pedido pertence a uma filial. O canal de origem (caixa, atendente, totem, web, WhatsApp, marketplace) é independente da modalidade (mesa, retirada, delivery, para levar).
- Uma mesa pode ter várias comandas simultâneas; uma comanda pode receber vários pedidos. Uma comanda não representa um pagamento.
- Pedidos sem mesa ou comanda também são permitidos.
- O estado de produção é independente do estado financeiro. Novas rodadas geram novos pedidos, sem reenviar itens anteriores à cozinha.
- Valores em Decimal e preços capturados no momento da venda. O servidor calcula totais e valida opções e limites do catálogo. Clientes não fornecem preços autoritativos.
- Toda operação é limitada à filial autorizada. Criação de pedido deve aceitar chave de idempotência por filial, com verificação do conteúdo em reenvios.
- Cancelamento, fechamento, estoque e pagamentos serão serviços transacionais com auditoria. Não excluir pedidos históricos.
- O núcleo não depende do segmento comercial.

## Cancelamento
- Pedido aguardando preparo: pode ser cancelado por quem vende (proprietário, gerente, atendente ou caixa).
- Pedido em preparo ou pronto: somente gerente ou proprietário.
- Pedido entregue não é cancelado.
- O motivo é obrigatório. O pedido continua no histórico, com quem cancelou e quando.
- Se houver pagamento, o estorno vem antes. Na comanda, só o valor que passaria a sobrar precisa ser estornado.
- API: `POST /api/v1/service/<filial>/orders/<pedido>/cancel/` com `reason`.
- A cozinha é avisada por 15 minutos: faixa no topo e ficha destacada na etapa em que o pedido estava, sem botões de ação. Pedidos que já saíram para entrega não entram no aviso.
- API do aviso: `GET /api/v1/service/<filial>/production/?cancelled=1`.

## Pagamento em dinheiro
- O registro guarda só o valor aplicado à venda. O dinheiro entregue pelo cliente e o troco são calculados na tela e não são armazenados.

## Estorno
- Somente gerente ou proprietário. Pode ser parcial, até o valor ainda não estornado.
- O pagamento original não é alterado nem apagado; o estorno é um registro à parte, com motivo e autor.
- Estorno em dinheiro exige um caixa aberto com saldo e sai desse caixa. Caixas já fechados não mudam.
- Pix e cartão são apenas registrados: o sistema não devolve o dinheiro.
- Conta de mesa encerrada não aceita estorno.
- API: `POST /api/v1/service/<filial>/payments/<pagamento>/reversals/` com `key`, `amount`, `reason` e `cash_session_id` (obrigatório em dinheiro).

## Relatório de vendas
- Disponível para proprietário e gerente, por dia, no menu **Relatório**.
- Vendido: pedidos criados no dia que não estão cancelados. Recebido: pagamentos registrados no dia, menos os estornos registrados no dia.
- Cancelamentos entram pela data do cancelamento. Um pedido cancelado deixa de contar no vendido do dia em que foi criado.
- A receber: saldo atual das contas, separado entre pedidos do dia e anteriores. Na comanda, o pagamento quita primeiro os pedidos mais antigos.
- API: `GET /api/v1/service/<filial>/reports/sales/?start=<ISO>&end=<ISO>`, com no máximo 31 dias; `end` não entra no período.

## Mesas e terminais
- Proprietário e gerente renomeiam, desativam e reativam em **Gestão → Estrutura**. Não há exclusão.
- Mesa com conta aberta e terminal com caixa aberto não podem ser desativados.
- API: `PATCH /api/v1/service/<filial>/tables/<mesa>/` e `PATCH /api/v1/service/<filial>/cash/terminals/<terminal>/`, com `name` e `active`.

## Lista de pedidos
- A tela mostra 30 por página, com os pedidos em aberto primeiro. Filtro, busca e contadores são feitos no servidor.
- `GET /api/v1/service/<filial>/orders/` aceita `status` (`open` ou uma situação), `search`, `ordering=open_first`, `page` e `page_size`. Sem esses parâmetros, o comportamento é o anterior.
- `search` procura no número, mesa, nome da conta, operador e tipo de atendimento.
- `GET /api/v1/service/<filial>/orders/summary/` devolve a quantidade de pedidos por situação.
- `GET /api/v1/service/<filial>/tabs/?status=open` devolve só as contas abertas.
