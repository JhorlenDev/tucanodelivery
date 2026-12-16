/**
 * Primitivos visuais compartilhados pelo PDV.
 * As telas devem reutilizar estes helpers em vez de criar SVGs e botões
 * manualmente em cada fluxo.
 */
export const iconPaths = {
  back:'<path d="M19 12H5M11 6l-6 6 6 6"/>',
  edit:'<path d="m16 3 5 5-12 12-6 1 1-6L16 3zM13 6l5 5"/>',
  archive:'<rect x="3" y="3" width="18" height="5" rx="1"/><path d="M5 8v13h14V8M10 12h4"/>',
  restore:'<path d="M3 10a9 9 0 1 1 2 8M3 4v6h6M12 8v8M8 12h8"/>',
  check:'<path d="M5 12l4 4L19 6"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
  orders:'<path d="M6 2h9l5 5v15H6z"/><path d="M14 2v6h6M9 13h8M9 17h6"/>',
  kitchen:'<path d="M4 3v8a4 4 0 0 0 4 4h8a4 4 0 0 0 4-4V3"/><path d="M8 21h8M12 15v6M8 7h8"/>',
  cash:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h2M15 15h2"/>',
  admin:'<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-2.83 2.83-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 .6 1.7 1.7 0 0 0-.4 1v.08h-4V21a1.7 1.7 0 0 0-1.1-1.6 1.7 1.7 0 0 0-1.88.34l-.06.06-2.83-2.83.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-.6-1 1.7 1.7 0 0 0-1-.4H3v-4h.08A1.7 1.7 0 0 0 4.6 8.5a1.7 1.7 0 0 0-.34-1.88L4.2 6.56l2.83-2.83.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-.6 1.7 1.7 0 0 0 .4-1V3h4v.08A1.7 1.7 0 0 0 15.5 4.6a1.7 1.7 0 0 0 1.88-.34l.06-.06 2.83 2.83-.06.06A1.7 1.7 0 0 0 19.4 9c.1.38.32.72.6 1 .28.28.62.5 1 .6h.08v4H21a1.7 1.7 0 0 0-1.6.4Z"/>',
  refresh:'<path d="M20 6v5h-5"/><path d="M18.5 15a7 7 0 1 1 .5-7l1 3"/>',
  search:'<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  cart:'<circle cx="9" cy="20" r="1"/><circle cx="18" cy="20" r="1"/><path d="M3 4h2l2.5 11h10l2-7H7"/>',
  logout:'<path d="M10 17v3H4V4h6v3M14 8l4 4-4 4M8 12h10"/>',
  user:'<circle cx="12" cy="8" r="3.5"/><path d="M5 20a7 7 0 0 1 14 0"/>',
  store:'<path d="M4 10v10h16V10M3 5h18l-1 5a2.5 2.5 0 0 1-4 1 2.5 2.5 0 0 1-4 0 2.5 2.5 0 0 1-4 0 2.5 2.5 0 0 1-4-1L3 5Z"/><path d="M9 20v-5h6v5"/>',
  close:'<path d="M6 6l12 12M18 6 6 18"/>',
  print:'<path d="M6 9V2h12v7M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><path d="M6 14h12v8H6z"/>',
  arrow:'<path d="M5 12h14M13 6l6 6-6 6"/>',
  menu:'<path d="M4 6h16M8 12h12M4 18h16"/>',
  grid:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  delivery:'<rect x="2" y="6" width="12" height="10" rx="1"/><path d="M14 9h4l4 4v3h-8z"/><circle cx="6" cy="18" r="2"/><circle cx="18" cy="18" r="2"/>',
  pickup:'<path d="M5 8h14l-1 13H6L5 8zM9 8V6a3 3 0 0 1 6 0v2"/>',
  takeaway:'<path d="M4 8h16l-1 12H5L4 8zM8 8V6a4 4 0 0 1 8 0v2"/><path d="M9 12h6"/>',
  table:'<path d="M3 10h18M5 10v9M19 10v9M8 10V6h8v4"/>',
  report:'<path d="M4 20h16M7 16v-5M12 16V5M17 16v-8"/>',
};

export function icon(name){
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 24 24");
  svg.setAttribute("aria-hidden","true");
  svg.classList.add("icon");
  svg.innerHTML=iconPaths[name]||iconPaths.plus;
  return svg;
}

export function withIcon(element,name){element.prepend(icon(name));return element;}
