import {money} from "../domain.js";
import {node} from "../dom.js";
import {field, pick} from "../station-helpers.js";
import {showActionSuccess} from "../feedback.js";
import {icon, withIcon} from "../ui.js";
import {categoryIcon, categoryIconPicker} from "../category-icons.js";

let activeAdminTab = "products";

export async function renderAdminOperations(context) {
  const {all, api, service, catalog, branch, branchesInfo, rolesFor, ops, opsMsg, action, form, renderStoreContext, showOps, showProductEditor} = context;
  const [categories, products, membersList, tables, terminals] = await Promise.all([
    all(catalog("categories/")),
    all(catalog("products/")),
    all(`/api/v1/branches/${branch}/team/`),
    all(service("tables/")),
    all(service("cash/terminals/")),
  ]);
  const currentBranch = branchesInfo.find(item => item.id === branch);
  const hero = node("section", "", "station-hero admin-hero");
  const heroCopy = node("div", "", "station-hero-copy");
  heroCopy.append(
    node("span", "CONFIGURAÇÃO DA FILIAL", "station-hero-eyebrow"),
    node("h2", currentBranch?.company?.name || "Central de gestão"),
    node("p", [currentBranch?.name, currentBranch?.city, "Central de gestão"].filter(Boolean).join(" • ")),
  );
  const heroStats = node("div", "", "station-hero-stats");
  for (const [value, label] of [[products.length, "produtos"], [categories.length, "categorias"], [membersList.filter(item => item.active).length, "pessoas ativas"]]) {
    const stat = node("div", "", "station-hero-stat");
    stat.append(node("strong", String(value)), node("span", label));
    heroStats.append(stat);
  }
  const heroSide = node("div", "", "admin-hero-side");
  const logout = withIcon(node("button", "Sair da conta", "admin-logout"), "logout");
  logout.type = "button";
  logout.onclick = () => document.getElementById("logout")?.click();
  heroSide.append(heroStats, logout);
  hero.append(heroCopy, heroSide);
  ops.append(hero);
  const tabs = node("nav", "", "admin-tabs");
  tabs.setAttribute("aria-label", "Áreas da gestão");
  const workspace = node("div", "", "admin-workspace");
  const panels = {};
  const tabOptions = [["products", "Produtos", products.length, "takeaway"], ["categories", "Categorias", categories.length, "menu"], ["tables", "Mesas", tables.length, "table"], ["terminals", "Terminais", terminals.length, "cash"], ["team", "Equipe", membersList.length, "user"], ["branch", "Filial", null, "store"]];
  const activateTab = name => {
    activeAdminTab = name;
    for (const button of tabs.querySelectorAll("button")) button.setAttribute("aria-selected", String(button.dataset.tab === name));
    for (const [key, panel] of Object.entries(panels)) panel.hidden = key !== name;
  };
  for (const [name, label, count, glyph] of tabOptions) {
    const button = withIcon(node("button", label, "admin-tab"), glyph);
    button.type = "button";
    button.dataset.tab = name;
    button.setAttribute("role", "tab");
    if (count !== null) button.append(node("span", String(count), "admin-tab-count"));
    button.onclick = () => activateTab(name);
    tabs.append(button);
    const panel = node("section", "", "admin-tab-panel admin-grid");
    panel.setAttribute("role", "tabpanel");
    panels[name] = panel;
    workspace.append(panel);
  }
  ops.append(tabs, workspace);
  const section = (title, description, panel, wide = false) => {
    const element = node("section", "", "admin-card");
    if (wide) element.classList.add("admin-card-wide");
    element.append(node("h3", title), node("p", description));
    panel.append(element);
    return element;
  };

  // Formulários ficam em diálogos, sem consumir a área de listagem.
  function createDialog(card, fields, label, save, submitLabel = "Salvar") {
    const dialog = node("dialog", "", "admin-dialog");
    dialog.setAttribute("aria-label", label);
    const heading = node("div", "", "admin-dialog-heading");
    const close = withIcon(node("button", "", "admin-dialog-close"), "close");
    close.type = "button"; close.setAttribute("aria-label", "Fechar formulário");
    close.onclick = () => dialog.close();
    heading.append(node("h3", label), close);
    const error = node("p", "", "admin-dialog-error"); error.setAttribute("role", "alert");
    const content = form(fields, submitLabel, async () => {
      error.textContent = "";
      try { await save(); if (dialog.open) dialog.close(); }
      catch (err) { error.textContent = err.message || "Não foi possível salvar."; }
    });
    const submit = content.querySelector('button[type="submit"]');
    submit.replaceChildren(icon("check"), document.createTextNode(submitLabel));
    const footer = node("div", "", "admin-editor-footer");
    const back = withIcon(node("button", "Voltar", "btn"), "back");
    back.type = "button"; back.onclick = () => dialog.close();
    footer.append(back, submit); content.append(footer);
    dialog.append(heading, error, content);
    const open = withIcon(node("button", label, "btn btn-primary admin-create"), "plus");
    const toolbar = node("div", "", "admin-toolbar");
    open.type = "button"; open.onclick = () => { error.textContent = ""; dialog.showModal(); };
    toolbar.append(open); card.append(toolbar, dialog);
  }
  function attachSearch(card, list, placeholder, filterCategories = null) {
    const wrap = node("label", "", "admin-search");
    const input = node("input", ""); input.type = "search"; input.placeholder = placeholder;
    input.setAttribute("aria-label", placeholder);
    wrap.append(icon("search"), input);
    const categoryFilter = filterCategories ? node("select", "", "admin-category-filter") : null;
    if (categoryFilter) {
      categoryFilter.setAttribute("aria-label", "Filtrar por categoria");
      for (const item of [{id: "", name: "Todas as categorias"}, ...filterCategories]) {
        const option = node("option", item.name); option.value = item.id; categoryFilter.append(option);
      }
    }
    const applyFilters = () => {
      const normalize = value => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("pt-BR");
      const query = normalize(input.value.trim());
      for (const row of list.children) row.hidden = !normalize(row.textContent).includes(query) || Boolean(categoryFilter?.value && row.dataset.category !== categoryFilter.value);
    };
    const toolbar = card.querySelector(".admin-toolbar");
    input.oninput = applyFilters;
    if (categoryFilter) categoryFilter.onchange = applyFilters;
    if (toolbar) { toolbar.prepend(wrap); if (categoryFilter) wrap.after(categoryFilter); } else { card.append(wrap); if (categoryFilter) card.append(categoryFilter); }
  }
  function simpleList(items, glyph) {
    const list = node("div", "", "admin-entity-list admin-simple-list");
    for (const item of items) {
      const row = node("div", "", "admin-entity-row");
      const visual = node("span", "", "admin-list-icon"); visual.append(icon(glyph));
      const info = node("div", "", "station-row-info"); info.append(node("strong", item.name));
      if (typeof item.active === "boolean") info.append(node("small", item.active ? "Ativo" : "Inativo"));
      row.append(visual, info); list.append(row);
    }
    if (!items.length) list.append(node("p", "Nenhum cadastro encontrado.", "admin-summary"));
    return list;
  }

  const branchCard = section("Empresa e filial", "Esses dados identificam o estabelecimento nas estações de atendimento e operação.", panels.branch, true);
  const companyName = field("Nome da empresa", "text", currentBranch?.company?.name || "");
  const branchName = field("Nome da filial", "text", currentBranch?.name || "");
  const city = field("Cidade / UF", "text", currentBranch?.city || "");
  companyName.input.maxLength = 180;
  branchName.input.maxLength = 180;
  const isOwner = rolesFor(branch).includes("owner");
  companyName.input.disabled = !isOwner;
  if (!isOwner) companyName.label.title = "Somente o proprietário pode alterar o nome da empresa.";
  city.input.required = false;
  city.input.maxLength = 120;
  city.input.placeholder = "Ex.: Manaus - AM";
  branchCard.append(form([companyName, branchName, city], "Salvar dados", async () => {
    const payload = {name: branchName.input.value, city: city.input.value};
    if (isOwner) payload.company_name = companyName.input.value;
    const result = await api(`/api/v1/branches/${branch}/`, "PATCH", payload);
    const target = branchesInfo.find(item => item.id === branch);
    if (target) {
      target.name = result.name;
      target.city = result.city;
      if (isOwner) target.company.name = companyName.input.value;
    }
    renderStoreContext();
    showActionSuccess("Cidade salva", "Filial atualizada");
    await showOps("admin");
    opsMsg.textContent = "Dados da empresa e da filial salvos.";
  }));

  const categoryCard = section("Categorias", "Organize os produtos do cardápio.", panels.categories, true);
  const name = field("Nome da categoria");
  const categoryGlyph = categoryIconPicker();
  createDialog(categoryCard, [name, categoryGlyph], "Nova categoria", async () => {
    await api(catalog("categories/"), "POST", {name: name.input.value, icon: categoryGlyph.input.value, active: true});
    showActionSuccess("Categoria criada", "Cadastro salvo");
    await showOps("admin");
  }, "Salvar categoria");
  const categoryList = node("div", "", "admin-entity-list admin-simple-list");
  for (const item of categories) {
    const row = node("div", "", "admin-entity-row category-row");
    const visual = node("span", "", "admin-list-icon");
    visual.append(categoryIcon(item.icon) || icon("menu"));
    const info = node("div", "", "station-row-info");
    info.append(node("strong", item.name), node("small", item.active ? "Ativa" : "Inativa"));
    const edit = withIcon(node("button", "", "btn admin-icon-action"), "edit");
    edit.type = "button"; edit.title = `Editar ${item.name}`; edit.setAttribute("aria-label", `Editar ${item.name}`);
    edit.onclick = () => {
      const editName = field("Nome da categoria", "text", item.name);
      const editGlyph = categoryIconPicker(item.icon || "");
      const dialog = node("dialog", "", "admin-dialog");
      dialog.setAttribute("aria-label", `Editar ${item.name}`);
      const heading = node("div", "", "admin-dialog-heading");
      const close = withIcon(node("button", "", "admin-dialog-close"), "close");
      close.type = "button"; close.setAttribute("aria-label", "Fechar"); close.onclick = () => dialog.close();
      heading.append(node("h3", "Editar categoria"), close);
      const error = node("p", "", "admin-dialog-error"); error.setAttribute("role", "alert");
      const editor = form([editName, editGlyph], "Salvar alterações", async () => {
        error.textContent = "";
        try {
          await api(catalog(`categories/${item.id}/`), "PATCH", {name: editName.input.value, icon: editGlyph.input.value});
          showActionSuccess("Categoria atualizada", editName.input.value);
          dialog.close(); await showOps("admin");
        } catch (err) { error.textContent = err.message || "Não foi possível salvar."; }
      });
      const save = editor.querySelector('button[type="submit"]');
      save.replaceChildren(icon("check"), document.createTextNode("Salvar alterações"));
      const footer = node("div", "", "admin-editor-footer");
      const back = withIcon(node("button", "Voltar", "btn"), "back");
      back.type = "button"; back.onclick = () => dialog.close();
      footer.append(back, save); editor.append(footer);
      dialog.append(heading, error, editor);
      dialog.addEventListener("close", () => dialog.remove(), {once: true});
      categoryCard.append(dialog); dialog.showModal();
    };
    row.append(visual, info, edit); categoryList.append(row);
  }
  if (!categories.length) categoryList.append(node("p", "Nenhuma categoria cadastrada.", "admin-summary"));
  attachSearch(categoryCard, categoryList, "Buscar categoria");
  categoryCard.append(categoryList);

  const productCard = section("Produtos", "Cadastre produtos, atualize preços e controle a disponibilidade.", panels.products, true);
  const category = pick("Categoria", categories.filter(item => item.active));
  const product = field("Nome do produto");
  const description = field("Descrição ou ingredientes");
  const price = field("Preço", "number", "0");
  const imageFile = field("Imagem do dispositivo", "file");
  const imageUrl = field("Link da imagem (opcional)");
  description.input.required = false;
  description.input.placeholder = "Ex.: queijo, tomate e orégano";
  imageUrl.input.required = false;
  imageUrl.input.type = "url";
  imageFile.input.required = false;
  imageFile.input.accept = "image/jpeg,image/png,image/webp";
  createDialog(productCard, [category, product, description, price, imageFile, imageUrl], "Novo produto", async () => {
    const values = {category: category.input.value, name: product.input.value, description: description.input.value, price: price.input.value, image_url: imageUrl.input.value, active: true};
    let payload = values;
    if (imageFile.input.files[0]) {
      payload = new FormData();
      for (const [key, value] of Object.entries(values)) payload.append(key, String(value));
      payload.append("image", imageFile.input.files[0]);
    }
    await api(catalog("products/"), "POST", payload);
    showActionSuccess("Produto cadastrado", "Produto salvo");
    await showOps("admin");
  });
  productCard.append(node("p", `${products.length} ${products.length === 1 ? "produto cadastrado" : "produtos cadastrados"}.`, "admin-summary"));
  const productsList = node("div", "", "admin-entity-list product-list");
  for (const item of products) {
    const line = node("div", "", "admin-entity-row product-row");
    line.dataset.category = String(item.category ?? "");
    const visual = node("div", item.name.charAt(0), "admin-product-thumb");
    if (item.image_url) {
      const image = document.createElement("img");
      image.src = item.image_url;
      image.alt = "";
      image.loading = "lazy";
      image.onerror = () => image.remove();
      visual.append(image);
    }
    const info = node("div", "", "station-row-info");
    info.append(node("strong", item.name), node("small", `${money(item.price)}${item.active ? " • Disponível" : " • Indisponível"}`));
    const controls = node("div", "", "admin-row-actions");
    const edit = action("Editar", () => showProductEditor(item.id));
    const iconAction = (button, glyph, label) => {
      button.replaceChildren(icon(glyph));
      button.title = label;
      button.setAttribute("aria-label", label);
      button.classList.add("admin-icon-action");
      return button;
    };
    controls.append(iconAction(edit, "edit", `Editar ${item.name}`));
    const toggle = action(item.active ? "Arquivar" : "Reativar", async () => {
      if (item.active && !confirm(`Arquivar ${item.name}? O produto sairá do atendimento, mas continuará nos pedidos antigos.`)) return;
      await api(catalog(`products/${item.id}/`), "PATCH", {active: !item.active});
      showActionSuccess(item.active ? "Produto arquivado" : "Produto reativado", item.name);
      await showOps("admin");
    });
    toggle.classList.add(item.active ? "btn-danger-quiet" : "btn-success-quiet");
    controls.append(iconAction(toggle, item.active ? "archive" : "restore", `${item.active ? "Arquivar" : "Reativar"} ${item.name}`));
    line.append(visual, info, controls);
    productsList.append(line);
  }
  if (!products.length) productsList.append(node("p", "Nenhum produto cadastrado.", "admin-summary"));
  attachSearch(productCard, productsList, "Buscar produto", categories);
  productCard.append(productsList);

  const tableCard = section("Mesas", "Organize os pontos de atendimento da filial.", panels.tables, true);
  const table = field("Nome da mesa");
  createDialog(tableCard, [table], "Nova mesa", async () => {
    await api(service("tables/"), "POST", {name: table.input.value});
    showActionSuccess("Mesa cadastrada", "Cadastro salvo"); await showOps("admin");
  });
  const tablesList = simpleList(tables, "table");
  attachSearch(tableCard, tablesList, "Buscar mesa"); tableCard.append(tablesList);

  const terminalCard = section("Terminais", "Gerencie os pontos de caixa da filial.", panels.terminals, true);
  const terminal = field("Nome do terminal");
  createDialog(terminalCard, [terminal], "Novo terminal", async () => {
    await api(service("cash/terminals/"), "POST", {name: terminal.input.value});
    showActionSuccess("Terminal cadastrado", "Cadastro salvo"); await showOps("admin");
  });
  const terminalsList = simpleList(terminals, "cash");
  attachSearch(terminalCard, terminalsList, "Buscar terminal"); terminalCard.append(terminalsList);

  const team = section("Equipe", "Cada funcionário usa seu próprio acesso. O nome aparece nos pedidos registrados.", panels.team, true);
  const employeeName = field("Nome completo");
  const username = field("Usuário de acesso");
  const password = field("Senha inicial", "password");
  const roleOptions = [
    {id: "attendant", name: "Atendimento"}, {id: "kitchen", name: "Cozinha"},
    {id: "cashier", name: "Caixa"}, {id: "courier", name: "Entregador"},
    ...(rolesFor(branch).includes("owner") ? [{id: "manager", name: "Gerente"}] : []),
  ];
  const role = pick("Função", roleOptions);
  password.input.minLength = 10;
  password.input.autocomplete = "new-password";
  createDialog(team, [employeeName, username, password, role], "Novo funcionário", async () => {
    await api(`/api/v1/branches/${branch}/team/`, "POST", {name: employeeName.input.value, username: username.input.value, password: password.input.value, role: role.input.value});
    password.input.value = "";
    showActionSuccess("Funcionário cadastrado", "Acesso criado");
    await showOps("admin");
  });
  const roleNames = {owner: "Proprietário", manager: "Gerente", attendant: "Atendimento", kitchen: "Cozinha", cashier: "Caixa", courier: "Entregador"};
  const members = node("div", "", "admin-entity-list member-list");
  for (const member of membersList) {
    const line = node("div", "", "admin-entity-row member-row");
    const info = node("div", "", "station-row-info");
    info.append(node("strong", member.name), node("small", `Usuário: ${member.username}`));
    line.append(info, node("span", `${roleNames[member.role] || member.role}${member.active ? "" : " • inativo"}`, "team-role"));
    members.append(line);
  }
  attachSearch(team, members, "Buscar funcionário");
  team.append(members);
  activateTab(activeAdminTab);
}
