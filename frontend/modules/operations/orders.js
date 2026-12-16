import {modalityLabels, money, orderDisplayStatus, orderNumber, orderStatusLabels} from "../domain.js";
import {icon, withIcon} from "../ui.js";
import {node} from "../dom.js";
import {orderDate} from "../station-helpers.js";

// A tela busca só a página exibida; filtro, busca e contadores ficam no servidor.
const PAGE_SIZE = 30;

export async function renderOrdersOperations(context) {
  const {all, api, service, ops, action, execute, paymentPanel, showOrderDetails, refreshTabs, updateTableChoices, getBranch, getMode, isBusy, stationKey} = context;
  const query = {status: "", search: "", page: 1};
  const fetchPage = async () => {
    const params = new URLSearchParams({ordering: "open_first", page_size: String(PAGE_SIZE), page: String(query.page)});
    if (query.status) params.set("status", query.status);
    if (query.search) params.set("search", query.search);
    try {
      return await Promise.all([api(service("orders/?" + params)), api(service("orders/summary/"))]);
    } catch (error) {
      // A lista pode encolher enquanto se está numa página adiante.
      if (error.status !== 404 || query.page === 1) throw error;
      query.page = 1;
      return fetchPage();
    }
  };
  const [tableList, [firstPage, firstSummary]] = await Promise.all([all(service("tables/")), fetchPage()]);
  let page = firstPage, counts = firstSummary;
  context.setTables(tableList.filter(item => item.active));
  await refreshTabs();
  updateTableChoices();
  const tables = context.getTables();
  const tabs = context.getTabs();
  const branch = getBranch();
  const canPay = context.rolesFor(branch).some(role => ["owner", "manager", "cashier"].includes(role));

  if (stationKey === "atendimento") {
    const heading = ops.querySelector("h2");
    const titlebar = node("div", "", "orders-titlebar");
    const help = document.createElement("details");
    const summary = document.createElement("summary");
    help.className = "orders-help";
    summary.setAttribute("aria-label", "Como funcionam as contas de mesa");
    summary.title = "Como funcionam as contas de mesa";
    summary.append(icon("info"));
    help.append(summary, node("p", "Para vender em uma mesa, escolha os produtos e selecione a mesa no pedido. A conta é aberta automaticamente no primeiro envio."));
    heading.before(titlebar);
    titlebar.append(heading, help);
  } else {
    ops.append(node("p", "Para vender em uma mesa, escolha os produtos e selecione a mesa no pedido. A conta é aberta automaticamente no primeiro envio.", "ops-help"));
  }

  ops.append(node("h3", "Contas abertas", "ops-section-title"));
  const tableCards = node("div", "", "open-tables");
  if (!tabs.length) tableCards.append(node("p", "Nenhuma conta aberta.", "ops-empty"));
  ops.append(tableCards);

  ops.append(node("h3", "Pedidos enviados", "ops-section-title"));
  const filters = node("div", "", "order-filters");
  const search = document.createElement("input");
  const filter = document.createElement("select");
  const list = node("div", "", "order-list");
  search.type = "search";
  search.placeholder = "Buscar pedido, mesa ou operador";
  search.setAttribute("aria-label", "Buscar pedidos");
  search.maxLength = 100;
  const pager = node("nav", "", "order-pager");
  pager.setAttribute("aria-label", "Páginas de pedidos");
  filter.setAttribute("aria-label", "Filtrar por situação");
  filter.append(new Option("Todas as situações", ""), ...Object.entries(orderStatusLabels).map(([value, label]) => new Option(label, value)));
  const statusNav = node("nav", "", "order-status-nav");
  statusNav.setAttribute("aria-label", "Filtrar pedidos por etapa");
  filter.append(new Option("Pedidos em aberto", "open"));
  const statusOptions = [["", "Todos"], ["open", "Em aberto"], ["pending", "Aguardando"], ["preparing", "Em preparo"], ["ready", "Prontos"], ["completed", "Finalizados"], ["cancelled", "Cancelados"]];
  const renderStatusNav = () => {
    for (const button of statusNav.querySelectorAll("button")) {
      const value = button.dataset.status;
      button.querySelector("span").textContent = String(counts[value || "all"]);
      button.setAttribute("aria-pressed", String(query.status === value));
    }
  };
  for (const [value, label] of statusOptions) {
    const button = node("button", "", "order-status-tab");
    button.type = "button";
    button.dataset.status = value;
    button.append(document.createTextNode(label), node("span", "0", "order-status-count"));
    button.onclick = () => { filter.value = value; applyFilters(); };
    statusNav.append(button);
  }

  const renderPager = () => {
    const pages = Math.ceil(page.count / PAGE_SIZE);
    pager.hidden = pages <= 1;
    pager.replaceChildren();
    if (pager.hidden) return;
    const move = (label, target) => {
      const button = node("button", label, "btn");
      button.type = "button";
      button.disabled = target < 1 || target > pages;
      button.onclick = async () => { query.page = target; await reload(); list.scrollIntoView({block: "start"}); };
      return button;
    };
    pager.append(move("Mais recentes", query.page - 1), node("span", `Página ${query.page} de ${pages} • ${page.count} pedidos`), move("Mais antigos", query.page + 1));
  };

  const renderOrders = () => {
    list.replaceChildren();
    renderStatusNav();
    renderPager();
    if (!page.results.length) {
      list.append(node("p", counts.all ? "Nenhum pedido encontrado." : "Nenhum pedido enviado ainda.", "ops-empty"));
      return;
    }
    for (const order of page.results) {
      const button = action("", () => showOrderDetails(order.id));
      button.className = "order-card";
      const info = node("span", "", "order-card-info");
      const top = node("span", "", "order-card-top");
      const meta = node("span", "", "order-card-meta");
      const badge = withIcon(node("span", orderDisplayStatus(order), `order-status status-${order.production_status}`), ["completed", "ready"].includes(order.production_status) ? "check" : order.production_status === "pending" ? "clock" : "arrow");
      top.append(node("strong", `#${orderNumber(order)}`), badge);
      meta.append(node("span", order.table_name || modalityLabels[order.modality] || order.modality), node("span", orderDate(order.created_at)), node("span", order.created_by_name || "—"));
      info.append(top, meta);
      button.append(info, node("span", money(order.total), "order-card-amount"), icon("arrow"));
      list.append(button);
    }
  };

  // Só a resposta do pedido mais recente vale; uma busca antiga não sobrescreve a nova.
  let request = 0, loading = false;
  const load = async () => {
    const sequence = ++request;
    loading = true;
    try {
      const [nextPage, nextSummary] = await fetchPage();
      if (sequence !== request) return false;
      page = nextPage;
      counts = nextSummary;
      return true;
    } finally {
      if (sequence === request) loading = false;
    }
  };
  const reload = async () => {
    renderStatusNav();
    try {
      if (await load()) renderOrders();
    } catch {
      // Melhor avisar do que mostrar o resultado do filtro anterior.
      list.replaceChildren(node("p", "Não foi possível carregar os pedidos. Confira a conexão.", "ops-empty"));
      pager.hidden = true;
    }
  };
  const applyFilters = () => {
    query.status = filter.value;
    query.search = search.value.trim();
    query.page = 1;
    return reload();
  };

  for (const tab of tabs) {
    const table = tables.find(item => item.id === tab.table);
    const name = `${table?.name || "Conta sem mesa"}${tab.label ? ` • ${tab.label}` : ""}`;
    const card = node("button", "", "open-table-card");
    card.type = "button";
    card.append(icon("table"), node("span", name), node("small", canPay ? "Ver conta" : "Ver pedidos"));
    card.onclick = () => {
      if (canPay) execute(() => paymentPanel("tab", tab.id));
      else {
        search.value = table?.name || "";
        filter.value = "";
        applyFilters().then(() => list.scrollIntoView({behavior: "smooth", block: "start"}));
      }
    };
    tableCards.append(card);
  }

  filters.append(search, filter);
  ops.append(statusNav, filters, list, pager);
  let typing;
  search.oninput = () => { clearTimeout(typing); typing = setTimeout(applyFilters, 300); };
  filter.onchange = () => { applyFilters(); };
  renderOrders();

  const timer = setInterval(async () => {
    if (!list.isConnected || getBranch() !== branch || getMode() !== "orders") {
      clearInterval(timer);
      return;
    }
    if (document.visibilityState !== "visible" || isBusy() || loading || !list.getClientRects().length) return;
    try {
      if (await load() && list.isConnected && getBranch() === branch && getMode() === "orders") renderOrders();
    } catch {
      // A atualização automática é oportunista; a tela mantém os dados atuais.
    }
  }, 15000);
}
