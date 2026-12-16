import {money} from "../domain.js";
import {node} from "../dom.js";
import {field, pick} from "../station-helpers.js";
import {showActionSuccess} from "../feedback.js";
import {renderTeamList} from "./team.js";
import {listKinds, renderNamedList} from "./named-list.js";

let activeAdminTab = "catalog";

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
  const activeCategories = categories.filter(item => item.active).length;
  const hero = node("section", "", "station-hero admin-hero");
  const heroCopy = node("div", "", "station-hero-copy");
  heroCopy.append(
    node("span", "CONFIGURAÇÃO DA FILIAL", "station-hero-eyebrow"),
    node("h2", currentBranch?.company?.name || "Central de gestão"),
    node("p", [currentBranch?.name, currentBranch?.city, "Central de gestão"].filter(Boolean).join(" • ")),
  );
  const heroStats = node("div", "", "station-hero-stats");
  for (const [value, label] of [[products.length, "produtos"], [activeCategories, activeCategories === 1 ? "categoria" : "categorias"], [membersList.filter(item => item.active).length, "pessoas ativas"]]) {
    const stat = node("div", "", "station-hero-stat");
    stat.append(node("strong", String(value)), node("span", label));
    heroStats.append(stat);
  }
  const heroSide = node("div", "", "admin-hero-side");
  const logout = node("button", "Sair da conta", "admin-logout");
  logout.type = "button";
  logout.onclick = () => document.getElementById("logout")?.click();
  heroSide.append(heroStats, logout);
  hero.append(heroCopy, heroSide);
  ops.append(hero);
  const tabs = node("nav", "", "admin-tabs");
  tabs.setAttribute("aria-label", "Áreas da gestão");
  const workspace = node("div", "", "admin-workspace");
  const panels = {};
  const tabOptions = [["catalog", "Cardápio", products.length], ["branch", "Filial", null], ["structure", "Estrutura", null], ["team", "Equipe", membersList.filter(item => item.active).length]];
  const activateTab = name => {
    activeAdminTab = name;
    for (const button of tabs.querySelectorAll("button")) button.setAttribute("aria-selected", String(button.dataset.tab === name));
    for (const [key, panel] of Object.entries(panels)) panel.hidden = key !== name;
  };
  for (const [name, label, count] of tabOptions) {
    const button = node("button", label, "admin-tab");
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

  const categoryCard = section("Categorias", "Organize os produtos do cardápio. Arquivar tira da venda todos os produtos da categoria.", panels.catalog);
  categoryCard.classList.add("category-card");
  const productsOf = category => products.filter(item => item.category === category.id);
  const count = total => `${total} ${total === 1 ? "produto" : "produtos"}`;
  categoryCard.append(...renderNamedList({
    kind: "category", items: categories, url: catalog, api, action, form, reload: () => showOps("admin"),
    detail: category => count(productsOf(category).length) + (category.active ? "" : " • Arquivada"),
    question: category => {
      const onSale = productsOf(category).filter(item => item.active).length;
      if (!onSale) return `Arquivar ${category.name}?`;
      return `Arquivar ${category.name}? ${count(onSale)} ${onSale === 1 ? "sairá" : "sairão"} da venda até a categoria ser reativada.`;
    },
  }));

  const productCard = section("Produtos", "Cadastre produtos, atualize preços e controle a disponibilidade.", panels.catalog);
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
  productCard.append(form([category, product, description, price, imageFile, imageUrl], "Criar produto", async () => {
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
  }));
  productCard.append(node("p", `${products.length} ${products.length === 1 ? "produto cadastrado" : "produtos cadastrados"}.`, "admin-summary"));
  const productsList = node("div", "", "admin-entity-list product-list");
  const archivedCategories = new Set(categories.filter(item => !item.active).map(item => item.id));
  for (const item of products) {
    const line = node("div", "", "admin-entity-row product-row");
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
    controls.append(
      action("Editar", () => showProductEditor(item.id)),
      action(groupCount ? `Adicionais (${groupCount})` : "Adicionais", () => showProductOptions(item.id)),
    );
    const toggle = action(item.active ? "Arquivar" : "Reativar", async () => {
      if (item.active && !confirm(`Arquivar ${item.name}? O produto sairá do atendimento, mas continuará nos pedidos antigos.`)) return;
      await api(catalog(`products/${item.id}/`), "PATCH", {active: !item.active});
      showActionSuccess(item.active ? "Produto arquivado" : "Produto reativado", item.name);
      await showOps("admin");
    });
    toggle.classList.add(item.active ? "btn-danger-quiet" : "btn-success-quiet");
    controls.append(toggle);
    line.append(visual, info, controls);
    productsList.append(line);
  }
  productCard.append(productsList);

  for (const [kind, title, description, points] of [
    ["table", "Mesas", "Mesa desativada sai do atendimento e continua nos pedidos antigos.", tables],
    ["terminal", "Terminais de caixa", "Terminal desativado não abre caixa, e o histórico é mantido.", terminals],
  ]) {
    const card = section(title, description, panels.structure);
    card.classList.add("structure-card");
    card.append(...renderNamedList({kind, items: points, url: service, api, action, form, reload: () => showOps("admin")}));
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
  team.append(form([employeeName, username, password, role], "Cadastrar funcionário", async () => {
    await api(`/api/v1/branches/${branch}/team/`, "POST", {name: employeeName.input.value, username: username.input.value, password: password.input.value, role: role.input.value});
    password.input.value = "";
    showActionSuccess("Funcionário cadastrado", "Acesso criado");
    await showOps("admin");
  }));
  team.append(renderTeamList({
    members: membersList, api, branch, action, form, onSelfChange,
    roleOptions, reload: () => showOps("admin"),
  }));
  activateTab(activeAdminTab);
}
