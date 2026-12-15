import {money} from "../domain.js";
import {node} from "../dom.js";
import {field, orderDate, pick, row} from "../station-helpers.js";
import {showActionSuccess} from "../feedback.js";

export function createPaymentPanels(context) {
  const {api, all, service, ops, action, form, keyed, showOps} = context;

  async function paymentPanel(type, id) {
    const [balance, sessions, terminals] = await Promise.all([
      api(service(`finance/${type}/${id}/balance/`)),
      all(service("cash/sessions/?state=open")),
      all(service("cash/terminals/")),
    ]);
    const back = action("Voltar para pedidos", () => showOps("orders"));
    back.classList.add("order-back");
    ops.replaceChildren(back, node("h2", type === "tab" ? "Conta da mesa" : "Recebimento do pedido"));
    const totals = node("div", "", "amount-grid");
    for (const [label, value] of [["Total", balance.total], ["Já recebido", balance.paid], ["Saldo a receber", balance.balance]]) {
      const tile = node("div", "", "amount-tile");
      tile.append(node("span", label), node("strong", money(value)));
      totals.append(tile);
    }
    ops.append(totals);
    if (Number(balance.balance) > 0 && !sessions.length) ops.append(node("p", "Abra um caixa em seu usuário antes de registrar um recebimento.", "ops-help"));

    const session = pick("Caixa aberto", sessions.map(item => ({id: item.id, name: `${terminals.find(terminal => terminal.id === item.terminal)?.name || "Terminal"} • aberto ${orderDate(item.opened_at)}`})));
    const method = pick("Forma de pagamento", [{id: "cash", name: "Dinheiro"}, {id: "pix", name: "Pix"}, {id: "credit", name: "Crédito"}, {id: "debit", name: "Débito"}, {id: "other", name: "Outro"}]);
    const amount = field("Valor recebido", "number", balance.balance);
    amount.input.min = "0.01";
    if (Number(balance.balance) > 0 && sessions.length) {
      ops.append(
        node("p", "Registre apenas valores que você já recebeu. Você pode lançar mais de uma forma de pagamento.", "ops-help"),
        form([session, method, amount], "Registrar valor recebido", async () => {
          await keyed("payments/", {[`${type}_id`]: id, cash_session_id: session.input.value, method: method.input.value, amount: amount.input.value});
          showActionSuccess("Recebimento registrado", "Valor lançado no caixa");
          await paymentPanel(type, id);
        }),
      );
    }
    if (type === "tab" && Number(balance.balance) === 0) {
      ops.append(
        node("p", "Saldo quitado. A conta só pode ser encerrada quando todos os pedidos estiverem entregues.", "ops-help"),
        action("Encerrar conta da mesa", async () => {
          await api(service(`tabs/${id}/close/`), "POST", {});
          showActionSuccess("Conta encerrada", "Encerramento confirmado");
          await showOps("orders");
        }),
      );
    }
  }

  async function cashPanel(id) {
    const path = `cash/sessions/${id}/`;
    const summary = await api(service(`${path}summary/`));
    const back = action("Voltar para caixa", () => showOps("cash"));
    back.classList.add("order-back");
    ops.replaceChildren(back, node("h2", summary.session.closed_at ? "Caixa fechado" : "Conferência do caixa"));
    const totals = node("div", "", "amount-grid");
    for (const [label, value] of [["Abertura", money(summary.session.opening_amount)], ["Dinheiro esperado", money(summary.expected_cash)], ["Diferença", summary.difference === null ? "—" : money(summary.difference)]]) {
      const tile = node("div", "", "amount-tile");
      tile.append(node("span", label), node("strong", value));
      totals.append(tile);
    }
    ops.append(totals);
    const names = {cash: "Dinheiro", pix: "Pix", credit: "Crédito", debit: "Débito", other: "Outro", supply: "Suprimentos", withdrawal: "Sangrias"};
    for (const [title, values] of [["Recebimentos", summary.received_by_method], ["Movimentos", summary.movements_by_kind]]) {
      ops.append(node("h3", title, "ops-section-title"));
      if (!Object.keys(values).length) ops.append(node("p", "Nenhum registro.", "station-empty"));
      for (const [key, value] of Object.entries(values)) ops.append(row(node("span", names[key] || key), node("strong", money(value))));
    }
    if (summary.session.closed_at) return;

    const kind = pick("Tipo de movimento", [{id: "supply", name: "Suprimento"}, {id: "withdrawal", name: "Sangria"}]);
    const amount = field("Valor", "number");
    const reason = field("Justificativa");
    amount.input.min = "0.01";
    ops.append(node("h3", "Registrar movimento", "ops-section-title"), form([kind, amount, reason], "Registrar movimento", async () => {
      await keyed(`${path}movements/`, {kind: kind.input.value, amount: amount.input.value, reason: reason.input.value});
      showActionSuccess("Movimento registrado", "Lançamento salvo");
      await cashPanel(id);
    }));
    const counted = field("Dinheiro contado", "number");
    ops.append(
      node("h3", "Fechar caixa", "ops-section-title"),
      node("p", "Conte o dinheiro físico antes de fechar. O sistema registrará a diferença.", "ops-help"),
      form([counted], "Fechar caixa", async () => {
        await api(service(`${path}close/`), "POST", {counted_amount: counted.input.value});
        showActionSuccess("Caixa fechado", "Conferência registrada");
        await cashPanel(id);
      }),
    );
  }

  return {paymentPanel, cashPanel};
}
