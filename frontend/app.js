const $ = id => document.getElementById(id);
const money = n => Number(n).toLocaleString("pt-BR", {style:"currency", currency:"BRL"});
let access = "", refresh = "", branch = "", categories = [], products = [], groups = [], options = [], tabs = [], cart = [], selected = null, pending = null, busy = false;
let generation = 0, refreshPromise = null, identity = null, kitchenTimer = null;
const authStorageKey="tucano.pdv.auth";
const branchStorageKey="tucano.pdv.branch";
function persistAuth(){if(access&&refresh)sessionStorage.setItem(authStorageKey,JSON.stringify({access,refresh}));else sessionStorage.removeItem(authStorageKey);}
function restoreAuth(){try{const saved=JSON.parse(sessionStorage.getItem(authStorageKey)||"null");if(saved?.access&&saved?.refresh){access=saved.access;refresh=saved.refresh;return true;}}catch{}sessionStorage.removeItem(authStorageKey);return false;}
const stationKey=location.pathname.split("/").filter(Boolean)[0]||"pdv";
const stations={
  pdv:{mode:null,roles:["owner","manager","attendant","cashier","kitchen"],label:"Operação completa",title:"Olá! Vamos começar?",description:"Selecione a filial e acesse sua área de trabalho."},
  atendimento:{mode:"orders",roles:["owner","manager","attendant","cashier"],label:"Estação de atendimento",title:"Atendimento e pedidos",description:"Registre pedidos, comandas e acompanhe a entrega."},
  cozinha:{mode:"kitchen",roles:["owner","manager","kitchen"],label:"Monitor de produção",title:"Cozinha",description:"Acompanhe os pedidos e organize o preparo em tempo real."},
  caixa:{mode:"cash",roles:["owner","manager","cashier"],label:"Estação de caixa",title:"Caixa e recebimentos",description:"Receba pagamentos e confira os movimentos do caixa."},
  gestao:{mode:"admin",roles:["owner","manager"],label:"Área de gestão",title:"Cadastros e configuração",description:"Gerencie o catálogo, mesas e terminais da filial."},
};
const station=stations[stationKey]||stations.pdv;
const msg = text => $("message").textContent = text || "";
function node(tag, text, cls) { const el = document.createElement(tag); el.textContent = text; if(cls) el.className = cls; return el; }
const iconPaths={
  orders:'<path d="M6 2h9l5 5v15H6z"/><path d="M14 2v6h6M9 13h8M9 17h6"/>',
  kitchen:'<path d="M4 3v8a4 4 0 0 0 4 4h8a4 4 0 0 0 4-4V3"/><path d="M8 21h8M12 15v6M8 7h8"/>',
  cash:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h2M15 15h2"/>',
  admin:'<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-2.83 2.83-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 .6 1.7 1.7 0 0 0-.4 1v.08h-4V21a1.7 1.7 0 0 0-1.1-1.6 1.7 1.7 0 0 0-1.88.34l-.06.06-2.83-2.83.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-.6-1 1.7 1.7 0 0 0-1-.4H3v-4h.08A1.7 1.7 0 0 0 4.6 8.5a1.7 1.7 0 0 0-.34-1.88L4.2 6.56l2.83-2.83.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-.6 1.7 1.7 0 0 0 .4-1V3h4v.08A1.7 1.7 0 0 0 15.5 4.6a1.7 1.7 0 0 0 1.88-.34l.06-.06 2.83 2.83-.06.06A1.7 1.7 0 0 0 19.4 9c.1.38.32.72.6 1 .28.28.62.5 1 .6h.08v4H21a1.7 1.7 0 0 0-1.6.4Z"/>',
  refresh:'<path d="M20 6v5h-5"/><path d="M18.5 15a7 7 0 1 1 .5-7l1 3"/>',
  search:'<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  cart:'<circle cx="9" cy="20" r="1"/><circle cx="18" cy="20" r="1"/><path d="M3 4h2l2.5 11h10l2-7H7"/>',
  print:'<path d="M6 9V2h12v7M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><path d="M6 14h12v8H6z"/>',
  arrow:'<path d="M5 12h14M13 6l6 6-6 6"/>',
};
function icon(name){const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("aria-hidden","true");svg.classList.add("icon");svg.innerHTML=iconPaths[name]||iconPaths.plus;return svg;}
function withIcon(button,name){button.prepend(icon(name));return button;}
function selectItems(el, items, placeholder, label) {
  el.replaceChildren(new Option(placeholder,""), ...items.map(x => new Option(label(x),x.id)));
}
async function api(path, method="GET", body, retry=true) {
  const url = new URL(path, location.origin);
  if(url.origin !== location.origin || !url.pathname.startsWith("/api/v1/")) throw Error("Endereço de API inválido.");
  const response = await fetch(url, {method, headers:{"Content-Type":"application/json", ...(access ? {Authorization:"Bearer "+access}: {})}, ...(body===undefined?{}:{body:JSON.stringify(body)})});
  const data = await response.json().catch(()=>({detail:"Resposta inválida do servidor."}));
  if(response.status===401 && refresh && retry && !/\/auth\/(token|refresh|logout)\//.test(url.pathname)) {
    if(!refreshPromise) refreshPromise=api("/api/v1/auth/refresh/","POST",{refresh},false).then(token=>{access=token.access;refresh=token.refresh||refresh;persistAuth();}).finally(()=>{refreshPromise=null;});
    await refreshPromise; return api(path,method,body,false);
  }
  if(!response.ok) {const error=Error(data.detail || JSON.stringify(data)); error.status=response.status; throw error;}
  return data;
}
async function all(path) {
  let result=[], next=path;
  while(next){ const page=await api(next); if(Array.isArray(page)) return page; result.push(...(page.results||[])); next=page.next; }
  return result;
}
const service = suffix => "/api/v1/service/"+branch+"/"+suffix;
const catalog = suffix => "/api/v1/catalog/"+branch+"/"+suffix;
const rolesFor = branchId => (identity?.memberships||[]).filter(item=>item.branch===branchId).map(item=>item.role);
const canUseStation = branchId => rolesFor(branchId).some(role=>station.roles.includes(role));
function configureStation(){
  $("station-label").textContent=station.label;$("station-title").textContent=station.title;$("station-description").textContent=station.description;
  const hideSales=station.mode&&station.mode!=="orders";$("sale-tools").hidden=hideSales;$("sale-area").hidden=hideSales;
}
async function enterWorkspace(){
  const [branches,me]=await Promise.all([all("/api/v1/branches/"),api("/api/v1/auth/me/")]);identity=me;
  const permitted=branches.filter(item=>canUseStation(item.id));selectItems($("branch"),permitted,"Selecione",b=>b.company.name+" / "+b.name);
  $("login").hidden=true;$("workspace").hidden=false;$("logout").hidden=false;
  if(!permitted.length){$("access-note").textContent="Seu usuário não possui permissão para esta estação.";$("access-note").hidden=false;}
  const remembered=sessionStorage.getItem(branchStorageKey),selected=permitted.find(item=>item.id===remembered)||(permitted.length===1?permitted[0]:null);
  if(selected){$("branch").value=selected.id;await loadBranch();}
}
async function loadBranch() {
  const token=++generation; branch=$("branch").value; cart=[]; pending=null; categories=[]; products=[]; groups=[]; options=[]; tabs=[]; renderCart(); renderProducts(); msg("");
  if(branch)sessionStorage.setItem(branchStorageKey,branch);else sessionStorage.removeItem(branchStorageKey);
  $( "operations").hidden=!branch; $("ops-body").replaceChildren();
  if(!branch) return;
  if(!canUseStation(branch)){ $("operations").hidden=true;$("access-note").hidden=false;$("access-note").textContent="Esta credencial não possui acesso a esta estação nesta filial.";return; }
  $("access-note").hidden=true;
  const activeRoles=rolesFor(branch);document.querySelectorAll("#ops-nav button[data-mode]").forEach(button=>{const allowed=button.dataset.roles.split(",").some(role=>activeRoles.includes(role));button.hidden=!allowed||(station.mode&&button.dataset.mode!==station.mode);});
  busy=true; renderCart();
  try {
    const [cats,ps,gs,os,ts]=await Promise.all(["categories/","products/","option-groups/","options/"].map(x=>all(catalog(x))).concat(all(service("tabs/")).catch(e=>{if(e.status===403)return [];throw e;})));
    if(token!==generation) return;
    const active=cats.filter(x=>x.active); categories=active; const ids=new Set(active.map(x=>x.id));
    products=ps.filter(x=>x.active&&ids.has(x.category)); groups=gs.filter(x=>x.active); options=os.filter(x=>x.active); tabs=ts.filter(x=>x.status==="open");
    selectItems($("category"),active,"Todas",x=>x.name); selectItems($("tab"),tabs,"Sem comanda",x=>x.label||x.id.slice(0,8)); renderProducts();
    if(station.mode) await showOps(station.mode);
    clearInterval(kitchenTimer);if(station.mode==="kitchen")kitchenTimer=setInterval(()=>{if(!busy&&!opBusy&&branch)showOps("kitchen").catch(e=>opsMsg.textContent=e.message);},15000);
  } catch(e){ if(token===generation) msg(e.message); } finally { if(token===generation){busy=false;renderCart();} }
}
function renderProducts(){
 const q=$("search").value.toLocaleLowerCase("pt-BR"), c=$("category").value;
 const visible=products.filter(p=>(!c||p.category===c)&&p.name.toLocaleLowerCase("pt-BR").includes(q));
 $("product-count").textContent=visible.length+` ${visible.length===1?"item":"itens"}`;
 if(!visible.length){const empty=node("div","","empty"),copy=document.createElement("div");copy.append(node("strong",products.length?"Nenhum produto encontrado":"Catálogo vazio"),document.createTextNode(products.length?"Tente buscar outro nome ou categoria.":"Cadastre produtos para começar a vender."));empty.append(copy);$("products").replaceChildren(empty);return;}
 $("products").replaceChildren(...visible.map(p=>{
   const b=node("button","","product"); b.type="button"; b.disabled=!!pending||busy;
   const visual=node("div","","product-visual");if(p.image_url){const image=document.createElement("img");image.src=p.image_url;image.alt="";image.loading="lazy";visual.append(image);}else visual.append(node("span",p.name.charAt(0),"product-fallback"));
   const info=node("div","","product-info"),category=categories.find(item=>item.id===p.category);info.append(node("small",category?.name||"Produto"),node("strong",p.name));
   const footer=node("div","","product-footer");footer.append(node("span",money(p.price),"price"),withIcon(node("span","","add-product"),"plus"));b.append(visual,info,footer); b.onclick=()=>choose(p); return b;
 }));
}
function choose(p){
 if(pending||busy)return; selected=p; $("option-title").textContent=p.name; $("quantity").value="1"; $("note").value=""; $("option-error").textContent="";
 $("groups").replaceChildren(...groups.filter(g=>g.product===p.id).map(g=>{
   const fs=document.createElement("fieldset"); fs.dataset.group=g.id; fs.append(node("legend",g.name+" ("+g.min_choices+"–"+g.max_choices+")"));
   for(const o of options.filter(o=>o.group===g.id)){const l=document.createElement("label"), i=document.createElement("input"); i.type="checkbox"; i.value=o.id; l.append(i,document.createTextNode(o.name+" "+money(o.price_delta))); fs.append(l);}
   return fs;
 })); $("options").showModal();
}
$("options-form").onsubmit=e=>{
 e.preventDefault(); if(!selected||pending||busy)return; const ids=[];
 for(const fs of $("groups").querySelectorAll("fieldset")){const g=groups.find(x=>x.id===fs.dataset.group), chosen=[...fs.querySelectorAll("input:checked")].map(x=>x.value); if(chosen.length<g.min_choices||chosen.length>g.max_choices){$("option-error").textContent="Confira as opções de "+g.name;return;} ids.push(...chosen);}
 if(cart.length>=100){$("option-error").textContent="Limite de 100 itens.";return;}
 cart.push({product:selected.id,name:selected.name,quantity:$("quantity").value,options:ids,note:$("note").value,price:Number(selected.price)+ids.reduce((s,id)=>s+Number(options.find(o=>o.id===id).price_delta),0)});
 $("options").close();renderCart();
};
$("cancel").onclick=()=>$("options").close();
function renderCart(){
 $("cart-count").textContent=cart.length;
 if(!cart.length){const empty=node("div","","cart-empty"),bag=node("div","","bag");bag.append(icon("cart"));empty.append(bag,node("strong","Seu pedido está vazio"),document.createElement("br"),document.createTextNode("Selecione um produto para começar."));$("cart").replaceChildren(empty);}
 else $("cart").replaceChildren(...cart.map((item,i)=>{const row=node("div","","line cart-line"), b=node("button","Remover item"); b.disabled=!!pending||busy; b.onclick=()=>{cart.splice(i,1);renderCart();}; row.append(node("span",item.quantity+" × "+item.name,"item-name"),node("span",money(Number(item.quantity)*item.price),"item-price"),b);return row;}));
 $("total").textContent=money(cart.reduce((s,x)=>s+Math.round(Number(x.quantity)*x.price*100)/100,0));
 $("submit").disabled=busy||!branch||!cart.length; $("submit").replaceChildren(icon(pending?"refresh":"arrow"),document.createTextNode(pending?"Reenviar mesmo pedido":"Registrar pedido"));
 for(const id of ["branch","modality","tab","reload","logout"]) $(id).disabled=busy||!!pending;
 renderProducts();
}
$("login-form").onsubmit=async e=>{
 e.preventDefault(); if(busy)return; busy=true; msg(""); const form=e.currentTarget, button=form.querySelector("button");button.disabled=true;
 try{const credentials=Object.fromEntries(new FormData(form));const token=await api("/api/v1/auth/token/","POST",credentials,false);access=token.access;refresh=token.refresh;persistAuth();form.reset();await enterWorkspace();}
 catch(e){access=refresh="";persistAuth();msg(e.message);}finally{busy=false;button.disabled=false;renderCart();}
};
$("logout").onclick=async()=>{if(pending||busy)return;try{if(refresh)await api("/api/v1/auth/logout/","POST",{refresh},false);}catch{}access=refresh=branch="";persistAuth();sessionStorage.removeItem(branchStorageKey);identity=null;clearInterval(kitchenTimer);generation++;cart=[];products=[];groups=[];options=[];tabs=[];renderCart();$("workspace").hidden=true;$("operations").hidden=true;$("ops-body").replaceChildren();$("logout").hidden=true;$("login").hidden=false;msg("");};
$("branch").onchange=loadBranch;$("reload").onclick=()=>{if(!pending&&!busy&&(!cart.length||confirm("Limpar o carrinho e atualizar?")))loadBranch();};$("search").oninput=renderProducts;$("category").onchange=renderProducts;
$("submit").onclick=async()=>{
 if(busy||!cart.length)return; msg("");
 if(!pending){const modality=$("modality").value, tab_id=$("tab").value||null;if(modality==="table"&&!tabs.find(t=>t.id===tab_id&&t.table)){msg("Selecione uma comanda vinculada a uma mesa.");return;} pending={key:crypto.randomUUID(),channel:"cashier",modality,tab_id,items:cart.map(({product,quantity,options,note})=>({product,quantity,options,note}))};}
 busy=true;renderCart();
 try{const order=await api(service("orders/"),"POST",pending),print=action("Imprimir pedido",()=>printOrder(order),"print");print.onclick=()=>printOrder(order);$("receipt").replaceChildren(node("span","Pedido #"+order.id.slice(0,8)+" registrado • "+money(order.total)),print);cart=[];pending=null;}
 catch(e){msg("Não foi possível confirmar o pedido. Reenvie com a mesma chave para evitar duplicidade. "+e.message);}
 finally{busy=false;renderCart();}
};
$("reload").textContent="Atualizar";withIcon($("reload"),"refresh");const searchIcon=icon("search");searchIcon.classList.add("search-icon");document.querySelector(".search-wrap").prepend(searchIcon);configureStation();renderCart();

const ops = $("ops-body"), opsMsg = $("ops-message");
let opMode="orders", opBusy=false, retryAction=null;
function field(name,type="text",value=""){const label=node("label",name), input=document.createElement("input");input.type=type;input.value=value;input.required=true;if(type==="number"){input.step="0.01";input.min="0";} label.append(input);return {label,input};}
function pick(name,items,caption){const label=node("label",name), input=document.createElement("select");input.required=true;selectItems(input,items,caption||"Selecione",x=>x.name);label.append(input);return {label,input};}
function action(label,fn,iconName){const b=node("button",label,"btn");b.type="button";if(iconName)withIcon(b,iconName);b.onclick=()=>execute(fn);return b;}
async function execute(fn){if(opBusy||busy||pending||!branch)return;opBusy=true;busy=true;renderCart();opsMsg.textContent="";try{await fn();}catch(e){opsMsg.textContent=e.message;}finally{opBusy=false;busy=false;renderCart();}}
function form(fields,label,fn){const f=document.createElement("form");for(const x of fields)f.append(x.label);const b=withIcon(node("button",label,"btn btn-primary"),"plus");f.append(b);f.onsubmit=e=>{e.preventDefault();execute(async()=>{await fn();});};return f;}
function stableKey(path,body){const signature=JSON.stringify([branch,path,body]);if(retryAction&&retryAction.signature!==signature)throw Error("Existe uma operação não confirmada. Reenvie os mesmos dados antes de iniciar outra.");if(!retryAction)retryAction={signature,key:crypto.randomUUID()};return retryAction.key;}
async function keyed(path,body){const key=stableKey(path,body);try{const result=await api(service(path),"POST",{...body,key});retryAction=null;return result;}catch(e){if(e.status>=400&&e.status<500&&e.status!==401&&e.status!==408&&e.status!==429)retryAction=null;throw e;}}
function row(...children){const el=node("div","","line");el.append(...children);return el;}
function describe(o){return o.label||o.name||o.id.slice(0,8);}
const modalityLabels={table:"Mesa",pickup:"Retirada",delivery:"Entrega",takeaway:"Para levar"};
function buildTicket(order){
 const ticket=node("article","","kitchen-ticket thermal-ticket"),brand=node("div","","ticket-brand"),logo=document.createElement("img"),heading=document.createElement("div");logo.src="/pdv/logo-tucano-dev.png";logo.alt="";heading.append(node("strong",order.company_name||"Tucano Delivery"),node("span",order.branch_name||""));brand.append(logo,heading);
 const header=node("div","","thermal-heading");header.append(node("strong","PEDIDO DE PRODUÇÃO"),node("span","#"+order.id.slice(0,8).toUpperCase()));ticket.append(brand,node("div","","ticket-divider"),header);
 const meta=node("div","","thermal-meta");meta.append(node("span",new Date(order.created_at).toLocaleString("pt-BR")),node("span",modalityLabels[order.modality]||order.modality));if(order.table_name)meta.append(node("strong",order.table_name+(order.account_label?" • "+order.account_label:"")));ticket.append(meta,node("div","","ticket-divider dashed"));
 const items=node("div","","thermal-items");for(const item of order.items){const line=node("div","","thermal-item"),main=node("div",item.quantity+" × "+item.product_name,"thermal-item-main");line.append(main,node("strong",money(Number(item.quantity)*Number(item.unit_price))));for(const option of item.options_snapshot||[])line.append(node("small","+ "+option.name));if(item.note)line.append(node("em","OBS: "+item.note));items.append(line);}ticket.append(items,node("div","","ticket-divider dashed"));
 const total=node("div","","thermal-total");total.append(node("span","TOTAL"),node("strong",money(order.total)));ticket.append(total,node("p","Confira os itens antes de iniciar o preparo.","thermal-footer"));return ticket;
}
function printTicket(ticket,removeAfter=false){ticket.classList.add("printing");const cleanup=()=>{ticket.classList.remove("printing");if(removeAfter)ticket.remove();};window.addEventListener("afterprint",cleanup,{once:true});window.print();setTimeout(cleanup,1500);}
function printOrder(order){const ticket=buildTicket(order);document.body.append(ticket);printTicket(ticket,true);}
async function refreshTabs(){tabs=(await all(service("tabs/"))).filter(t=>t.status==="open");const current=$("tab").value;selectItems($("tab"),tabs,"Sem comanda",describe);if(tabs.some(t=>t.id===current))$("tab").value=current;}
async function showOps(mode){opMode=mode;document.querySelectorAll("#ops-nav button").forEach(button=>button.classList.toggle("active",button.dataset.mode===mode));ops.replaceChildren();const path=service;const heading=node("h2",({orders:"Pedidos e comandas",kitchen:"Cozinha",cash:"Caixa",admin:"Catálogo e terminais"})[mode]);ops.append(heading);
 if(mode==="orders"){
  const [tables,orders]=await Promise.all([all(path("tables/")),all(path("orders/"))]);await refreshTabs();
  const table=pick("Mesa",tables.filter(x=>x.active).map(x=>({id:x.id,name:x.name})),"Sem mesa");table.input.required=false;const label=field("Identificação da comanda");label.input.required=false;
  ops.append(form([table,label],"Abrir comanda",async()=>{const tab=await api(path("tabs/"),"POST",{table_id:table.input.value||null,label:label.input.value});await refreshTabs();$("tab").value=tab.id;await showOps(mode);}));
  for(const t of tabs){ops.append(row(node("span","Comanda "+describe(t)),action("Pagar / fechar",()=>paymentPanel("tab",t.id))));}
  for(const o of orders){const buttons=[];if(o.production_status==="ready")buttons.push(action("Concluir",async()=>{await api(path("orders/"+o.id+"/complete/"),"POST",{});await showOps(mode);}));if(!o.tab&&o.production_status!=="cancelled")buttons.push(action("Pagamento",()=>paymentPanel("order",o.id)));ops.append(row(node("span",o.id.slice(0,8)+" • "+o.production_status+" • "+money(o.total)),...buttons));}
 }
 if(mode==="kitchen"){const queue=await all(path("production/"));if(!queue.length)ops.append(node("p","Nenhum pedido aguardando preparo."));for(const o of queue){const ticket=buildTicket(o),buttons=node("div","","ticket-actions"),print=action("Imprimir",()=>printTicket(ticket),"print");print.onclick=()=>printTicket(ticket);buttons.append(print);const next={pending:"preparing",preparing:"ready"}[o.production_status];if(next)buttons.append(action(next==="ready"?"Marcar pronto":"Iniciar preparo",async()=>{await api(path("production/"+o.id+"/"),"PATCH",{production_status:next});await showOps(mode);},next==="ready"?"plus":"kitchen"));ticket.append(buttons);ops.append(ticket);}}
 if(mode==="cash"){const [terminals,sessions]=await Promise.all([all(path("cash/terminals/")),all(path("cash/sessions/"))]);const terminal=pick("Terminal",terminals.filter(t=>t.active));const amount=field("Saldo inicial","number","0");ops.append(form([terminal,amount],"Abrir caixa",async()=>{await api(path("cash/sessions/"),"POST",{terminal_id:terminal.input.value,opening_amount:amount.input.value});await showOps(mode);}));
 for(const s of sessions){const summary=action("Conferir",()=>cashPanel(s.id));ops.append(row(node("span",(terminals.find(t=>t.id===s.terminal)?.name||s.id.slice(0,8))+" • "+(s.closed_at?"Fechado":"Aberto")),summary));}}
 if(mode==="admin"){const cats=await all(catalog("categories/"));const name=field("Categoria");ops.append(form([name],"Criar categoria",async()=>{await api(catalog("categories/"),"POST",{name:name.input.value,active:true});await showOps(mode);}));
 const cat=pick("Categoria",cats.filter(x=>x.active)), product=field("Produto"), price=field("Preço","number","0"),imageUrl=field("URL da imagem");imageUrl.input.required=false;imageUrl.input.type="url";ops.append(form([cat,product,price,imageUrl],"Criar produto",async()=>{await api(catalog("products/"),"POST",{category:cat.input.value,name:product.input.value,price:price.input.value,image_url:imageUrl.input.value,active:true});await showOps(mode);}));
 const terminal=field("Nome do terminal"), table=field("Nome da mesa");ops.append(form([terminal],"Criar terminal",async()=>{await api(path("cash/terminals/"),"POST",{name:terminal.input.value});await showOps(mode);}),form([table],"Criar mesa",async()=>{await api(path("tables/"),"POST",{name:table.input.value});await showOps(mode);}));
 }
}
async function paymentPanel(type,id){const b=await api(service("finance/"+type+"/"+id+"/balance/"));const sessions=await all(service("cash/sessions/?state=open"));ops.replaceChildren(node("h2","Pagamento"),node("p","Total "+money(b.total)+" • Pago "+money(b.paid)+" • Saldo "+money(b.balance)));const session=pick("Caixa",sessions.map(s=>({id:s.id,name:s.id.slice(0,8)}))),method=pick("Forma",[{id:"cash",name:"Dinheiro"},{id:"pix",name:"Pix"},{id:"credit",name:"Crédito"},{id:"debit",name:"Débito"},{id:"other",name:"Outro"}]),amount=field("Valor","number",b.balance);amount.input.min="0.01";if(Number(b.balance)>0)ops.append(form([session,method,amount],"Registrar pagamento recebido",async()=>{await keyed("payments/",{[type+"_id"]:id,cash_session_id:session.input.value,method:method.input.value,amount:amount.input.value});await paymentPanel(type,id);}));
 if(type==="tab"&&Number(b.balance)===0)ops.append(action("Fechar comanda",async()=>{await api(service("tabs/"+id+"/close/"),"POST",{});await showOps("orders");}));}
async function cashPanel(id){const path="cash/sessions/"+id+"/", s=await api(service(path+"summary/"));ops.replaceChildren(node("h2","Conferência"),node("p","Dinheiro esperado: "+money(s.expected_cash)),node("p","Diferença: "+(s.difference===null?"—":money(s.difference))));for(const [k,v] of Object.entries(s.received_by_method))ops.append(node("p",k+": "+money(v)));for(const [k,v] of Object.entries(s.movements_by_kind))ops.append(node("p",k+": "+money(v)));if(s.session.closed_at)return;
 const kind=pick("Movimento",[{id:"supply",name:"Suprimento"},{id:"withdrawal",name:"Sangria"}]),amount=field("Valor","number"),reason=field("Justificativa");amount.input.min="0.01";ops.append(form([kind,amount,reason],"Registrar movimento",async()=>{await keyed(path+"movements/",{kind:kind.input.value,amount:amount.input.value,reason:reason.input.value});await cashPanel(id);}));
 const counted=field("Dinheiro contado","number");ops.append(form([counted],"Fechar caixa",async()=>{await api(service(path+"close/"),"POST",{counted_amount:counted.input.value});await cashPanel(id);}));}
for(const [id,label,roles] of [["orders","Pedidos","owner,manager,attendant,cashier"],["kitchen","Cozinha","owner,manager,kitchen"],["cash","Caixa","owner,manager,cashier"],["admin","Cadastros","owner,manager"]]){const button=action(label,()=>showOps(id),id);button.dataset.mode=id;button.dataset.roles=roles;$("ops-nav").append(button);}
$("ops-nav").append(action("Atualizar",()=>showOps(opMode),"refresh"));
(async()=>{if(!restoreAuth())return;busy=true;try{await enterWorkspace();}catch{access=refresh="";persistAuth();msg("Sua sessão expirou. Entre novamente.");}finally{busy=false;renderCart();}})();
