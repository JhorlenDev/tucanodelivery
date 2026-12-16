import {money, choiceRule} from "../domain.js";
import {node} from "../dom.js";
import {field} from "../station-helpers.js";
import {showActionSuccess} from "../feedback.js";

// Adicionais de um produto: grupos de escolha (sabores, molhos, extras) e suas opções.
export async function renderProductOptions(context) {
  const {all, api, catalog, productId, ops, action, form, showOps, onChange} = context;

  async function save(path, method, payload, title, detail) {
    await api(catalog(path), method, payload);
    showActionSuccess(title, detail);
    await render();
  }

  // Ativos primeiro; os arquivados continuam visíveis para poderem voltar.
  const activeFirst = items => [...items].sort((a, b) => Number(b.active) - Number(a.active));

  const toggleButton = (item, run) => {
    const button = action(item.active ? "Arquivar" : "Reativar", run);
    button.classList.add(item.active ? "btn-danger-quiet" : "btn-success-quiet");
    return button;
  };

  const wholeNumber = (label, value, min) => {
    const result = field(label, "number", String(value));
    result.input.step = "1";
    result.input.min = String(min);
    result.input.inputMode = "numeric";
    return result;
  };

  const nameField = (label, value = "") => {
    const result = field(label, "text", value);
    result.input.maxLength = 120;
    return result;
  };

  // Troca a linha (ou o cabeçalho do grupo) pelo formulário de edição, sem sair da tela.
  function editInPlace(target, fields, run) {
    const editor = form(fields, "Salvar", run, "check");
    editor.classList.add("option-edit-form");
    const cancel = node("button", "Cancelar", "btn");
    cancel.type = "button";
    cancel.onclick = () => editor.replaceWith(target);
    editor.append(cancel);
    target.replaceWith(editor);
    fields[0].input.focus();
  }

  function optionRow(option) {
    const line = node("div", "", "admin-entity-row option-row");
    line.classList.toggle("is-archived", !option.active);
    const info = node("div", "", "station-row-info");
    const price = Number(option.price_delta) ? "+ " + money(option.price_delta) : "Sem custo adicional";
    info.append(node("strong", option.name), node("small", price + (option.active ? "" : " • Arquivada")));
    const controls = node("div", "", "admin-row-actions");
    controls.append(
      action("Editar", () => {
        const name = nameField("Nome da opção", option.name);
        const delta = field("Preço adicional", "number", option.price_delta);
        editInPlace(line, [name, delta], () => save(`options/${option.id}/`, "PATCH",
          {name: name.input.value, price_delta: delta.input.value}, "Opção atualizada", name.input.value));
      }),
      toggleButton(option, () => save(`options/${option.id}/`, "PATCH", {active: !option.active},
        option.active ? "Opção arquivada" : "Opção reativada", option.name)),
    );
    line.append(info, controls);
    return line;
  }

  function groupCard(group, options) {
    const card = node("section", "", "admin-card admin-card-wide option-group");
    card.classList.toggle("is-archived", !group.active);
    const head = node("div", "", "option-group-head");
    const title = node("div", "", "option-group-title");
    title.append(node("h3", group.name), node("p", choiceRule(group.min_choices, group.max_choices) + (group.active ? "" : " • Arquivado")));
    const controls = node("div", "", "admin-row-actions");
    controls.append(
      action("Editar grupo", () => {
        const name = nameField("Nome do grupo", group.name);
        const minimum = wholeNumber("Mínimo de escolhas", group.min_choices, 0);
        const maximum = wholeNumber("Máximo de escolhas", group.max_choices, 1);
        editInPlace(head, [name, minimum, maximum], () => save(`option-groups/${group.id}/`, "PATCH",
          {name: name.input.value, min_choices: Number(minimum.input.value), max_choices: Number(maximum.input.value)},
          "Grupo atualizado", name.input.value));
      }),
      toggleButton(group, async () => {
        if (group.active && !confirm(`Arquivar o grupo ${group.name}? Ele deixará de aparecer na venda; os pedidos antigos não mudam.`)) return;
        await save(`option-groups/${group.id}/`, "PATCH", {active: !group.active},
          group.active ? "Grupo arquivado" : "Grupo reativado", group.name);
      }),
    );
    head.append(title, controls);
    card.append(head);
    if (!group.active) return card;

    const available = options.filter(option => option.active).length;
    if (available < group.min_choices) {
      card.append(node("p", `Este grupo é obrigatório e pede ${group.min_choices} ${group.min_choices === 1 ? "opção ativa" : "opções ativas"}, mas tem ${available}. Enquanto isso, o produto não pode ser vendido.`, "option-warning is-blocking"));
    } else if (!available) {
      card.append(node("p", "Sem opções ativas: este grupo ainda não aparece na venda.", "option-warning"));
    }
    const list = node("div", "", "admin-entity-list");
    for (const option of activeFirst(options)) list.append(optionRow(option));
    card.append(list);

    const name = nameField("Nova opção");
    name.input.placeholder = "Ex.: Catupiry";
    const delta = field("Preço adicional", "number", "0");
    const add = form([name, delta], "Adicionar opção", () => save("options/", "POST",
      {group: group.id, name: name.input.value, price_delta: delta.input.value, active: true}, "Opção criada", name.input.value));
    add.classList.add("option-add-form");
    card.append(add);
    return card;
  }

  function newGroupCard(product, isFirst) {
    const card = node("section", "", "admin-card admin-card-wide");
    card.append(
      node("h3", isFirst ? "Criar o primeiro grupo" : "Novo grupo"),
      node("p", "Um grupo reúne escolhas do mesmo tipo, como “Molhos” ou “Tamanho”. Mínimo 0 deixa a escolha opcional; mínimo 1 ou mais obriga a escolher antes de vender."),
    );
    const name = nameField("Nome do grupo");
    name.input.placeholder = "Ex.: Adicionais";
    const minimum = wholeNumber("Mínimo de escolhas", 0, 0);
    const maximum = wholeNumber("Máximo de escolhas", 1, 1);
    const create = form([name, minimum, maximum], "Criar grupo", () => save("option-groups/", "POST",
      {product: product.id, name: name.input.value, min_choices: Number(minimum.input.value), max_choices: Number(maximum.input.value), active: true},
      "Grupo criado", name.input.value));
    create.classList.add("option-group-form");
    card.append(create);
    return card;
  }

  async function render() {
    const [product, groups, options] = await Promise.all([
      api(catalog(`products/${productId}/`)),
      all(catalog("option-groups/")),
      all(catalog("options/")),
    ]);
    onChange(groups, options);
    const back = action("Voltar para cadastros", () => showOps("admin"));
    back.classList.add("order-back");
    const screen = node("div", "", "admin-workspace options-screen");
    const intro = node("div", "", "options-intro");
    intro.append(node("h2", "Adicionais de " + product.name), node("p", "As escolhas abaixo aparecem quando o item é vendido. As alterações valem para novos pedidos."));
    screen.append(intro);
    const own = activeFirst(groups.filter(group => group.product === product.id));
    for (const group of own) screen.append(groupCard(group, options.filter(option => option.group === group.id)));
    screen.append(newGroupCard(product, !own.length));
    // Troca tudo de uma vez para a página não pular depois de cada alteração.
    ops.replaceChildren(back, screen);
  }

  await render();
  // Quem abre a partir do fim da lista de produtos precisa começar pelo topo da tela.
  ops.scrollIntoView({block: "start"});
}
