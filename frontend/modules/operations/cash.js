import {money} from "../domain.js";
import {node} from "../dom.js";
import {field, orderDate, pick, row} from "../station-helpers.js";
import {showActionSuccess} from "../feedback.js";

export async function renderCashOperations(context) {
  const {all, api, service, ops, action, form, showOps, cashPanel} = context;
  const [terminals, sessions] = await Promise.all([
    all(service("cash/terminals/")),
    all(service("cash/sessions/")),
  ]);
  const open = sessions.filter(session => !session.closed_at);
  const closed = sessions.filter(session => session.closed_at);

  const hero = node("section", "", "station-hero cash-hero");
  const heroCopy = node("div", "", "station-hero-copy");
  heroCopy.append(
    node("span", "OPERAÇÃO FINANCEIRA", "station-hero-eyebrow"),
    node("h2", "Caixa do dia"),
    node("p", "Abra, acompanhe e confira cada sessão com o histórico preservado."),
  );
  const heroStats = node("div", "", "station-hero-stats");
  const openStat = node("div", "", "station-hero-stat");
  openStat.append(node("strong", String(open.length)), node("span", open.length === 1 ? "caixa aberto" : "caixas abertos"));
  const terminalStat = node("div", "", "station-hero-stat");
  terminalStat.append(node("strong", String(terminals.filter(item => item.active).length)), node("span", "terminais ativos"));
  heroStats.append(openStat, terminalStat);
  hero.append(heroCopy, heroStats);
  ops.append(hero);

  ops.append(node("p", "Abra o caixa para registrar recebimentos. Acesse Pedidos para localizar uma venda ou conta de mesa.", "ops-help"));
  const shortcuts = node("div", "", "station-toolbar");
  shortcuts.append(
    action("Ver pedidos e receber", () => showOps("orders"), "orders"),
    action("Atualizar", () => showOps("cash"), "refresh"),
  );
  ops.append(shortcuts, node("h3", "Caixas abertos", "ops-section-title"));

  if (!open.length) ops.append(node("p", "Nenhum caixa aberto por este usuário.", "station-empty"));
  for (const session of open) {
    const info = node("div", "", "station-row-info");
    info.append(
      node("strong", terminals.find(item => item.id === session.terminal)?.name || "Terminal"),
      node("small", `Aberto em ${orderDate(session.opened_at)} • Saldo inicial ${money(session.opening_amount)}`),
    );
    ops.append(row(info, action("Conferir", () => cashPanel(session.id), "cash")));
  }

  const available = terminals.filter(terminal => terminal.active && !open.some(session => session.terminal === terminal.id));
  if (available.length) {
    const terminal = pick("Terminal", available);
    const amount = field("Saldo inicial em dinheiro", "number", "0");
    ops.append(
      node("h3", "Abrir caixa", "ops-section-title"),
      form([terminal, amount], "Abrir caixa", async () => {
        await api(service("cash/sessions/"), "POST", {terminal_id: terminal.input.value, opening_amount: amount.input.value});
        showActionSuccess("Caixa aberto", "Abertura registrada");
        await showOps("cash");
      }),
    );
  } else if (!terminals.some(terminal => terminal.active)) {
    ops.append(node("p", "Nenhum terminal ativo. Peça à gestão para cadastrar ou reativar um terminal.", "station-empty"));
  }

  if (closed.length) {
    ops.append(node("h3", "Sessões fechadas", "ops-section-title"));
    for (const session of closed) {
      const info = node("div", "", "station-row-info");
      info.append(
        node("strong", terminals.find(item => item.id === session.terminal)?.name || "Terminal"),
        node("small", `Fechado em ${orderDate(session.closed_at)}`),
      );
      ops.append(row(info, action("Consultar", () => cashPanel(session.id))));
    }
  }
}
