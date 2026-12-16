import {node} from "../dom.js";
import {editInPlace, field} from "../station-helpers.js";
import {showActionSuccess} from "../feedback.js";

// Mesas e terminais têm o mesmo ciclo: nome, ativo ou não, e um uso em aberto que impede desativar.
export const pointKinds = {
  table: {
    path: "tables/", noun: "Mesa", on: "Ativa", off: "Desativada", created: "Mesa cadastrada", updated: "Mesa atualizada",
    field: "Nome da mesa", create: "Criar mesa", busy: "Conta aberta", empty: "Nenhuma mesa cadastrada.",
    deactivate: "Ela sairá do atendimento, mas continuará nos pedidos antigos.",
  },
  terminal: {
    path: "cash/terminals/", noun: "Terminal", on: "Ativo", off: "Desativado", created: "Terminal cadastrado", updated: "Terminal atualizado",
    field: "Nome do terminal", create: "Criar terminal", busy: "Caixa aberto", empty: "Nenhum terminal cadastrado.",
    deactivate: "Não será possível abrir caixa nele, mas o histórico continua.",
  },
};

export function renderServicePoints(context) {
  const {kind, points, api, service, action, form, reload} = context;
  const text = pointKinds[kind];

  const name = field(text.field);
  name.input.maxLength = 80;
  const creator = form([name], text.create, async () => {
    await api(service(text.path), "POST", {name: name.input.value});
    showActionSuccess(text.created, name.input.value);
    await reload();
  });

  const list = node("div", "", "admin-entity-list point-list");
  if (!points.length) list.append(node("p", text.empty, "admin-summary"));

  async function change(point, changes, title) {
    const updated = await api(service(`${text.path}${point.id}/`), "PATCH", changes);
    showActionSuccess(title, updated.name);
    await reload();
  }

  function editButton(point, line) {
    return action("Editar", () => {
      const input = field(text.field, "text", point.name);
      input.input.maxLength = 80;
      editInPlace(form, line, [input], () => change(point, {name: input.input.value}, text.updated));
    });
  }

  function accessButton(point) {
    const button = action(point.active ? "Desativar" : "Reativar", async () => {
      // Com uso em aberto o servidor recusa e explica, então não há o que confirmar.
      if (point.active && !point.in_use && !confirm(`Desativar ${point.name}? ${text.deactivate}`)) return;
      await change(point, {active: !point.active}, point.active ? `${text.noun} desativad${kind === "table" ? "a" : "o"}` : `${text.noun} reativad${kind === "table" ? "a" : "o"}`);
    });
    button.classList.add(point.active ? "btn-danger-quiet" : "btn-success-quiet");
    return button;
  }

  // Ativos primeiro; "Mesa 2" antes de "Mesa 10".
  const ordered = [...points].sort((a, b) => Number(b.active) - Number(a.active) || a.name.localeCompare(b.name, "pt-BR", {numeric: true}));
  for (const point of ordered) {
    const line = node("div", "", "admin-entity-row point-row");
    line.classList.toggle("is-archived", !point.active);
    const info = node("div", "", "station-row-info");
    info.append(
      node("strong", point.name),
      node("small", (point.active ? text.on : text.off) + (point.in_use ? ` • ${text.busy}` : "")),
    );
    const controls = node("div", "", "admin-row-actions");
    controls.append(editButton(point, line), accessButton(point));
    line.append(info, controls);
    list.append(line);
  }
  return [creator, list];
}
