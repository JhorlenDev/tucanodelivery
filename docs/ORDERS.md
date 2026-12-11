# Atendimento e pedidos

- Cada pedido pertence a uma filial. O canal de origem (caixa, atendente, totem, web, WhatsApp, marketplace) é independente da modalidade (mesa, retirada, delivery, para levar).
- Uma mesa pode ter várias comandas simultâneas; uma comanda pode receber vários pedidos. Uma comanda não representa um pagamento.
- Pedidos sem mesa ou comanda também são permitidos.
- O estado de produção é independente do estado financeiro. Novas rodadas geram novos pedidos, sem reenviar itens anteriores à cozinha.
- Valores em Decimal e preços capturados no momento da venda. O servidor calcula totais e valida opções e limites do catálogo. Clientes não fornecem preços autoritativos.
- Toda operação é limitada à filial autorizada. Criação de pedido deve aceitar chave de idempotência por filial, com verificação do conteúdo em reenvios.
- Cancelamento, fechamento, estoque e pagamentos serão serviços transacionais com auditoria. Não excluir pedidos históricos.
- O núcleo não depende do segmento comercial.
