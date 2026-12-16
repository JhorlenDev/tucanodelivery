import {money} from "../domain.js";
import {node} from "../dom.js";
import {field, orderDate, pick, row} from "../station-helpers.js";
import {showActionSuccess} from "../feedback.js";

const methodNames = {cash: "Dinheiro", pix: "Pix", credit: "Crédito", debit: "Débito", other: "Outro"};

export function createPaymentPanels(context) {
  const {api, all, service, ops, action, form, keyed, showOps, canReverse} = context;

  function reversalForm(payment, sessions, sessionOptions, reload) {
    const amount = field("Valor a estornar", "number", payment.reversible_amount);
    amount.input.min = "0.01";
    amount.input.max = payment.reversible_amount;
    const reason = field("Motivo do estorno");
    reason.input.maxLength = 250;
    const fields = [amount, reason];
    let drawer = null;
    if (payment.method === "cash") {
      if (!sessions.length) return node("p", "Abra um caixa para devolver dinheiro.", "ops-help");
      drawer = pick("Caixa que devolve o dinheiro", sessionOptions);
      if (sessions.length === 1) drawer.input.value = sessions[0].id;
      fields.unshift(drawer);
    }
    const wrapper = node("div", "");
    wrapper.append(
      node("p", "Registre apenas valores que você já devolveu. O sistema não movimenta Pix nem cartão.", "ops-help"),
      form(fields, "Registrar estorno", async () => {
        // Pix e cartão entram na conferência do caixa original, se ele ainda estiver aberto.
        const original = sessions.find(item => item.id === payment.cash_session);
        await keyed(`payments/${payment.id}/reversals/`, {amount: amount.input.value, reason: reason.input.value, cash_session_id: drawer ? drawer.input.value : original?.id ?? null});
        showActionSuccess("Estorno registrado", money(amount.input.value));
        await reload();
      }, "refresh"),
    );
    return wrapper;
  }

  function paymentEntry(payment, sessions, sessionOptions, reload) {
    const entry = node("div", "");
    const info = node("div", "", "station-row-info");
    info.append(node("strong", `${methodNames[payment.method] || payment.method} • ${money(payment.amount)}`), node("small", orderDate(payment.created_at)));
    for (const reversal of payment.reversals) info.append(node("small", `Estorno de ${money(reversal.amount)} em ${orderDate(reversal.created_at)}: ${reversal.reason}`));
    const line = row(info);
    entry.append(line);
    if (canReverse() && Number(payment.reversible_amount) > 0) {
      const button = action("Estornar", () => {
        button.hidden = true;
        entry.append(reversalForm(payment, sessions, sessionOptions, reload));
      });
      line.append(button);
    }
    return entry;
  }

  async function paymentPanel(type, id) {
    const [balance, sessions, terminals, payments] = await Promise.all([
      api(service(`finance/${type}/${id}/balance/`)),
      all(service("cash/sessions/?state=open")),
      all(service("cash/terminals/")),
      all(service(`payments/?${type}=${id}`)),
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

    const sessionOptions = sessions.map(item => ({id: item.id, name: `${terminals.find(terminal => terminal.id === item.terminal)?.name || "Terminal"} • aberto ${orderDate(item.opened_at)}`}));
    const session = pick("Caixa aberto", sessionOptions);
    const method = pick("Forma de pagamento", Object.entries(methodNames).map(([id, name]) => ({id, name})));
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
    if (payments.length) {
      ops.append(node("h3", "Recebimentos registrados", "ops-section-title"));
      for (const payment of payments) ops.append(paymentEntry(payment, sessions, sessionOptions, () => paymentPanel(type, id)));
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
    const names = {...methodNames, supply: "Suprimentos", withdrawal: "Sangrias"};
    for (const [title, values] of [["Recebimentos", summary.received_by_method], ["Estornos", summary.reversed_by_method], ["Movimentos", summary.movements_by_kind]]) {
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
