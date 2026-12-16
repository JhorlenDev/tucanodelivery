const fieldLabels={name:"Nome",username:"Usuário",password:"Senha",current_password:"Senha atual",role:"Função",price:"Preço",amount:"Valor",quantity:"Quantidade",category:"Categoria",image:"Imagem",image_url:"Link da imagem",city:"Cidade / UF",company_name:"Nome da empresa",reason:"Motivo",opening_amount:"Saldo inicial",counted_amount:"Dinheiro contado",min_choices:"Mínimo",max_choices:"Máximo",price_delta:"Preço adicional"};
// A API devolve texto em "detail", listas ou um objeto por campo; aqui tudo vira frase.
export function errorMessage(data){
  const messages=[];
  const collect=(value,label)=>{
    if(typeof value==="string")messages.push(label?label+": "+value:value);
    else if(Array.isArray(value))value.forEach(item=>collect(item,label));
    else if(value&&typeof value==="object")Object.entries(value).forEach(([key,item])=>collect(item,fieldLabels[key]||label));
  };
  collect(data?.detail??data);
  return [...new Set(messages)].join(" ")||"Não foi possível concluir a operação.";
}
export function createApiClient({getAccess,getRefresh,setTokens,persistAuth,onRefreshState}){
  let refreshPromise=null;
  async function api(path,method="GET",body,retry=true){
    const url=new URL(path,location.origin);
    if(url.origin!==location.origin||!url.pathname.startsWith("/api/v1/"))throw Error("Endereço de API inválido.");
    const isForm=body instanceof FormData;
    const response=await fetch(url,{method,headers:{...(!isForm?{"Content-Type":"application/json"}:{}),...(getAccess()?{Authorization:"Bearer "+getAccess()}: {})},...(body===undefined?{}:{body:isForm?body:JSON.stringify(body)})});
    const data=await response.json().catch(()=>({detail:"Resposta inválida do servidor."}));
    if(response.status===401&&getRefresh()&&retry&&!/\/auth\/(token|refresh|logout)\//.test(url.pathname)){
      if(!refreshPromise)refreshPromise=api("/api/v1/auth/refresh/","POST",{refresh:getRefresh()},false).then(token=>{setTokens(token);persistAuth();}).finally(()=>{refreshPromise=null;});
      // Acontece quando o dia expira ou a senha é trocada por outra pessoa.
      await refreshPromise.catch(error=>{if(error.status===401)error.message="Sua sessão terminou. Saia e entre novamente.";throw error;});
      return api(path,method,body,false);
    }
    if(!response.ok){const error=Error(errorMessage(data));error.status=response.status;throw error;}
    return data;
  }
  async function all(path){let result=[],next=path;while(next){const page=await api(next);if(Array.isArray(page))return page;result.push(...(page.results||[]));next=page.next;}return result;}
  return {api,all};
}
