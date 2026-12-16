import {money} from "../domain.js";
import {node} from "../dom.js";
import {field, iconAction, pick} from "../station-helpers.js";
import {showActionSuccess} from "../feedback.js";
import {icon, withIcon} from "../ui.js";
import {renderTeamList} from "./team.js";
import {listKinds, renderNamedList} from "./named-list.js";
import {categoryIcon, categoryIconPicker} from "../category-icons.js";

let activeAdminTab = "products";

export async function renderAdminOperations(context) {
  const {all, api, service, catalog, branch, branchesInfo, rolesFor, ops, opsMsg, action, form, renderStoreContext, showOps, showProductEditor, showProductOptions, onSelfChange} = context;
  const [categories, products, optionGroups, membersList, tables, terminals] = await Promise.all([
    all(catalog("categories/")),
    all(catalog("products/")),
    all(catalog("option-groups/")),
    all(`/api/v1/branches/${branch}/team/`),
    all(service(listKinds.table.path)),
    all(service(listKinds.terminal.path)),
  ]);
  const currentBranch = branchesInfo.find(item => item.id === branch);
  // Os contadores mostram o que está em uso; arquivados e desativados continuam nas listas.
  const inUse = items => items.filter(item => item.active).length;
  const activeCategories = inUse(categories);
  const hero = node("section", "", "station-hero admin-hero");
  const heroCopy = node("div", "", "station-hero-copy");
  heroCopy.append(
    node("span", "CONFIGURAÇÃO DA FILIAL", "station-hero-eyebrow"),
    node("h2", currentBranch?.company?.name || "Central de gestão"),
    node("p", [currentBranch?.name, currentBranch?.city, "Central de gestão"].filter(Boolean).join(" • ")),
  );
  const heroStats = node("div", "", "station-hero-stats");
  for (const [value, label] of [[products.length, "produtos"], [activeCategories, activeCategories === 1 ? "categoria" : "categorias"], [inUse(membersList), "pessoas ativas"]]) {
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
  const tabOptions = [["products", "Produtos", products.length, "takeaway"], ["categories", "Categorias", activeCategories, "menu"], ["tables", "Mesas", inUse(tables), "table"], ["terminals", "Terminais", inUse(terminals), "cash"], ["team", "Equipe", inUse(membersList), "user"], ["branch", "Filial", null, "store"]];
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
      // Só o que identifica a linha: o texto dos botões faria "editar" achar tudo.
      const describe = row => [...row.querySelectorAll(".station-row-info, .team-role")].map(part => part.textContent).join(" ");
      for (const row of list.children) row.hidden = !normalize(describe(row)).includes(query) || Boolean(categoryFilter?.value && row.dataset.category !== categoryFilter.value);
    };
    const toolbar = card.querySelector(".admin-toolbar");
    input.oninput = applyFilters;
    if (categoryFilter) categoryFilter.onchange = applyFilters;
    if (toolbar) { toolbar.prepend(wrap); if (categoryFilter) wrap.after(categoryFilter); } else { card.append(wrap); if (categoryFilter) card.append(categoryFilter); }
  }
  const namedList = options => renderNamedList({...options, api, action, form, reload: () => showOps("admin")});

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

  const categoryCard = section("Categorias", "Organize os produtos do cardápio. Arquivar tira da venda todos os produtos da categoria.", panels.categories, true);
  const name = field("Nome da categoria");
  name.input.maxLength = listKinds.category.maxLength;
  const categoryGlyph = categoryIconPicker();
  createDialog(categoryCard, [name, categoryGlyph], "Nova categoria", async () => {
    await api(catalog("categories/"), "POST", {name: name.input.value, icon: categoryGlyph.input.value, active: true});
    showActionSuccess("Categoria criada", "Cadastro salvo");
    await showOps("admin");
  }, "Salvar categoria");
  function editCategory(item) {
    const editName = field("Nome da categoria", "text", item.name);
    editName.input.maxLength = listKinds.category.maxLength;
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
  }
  const productsOf = category => products.filter(item => item.category === category.id);
  const count = total => `${total} ${total === 1 ? "produto" : "produtos"}`;
  const categoryList = namedList({
    kind: "category", items: categories, url: catalog, glyph: "menu",
    visual: category => categoryIcon(category.icon), rowClass: "category-row", edit: editCategory,
    detail: category => count(productsOf(category).length) + (category.active ? "" : " • Arquivada"),
    question: category => {
      const onSale = productsOf(category).filter(item => item.active).length;
      if (!onSale) return `Arquivar ${category.name}?`;
      return `Arquivar ${category.name}? ${count(onSale)} ${onSale === 1 ? "sairá" : "sairão"} da venda até a categoria ser reativada.`;
    },
  });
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
  const archivedCategories = new Set(categories.filter(item => !item.active).map(item => item.id));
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
    const availability = !item.active ? "Indisponível" : archivedCategories.has(item.category) ? "Fora da venda: categoria arquivada" : "Disponível";
    info.append(node("strong", item.name), node("small", `${money(item.price)} • ${availability}`));
    const controls = node("div", "", "admin-row-actions");
    const groupCount = optionGroups.filter(group => group.product === item.id && group.active).length;
    const edit = iconAction(action("Editar", () => showProductEditor(item.id)), "edit", `Editar ${item.name}`);
    // Adicionais fica por escrito: não há um ícone que se entenda sozinho.
    const addons = action(groupCount ? `Adicionais (${groupCount})` : "Adicionais", () => showProductOptions(item.id));
    const toggle = action(item.active ? "Arquivar" : "Reativar", async () => {
      if (item.active && !confirm(`Arquivar ${item.name}? O produto sairá do atendimento, mas continuará nos pedidos antigos.`)) return;
      await api(catalog(`products/${item.id}/`), "PATCH", {active: !item.active});
      showActionSuccess(item.active ? "Produto arquivado" : "Produto reativado", item.name);
      await showOps("admin");
    });
    toggle.classList.add(item.active ? "btn-danger-quiet" : "btn-success-quiet");
    iconAction(toggle, item.active ? "archive" : "restore", `${item.active ? "Arquivar" : "Reativar"} ${item.name}`);
    controls.append(edit, addons, toggle);
    line.append(visual, info, controls);
    productsList.append(line);
  }
  if (!products.length) productsList.append(node("p", "Nenhum produto cadastrado.", "admin-summary"));
  attachSearch(productCard, productsList, "Buscar produto", categories);
  productCard.append(productsList);

  for (const {kind, panel, title, intro, create, items, glyph, search} of [
    {kind: "table", panel: panels.tables, title: "Mesas", intro: "Mesa desativada sai do atendimento e continua nos pedidos antigos.", create: "Nova mesa", items: tables, glyph: "table", search: "Buscar mesa"},
    {kind: "terminal", panel: panels.terminals, title: "Terminais", intro: "Terminal desativado não abre caixa, e o histórico é mantido.", create: "Novo terminal", items: terminals, glyph: "cash", search: "Buscar terminal"},
  ]) {
    const kindText = listKinds[kind];
    const card = section(title, intro, panel, true);
    const input = field(kindText.field);
    input.input.maxLength = kindText.maxLength;
    createDialog(card, [input], create, async () => {
      await api(service(kindText.path), "POST", {name: input.input.value});
      showActionSuccess(kindText.created, input.input.value);
      await showOps("admin");
    });
    const list = namedList({kind, items, url: service, glyph});
    attachSearch(card, list, search);
    card.append(list);
  }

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
  const members = renderTeamList({
    members: membersList, api, branch, action, form, onSelfChange,
    roleOptions, reload: () => showOps("admin"),
  });
  attachSearch(team, members, "Buscar funcionário");
  team.append(members);
  activateTab(activeAdminTab);
}
