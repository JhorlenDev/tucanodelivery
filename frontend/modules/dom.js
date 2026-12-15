export function node(tag,text,cls){const el=document.createElement(tag);el.textContent=text;if(cls)el.className=cls;return el;}
export function selectItems(el,items,placeholder,label){el.replaceChildren(new Option(placeholder,""),...items.map(item=>new Option(label(item),item.id)));}
