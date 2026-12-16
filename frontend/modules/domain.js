export const modalityLabels={table:"Mesa",pickup:"Retirada",delivery:"Entrega",takeaway:"Para levar"};
export const orderStatusLabels={pending:"Aguardando preparo",preparing:"Em preparo",ready:"Pronto",completed:"Entregue",cancelled:"Cancelado"};
export const channelLabels={cashier:"Caixa",attendant:"Atendimento",kiosk:"Totem",table:"Mesa",web:"Web",whatsapp:"WhatsApp",marketplace:"Marketplace"};
export const paymentMethodLabels={cash:"Dinheiro",pix:"Pix",credit:"Crédito",debit:"Débito",other:"Outro"};
export const completionLabels={table:"Entregue à mesa",pickup:"Retirado",takeaway:"Entregue para levar",delivery:"Entregue"};
export function choiceRule(min,max){if(!min)return "Opcional, até "+max;return min===max?"Obrigatório, escolher "+min:"Obrigatório, de "+min+" a "+max;}
export const money=n=>Number(n).toLocaleString("pt-BR",{style:"currency",currency:"BRL"});
export const formatQuantity=value=>Number(value).toLocaleString("pt-BR",{maximumFractionDigits:3,useGrouping:false});
export function newRequestKey(){if(globalThis.crypto?.randomUUID)return crypto.randomUUID();if(!globalThis.crypto?.getRandomValues)throw Error("Seu navegador não oferece geração segura de identificadores.");const bytes=crypto.getRandomValues(new Uint8Array(16));bytes[6]=(bytes[6]&15)|64;bytes[8]=(bytes[8]&63)|128;const hex=Array.from(bytes,x=>x.toString(16).padStart(2,"0")).join("");return `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`;}
export const orderNumber=order=>order.number!=null?"P"+String(order.number).padStart(3,"0"):order.id.slice(0,8).toUpperCase();
export function elapsedTime(start,end){if(!start)return "—";const a=new Date(start).getTime(),b=end?new Date(end).getTime():Date.now();if(!Number.isFinite(a)||!Number.isFinite(b))return "—";const minutes=Math.max(0,Math.floor((b-a)/60000));return minutes<60?minutes+" min":Math.floor(minutes/60)+" h "+(minutes%60)+" min";}
export function orderDisplayStatus(order){if(order.production_status==="completed")return completionLabels[order.modality]||"Finalizado";return order.production_status==="ready"&&order.dispatched_at?"Saiu para entrega":(orderStatusLabels[order.production_status]||order.production_status);}
