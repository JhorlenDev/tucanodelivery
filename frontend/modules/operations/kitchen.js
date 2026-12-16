import {formatQuantity, orderNumber} from "../domain.js";
import {withIcon} from "../ui.js";
import {node} from "../dom.js";
import {printTicket} from "../printing.js";
import {showActionSuccess} from "../feedback.js";

const stages = [["pending", "Aguardando"], ["preparing", "Em preparo"], ["ready", "Prontos"], ["completed", "Finalizados"]];
// Etapa em que o pedido estava quando foi cancelado.
const stageOf = order => order.ready_at ? "ready" : order.preparation_started_at ? "preparing" : "pending";
const stageText = {pending: "aguardando preparo", preparing: "em preparo", ready: "pronto"};

// Fica acima dos filtros para aparecer qualquer que seja a etapa ou o tipo selecionado.
function cancelledNotice(cancelled) {
  const notice = node("section", "", "kitchen-cancelled");
  notice.setAttribute("aria-label", "Pedidos cancelados");
  notice.append(node("strong", cancelled.length === 1 ? "Pedido cancelado: não preparar" : "Pedidos cancelados: não preparar"));
  for (const order of cancelled) {
    const items = order.items.map(item => `${formatQuantity(item.quantity)} × ${item.product_name}`).join(", ");
    notice.append(node("p", [`#${orderNumber(order)}`, order.table_name, `estava ${stageText[stageOf(order)]}`, items].filter(Boolean).join(" • ")));
  }
  return notice;
}

export async function renderKitchenOperations(context) {
  const {queue, completedToday, cancelled, ops, opsMsg, action, api, service, buildTicket, showOps, rolesFor, branch, getFilter, setFilter, getModalityFilter, setModalityFilter, getCompletionDate, setCompletionDate} = context;
  if (cancelled.length) ops.append(cancelledNotice(cancelled));
  if (getFilter() === "completed") {
    const historyBar = node("div", "", "kitchen-history-bar");
    const historySummary = node("div", "", "kitchen-history-summary");
    historySummary.append(
      node("strong", "Pedidos finalizados"),
      node("span", `${queue.length} ${queue.length === 1 ? "pedido neste dia" : "pedidos neste dia"}`),
    );
    const dateLabel = node("label", "Dia dos pedidos finalizados");
    const dateInput = document.createElement("input");
    dateInput.type = "date";
    dateInput.required = true;
    dateInput.value = getCompletionDate();
    dateInput.onchange = () => {
      if (!dateInput.value || dateInput.value === getCompletionDate()) return;
      setCompletionDate(dateInput.value);
      showOps("kitchen").catch(() => { opsMsg.textContent = "Não foi possível carregar os pedidos deste dia."; });
    };
    dateLabel.append(dateInput);
    historyBar.append(historySummary, dateLabel);
    ops.append(historyBar);
  }

  const modalityFilters = node("nav", "", "kitchen-modality-filters");
  modalityFilters.setAttribute("aria-label", "Filtrar por tipo de atendimento");
  for (const [value, label] of [["", "Todos"], ["delivery", "Entrega"], ["pickup", "Retirada"], ["takeaway", "Para levar"], ["table", "Mesa"]]) {
    const button = node("button", "", "kitchen-modality-filter");
    button.type = "button";
    button.dataset.modality = value;
    if (value) withIcon(button, value);
    const count = value ? queue.filter(order => order.modality === value).length : queue.length;
    button.append(document.createTextNode(label), node("span", String(count), "kitchen-filter-count"));
    button.setAttribute("aria-pressed", String(getModalityFilter() === value));
    button.onclick = () => { setModalityFilter(value); applyModality(); };
    modalityFilters.append(button);
  }
  const historyButton = node("button", "", "kitchen-modality-filter kitchen-history-filter");
  historyButton.type = "button";
  historyButton.setAttribute("aria-pressed", String(getFilter() === "completed"));
  historyButton.append(
    document.createTextNode(getFilter() === "completed" ? "Voltar à fila" : "Finalizados"),
    node("span", String(completedToday.length), "kitchen-filter-count"),
  );
  historyButton.onclick = () => {
    setFilter(getFilter() === "completed" ? "pending" : "completed");
    showOps("kitchen").catch(() => { opsMsg.textContent = "Não foi possível carregar os pedidos."; });
  };
  modalityFilters.append(historyButton);
  ops.append(modalityFilters);

  const board = node("div", "", "kitchen-board");
  const filters = node("nav", "", "kitchen-filters");
  filters.setAttribute("aria-label", "Etapas dos pedidos");
  for (const [state, title] of stages.filter(([state]) => state !== "completed")) {
    const filter = node("button", "", "kitchen-filter");
    filter.type = "button";
    filter.dataset.state = state;
    filter.append(node("span", title, "kitchen-filter-label"), node("span", String(queue.filter(order => order.production_status === state).length), "kitchen-filter-count"));
    filter.setAttribute("aria-pressed", String(getFilter() === state));
    filter.onclick = () => {
      if (state === "completed" && getFilter() === "completed" && matchMedia("(min-width: 761px)").matches) {
        setFilter("pending");
        showOps("kitchen").catch(() => { opsMsg.textContent = "Não foi possível carregar os pedidos. Confira a conexão."; });
        return;
      }
      const historyChanged = (getFilter() === "completed") !== (state === "completed");
      setFilter(state);
      if (historyChanged) {
        showOps("kitchen").catch(() => { opsMsg.textContent = "Não foi possível carregar os pedidos. Confira a conexão."; });
        return;
      }
      filters.querySelectorAll("button").forEach(button => button.setAttribute("aria-pressed", String(button.dataset.state === state)));
      board.querySelectorAll(".kitchen-column").forEach(column => column.classList.toggle("kitchen-selected", column.dataset.state === state));
    };
    filters.append(filter);
  }
  ops.append(filters);

  for (const [state, title] of stages) {
    const orders = queue.filter(order => order.production_status === state);
    if (state === "ready") orders.sort((a, b) => (a.ready_at ? Date.parse(a.ready_at) : Infinity) - (b.ready_at ? Date.parse(b.ready_at) : Infinity) || Date.parse(a.created_at) - Date.parse(b.created_at));
    if (state === "completed") orders.sort((a, b) => (b.completed_at ? Date.parse(b.completed_at) : 0) - (a.completed_at ? Date.parse(a.completed_at) : 0) || Date.parse(b.created_at) - Date.parse(a.created_at));
    const column = node("section", "", "kitchen-column");
    const head = node("div", "", "kitchen-column-head");
    column.dataset.state = state;
    column.classList.toggle("kitchen-selected", getFilter() === state);
    column.classList.toggle("kitchen-history-view", getFilter() === "completed");
    head.append(node("h3", title), node("span", String(orders.length)));
    column.append(head);
    const stopped = getFilter() === "completed" ? [] : cancelled.filter(order => stageOf(order) === state);
    if (!orders.length && !stopped.length) column.append(node("p", "Nenhum pedido nesta etapa.", "station-empty"));
    // Sem botões de ação: a ficha só permanece para avisar quem estava com ela.
    for (const order of stopped) {
      const ticket = buildTicket(order);
      ticket.classList.add("is-cancelled");
      ticket.dataset.modality = order.modality;
      column.append(ticket);
    }
    for (const order of orders) {
      const ticket = buildTicket(order);
      const buttons = node("div", "", "ticket-actions");
      ticket.dataset.modality = order.modality;
      const print = action("Imprimir", () => printTicket(ticket), "print");
      print.onclick = () => printTicket(ticket);
      buttons.append(print);
      const next = {pending: "preparing", preparing: "ready"}[order.production_status];
      if (next) {
        const nextButton = action(next === "ready" ? "Marcar pronto" : "Iniciar preparo", async () => {
          const updated = await api(service(`production/${order.id}/`), "PATCH", {production_status: next});
          showActionSuccess(next === "ready" ? "Pedido pronto" : "Preparo iniciado", `Pedido #${orderNumber(updated)}`);
          await showOps("kitchen");
        }, "arrow");
        nextButton.classList.add("btn-primary");
        buttons.append(nextButton);
      }
      if (order.production_status === "ready" && order.modality === "table" && rolesFor(branch).some(role => ["owner", "manager", "attendant", "cashier"].includes(role))) {
        const complete = action("Entregue à mesa", async () => {
          const completed = await api(service(`orders/${order.id}/complete/`), "POST", {});
          showActionSuccess("Entregue à mesa", `Pedido #${orderNumber(completed)} confirmado`);
          await showOps("kitchen");
        }, "arrow");
        complete.classList.add("btn-primary");
        buttons.append(complete);
      }
      ticket.append(buttons);
      column.append(ticket);
    }
    board.append(column);
  }
  ops.append(board);

  function applyModality() {
    const modality = getModalityFilter();
    modalityFilters.querySelectorAll("button[data-modality]").forEach(button => button.setAttribute("aria-pressed", String(button.dataset.modality === modality)));
    for (const column of board.querySelectorAll(".kitchen-column")) {
      const tickets = [...column.querySelectorAll(".kitchen-ticket")];
      let shown = 0, visible = 0;
      for (const ticket of tickets) {
        ticket.hidden = !!modality && ticket.dataset.modality !== modality;
        if (ticket.hidden) continue;
        visible++;
        if (!ticket.classList.contains("is-cancelled")) shown++;
      }
      column.querySelector(".kitchen-column-head span").textContent = String(shown);
      let empty = column.querySelector(".station-empty");
      if (!empty) { empty = node("p", "", "station-empty"); column.append(empty); }
      empty.textContent = modality ? "Nenhum pedido deste tipo nesta etapa." : "Nenhum pedido nesta etapa.";
      empty.hidden = visible > 0;
      const stage = filters.querySelector(`button[data-state="${column.dataset.state}"]`);
      if (stage) {
        stage.querySelector(".kitchen-filter-label").textContent = ({pending: "Aguardando", preparing: "Em preparo", ready: "Prontos"})[column.dataset.state];
        stage.querySelector(".kitchen-filter-count").textContent = String(shown);
      }
    }
  }
  applyModality();
}
