const $ = id => document.getElementById(id);
const money = n => Number(n).toLocaleString("pt-BR", {style:"currency", currency:"BRL"});
let access = "", refresh = "", branch = "", products = [], groups = [], options = [], tabs = [], cart = [], selected = null, pending = null, busy = false;
let generation = 0, refreshPromise = null;
const msg = text => $("message").textContent = text || "";
function node(tag, text, cls) { const el = document.createElement(tag); el.textContent = text; if(cls) el.className = cls; return el; }
function selectItems(el, items, placeholder, label) {
  el.replaceChildren(new Option(placeholder,""), ...items.map(x => new Option(label(x),x.id)));
}
async function api(path, method="GET", body, retry=true) {
  const url = new URL(path, location.origin);
  if(url.origin !== location.origin || !url.pathname.startsWith("/api/v1/")) throw Error("Endereço de API inválido.");
  const response = await fetch(url, {method, headers:{"Content-Type":"application/json", ...(access ? {Authorization:"Bearer "+access}: {})}, ...(body===undefined?{}:{body:JSON.stringify(body)})});
  const data = await response.json().catch(()=>({detail:"Resposta inválida do servidor."}));
  if(response.status===401 && refresh && retry && !url.pathname.includes("/auth/")) {
    if(!refreshPromise) refreshPromise=api("/api/v1/auth/refresh/","POST",{refresh},false).then(token=>{access=token.access;refresh=token.refresh||refresh;}).finally(()=>{refreshPromise=null;});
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
async function loadBranch() {
  const token=++generation; branch=$("branch").value; cart=[]; pending=null; products=[]; groups=[]; options=[]; tabs=[]; renderCart(); renderProducts(); msg("");
  $( "operations").hidden=!branch; $("ops-body").replaceChildren();
  if(!branch) return;
  busy=true; renderCart();
  try {
    const [cats,ps,gs,os,ts]=await Promise.all(["categories/","products/","option-groups/","options/"].map(x=>all(catalog(x))).concat(all(service("tabs/")).catch(e=>{if(e.status===403)return [];throw e;})));
    if(token!==generation) return;
    const active=cats.filter(x=>x.active); const ids=new Set(active.map(x=>x.id));
    products=ps.filter(x=>x.active&&ids.has(x.category)); groups=gs.filter(x=>x.active); options=os.filter(x=>x.active); tabs=ts.filter(x=>x.status==="open");
    selectItems($("category"),active,"Todas",x=>x.name); selectItems($("tab"),tabs,"Sem comanda",x=>x.label||x.id.slice(0,8)); renderProducts();
  } catch(e){ if(token===generation) msg(e.message); } finally { if(token===generation){busy=false;renderCart();} }
}
function renderProducts(){
 const q=$("search").value.toLocaleLowerCase("pt-BR"), c=$("category").value;
 $("products").replaceChildren(...products.filter(p=>(!c||p.category===c)&&p.name.toLocaleLowerCase("pt-BR").includes(q)).map(p=>{
   const b=node("button","","product"); b.type="button"; b.disabled=!!pending||busy; b.append(node("strong",p.name),node("span",money(p.price),"price")); b.onclick=()=>choose(p); return b;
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
 $("cart").replaceChildren(...cart.map((item,i)=>{const row=node("div","","line"), b=node("button","Remover"); b.disabled=!!pending||busy; b.onclick=()=>{cart.splice(i,1);renderCart();}; row.append(node("span",item.quantity+" × "+item.name),node("span",money(Number(item.quantity)*item.price)),b);return row;}));
 $("total").textContent=money(cart.reduce((s,x)=>s+Math.round(Number(x.quantity)*x.price*100)/100,0));
 $("submit").disabled=busy||!branch||!cart.length; $("submit").textContent=pending?"Reenviar mesmo pedido":"Registrar pedido";
 for(const id of ["branch","modality","tab","reload","logout"]) $(id).disabled=busy||!!pending;
 renderProducts();
}
$("login-form").onsubmit=async e=>{
 e.preventDefault(); if(busy)return; busy=true; msg(""); const form=e.currentTarget, button=form.querySelector("button");button.disabled=true;
 try{const credentials=Object.fromEntries(new FormData(form));const token=await api("/api/v1/auth/token/","POST",credentials,false); access=token.access;refresh=token.refresh;form.reset();const branches=await all("/api/v1/branches/");selectItems($("branch"),branches,"Selecione",b=>b.company.name+" / "+b.name);$("login").hidden=true;$("workspace").hidden=false;$("logout").hidden=false;if(branches.length===1){$("branch").value=branches[0].id;await loadBranch();}}
 catch(e){access=refresh="";msg(e.message);}finally{busy=false;button.disabled=false;renderCart();}
};
$("logout").onclick=async()=>{if(pending||busy)return;try{if(refresh)await api("/api/v1/auth/logout/","POST",{refresh},false);}catch{}access=refresh=branch="";generation++;cart=[];products=[];groups=[];options=[];tabs=[];renderCart();$("workspace").hidden=true;$("operations").hidden=true;$("ops-body").replaceChildren();$("logout").hidden=true;$("login").hidden=false;msg("");};
$("branch").onchange=loadBranch;$("reload").onclick=()=>{if(!pending&&!busy&&(!cart.length||confirm("Limpar o carrinho e atualizar?")))loadBranch();};$("search").oninput=renderProducts;$("category").onchange=renderProducts;
$("submit").onclick=async()=>{
 if(busy||!cart.length)return; msg("");
 if(!pending){const modality=$("modality").value, tab_id=$("tab").value||null;if(modality==="table"&&!tabs.find(t=>t.id===tab_id&&t.table)){msg("Selecione uma comanda vinculada a uma mesa.");return;} pending={key:crypto.randomUUID(),channel:"cashier",modality,tab_id,items:cart.map(({product,quantity,options,note})=>({product,quantity,options,note}))};}
 busy=true;renderCart();
 try{const order=await api(service("orders/"),"POST",pending);$("receipt").textContent="Pedido registrado: "+order.id+" • "+money(order.total);cart=[];pending=null;}
 catch(e){msg("Não foi possível confirmar o pedido. Reenvie com a mesma chave para evitar duplicidade. "+e.message);}
 finally{busy=false;renderCart();}
};
renderCart();

const ops = $("ops-body"), opsMsg = $("ops-message");
let opMode="orders", opBusy=false, retryAction=null;
function field(name,type="text",value=""){const label=node("label",name), input=document.createElement("input");input.type=type;input.value=value;input.required=true;if(type==="number"){input.step="0.01";input.min="0";} label.append(input);return {label,input};}
function pick(name,items,caption){const label=node("label",name), input=document.createElement("select");input.required=true;selectItems(input,items,caption||"Selecione",x=>x.name);label.append(input);return {label,input};}
function action(label,fn){const b=node("button",label);b.type="button";b.onclick=()=>execute(fn);return b;}
async function execute(fn){if(opBusy||busy||pending||!branch)return;opBusy=true;busy=true;renderCart();opsMsg.textContent="";try{await fn();}catch(e){opsMsg.textContent=e.message;}finally{opBusy=false;busy=false;renderCart();}}
function form(fields,label,fn){const f=document.createElement("form");for(const x of fields)f.append(x.label);const b=node("button",label,"primary");f.append(b);f.onsubmit=e=>{e.preventDefault();execute(async()=>{await fn();});};return f;}
function stableKey(path,body){const signature=JSON.stringify([branch,path,body]);if(retryAction&&retryAction.signature!==signature)throw Error("Existe uma operação não confirmada. Reenvie os mesmos dados antes de iniciar outra.");if(!retryAction)retryAction={signature,key:crypto.randomUUID()};return retryAction.key;}
async function keyed(path,body){const key=stableKey(path,body);try{const result=await api(service(path),"POST",{...body,key});retryAction=null;return result;}catch(e){if(e.status>=400&&e.status<500&&e.status!==401&&e.status!==408&&e.status!==429)retryAction=null;throw e;}}
function row(...children){const el=node("div","","line");el.append(...children);return el;}
function describe(o){return o.label||o.name||o.id.slice(0,8);}
async function refreshTabs(){tabs=(await all(service("tabs/"))).filter(t=>t.status==="open");const current=$("tab").value;selectItems($("tab"),tabs,"Sem comanda",describe);if(tabs.some(t=>t.id===current))$("tab").value=current;}
async function showOps(mode){opMode=mode;ops.replaceChildren();const path=service;const heading=node("h2",({orders:"Pedidos e comandas",kitchen:"Cozinha",cash:"Caixa",admin:"Catálogo e terminais"})[mode]);ops.append(heading);
 if(mode==="orders"){
  const [tables,orders]=await Promise.all([all(path("tables/")),all(path("orders/"))]);await refreshTabs();
  const table=pick("Mesa",tables.filter(x=>x.active).map(x=>({id:x.id,name:x.name})),"Sem mesa");table.input.required=false;const label=field("Identificação da comanda");label.input.required=false;
  ops.append(form([table,label],"Abrir comanda",async()=>{const tab=await api(path("tabs/"),"POST",{table_id:table.input.value||null,label:label.input.value});await refreshTabs();$("tab").value=tab.id;await showOps(mode);}));
  for(const t of tabs){ops.append(row(node("span","Comanda "+describe(t)),action("Pagar / fechar",()=>paymentPanel("tab",t.id))));}
  for(const o of orders){const buttons=[];if(o.production_status==="ready")buttons.push(action("Concluir",async()=>{await api(path("orders/"+o.id+"/complete/"),"POST",{});await showOps(mode);}));if(!o.tab&&o.production_status!=="cancelled")buttons.push(action("Pagamento",()=>paymentPanel("order",o.id)));ops.append(row(node("span",o.id.slice(0,8)+" • "+o.production_status+" • "+money(o.total)),...buttons));}
 }
 if(mode==="kitchen"){const queue=await all(path("production/"));for(const o of queue){const details=node("div",o.id.slice(0,8)+" • "+o.production_status);for(const item of o.items)details.append(node("p",item.quantity+" × "+item.product_name+" "+(item.note||"")+" "+(item.options_snapshot||[]).map(x=>x.name).join(", ")));const next={pending:"preparing",preparing:"ready"}[o.production_status];ops.append(row(details,...(next?[action(next==="ready"?"Marcar pronto":"Iniciar preparo",async()=>{await api(path("production/"+o.id+"/"),"PATCH",{production_status:next});await showOps(mode);})]:[])));}}
 if(mode==="cash"){const [terminals,sessions]=await Promise.all([all(path("cash/terminals/")),all(path("cash/sessions/"))]);const terminal=pick("Terminal",terminals.filter(t=>t.active));const amount=field("Saldo inicial","number","0");ops.append(form([terminal,amount],"Abrir caixa",async()=>{await api(path("cash/sessions/"),"POST",{terminal_id:terminal.input.value,opening_amount:amount.input.value});await showOps(mode);}));
 for(const s of sessions){const summary=action("Conferir",()=>cashPanel(s.id));ops.append(row(node("span",(terminals.find(t=>t.id===s.terminal)?.name||s.id.slice(0,8))+" • "+(s.closed_at?"Fechado":"Aberto")),summary));}}
 if(mode==="admin"){const cats=await all(catalog("categories/"));const name=field("Categoria");ops.append(form([name],"Criar categoria",async()=>{await api(catalog("categories/"),"POST",{name:name.input.value,active:true});await showOps(mode);}));
 const cat=pick("Categoria",cats.filter(x=>x.active)), product=field("Produto"), price=field("Preço","number","0");ops.append(form([cat,product,price],"Criar produto",async()=>{await api(catalog("products/"),"POST",{category:cat.input.value,name:product.input.value,price:price.input.value,active:true});await showOps(mode);}));
 const terminal=field("Nome do terminal"), table=field("Nome da mesa");ops.append(form([terminal],"Criar terminal",async()=>{await api(path("cash/terminals/"),"POST",{name:terminal.input.value});await showOps(mode);}),form([table],"Criar mesa",async()=>{await api(path("tables/"),"POST",{name:table.input.value});await showOps(mode);}));
 }
}
async function paymentPanel(type,id){const b=await api(service("finance/"+type+"/"+id+"/balance/"));const sessions=await all(service("cash/sessions/?state=open"));ops.replaceChildren(node("h2","Pagamento"),node("p","Total "+money(b.total)+" • Pago "+money(b.paid)+" • Saldo "+money(b.balance)));const session=pick("Caixa",sessions.map(s=>({id:s.id,name:s.id.slice(0,8)}))),method=pick("Forma",[{id:"cash",name:"Dinheiro"},{id:"pix",name:"Pix"},{id:"credit",name:"Crédito"},{id:"debit",name:"Débito"},{id:"other",name:"Outro"}]),amount=field("Valor","number",b.balance);amount.input.min="0.01";if(Number(b.balance)>0)ops.append(form([session,method,amount],"Registrar pagamento recebido",async()=>{await keyed("payments/",{[type+"_id"]:id,cash_session_id:session.input.value,method:method.input.value,amount:amount.input.value});await paymentPanel(type,id);}));
 if(type==="tab"&&Number(b.balance)===0)ops.append(action("Fechar comanda",async()=>{await api(service("tabs/"+id+"/close/"),"POST",{});await showOps("orders");}));}
async function cashPanel(id){const path="cash/sessions/"+id+"/", s=await api(service(path+"summary/"));ops.replaceChildren(node("h2","Conferência"),node("p","Dinheiro esperado: "+money(s.expected_cash)),node("p","Diferença: "+(s.difference===null?"—":money(s.difference))));for(const [k,v] of Object.entries(s.received_by_method))ops.append(node("p",k+": "+money(v)));for(const [k,v] of Object.entries(s.movements_by_kind))ops.append(node("p",k+": "+money(v)));if(s.session.closed_at)return;
 const kind=pick("Movimento",[{id:"supply",name:"Suprimento"},{id:"withdrawal",name:"Sangria"}]),amount=field("Valor","number"),reason=field("Justificativa");amount.input.min="0.01";ops.append(form([kind,amount,reason],"Registrar movimento",async()=>{await keyed(path+"movements/",{kind:kind.input.value,amount:amount.input.value,reason:reason.input.value});await cashPanel(id);}));
 const counted=field("Dinheiro contado","number");ops.append(form([counted],"Fechar caixa",async()=>{await api(service(path+"close/"),"POST",{counted_amount:counted.input.value});await cashPanel(id);}));}
for(const [id,label] of [["orders","Pedidos e comandas"],["kitchen","Cozinha"],["cash","Caixa"],["admin","Cadastro"]])$("ops-nav").append(action(label,()=>showOps(id)));
$("ops-nav").append(action("Atualizar",()=>showOps(opMode)));
