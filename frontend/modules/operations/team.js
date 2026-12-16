import {node} from "../dom.js";
import {editInPlace, field, pick} from "../station-helpers.js";
import {showActionSuccess} from "../feedback.js";

export const roleNames = {owner: "Proprietário", manager: "Gerente", attendant: "Atendimento", kitchen: "Cozinha", cashier: "Caixa", courier: "Entregador"};

// Quem pode fazer o quê vem do servidor (can_edit_account, can_manage_access).
export function renderTeamList(context) {
  const {members, api, branch, action, form, roleOptions, reload, onSelfChange} = context;
  const list = node("div", "", "admin-entity-list member-list");
  const url = member => `/api/v1/branches/${branch}/team/${member.id}/`;

  function editButton(member, line) {
    return action("Editar", () => {
      const fields = [];
      let name = null, role = null;
      if (member.can_edit_account) {
        name = field("Nome completo", "text", member.name);
        name.input.maxLength = 150;
        fields.push(name);
      }
      if (member.can_manage_access) {
        role = pick("Função", roleOptions);
        role.input.value = member.role;
        fields.push(role);
      }
      editInPlace(form, line, fields, async () => {
        const changes = {};
        if (name) changes.name = name.input.value;
        if (role) changes.role = role.input.value;
        const updated = await api(url(member), "PATCH", changes);
        if (member.is_self) onSelfChange({name: updated.name});
        showActionSuccess("Funcionário atualizado", updated.name);
        await reload();
      });
    });
  }

  function passwordButton(member, line) {
    return action("Trocar senha", () => {
      const fields = [];
      let current = null;
      if (member.is_self) {
        current = field("Senha atual", "password");
        current.input.autocomplete = "current-password";
        fields.push(current);
      }
      const password = field("Nova senha", "password");
      const repeat = field("Repita a nova senha", "password");
      for (const item of [password, repeat]) {
        item.input.minLength = 10;
        item.input.maxLength = 128;
        item.input.autocomplete = "new-password";
      }
      fields.push(password, repeat);
      const editor = editInPlace(form, line, fields, async () => {
        if (password.input.value !== repeat.input.value) throw Error("As duas senhas novas não são iguais.");
        const body = {password: password.input.value};
        if (current) body.current_password = current.input.value;
        const result = await api(url(member) + "password/", "POST", body);
        if (member.is_self) onSelfChange({tokens: result});
        showActionSuccess("Senha trocada", member.name);
        await reload();
      });
      editor.prepend(node("strong", `Nova senha de ${member.name}`, "inline-edit-title"));
    });
  }

  function accessButton(member) {
    const button = action(member.active ? "Desativar" : "Reativar", async () => {
      if (member.active && !confirm(`Desativar o acesso de ${member.name}? A pessoa deixa de usar esta filial imediatamente. O que ela registrou continua no histórico.`)) return;
      await api(url(member), "PATCH", {active: !member.active});
      showActionSuccess(member.active ? "Acesso desativado" : "Acesso reativado", member.name);
      await reload();
    });
    button.classList.add(member.active ? "btn-danger-quiet" : "btn-success-quiet");
    return button;
  }

  // Ativos primeiro; os desativados continuam visíveis para poderem voltar.
  for (const member of [...members].sort((a, b) => Number(b.active) - Number(a.active))) {
    const line = node("div", "", "admin-entity-row member-row");
    line.classList.toggle("is-archived", !member.active);
    const info = node("div", "", "station-row-info");
    info.append(
      node("strong", member.name + (member.is_self ? " (você)" : "")),
      node("small", `Usuário: ${member.username}${member.active ? "" : " • Acesso desativado"}`),
    );
    const controls = node("div", "", "admin-row-actions");
    if (member.can_edit_account || member.can_manage_access) controls.append(editButton(member, line));
    if (member.can_edit_account) controls.append(passwordButton(member, line));
    if (member.can_manage_access) controls.append(accessButton(member));
    line.append(info, node("span", roleNames[member.role] || member.role, "team-role"), controls);
    list.append(line);
  }
  return list;
}
