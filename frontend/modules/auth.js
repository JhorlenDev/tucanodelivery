export function createAuthStore(key){
  return {
    persist(access,refresh){if(access&&refresh)sessionStorage.setItem(key,JSON.stringify({access,refresh}));else sessionStorage.removeItem(key);},
    restore(){try{const saved=JSON.parse(sessionStorage.getItem(key)||"null");if(saved?.access&&saved?.refresh)return saved;}catch{}sessionStorage.removeItem(key);return null;},
    clear(){sessionStorage.removeItem(key);}
  };
}
