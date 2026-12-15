import {icon, withIcon} from "./ui.js";
import {node} from "./dom.js";

export function createMobileMenu({
  id,
  label,
  labelClass,
  labelIcon,
  buttonClass,
  animatedIcon = false,
  topActions = document.querySelector(".top-actions"),
  branchSelect = document.getElementById("branch"),
}) {
  const button = node("button", "", `btn ${buttonClass}`);
  const stationLabel = withIcon(node("span", label, labelClass), labelIcon);

  button.id = "menu-trigger";
  button.type = "button";
  button.hidden = true;
  button.setAttribute("aria-controls", id);

  if (animatedIcon) {
    const menuIcon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    menuIcon.setAttribute("viewBox", "0 0 24 24");
    menuIcon.setAttribute("aria-hidden", "true");
    menuIcon.classList.add("icon", "menu-icon");
    menuIcon.innerHTML = '<path class="menu-line menu-line-top" d="M4 6h16"/><path class="menu-line menu-line-middle" d="M8 12h12"/><path class="menu-line menu-line-bottom" d="M4 18h16"/>';
    button.append(menuIcon);
  } else {
    button.append(icon("menu"));
  }

  const close = () => {
    topActions.hidden = true;
    button.setAttribute("aria-expanded", "false");
    button.setAttribute("aria-label", "Abrir menu");
  };

  button.onclick = () => {
    const opening = topActions.hidden;
    topActions.hidden = !opening;
    button.setAttribute("aria-expanded", String(opening));
    button.setAttribute("aria-label", opening ? "Fechar menu" : "Abrir menu");
  };

  document.addEventListener("click", event => {
    if (!topActions.hidden && !topActions.contains(event.target) && !button.contains(event.target)) close();
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !topActions.hidden) {
      close();
      button.focus();
    }
  });
  branchSelect?.addEventListener("change", close);

  topActions.id = id;
  topActions.classList.add("attendance-menu");
  topActions.hidden = true;
  topActions.before(stationLabel, button);
  close();

  return {button, close};
}
