import {icon} from "./ui.js";

export function showActionSuccess(title,detail){
  const previous=document.querySelector(".delivery-success");
  if(previous)previous.remove();
  const toast=document.createElement("div");toast.className="delivery-success";toast.setAttribute("role","status");toast.setAttribute("aria-live","polite");
  const mark=document.createElement("span");mark.className="delivery-success-mark";mark.append(icon("check"));
  const copy=document.createElement("span");copy.className="delivery-success-copy";copy.append(Object.assign(document.createElement("strong"),{textContent:title}),Object.assign(document.createElement("small"),{textContent:detail}));
  toast.append(mark,copy);const dialog=document.querySelector("dialog[open]");
  if(dialog){const rect=dialog.getBoundingClientRect();toast.classList.add("delivery-success-in-modal");toast.style.left=(rect.left+rect.width/2)+"px";toast.style.top=(rect.top+rect.height/2)+"px";dialog.append(toast);}else document.body.append(toast);
  setTimeout(()=>toast.remove(),2400);
}
