import {modalityLabels, money, orderDisplayStatus, orderNumber, orderStatusLabels} from "../domain.js";
import {icon, withIcon} from "../ui.js";
import {node} from "../dom.js";
import {orderDate} from "../station-helpers.js";

export async function renderOrdersOperations(context) {
  const {all, service, ops, action, execute, paymentPanel, showOrderDetails, refreshTabs, updateTableChoices, getBranch, getMode, isBusy, stationKey} = context;
  const [tableList, initialOrders] = await Promise.all([all(service("tables/")), all(service("orders/"))]);
  context.setTables(tableList.filter(item => item.active));
  await refreshTabs();
  updateTableChoices();
  let orders = initialOrders;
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
  filter.setAttribute("aria-label", "Filtrar por situação");
  filter.append(new Option("Todas as situações", ""), ...Object.entries(orderStatusLabels).map(([value, label]) => new Option(label, value)));
  const statusNav = node("nav", "", "order-status-nav");
  statusNav.setAttribute("aria-label", "Filtrar pedidos por etapa");
  filter.append(new Option("Pedidos em aberto", "open"));
  const statusOptions = [["", "Todos"], ["open", "Em aberto"], ["pending", "Aguardando"], ["preparing", "Em preparo"], ["ready", "Prontos"], ["completed", "Finalizados"], ["cancelled", "Cancelados"]];
  const renderStatusNav = () => {
    for (const button of statusNav.querySelectorAll("button")) {
      const value = button.dataset.status;
      const count = value === "open"
        ? orders.filter(order => ["pending", "preparing", "ready"].includes(order.production_status)).length
        : value ? orders.filter(order => order.production_status === value).length : orders.length;
      button.querySelector("span").textContent = String(count);
      button.setAttribute("aria-pressed", String(filter.value === value));
    }
  };
  for (const [value, label] of statusOptions) {
    const button = node("button", "", "order-status-tab");
    button.type = "button";
    button.dataset.status = value;
    button.append(document.createTextNode(label), node("span", "0", "order-status-count"));
    button.onclick = () => {
      filter.value = value;
      renderStatusNav();
      renderOrders();
    };
    statusNav.append(button);
  }

  const renderOrders = () => {
    const query = search.value.trim().toLocaleLowerCase("pt-BR");
    const visible = orders.filter(order =>
      (!filter.value || (filter.value === "open" ? ["pending", "preparing", "ready"].includes(order.production_status) : order.production_status === filter.value)) &&
      [order.id, orderNumber(order), order.number, order.table_name, order.account_label, order.created_by_name, modalityLabels[order.modality]]
        .some(value => String(value || "").toLocaleLowerCase("pt-BR").includes(query))
    ).sort((a, b) => {
      const done = order => ["completed", "cancelled"].includes(order.production_status) ? 1 : 0;
      return done(a) - done(b) || Date.parse(b.created_at) - Date.parse(a.created_at);
    });
    list.replaceChildren();
    renderStatusNav();
    if (!visible.length) {
      list.append(node("p", orders.length ? "Nenhum pedido encontrado." : "Nenhum pedido enviado ainda.", "ops-empty"));
      return;
    }
    for (const order of visible) {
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
        renderOrders();
        list.scrollIntoView({behavior: "smooth", block: "start"});
      }
    };
    tableCards.append(card);
  }

  filters.append(search, filter);
  ops.append(statusNav, filters, list);
  search.oninput = renderOrders;
  filter.onchange = () => { renderStatusNav(); renderOrders(); };
  renderOrders();

  let refreshing = false;
  const timer = setInterval(async () => {
    if (!list.isConnected || getBranch() !== branch || getMode() !== "orders") {
      clearInterval(timer);
      return;
    }
    if (document.visibilityState !== "visible" || isBusy() || refreshing || !list.getClientRects().length) return;
    refreshing = true;
    try {
      const latest = await all(service("orders/"));
      if (list.isConnected && getBranch() === branch && getMode() === "orders") {
        orders = latest;
        renderOrders();
      }
    } catch {
      // A atualização automática é oportunista; a tela mantém os dados atuais.
    } finally {
      refreshing = false;
    }
  }, 15000);
}
