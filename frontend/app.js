const $ = id => document.getElementById(id);
const money = n => Number(n).toLocaleString("pt-BR", {style:"currency", currency:"BRL"});
let access = "", refresh = "", branch = "", products = [], groups = [], options = [], tabs = [], cart = [], selected = null, pending = null, busy = false;
let generation = 0;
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
    const token = await api("/api/v1/auth/refresh/","POST",{refresh},false);
    access=token.access; refresh=token.refresh || refresh; return api(path,method,body,false);
  }
  if(!response.ok) throw Error(data.detail || JSON.stringify(data));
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
  if(!branch) return;
  busy=true; renderCart();
  try {
    const [cats,ps,gs,os,ts]=await Promise.all(["categories/","products/","option-groups/","options/"].map(x=>all(catalog(x))).concat(all(service("tabs/"))));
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
$("logout").onclick=async()=>{if(pending||busy)return;try{if(refresh)await api("/api/v1/auth/logout/","POST",{refresh},false);}catch{}access=refresh=branch="";generation++;cart=[];products=[];groups=[];options=[];tabs=[];renderCart();$("workspace").hidden=true;$("logout").hidden=true;$("login").hidden=false;msg("");};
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
