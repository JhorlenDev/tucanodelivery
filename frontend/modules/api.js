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
      await refreshPromise;return api(path,method,body,false);
    }
    if(!response.ok){const error=Error(data.detail||JSON.stringify(data));error.status=response.status;throw error;}
    return data;
  }
  async function all(path){let result=[],next=path;while(next){const page=await api(next);if(Array.isArray(page))return page;result.push(...(page.results||[]));next=page.next;}return result;}
  return {api,all};
}
