import {elapsedTime, formatQuantity, modalityLabels, money, orderDisplayStatus, orderNumber} from "./domain.js";
import {node} from "./dom.js";
import {orderDate} from "./station-helpers.js";
import {withIcon} from "./ui.js";

export function buildOrderTicket(order) {
  const ticket = node("article", "", "kitchen-ticket thermal-ticket");
  const brand = node("div", "", "ticket-brand");
  const brandHeading = document.createElement("div");
  brandHeading.append(node("strong", order.company_name || "Estabelecimento"), node("span", order.branch_name || ""));
  brand.append(brandHeading);

  const heading = node("div", "", "thermal-heading");
  heading.append(node("strong", "PEDIDO DE PRODUÇÃO"), node("span", `#${orderNumber(order)}`));
  ticket.append(brand, node("div", "", "ticket-divider"), heading);

  const meta = node("div", "", "thermal-meta");
  const modality = node("span", modalityLabels[order.modality] || order.modality, `ticket-modality modality-${order.modality}`);
  if (["table", "pickup", "delivery", "takeaway"].includes(order.modality)) withIcon(modality, order.modality);
  meta.append(node("span", new Date(order.created_at).toLocaleString("pt-BR")), modality);
  if (order.created_by_name) meta.append(node("span", `Atendido por: ${order.created_by_name}`));
  if (order.table_name) meta.append(node("strong", `${order.table_name}${order.account_label ? ` • ${order.account_label}` : ""}`));
  ticket.append(meta);

  if (order.production_status === "completed") {
    const completion = node("div", "", "completion-details");
    completion.append(
      node("strong", orderDisplayStatus(order)),
      node("span", order.completed_at ? `Em: ${orderDate(order.completed_at)}` : "Horário de finalização não registrado"),
      node("span", order.completed_by_name ? `Confirmado por: ${order.completed_by_name}` : "Responsável não registrado"),
    );
    if (order.completion_recipient) completion.append(node("span", `Recebido por: ${order.completion_recipient}`));
    ticket.append(completion);
  }

  if (order.production_status === "cancelled") {
    const cancellation = node("div", "", "cancellation-details");
    cancellation.append(node("strong", "PEDIDO CANCELADO"), node("span", `Motivo: ${order.cancellation_reason || "não registrado"}`));
    if (order.cancelled_by_name && order.cancelled_at) cancellation.append(node("span", `Por ${order.cancelled_by_name} em ${orderDate(order.cancelled_at)}`));
    ticket.append(cancellation);
  }

  if (order.preparation_started_at || order.ready_at) {
    const timing = node("div", "", "production-timing");
    if (order.preparation_started_at) {
      const elapsed = node("span", "", "production-elapsed");
      elapsed.dataset.start = order.preparation_started_at;
      // O cronômetro também para quando o pedido é cancelado.
      const end = order.ready_at || order.cancelled_at;
      if (end) elapsed.dataset.end = end;
      elapsed.textContent = `Preparo: ${elapsedTime(order.preparation_started_at, end)}`;
      timing.append(node("span", `Início: ${orderDate(order.preparation_started_at)}`), elapsed);
    }
    if (order.ready_at) timing.append(node("span", `Pronto: ${orderDate(order.ready_at)}`));
    ticket.append(timing);
  }

  ticket.append(node("div", "", "ticket-divider dashed"));
  const items = node("div", "", "thermal-items");
  for (const item of order.items) {
    const line = node("div", "", "thermal-item");
    line.append(node("div", `${formatQuantity(item.quantity)} × ${item.product_name}`, "thermal-item-main"), node("strong", money(Number(item.quantity) * Number(item.unit_price))));
    for (const option of item.options_snapshot || []) line.append(node("small", `+ ${option.name}`));
    if (item.note) line.append(node("em", `OBS: ${item.note}`));
    items.append(line);
  }
  ticket.append(items, node("div", "", "ticket-divider dashed"));

  const total = node("div", "", "thermal-total");
  total.append(node("span", "TOTAL"), node("strong", money(order.total)));
  ticket.append(total, node("p", order.production_status === "cancelled" ? "Não preparar este pedido." : "Confira os itens antes de iniciar o preparo.", "thermal-footer"));
  return ticket;
}
