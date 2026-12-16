import {formatQuantity, modalityLabels, money, orderNumber, paymentMethodLabels} from "../domain.js";
import {node} from "../dom.js";
import {orderDate, row} from "../station-helpers.js";

// O dia começa e termina no fuso do aparelho; o servidor recebe os instantes.
function dayPeriod(day) {
  const [year, month, date] = day.split("-").map(Number);
  return new URLSearchParams({
    start: new Date(year, month - 1, date).toISOString(),
    end: new Date(year, month - 1, date + 1).toISOString(),
  });
}

const dayTitle = day => new Date(day + "T12:00:00").toLocaleDateString("pt-BR", {weekday: "long", day: "2-digit", month: "2-digit", year: "numeric"});

function entry(title, detail, value) {
  const info = node("div", "", "station-row-info");
  info.append(node("strong", title));
  if (detail) info.append(node("small", detail));
  return row(info, node("strong", value, "report-value"));
}

function section(title, lines, emptyText) {
  return [node("h3", title, "ops-section-title"), ...(lines.length ? lines : [node("p", emptyText, "station-empty")])];
}

function tiles(values) {
  const grid = node("div", "", "amount-grid");
  for (const [label, value] of values) {
    const tile = node("div", "", "amount-tile");
    tile.append(node("span", label), node("strong", value));
    grid.append(tile);
  }
  return grid;
}

function openEntry(item) {
  const isTab = item.kind === "tab";
  const title = isTab
    ? [item.table || "Comanda", item.label].filter(Boolean).join(" • ")
    : `Pedido #${orderNumber(item.orders[0])} • ${modalityLabels[item.modality] || item.modality}`;
  const detail = [`Desde ${orderDate(item.since)}`];
  if (isTab) detail.push("Pedidos " + item.orders.map(order => "#" + orderNumber(order)).join(", "));
  if (Number(item.paid)) detail.push(`Total ${money(item.total)}, recebido ${money(item.paid)}`);
  return entry(title, detail.join(" • "), money(item.balance));
}

function openSection(title, block, emptyText) {
  const lines = block.items.map(openEntry);
  if (block.count > lines.length) lines.push(node("p", `Mostrando as ${lines.length} mais antigas de ${block.count}.`, "station-empty"));
  return section(`${title} (${block.count})`, lines, emptyText);
}

function reportContent(data) {
  const {sales, payments, products, cancellations, reversals, open} = data;
  const methodName = method => paymentMethodLabels[method] || method;
  return [
    tiles([
      ["Total vendido", money(sales.total)],
      ["Recebido líquido", money(payments.net)],
      ["A receber do dia", money(open.period.total)],
      ["A receber de antes", money(open.before.total)],
      ["Pedidos", String(sales.orders)],
      ["Ticket médio", money(sales.average)],
      ["Estornado", money(payments.reversed)],
      ["Cancelado", money(cancellations.total)],
    ]),
    ...openSection("A receber deste dia", open.period, "Nada a receber dos pedidos deste dia."),
    ...(open.before.count ? openSection("Em aberto de dias anteriores", open.before) : []),
    ...section("Recebido por forma de pagamento", payments.methods.map(item => entry(
      methodName(item.method),
      Number(item.reversed) ? `Recebido ${money(item.received)} • Estornado ${money(item.reversed)}` : "",
      money(item.net),
    )), "Nenhum recebimento neste dia."),
    ...section("Produtos mais vendidos", products.map((item, index) => entry(
      `${index + 1}. ${item.name}`,
      `Quantidade: ${formatQuantity(item.quantity)}`,
      money(item.total),
    )), "Nenhum produto vendido neste dia."),
    ...section(`Cancelamentos (${cancellations.count})`, cancellations.items.map(item => entry(
      "Pedido #" + orderNumber(item),
      `${orderDate(item.cancelled_at)} • por ${item.cancelled_by_name || "não registrado"} • Motivo: ${item.reason || "não informado"}`,
      money(item.total),
    )), "Nenhum pedido cancelado neste dia."),
    ...section(`Estornos (${reversals.length})`, reversals.map(item => entry(
      methodName(item.method),
      `${orderDate(item.created_at)} • por ${item.recorded_by_name} • Motivo: ${item.reason}`,
      money(item.amount),
    )), "Nenhum estorno neste dia."),
  ];
}

export async function renderReportOperations(context) {
  const {api, service, ops, opsMsg, getDay, setDay, today} = context;
  const header = node("div", "", "report-header");
  const title = node("div", "", "station-row-info");
  const heading = node("strong");
  title.append(heading, node("small", "Vendido conta os pedidos feitos no dia, e Recebido, o dinheiro que entrou no dia. A receber é o que continua em aberto agora."));
  const label = node("label", "Dia");
  const input = document.createElement("input");
  input.type = "date";
  input.required = true;
  input.max = today();
  input.value = getDay();
  label.append(input);
  header.append(title, label);
  const results = node("div", "", "report-results");
  ops.append(header, results);

  // Só os números são trocados, para o campo de data não perder o foco durante a digitação.
  let latest = 0;
  async function load(day) {
    const turn = ++latest;
    heading.textContent = (day === today() ? "Vendas de hoje, " : "Vendas de ") + dayTitle(day);
    results.setAttribute("aria-busy", "true");
    results.replaceChildren(node("p", "Carregando…", "station-empty"));
    try {
      const data = await api(service("reports/sales/?" + dayPeriod(day)));
      if (turn === latest) results.replaceChildren(...reportContent(data));
    } catch (error) {
      if (turn === latest) results.replaceChildren();
      throw error;
    } finally {
      if (turn === latest) results.removeAttribute("aria-busy");
    }
  }
  input.onchange = () => {
    // Ao digitar o ano, o campo passa por datas como 0002; essas são ignoradas.
    if (!input.value || input.value < "2000-01-01" || input.value > today() || input.value === getDay()) return;
    setDay(input.value);
    opsMsg.textContent = "";
    load(input.value).catch(error => { opsMsg.textContent = error.message; });
  };
  await load(getDay());
}
