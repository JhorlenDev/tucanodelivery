import {icon, withIcon} from "./ui.js";
import {money,formatQuantity,newRequestKey,modalityLabels,channelLabels,orderNumber,elapsedTime,orderDisplayStatus,choiceRule} from "./domain.js";
import {stations} from "./stations.js";
import {showActionSuccess} from "./feedback.js";
import {printOrder as printOrderBase} from "./printing.js";
import {createApiClient} from "./api.js";
import {createAuthStore} from "./auth.js";
import {node,selectItems} from "./dom.js";
import {field,pick,describe,orderDate,orderDetailsRow} from "./station-helpers.js";
import {createMobileMenu} from "./mobile-menu.js";
import {installPullToRefresh} from "./pull-to-refresh.js";
import {renderCashOperations} from "./operations/cash.js";
import {renderAdminOperations} from "./operations/admin.js";
import {renderOrdersOperations} from "./operations/orders.js";
import {renderKitchenOperations} from "./operations/kitchen.js";
import {renderProductOptions} from "./operations/product-options.js";
import {buildOrderTicket} from "./order-ticket.js";
import {createPaymentPanels} from "./operations/payments.js";
import {renderReportOperations} from "./operations/report.js";
import {categoryIcon} from "./category-icons.js";
const $ = id => document.getElementById(id);
let access = "", refresh = "", branch = "", branchesInfo = [], categories = [], products = [], groups = [], options = [], tabs = [], tables = [], cart = [], selected = null, pending = null, busy = false;
let generation = 0, refreshPromise = null, identity = null, kitchenTimer = null, kitchenFilter = "pending", kitchenModalityFilter = "", kitchenPolling = false, opsSequence = 0;
const todayValue=()=>{const now=new Date();return `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,"0")}-${String(now.getDate()).padStart(2,"0")}`;};
let kitchenCompletionDate=todayValue();
// Vazio significa "hoje", para o relatório acompanhar a virada do dia.
let reportDate="";
const authStorageKey="tucano.pdv.auth";
const branchStorageKey="tucano.pdv.branch";
const authStore=createAuthStore(authStorageKey);
function persistAuth(){authStore.persist(access,refresh);}
function restoreAuth(){const saved=authStore.restore();if(!saved)return false;access=saved.access;refresh=saved.refresh;return true;}
const stationKey=location.pathname.split("/").filter(Boolean)[0]||"pdv";
const station=stations[stationKey]||stations.pdv;
// Na tela completa (/pdv/) só a área escolhida no menu aparece; a venda é uma delas.
const fullStation=!station.mode,sellRoles=["owner","manager","attendant","cashier"];
function showView(view){
 if(!fullStation)return;
 const selling=view==="sale";
 $("sale-tools").hidden=$("sale-area").hidden=!selling;
 $("operations").hidden=selling;
 document.querySelector(".workspace-head>div").hidden=!selling;
 if(refreshButton)refreshButton.hidden=selling;
 document.body.classList.toggle("kitchen-view",view==="kitchen");
 document.querySelectorAll("#ops-nav button[data-mode]").forEach(button=>button.classList.toggle("active",button.dataset.mode===view));
 msg("");
}
const msg = text => $("message").textContent = text || "";
const {api,all}=createApiClient({getAccess:()=>access,getRefresh:()=>refresh,setTokens:token=>{access=token.access;refresh=token.refresh||refresh;},persistAuth});
const service = suffix => "/api/v1/service/"+branch+"/"+suffix;
const catalog = suffix => "/api/v1/catalog/"+branch+"/"+suffix;
const rolesFor = branchId => (identity?.memberships||[]).filter(item=>item.branch===branchId).map(item=>item.role);
const canUseStation = branchId => rolesFor(branchId).some(role=>station.roles.includes(role));
function renderStoreContext(){const store=branchesInfo.find(item=>item.id===branch);if($("store-name")){$("store-name").textContent=store?.company.name||"Selecione uma filial";$("store-branch").textContent=store?.city||"";}}
function configureStation(){
  $("station-label").textContent=station.label;$("station-title").textContent=station.title;$("station-description").textContent=station.description;
  const hideSales=station.mode&&station.mode!=="orders";$("sale-tools").hidden=hideSales;$("sale-area").hidden=hideSales;
}
async function enterWorkspace(){
  const [branches,me]=await Promise.all([all("/api/v1/branches/"),api("/api/v1/auth/me/")]);identity=me;
  const operator=$("operator-name");if(operator){operator.textContent=me.display_name||me.username;operator.title="Operador conectado: "+operator.textContent;}$("cart-label").textContent="Atendimento: "+(me.display_name||me.username);
  const permitted=branches.filter(item=>canUseStation(item.id));branchesInfo=permitted;selectItems($("branch"),permitted,"Selecione",b=>b.company.name+" / "+b.name);
  $("login").hidden=true;$("workspace").hidden=false;$("logout").hidden=false;
  if($("menu-trigger"))$("menu-trigger").hidden=false;
  if(!permitted.length){$("access-note").textContent="Seu usuário não possui permissão para esta estação.";$("access-note").hidden=false;}
  const remembered=sessionStorage.getItem(branchStorageKey),selected=permitted.find(item=>item.id===remembered)||(permitted.length===1?permitted[0]:null);
  if(selected){$("branch").value=selected.id;await loadBranch();}
}
async function loadBranch() {
  const token=++generation; branch=$("branch").value; cart=[]; pending=null; categories=[]; products=[]; groups=[]; options=[]; tabs=[]; tables=[];if(stationKey==="cozinha")kitchenFilter="pending"; renderCart(); renderProducts(); msg("");
  renderStoreContext();
  if(branch)sessionStorage.setItem(branchStorageKey,branch);else sessionStorage.removeItem(branchStorageKey);
  $( "operations").hidden=!branch; $("ops-body").replaceChildren(); opMode="sale"; showView("sale");
  if(!branch) return;
  if(!canUseStation(branch)){ $("operations").hidden=true;$("access-note").hidden=false;$("access-note").textContent="Esta credencial não possui acesso a esta estação nesta filial.";return; }
  $("access-note").hidden=true;
  const activeRoles=rolesFor(branch),sells=activeRoles.some(role=>sellRoles.includes(role));if(!sells)showView("kitchen");document.querySelectorAll("#ops-nav button[data-mode]").forEach(button=>{const allowed=button.dataset.roles.split(",").some(role=>activeRoles.includes(role));const stationModes=stationKey==="caixa"?["cash","orders"]:stationKey==="gestao"?["admin","report"]:station.mode?[station.mode]:null;button.hidden=!allowed||(stationModes&&!stationModes.includes(button.dataset.mode));});
  busy=true; renderCart();
  try {
    const [cats,ps,gs,os,ts,tableList]=await Promise.all(["categories/","products/","option-groups/","options/"].map(x=>all(catalog(x))).concat(all(service("tabs/?status=open")).catch(e=>{if(e.status===403)return [];throw e;}),all(service("tables/"))));
    if(token!==generation) return;
    const active=cats.filter(x=>x.active); categories=active; const ids=new Set(active.map(x=>x.id));
    products=ps.filter(x=>x.active&&ids.has(x.category)); groups=gs.filter(x=>x.active); options=os.filter(x=>x.active); tabs=ts.filter(x=>x.status==="open");tables=tableList.filter(x=>x.active);
    selectItems($("category"),active,"Todas",x=>x.name); selectItems($("tab"),tabs,"Sem comanda",x=>x.label||x.id.slice(0,8)); renderProducts();
    if(station.mode) await showOps(station.mode);else if(!sells) await showOps("kitchen");updateTableChoices();
    clearInterval(kitchenTimer);if(station.mode==="kitchen")kitchenTimer=setInterval(()=>{
      // Um botão tocado continua focado e não pode parar a fila: só pausa quem está preenchendo um campo ou navegando pelo teclado.
      const editing=ops.contains(document.activeElement)&&document.activeElement.matches("input,select,textarea,:focus-visible");
      if(!editing&&!kitchenPolling&&!busy&&!opBusy&&!$("operations").classList.contains("kitchen-refreshing")&&branch&&opMode==="kitchen"&&document.visibilityState==="visible"&&!document.querySelector("dialog[open]")){kitchenPolling=true;showOps("kitchen").catch(e=>opsMsg.textContent=e.message).finally(()=>{kitchenPolling=false;});}
    },5000);
  } catch(e){ if(token===generation) msg(e.message); } finally { if(token===generation){busy=false;renderCart();} }
}
let catalogRefreshing=false,refreshNoticeTimer=null;
function catalogNotice(message,temporary=false,isError=false){const notice=$("catalog-refresh-status");if(!notice)return;clearTimeout(refreshNoticeTimer);notice.classList.toggle("is-error",isError);notice.textContent=message;notice.hidden=!message;if(temporary)refreshNoticeTimer=setTimeout(()=>{notice.hidden=true;notice.textContent="";notice.classList.remove("is-error");},3000);}
async function refreshCatalog(manual=false){
 if(!branch||!access||!canUseStation(branch)||busy||pending||catalogRefreshing||document.querySelector("dialog[open]")){if(manual)catalogNotice("Feche a janela ou finalize a operação para atualizar.",true,true);return;}
 const currentBranch=branch,token=generation,saleArea=$("sale-area"),startedAt=performance.now();catalogRefreshing=true;saleArea.classList.add("catalog-refreshing");saleArea.setAttribute("aria-busy","true");if(manual)catalogNotice("Atualizando cardápio…");
 try{
  const [cats,ps,gs,os,ts,tableList,branchData]=await Promise.all(["categories/","products/","option-groups/","options/"].map(x=>all(catalog(x))).concat(all(service("tabs/?status=open")).catch(e=>{if(e.status===403)return [];throw e;}),all(service("tables/")),api("/api/v1/branches/"+currentBranch+"/")));
  if(manual){const remaining=300-(performance.now()-startedAt);if(remaining>0)await new Promise(resolve=>setTimeout(resolve,remaining));}
  if(token!==generation||branch!==currentBranch||busy||pending||document.querySelector("dialog[open]")){if(manual)catalogNotice("Atualização adiada. Tente novamente.",true,true);return;}
  const selectedCategory=$("category").value,currentTab=$("tab").value;categories=cats.filter(x=>x.active);const ids=new Set(categories.map(x=>x.id));products=ps.filter(x=>x.active&&ids.has(x.category));groups=gs.filter(x=>x.active);options=os.filter(x=>x.active);tabs=ts.filter(x=>x.status==="open");tables=tableList.filter(x=>x.active);const branchIndex=branchesInfo.findIndex(item=>item.id===currentBranch);if(branchIndex!==-1){branchesInfo[branchIndex]=branchData;renderStoreContext();}
  selectItems($("category"),categories,"Todas",x=>x.name);if(categories.some(x=>x.id===selectedCategory))$("category").value=selectedCategory;selectItems($("tab"),tabs,"Sem comanda",describe);if(tabs.some(x=>x.id===currentTab))$("tab").value=currentTab;updateTableChoices();renderProducts();if(manual)catalogNotice("Cardápio atualizado.",true);
 }catch(e){if(token===generation&&branch===currentBranch)catalogNotice("Não foi possível atualizar o cardápio. Confira a conexão.",true,true);}
 finally{saleArea.classList.remove("catalog-refreshing");saleArea.removeAttribute("aria-busy");catalogRefreshing=false;}
}
function renderProducts(){
 const q=$("search").value.toLocaleLowerCase("pt-BR"), c=$("category").value;
 const categoryStrip=$("category-strip");if(categoryStrip){categoryStrip.replaceChildren(...[{id:"",name:"Todos",icon:"grid"},...categories].map(category=>{const button=node("button","","category-chip"),glyph=category.id?categoryIcon(category.icon):icon("grid");button.append(glyph||document.createDocumentFragment(),document.createTextNode(category.name));button.type="button";button.classList.toggle("active",category.id===c);button.setAttribute("aria-pressed",String(category.id===c));button.onclick=()=>{$("category").value=category.id;renderProducts();};return button;}));}
 const visible=products.filter(p=>(!c||p.category===c)&&p.name.toLocaleLowerCase("pt-BR").includes(q));
 const sectionTitle=$("menu-section-title");if(sectionTitle)sectionTitle.textContent=c?(categories.find(item=>item.id===c)?.name||"Produtos"):"Cardápio";const sectionCount=$("menu-section-count");if(sectionCount)sectionCount.textContent=visible.length+` ${visible.length===1?"produto":"produtos"}`;
 $("product-count").textContent=visible.length+` ${visible.length===1?"item":"itens"}`;
 if(!visible.length){const empty=node("div","","empty"),copy=document.createElement("div");copy.append(node("strong",products.length?"Nenhum produto encontrado":"Catálogo vazio"),document.createTextNode(products.length?"Tente buscar outro nome ou categoria.":"Cadastre produtos para começar a vender."));empty.append(copy);$("products").replaceChildren(empty);return;}
 $("products").replaceChildren(...visible.map(p=>{
   const b=node("button","","product"); b.type="button"; b.disabled=!!pending||busy;
   const visual=node("div","","product-visual"),category=categories.find(item=>item.id===p.category);if(p.image_url){const image=document.createElement("img");image.src=p.image_url;image.alt="";image.loading="lazy";image.onerror=()=>image.replaceWith(node("span",p.name.charAt(0),"product-fallback"));visual.append(image);}else visual.append(node("span",p.name.charAt(0),"product-fallback"));const categoryBadge=node("span","","product-category"),categoryGlyph=categoryIcon(category?.icon);if(categoryGlyph)categoryBadge.append(categoryGlyph);categoryBadge.append(document.createTextNode(category?.name||"Produto"));visual.append(categoryBadge);
   const info=node("div","","product-info");info.append(node("strong",p.name));
   const footer=node("div","","product-footer");footer.append(node("span",money(p.price),"price"),withIcon(node("span","","add-product"),"plus"));b.append(visual,info,footer); b.onclick=()=>choose(p); return b;
 }));
}
function choose(p){
 if(pending||busy)return; selected=p; $("option-title").textContent=p.name; $("quantity").value="1"; $("note").value=""; $("option-error").textContent="";
 let details=$("option-details");if(!details){details=node("div","","option-details");details.id="option-details";$("option-title").after(details);}details.replaceChildren();
 if(p.image_url){const photo=document.createElement("img");photo.className="option-photo";photo.src=p.image_url;photo.alt="";photo.onerror=()=>photo.remove();details.append(photo);}
 const copy=node("div","","option-copy"),category=categories.find(item=>item.id===p.category);copy.append(node("span",category?.name||"Produto","option-category"),node("p",p.description||"Descrição não cadastrada.","option-description"),node("strong","Preço base: "+money(p.price),"option-price"));details.append(copy);
 $("groups").replaceChildren(...groups.filter(g=>g.product===p.id&&(g.min_choices>0||options.some(o=>o.group===g.id))).map(g=>{
   const fs=document.createElement("fieldset"); fs.dataset.group=g.id; fs.append(node("legend",g.name+" · "+choiceRule(g.min_choices,g.max_choices)));
   for(const o of options.filter(o=>o.group===g.id)){const l=document.createElement("label"), i=document.createElement("input"); i.type="checkbox"; i.value=o.id; l.append(i,document.createTextNode(o.name+" "+money(o.price_delta))); fs.append(l);}
   return fs;
 })); $("options").setAttribute("aria-labelledby","option-title");$("option-title").setAttribute("tabindex","-1");$("options").showModal();$("option-title").focus({preventScroll:true});
}
$("options-form").onsubmit=e=>{
 e.preventDefault(); if(!selected||pending||busy)return; const ids=[];
 for(const fs of $("groups").querySelectorAll("fieldset")){const g=groups.find(x=>x.id===fs.dataset.group), chosen=[...fs.querySelectorAll("input:checked")].map(x=>x.value); if(chosen.length<g.min_choices||chosen.length>g.max_choices){$("option-error").textContent="Confira as opções de "+g.name;return;} ids.push(...chosen);}
 if(cart.length>=100){$("option-error").textContent="Limite de 100 itens.";return;}
 const extras=ids.map(id=>options.find(o=>o.id===id)).map(o=>({name:o.name,price:Number(o.price_delta)}));
 cart.push({product:selected.id,name:selected.name,quantity:$("quantity").value,options:ids,extras,note:$("note").value.trim(),price:extras.reduce((s,x)=>s+x.price,Number(selected.price))});
 $("options").close();renderCart();
};
$("cancel").onclick=()=>$("options").close();
// Adicionais e observação aparecem antes de registrar, para conferir com o cliente.
function cartDetails(item){
 const each=Number(item.quantity)===1?"":" / un.";
 const lines=item.extras.map(x=>node("span","+ "+x.name+(x.price?" • "+money(x.price)+each:""),"item-extra"));
 if(item.note)lines.push(node("span","Observação: "+item.note,"item-note"));
 return lines;
}
function renderCart(){
 $("cart-count").textContent=cart.length;
 const mobileCartButton=$("mobile-cart-button");if(mobileCartButton){mobileCartButton.querySelector(".mobile-cart-count").textContent=cart.length+` ${cart.length===1?"item":"itens"}`;mobileCartButton.querySelector(".mobile-cart-total").textContent=money(cart.reduce((s,x)=>s+Math.round(Number(x.quantity)*x.price*100)/100,0));}
 if(!cart.length){const empty=node("div","","cart-empty"),bag=node("div","","bag");bag.append(icon("cart"));empty.append(bag,node("strong","Seu pedido está vazio"),document.createElement("br"),document.createTextNode("Selecione um produto para começar."));$("cart").replaceChildren(empty);}
 else $("cart").replaceChildren(...cart.map((item,i)=>{const row=node("div","","line cart-line"), b=node("button","Remover item"); b.disabled=!!pending||busy; b.onclick=()=>{cart.splice(i,1);renderCart();}; row.append(node("span",formatQuantity(item.quantity)+" × "+item.name,"item-name"),node("span",money(Number(item.quantity)*item.price),"item-price"),...cartDetails(item),b);return row;}));
 $("total").textContent=money(cart.reduce((s,x)=>s+Math.round(Number(x.quantity)*x.price*100)/100,0));
 $("submit").disabled=busy||!branch||!cart.length; $("submit").replaceChildren(icon(pending?"refresh":"arrow"),document.createTextNode(pending?"Reenviar mesmo pedido":"Registrar pedido"));
 for(const id of ["branch","modality","tab","reload","logout"]) $(id).disabled=busy||!!pending;
 if($("table-choice"))$("table-choice").disabled=busy||!!pending;
 renderProducts();
}
const loginPassword=$("login-password"),togglePassword=$("toggle-password");
function hideLoginPassword(){loginPassword.type="password";togglePassword.setAttribute("aria-pressed","false");togglePassword.setAttribute("aria-label","Mostrar senha");}
togglePassword.onclick=()=>{const showing=loginPassword.type==="password";loginPassword.type=showing?"text":"password";togglePassword.setAttribute("aria-pressed",String(showing));togglePassword.setAttribute("aria-label",showing?"Ocultar senha":"Mostrar senha");};
$("login-form").onsubmit=async e=>{
 e.preventDefault(); if(busy)return; busy=true; msg(""); const form=e.currentTarget, button=form.querySelector('button[type="submit"]');button.disabled=true;button.textContent="Entrando...";
 let authenticated=false;
 try{const credentials=Object.fromEntries(new FormData(form));const token=await api("/api/v1/auth/token/","POST",credentials,false);authenticated=true;access=token.access;refresh=token.refresh;persistAuth();await enterWorkspace();form.reset();hideLoginPassword();}
 catch(error){access=refresh="";persistAuth();if(!authenticated&&(error.status===401||error.status===400))msg("Usuário ou senha incorretos. Confira seus dados e tente novamente.");else if(error instanceof TypeError)msg("Não foi possível conectar ao servidor. Verifique sua conexão e tente novamente.");else if(error.status===429)msg("Muitas tentativas. Aguarde um pouco e tente novamente.");else msg("Não foi possível entrar agora. Tente novamente em instantes.");}finally{busy=false;button.disabled=false;button.textContent="Entrar";renderCart();}
};
$("logout").onclick=async()=>{if(pending||busy)return;try{if(refresh)await api("/api/v1/auth/logout/","POST",{refresh},false);}catch{}access=refresh=branch="";persistAuth();sessionStorage.removeItem(branchStorageKey);identity=null;opMode="sale";showView("sale");clearInterval(kitchenTimer);generation++;cart=[];products=[];groups=[];options=[];tabs=[];renderCart();$("workspace").hidden=true;$("operations").hidden=true;$("ops-body").replaceChildren();$("logout").hidden=true;$("login").hidden=false;if($("menu-trigger")){$("menu-trigger").hidden=true;$("menu-trigger").setAttribute("aria-expanded","false");document.querySelector(".attendance-menu").hidden=true;}msg("");};
$("branch").onchange=loadBranch;$("reload").onclick=()=>{if(!pending&&!busy&&(!cart.length||confirm("Limpar o carrinho e atualizar?")))loadBranch();};$("search").oninput=renderProducts;$("category").onchange=renderProducts;
$("submit").onclick=async()=>{
 if(busy||!cart.length)return; msg("");const cartError=$("cart-error");if(cartError)cartError.textContent="";
 if(!pending){const modality=$("modality").value,choice=$("table-choice")?.value||"",legacyTab=$("tab").value||null;let tab_id=modality==="table"?legacyTab:null,table_id=null;if(modality==="table"&&$("table-choice")){tab_id=choice.startsWith("account:")?choice.slice(8):null;table_id=choice.startsWith("table:")?choice.slice(6):null;}if(modality==="table"&&!tab_id&&!table_id){if(cartError)cartError.textContent="Selecione a mesa para enviar o pedido.";else msg("Selecione uma conta vinculada a uma mesa.");return;} try{pending={key:newRequestKey(),channel:stationKey==="atendimento"?"attendant":"cashier",modality,tab_id,...(table_id?{table_id}:{}),items:cart.map(({product,quantity,options,note})=>({product,quantity,options,note}))};}catch(e){if(cartError)cartError.textContent=e.message;else msg(e.message);return;}}
 busy=true;renderCart();
 try{const order=await api(service("orders/"),"POST",pending),print=action("Imprimir pedido",()=>printOrder(order),"print");print.onclick=()=>printOrder(order);$("receipt").replaceChildren(node("span","Pedido #"+orderNumber(order)+" registrado • "+money(order.total)),print);cart=[];pending=null;showActionSuccess("Pedido registrado","Pedido #"+orderNumber(order)+" enviado");if(order.modality==="table")await refreshTabs().then(updateTableChoices).catch(()=>{});}
 catch(e){const definite=e.status>=400&&e.status<500&&![401,408,429].includes(e.status);if(definite){pending=null;if($("modality").value==="table")await refreshTabs().then(updateTableChoices).catch(()=>{});}const detail=definite?"Pedido não enviado. "+e.message:"Não foi possível confirmar o pedido. Reenvie com a mesma chave para evitar duplicidade. "+e.message;if(cartError)cartError.textContent=detail;else msg(detail);}
 finally{busy=false;renderCart();}
};
$("reload").textContent="Atualizar";withIcon($("reload"),"refresh");const searchIcon=icon("search");searchIcon.classList.add("search-icon");document.querySelector(".search-wrap").prepend(searchIcon);configureStation();renderCart();

const ops = $("ops-body"), opsMsg = $("ops-message");
let opMode="orders", opBusy=false, retryAction=null, refreshButton=null;
function action(label,fn,iconName){const b=node("button",label,"btn");b.type="button";if(/^Voltar/.test(label))withIcon(b,"back");else if(iconName)withIcon(b,iconName);b.onclick=()=>execute(fn);return b;}
async function execute(fn){if(opBusy||busy||pending||!branch)return;opBusy=true;busy=true;renderCart();opsMsg.textContent="";try{await fn();}catch(e){if($("operations").hidden)msg(e.message);else{opsMsg.textContent=e.message;opsMsg.scrollIntoView({block:"nearest"});}}finally{opBusy=false;busy=false;renderCart();}}
function form(fields,label,fn,iconName=/^Salvar/.test(label)?"check":"plus"){const f=document.createElement("form");for(const x of fields)f.append(x.label);const b=withIcon(node("button",label,"btn btn-primary"),iconName);b.type="submit";f.append(b);f.onsubmit=e=>{e.preventDefault();execute(async()=>{await fn();});};return f;}
function stableKey(path,body){const signature=JSON.stringify([branch,path,body]);if(retryAction&&retryAction.signature!==signature)throw Error("Existe uma operação não confirmada. Reenvie os mesmos dados antes de iniciar outra.");if(!retryAction)retryAction={signature,key:newRequestKey()};return retryAction.key;}
async function keyed(path,body){const key=stableKey(path,body);try{const result=await api(service(path),"POST",{...body,key});retryAction=null;return result;}catch(e){if(e.status>=400&&e.status<500&&e.status!==401&&e.status!==408&&e.status!==429)retryAction=null;throw e;}}
const {paymentPanel,cashPanel}=createPaymentPanels({api,all,service,ops,action,form,keyed,showOps,canReverse:()=>rolesFor(branch).some(role=>["owner","manager"].includes(role))});
async function showProductEditor(id){
 const [product,categoryList]=await Promise.all([api(catalog("products/"+id+"/")),all(catalog("categories/"))]);
 // A categoria atual aparece mesmo arquivada, para o campo não trocar o produto de lugar sozinho.
 const current=categoryList.find(item=>item.id===product.category),category=pick("Categoria",categoryList.filter(item=>item.active||item===current).map(item=>({id:item.id,name:item.active?item.name:item.name+" (arquivada)"})));category.input.value=product.category;
 const dialog=node("dialog","","admin-dialog");dialog.setAttribute("aria-label","Editar produto");
 const heading=node("div","","admin-dialog-heading"),close=withIcon(node("button","","admin-dialog-close"),"close");close.type="button";close.setAttribute("aria-label","Fechar");close.onclick=()=>dialog.close();heading.append(node("h3","Editar produto"),close);
 const error=node("p","","admin-dialog-error");error.setAttribute("role","alert");
 dialog.append(heading,node("p","As alterações valem para novos pedidos; vendas anteriores mantêm os preços registrados.","ops-help"));
 if(current&&!current.active)dialog.append(node("p","A categoria deste produto está arquivada, por isso ele está fora da venda. Escolha outra para voltar a vender.","ops-help"));
 dialog.append(error);
 dialog.addEventListener("close",()=>dialog.remove(),{once:true});
 const name=field("Nome do produto","text",product.name),description=field("Descrição ou ingredientes","text",product.description||""),price=field("Preço","number",product.price),availability=pick("Disponibilidade",[{id:"active",name:"Disponível"},{id:"inactive",name:"Indisponível"}]),imageFile=field("Nova imagem do dispositivo","file"),imageUrl=field("Novo link da imagem (opcional)");description.input.required=false;description.input.placeholder="Ex.: queijo, tomate e orégano";availability.input.value=product.active?"active":"inactive";imageFile.input.required=false;imageFile.input.accept="image/jpeg,image/png,image/webp";imageUrl.input.type="url";imageUrl.input.required=false;imageUrl.input.placeholder="https://...";
 const editor=form([name,category,description,price,availability,imageFile,imageUrl],"Salvar alterações",async()=>{error.textContent="";try{const values={name:name.input.value,description:description.input.value,price:price.input.value,active:availability.input.value==="active"};if(category.input.value!==product.category)values.category=category.input.value;if(imageUrl.input.value)values.image_url=imageUrl.input.value;let payload=values;if(imageFile.input.files[0]){payload=new FormData();for(const [key,value] of Object.entries(values))payload.append(key,String(value));payload.append("image",imageFile.input.files[0]);}await api(catalog("products/"+id+"/"),"PATCH",payload);showActionSuccess("Produto atualizado","Alterações salvas");dialog.close();await showOps("admin");}catch(e){error.textContent=e.message||"Não foi possível salvar.";}}); editor.classList.add("product-editor");const save=editor.querySelector("button");save.replaceChildren(icon("check"),document.createTextNode("Salvar alterações"));const footer=node("div","","admin-editor-footer"),back=withIcon(node("button","Voltar","btn"),"back");back.type="button";back.onclick=()=>dialog.close();footer.append(back,save);editor.append(footer);dialog.append(editor);ops.append(dialog);dialog.showModal();
}
async function showProductOptions(id){
 await renderProductOptions({all,api,catalog,productId:id,ops,action,form,showOps,onChange:(allGroups,allOptions)=>{groups=allGroups.filter(x=>x.active);options=allOptions.filter(x=>x.active);}});
}
async function showOrderDetails(id){
 const order=await api(service("orders/"+id+"/")),canPay=rolesFor(branch).some(role=>["owner","manager","cashier"].includes(role));
 ops.replaceChildren();const back=action("Voltar para pedidos",()=>showOps("orders"),"arrow");back.classList.add("order-back");ops.append(back);
 const header=node("div","","order-detail-head"),title=node("div","","order-detail-title");title.append(node("small","DETALHES DO PEDIDO"),node("h2","Pedido #"+orderNumber(order)));const status=node("span",orderDisplayStatus(order),"order-status status-"+order.production_status);header.append(title,status);ops.append(header);
 const facts=node("div","","order-detail-facts");facts.append(orderDetailsRow("Pedido feito",orderDate(order.created_at)),orderDetailsRow("Início do preparo",order.preparation_started_at?orderDate(order.preparation_started_at):"Não iniciado"),orderDetailsRow("Pronto às",order.ready_at?orderDate(order.ready_at):"Ainda não finalizado"),...(order.dispatched_at?[orderDetailsRow("Saiu para entrega",orderDate(order.dispatched_at))]:[]),...(order.production_status==="completed"?[orderDetailsRow("Finalização",orderDisplayStatus(order)),orderDetailsRow("Finalizado em",order.completed_at?orderDate(order.completed_at):"Não registrado"),orderDetailsRow("Confirmado por",order.completed_by_name||"Não registrado"),...(order.completion_recipient?[orderDetailsRow("Recebido por",order.completion_recipient)]:[])]:[]),...(order.production_status==="cancelled"?[orderDetailsRow("Cancelado em",order.cancelled_at?orderDate(order.cancelled_at):"Não registrado"),orderDetailsRow("Cancelado por",order.cancelled_by_name||"Não registrado"),orderDetailsRow("Motivo",order.cancellation_reason||"Não registrado")]:[]),orderDetailsRow("Registrado por",order.created_by_name),orderDetailsRow("Atendimento",order.table_name?order.table_name+(order.account_label?" • "+order.account_label:""):(modalityLabels[order.modality]||order.modality)),orderDetailsRow("Origem",channelLabels[order.channel]||order.channel));ops.append(facts,node("h3","Itens do pedido","ops-section-title"));
 const items=node("div","","order-detail-items");for(const item of order.items){const line=node("div","","order-detail-item"),top=node("div","","order-detail-item-top");top.append(node("strong",formatQuantity(item.quantity)+" × "+item.product_name),node("span",money(item.unit_price)+" / un."));line.append(top);for(const option of item.options_snapshot||[])line.append(node("p","+ "+option.name,"order-detail-option"));if(item.note)line.append(node("p","Observação: "+item.note,"order-detail-note"));items.append(line);}ops.append(items);
 const total=node("div","","order-detail-total");total.append(node("span","Total do pedido"),node("strong",money(order.total)));ops.append(total);
 const actions=node("div","","order-detail-actions");const print=action("Imprimir",()=>printOrder(order),"print");print.onclick=()=>printOrder(order);actions.append(print);if(order.production_status==="ready"&&order.modality==="delivery"&&!order.dispatched_at)actions.append(action("Saiu para entrega",async()=>{const dispatched=await api(service("orders/"+id+"/dispatch/"),"POST",{});showActionSuccess("Saiu para entrega","Pedido #"+orderNumber(dispatched));await showOrderDetails(id);},"delivery"));if(order.production_status==="ready")actions.append(action(({table:"Entregue à mesa",pickup:"Confirmar retirada",takeaway:"Entregue para levar",delivery:"Marcar como entregue"})[order.modality]||"Finalizar pedido",async()=>{let recipient="";if(["pickup","takeaway","delivery"].includes(order.modality)){const name=prompt("Quem recebeu o pedido? (opcional)","");if(name===null)return;recipient=name.trim();if(recipient.length>120)throw Error("O nome deve ter até 120 caracteres.");}const completed=await api(service("orders/"+id+"/complete/"),"POST",{recipient});showActionSuccess(orderDisplayStatus(completed),"Pedido #"+orderNumber(completed)+" confirmado");await showOrderDetails(id);},"arrow"));const roles=rolesFor(branch),manages=roles.some(role=>["owner","manager"].includes(role));if(canPay&&!order.tab)actions.append(action(order.production_status==="cancelled"?"Ver pagamentos":manages?"Receber ou estornar":"Receber pagamento",()=>paymentPanel("order",id),"cash"));if(canPay&&order.tab)actions.append(action("Ver conta da mesa",()=>paymentPanel("tab",order.tab),"cash"));
 const canCancel=order.production_status==="pending"?roles.some(role=>["owner","manager","attendant","cashier"].includes(role)):manages&&["preparing","ready"].includes(order.production_status);
 if(canCancel){const cancel=action("Cancelar pedido",()=>{cancel.hidden=true;const reason=field("Motivo do cancelamento");reason.input.maxLength=250;ops.append(form([reason],"Confirmar cancelamento",async()=>{await api(service("orders/"+id+"/cancel/"),"POST",{reason:reason.input.value});showActionSuccess("Pedido cancelado","Pedido #"+orderNumber(order));await showOrderDetails(id);},"close"));reason.input.focus();},"close");cancel.classList.add("btn-danger-quiet");actions.append(cancel);}
 ops.append(actions);
}
const buildTicket=buildOrderTicket;
function printOrder(order){return printOrderBase(order,buildTicket);}
async function refreshTabs(){tabs=(await all(service("tabs/?status=open"))).filter(t=>t.status==="open");const current=$("tab").value;selectItems($("tab"),tabs,"Sem comanda",describe);if(tabs.some(t=>t.id===current))$("tab").value=current;}
function updateTableChoices(){const select=$("table-choice");if(!select)return;const current=select.value,items=[];for(const table of tables){const accounts=tabs.filter(t=>t.table===table.id);if(accounts.length>1){for(const account of accounts)items.push({id:"account:"+account.id,name:table.name+" • "+(account.label||account.id.slice(0,8))});}else items.push({id:"table:"+table.id,name:table.name+(accounts.length?" • conta aberta":" • nova conta")});}selectItems(select,items,"Selecione a mesa",x=>x.name);if(items.some(x=>x.id===current))select.value=current;}
function kitchenHistorySuffix(){const [year,month,day]=kitchenCompletionDate.split("-").map(Number),start=new Date(year,month-1,day),end=new Date(year,month-1,day+1),params=new URLSearchParams({history:"1",completed_from:start.toISOString(),completed_to:end.toISOString()});return "?"+params;}
async function showOps(mode){
 const requestedBranch=branch,sequence=++opsSequence;let kitchen=null;
 if(fullStation){if(mode!==opMode)ops.replaceChildren();opMode=mode;showView(mode);}
 if(mode==="kitchen"){
  // Busca tudo antes de desenhar, para duas atualizações simultâneas não duplicarem o quadro.
  const [active,completed,cancelled]=await Promise.all([kitchenFilter==="completed"?null:all(service("production/")),all(service("production/"+kitchenHistorySuffix())),all(service("production/?cancelled=1"))]);
  if(requestedBranch!==branch||sequence!==opsSequence)return;
  kitchen={queue:active||completed,completedToday:completed,cancelled};
 }
 opMode=mode;document.querySelectorAll("#ops-nav button").forEach(button=>button.classList.toggle("active",button.dataset.mode===mode));ops.replaceChildren();const path=service;const heading=node("h2",({orders:"Pedidos e contas",kitchen:"Cozinha",cash:"Caixa",report:"Relatório de vendas",admin:"Gestão"})[mode]);if(!(stationKey==="cozinha"&&mode==="kitchen"))ops.append(heading);
 if(mode==="orders")await renderOrdersOperations({all,api,service,ops,action,execute,paymentPanel,showOrderDetails,refreshTabs,updateTableChoices,getBranch:()=>branch,getMode:()=>opMode,isBusy:()=>busy||opBusy,stationKey,setTables:value=>{tables=value;},getTables:()=>tables,getTabs:()=>tabs,rolesFor});
 if(mode==="kitchen")await renderKitchenOperations({...kitchen,ops,opsMsg,action,api,service,buildTicket,showOps,rolesFor,branch,getFilter:()=>kitchenFilter,setFilter:value=>{kitchenFilter=value;},getModalityFilter:()=>kitchenModalityFilter,setModalityFilter:value=>{kitchenModalityFilter=value;},getCompletionDate:()=>kitchenCompletionDate,setCompletionDate:value=>{kitchenCompletionDate=value;}});
 if(mode==="cash")await renderCashOperations({all,api,service,ops,action,form,showOps,cashPanel});
 if(mode==="report")await renderReportOperations({api,service,ops,opsMsg,today:todayValue,getDay:()=>reportDate||todayValue(),setDay:value=>{reportDate=value===todayValue()?"":value;}});
 if(mode==="admin")await renderAdminOperations({all,api,service,catalog,branch,branchesInfo,rolesFor,ops,opsMsg,action,form,renderStoreContext,showOps,showProductEditor,showProductOptions,onSelfChange:({name,tokens})=>{
  // Quem troca a própria senha continua conectado com os tokens novos.
  if(tokens){access=tokens.access;refresh=tokens.refresh;persistAuth();}
  if(name){identity.display_name=name;$("operator-name").textContent=name;}
 }});
}
if(fullStation){const sale=action("Venda",async()=>{opMode="sale";showView("sale");setTimeout(()=>refreshCatalog());},"cart");sale.dataset.mode="sale";sale.dataset.roles=sellRoles.join(",");$("ops-nav").append(sale);}
for(const [id,label,roles] of [["orders","Pedidos","owner,manager,attendant,cashier"],["kitchen","Cozinha","owner,manager,kitchen"],["cash","Caixa","owner,manager,cashier"],["report","Relatório","owner,manager"],["admin","Gestão","owner,manager"]]){const button=action(label,()=>showOps(id),id);button.dataset.mode=id;button.dataset.roles=roles;$("ops-nav").append(button);}
if(stationKey!=="cozinha"){refreshButton=action("Atualizar",()=>showOps(opMode),"refresh");$("ops-nav").append(refreshButton);}
const operatorBadge=node("span","","operator-badge");operatorBadge.id="operator-name";document.querySelector(".top-actions").insertBefore(operatorBadge,$("logout"));
if(["cozinha","caixa","gestao"].includes(stationKey)){
 document.body.classList.add("station-page");const topActions=document.querySelector(".top-actions"),branchControl=document.querySelector(".branch-control"),sidebar=document.querySelector(".sidebar");topActions.prepend(branchControl,sidebar);$("logout").replaceChildren(icon("logout"),node("span","Sair"));$("logout").setAttribute("aria-label","Sair");
}
if(["caixa","gestao"].includes(stationKey)){
 document.body.classList.add("station-compact");const topActions=document.querySelector(".top-actions"),branchControl=document.querySelector(".branch-control");
 branchControl.firstChild.textContent="Filial";
 const {close:closeMenu}=createMobileMenu({id:"station-menu",label:stationKey==="caixa"?"Caixa":"Gestão",labelClass:"station-compact-label",labelIcon:stationKey==="caixa"?"cash":"admin",buttonClass:"station-menu-trigger",topActions});
 document.querySelectorAll("#ops-nav button").forEach(button=>button.addEventListener("click",closeMenu));
}
if(stationKey==="cozinha"){
 document.body.classList.add("kitchen-page","kitchen-view");const kitchenArea=$("operations"),kitchenLoader=node("div","","kitchen-loader"),kitchenStatus=node("p","","kitchen-refresh-status");kitchenLoader.setAttribute("aria-hidden","true");for(let i=0;i<3;i++)kitchenLoader.append(node("span"));kitchenStatus.setAttribute("role","status");kitchenStatus.setAttribute("aria-live","polite");kitchenArea.prepend(kitchenLoader,kitchenStatus);
 let kitchenRefreshing=false,kitchenNoticeTimer=null;
 const kitchenNotice=(text,error=false)=>{clearTimeout(kitchenNoticeTimer);kitchenStatus.textContent=text;kitchenStatus.classList.toggle("is-error",error);if(text&&error)kitchenNoticeTimer=setTimeout(()=>{kitchenStatus.textContent="";kitchenStatus.classList.remove("is-error");},5000);};
 async function refreshKitchen(){if(kitchenRefreshing||busy||opBusy||!branch||$("workspace").hidden||document.querySelector("dialog[open]"))return;const requestedBranch=branch,started=performance.now();kitchenRefreshing=true;kitchenArea.classList.add("kitchen-refreshing");kitchenArea.setAttribute("aria-busy","true");kitchenNotice("Atualizando pedidos…");try{await showOps("kitchen");const remaining=300-(performance.now()-started);if(remaining>0)await new Promise(resolve=>setTimeout(resolve,remaining));if(requestedBranch===branch)kitchenNotice("");}catch{if(requestedBranch===branch)kitchenNotice("Não foi possível atualizar os pedidos. Confira sua conexão.",true);}finally{kitchenArea.classList.remove("kitchen-refreshing");kitchenArea.removeAttribute("aria-busy");kitchenRefreshing=false;}}
 installPullToRefresh({element:kitchenArea,className:"kitchen-pulling",canStart:event=>!event.target.closest("dialog,textarea,select")&&!$("workspace").hidden&&document.querySelector(".top-actions").hidden,refresh:refreshKitchen});
 const topActions=document.querySelector(".top-actions"),branchControl=document.querySelector(".branch-control");
 branchControl.firstChild.textContent="Filial";
 createMobileMenu({id:"kitchen-menu",label:"Cozinha",labelClass:"kitchen-station-label",labelIcon:"kitchen",buttonClass:"kitchen-menu-trigger",topActions});
}
if(stationKey==="atendimento"){
 document.body.classList.add("mobile-attendance");
 const sale=$("sale-area"),cartPanel=sale.querySelector(".cart-panel"),operations=$("operations");
 const storeHeader=node("div","","store-header"),storeIdentity=node("div","","store-identity"),storeText=node("div","","store-text"),storeName=node("span","Selecione uma filial"),storeBranch=node("span",""),storeClock=node("time","","store-clock"),clockDate=node("span","","clock-date"),clockTime=node("span","","clock-time");storeName.id="store-name";storeBranch.id="store-branch";storeClock.id="store-clock";storeText.append(storeName,storeBranch);storeIdentity.append(icon("store"),storeText);storeClock.append(clockDate,clockTime);storeHeader.append(storeIdentity,storeClock);$("sale-tools").before(storeHeader);
 const updateClock=()=>{const now=new Date(),date=now.toLocaleDateString("pt-BR"),time=now.toLocaleTimeString("pt-BR",{hour:"2-digit",minute:"2-digit"});clockDate.textContent=date;clockTime.textContent=time;storeClock.dateTime=now.toISOString();storeClock.setAttribute("aria-label",date+" às "+time);storeClock.title="Data e hora do dispositivo";};updateClock();setInterval(updateClock,1000);
 const catalogLoader=node("div","","catalog-loader");catalogLoader.setAttribute("aria-hidden","true");for(let i=0;i<3;i++)catalogLoader.append(node("span","","catalog-dot"));sale.append(catalogLoader);
 const topActions=document.querySelector(".top-actions"),branchControl=document.querySelector(".branch-control"),sidebar=document.querySelector(".sidebar");topActions.prepend(branchControl,sidebar);
 branchControl.firstChild.textContent="Filial";
 const {close:closeMenu}=createMobileMenu({id:"attendance-menu",label:"Atendimento",labelClass:"top-station-label",labelIcon:"user",buttonClass:"attendance-menu-trigger",animatedIcon:true,topActions});
 const categoryStrip=node("nav","","category-strip");categoryStrip.id="category-strip";categoryStrip.setAttribute("aria-label","Categorias de produtos");$("products").before(categoryStrip);$("category").parentElement.classList.add("category-select-fallback");
 const sectionHeader=node("div","","menu-section-header"),sectionTitle=node("h2","Cardápio"),sectionCount=node("span","0 produtos");sectionTitle.id="menu-section-title";sectionCount.id="menu-section-count";sectionHeader.append(sectionTitle,sectionCount);$("products").before(sectionHeader);
 const cartSheet=node("dialog","","mobile-sheet"),opsSheet=node("dialog","","mobile-sheet"),cartClose=withIcon(node("button","Fechar","sheet-close"),"close"),opsClose=withIcon(node("button","Fechar","sheet-close"),"close"),cartButton=node("button","","btn btn-primary mobile-cart-button");
 cartClose.type=opsClose.type=cartButton.type="button";cartSheet.setAttribute("aria-label","Pedido atual");opsSheet.setAttribute("aria-label","Pedidos e contas");opsSheet.classList.add("orders-sheet");cartClose.onclick=()=>cartSheet.close();opsClose.onclick=()=>opsSheet.close();cartSheet.append(cartClose);opsSheet.append(opsClose);cartButton.id="mobile-cart-button";const cartTitle=node("span","Ver pedido","mobile-cart-title");withIcon(cartTitle,"cart");cartButton.append(cartTitle,node("span","0 itens","mobile-cart-count"),node("strong",money(0),"mobile-cart-total"));cartButton.onclick=()=>cartSheet.showModal();$("workspace").append(cartButton,cartSheet,opsSheet);
 const tableLabel=node("label","Mesa","table-choice-label"),tableChoice=document.createElement("select"),cartError=node("p","","cart-error");tableChoice.id="table-choice";tableLabel.append(tableChoice);$("tab").parentElement.hidden=true;$("tab").parentElement.after(tableLabel);cartError.id="cart-error";cartError.setAttribute("role","alert");$("submit").before(cartError);const syncModality=()=>{tableLabel.hidden=$("modality").value!=="table";cartError.textContent="";};$("modality").addEventListener("change",syncModality);syncModality();
 $("logout").replaceChildren(icon("logout"),node("span","Sair"));$("logout").setAttribute("aria-label","Sair");
 const ordersButton=document.querySelector('#ops-nav button[data-mode="orders"]'),quickOrders=withIcon(node("button","Pedidos","quick-orders"),"orders");quickOrders.type="button";quickOrders.onclick=()=>{if(branch&&!opsSheet.open){showOps("orders").then(()=>opsSheet.showModal()).catch(()=>msg("Não foi possível carregar os pedidos."));}};$("sale-tools").append(quickOrders);ordersButton.addEventListener("click",()=>{if(branch&&!opsSheet.open){closeMenu();opsSheet.showModal();}});
 cartSheet.append(cartPanel);opsSheet.append(operations);renderCart();
 const refreshStatus=node("p","","catalog-refresh-status");refreshStatus.id="catalog-refresh-status";refreshStatus.hidden=true;refreshStatus.setAttribute("role","status");refreshStatus.setAttribute("aria-live","polite");$("sale-tools").before(refreshStatus);
 installPullToRefresh({element:sale,className:"catalog-pulling",canStart:event=>!event.target.closest("dialog,textarea,select")&&!$("workspace").hidden&&topActions.hidden,refresh:()=>refreshCatalog(true),onProgress:({active,ready})=>catalogNotice(active?(ready?"Solte para atualizar":"Puxe para atualizar"):"")});
 setInterval(()=>{if(document.visibilityState==="visible"&&!$("workspace").hidden)refreshCatalog();},30000);document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="visible"&&!$("workspace").hidden)refreshCatalog();});
}
(async()=>{if(!restoreAuth())return;busy=true;try{await enterWorkspace();}catch{access=refresh="";persistAuth();msg("Sua sessão expirou. Entre novamente.");}finally{busy=false;renderCart();}})();

setInterval(()=>{document.querySelectorAll(".production-elapsed").forEach(el=>{el.textContent="Preparo: "+elapsedTime(el.dataset.start,el.dataset.end);});},30000);
