import {node} from "../dom.js";
import {editInPlace, field, iconAction} from "../station-helpers.js";
import {showActionSuccess} from "../feedback.js";
import {icon} from "../ui.js";

// Categorias, mesas e terminais têm o mesmo ciclo: nome, em uso ou não, e nada é apagado.
export const listKinds = {
  category: {
    path: "categories/", maxLength: 120, field: "Nome da categoria", empty: "Nenhuma categoria cadastrada.",
    updated: "Categoria atualizada", on: "Ativa", off: "Arquivada",
    remove: "Arquivar", removed: "Categoria arquivada", restored: "Categoria reativada",
  },
  table: {
    path: "tables/", maxLength: 80, field: "Nome da mesa", empty: "Nenhuma mesa cadastrada.",
    created: "Mesa cadastrada", updated: "Mesa atualizada", on: "Ativa", off: "Desativada", busy: "Conta aberta",
    remove: "Desativar", removed: "Mesa desativada", restored: "Mesa reativada",
    consequence: "Ela sairá do atendimento, mas continuará nos pedidos antigos.",
  },
  terminal: {
    path: "cash/terminals/", maxLength: 80, field: "Nome do terminal", empty: "Nenhum terminal cadastrado.",
    created: "Terminal cadastrado", updated: "Terminal atualizado", on: "Ativo", off: "Desativado", busy: "Caixa aberto",
    remove: "Desativar", removed: "Terminal desativado", restored: "Terminal reativado",
    consequence: "Não será possível abrir caixa nele, mas o histórico continua.",
  },
};

export function renderNamedList(context) {
  const {kind, items, url, glyph, api, action, form, reload} = context;
  const text = listKinds[kind];
  const detail = context.detail || (item => (item.active ? text.on : text.off) + (item.in_use ? ` • ${text.busy}` : ""));
  // Sem texto de confirmação, a ação segue direto: o servidor recusa e explica o motivo.
  const question = context.question || (item => (item.in_use ? "" : `${text.remove} ${item.name}? ${text.consequence}`));

  const list = node("div", "", "admin-entity-list admin-simple-list named-list");
  if (!items.length) list.append(node("p", text.empty, "admin-summary"));

  async function change(item, changes, title) {
    const updated = await api(url(`${text.path}${item.id}/`), "PATCH", changes);
    showActionSuccess(title, updated.name);
    await reload();
  }

  function editButton(item, line) {
    const button = action("Editar", () => {
      if (context.edit) return context.edit(item);
      const input = field(text.field, "text", item.name);
      input.input.maxLength = text.maxLength;
      editInPlace(form, line, [input], () => change(item, {name: input.input.value}, text.updated));
    });
    return iconAction(button, "edit", `Editar ${item.name}`);
  }

  function accessButton(item) {
    const button = action(item.active ? text.remove : "Reativar", async () => {
      const message = item.active ? question(item) : "";
      if (message && !confirm(message)) return;
      await change(item, {active: !item.active}, item.active ? text.removed : text.restored);
    });
    button.classList.add(item.active ? "btn-danger-quiet" : "btn-success-quiet");
    return iconAction(button, item.active ? "archive" : "restore", `${item.active ? text.remove : "Reativar"} ${item.name}`);
  }

  // Ativos primeiro; "Mesa 2" antes de "Mesa 10".
  const ordered = [...items].sort((a, b) => Number(b.active) - Number(a.active) || a.name.localeCompare(b.name, "pt-BR", {numeric: true}));
  for (const item of ordered) {
    const line = node("div", "", "admin-entity-row named-row");
    if (context.rowClass) line.classList.add(context.rowClass);
    line.classList.toggle("is-archived", !item.active);
    const info = node("div", "", "station-row-info");
    info.append(node("strong", item.name), node("small", detail(item)));
    const controls = node("div", "", "admin-row-actions");
    controls.append(editButton(item, line), accessButton(item));
    const visual = node("span", "", "admin-list-icon");
    visual.append(context.visual?.(item) || icon(glyph));
    line.append(visual, info, controls);
    list.append(line);
  }
  return list;
}
