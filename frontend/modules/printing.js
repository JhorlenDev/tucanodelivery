export function printTicket(ticket,removeAfter=false){
  ticket.classList.add("printing");
  const cleanup=()=>{ticket.classList.remove("printing");if(removeAfter)ticket.remove();};
  window.addEventListener("afterprint",cleanup,{once:true});window.print();setTimeout(cleanup,1500);
}
export function printOrder(order,buildTicket){const ticket=buildTicket(order);document.body.append(ticket);printTicket(ticket,true);}
