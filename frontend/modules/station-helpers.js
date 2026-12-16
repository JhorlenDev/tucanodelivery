import {node,selectItems} from "./dom.js";
import {icon} from "./ui.js";
// Botão só com ícone; o nome da ação fica para o leitor de tela e para a dica ao passar o mouse.
export function iconAction(button,glyph,label){button.replaceChildren(icon(glyph));button.title=label;button.setAttribute("aria-label",label);button.classList.add("admin-icon-action");return button;}
export function field(name,type="text",value=""){const label=node("label",name),input=document.createElement("input");input.type=type;input.value=value;input.required=true;if(type==="number"){input.step="0.01";input.min="0";}label.append(input);return {label,input};}
export function pick(name,items,caption){const label=node("label",name),input=document.createElement("select");input.required=true;selectItems(input,items,caption||"Selecione",x=>x.name);label.append(input);return {label,input};}
export function row(...children){const el=node("div","","line");el.append(...children);return el;}
export function describe(value){return value.label||value.name||value.id.slice(0,8);}
export function orderDate(value){const date=new Date(value);return Number.isNaN(date.getTime())?"—":date.toLocaleString("pt-BR",{dateStyle:"short",timeStyle:"short"});}
export function orderDetailsRow(label,value){const line=node("div","","order-detail-row");line.append(node("span",label),node("strong",value||"—"));return line;}
// Troca uma linha da lista pelo formulário de edição, sem sair da tela.
export function editInPlace(form,target,fields,run){
  const editor=form(fields,"Salvar",run,"check");
  editor.classList.add("inline-edit-form");
  const cancel=node("button","Cancelar","btn");cancel.type="button";cancel.onclick=()=>editor.replaceWith(target);
  editor.append(cancel);
  target.replaceWith(editor);
  fields[0].input.focus();
  return editor;
}
