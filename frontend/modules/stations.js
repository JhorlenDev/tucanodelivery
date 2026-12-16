export const stations={
  pdv:{mode:null,roles:["owner","manager","attendant","cashier","kitchen"],label:"Operação completa",title:"Olá! Vamos começar?",description:"Selecione a filial e acesse sua área de trabalho."},
  atendimento:{mode:"orders",roles:["owner","manager","attendant","cashier"],label:"Estação de atendimento",title:"Atendimento e pedidos",description:"Registre pedidos, comandas e acompanhe a entrega."},
  cozinha:{mode:"kitchen",roles:["owner","manager","kitchen"],label:"Monitor de produção",title:"Cozinha",description:"Acompanhe os pedidos e organize o preparo em tempo real."},
  caixa:{mode:"cash",roles:["owner","manager","cashier"],label:"Estação de caixa",title:"Caixa e recebimentos",description:"Receba pagamentos e confira os movimentos do caixa."},
  gestao:{mode:"admin",roles:["owner","manager"],label:"Área de gestão",title:"Gestão do estabelecimento",description:"Catálogo, mesas, terminais, equipe e relatório de vendas."},
};
