export const $=id=>document.getElementById(id);
export const format=t=>t?new Date(t*1000).toLocaleString('ar',{hour12:false}):'—';
export const number=(x,n=1)=>typeof x==='number'&&Number.isFinite(x)?x.toFixed(n):'—';
export function el(tag,text='',cls=''){const node=document.createElement(tag);node.textContent=text;if(cls)node.className=cls;return node}
export function btn(text,fn,cls='secondary'){const b=el('button',text,cls);b.onclick=fn;return b}
export function message(s){$('banner').hidden=!s;$('banner').textContent=s}
export function storage(key,v){try{if(v===undefined)return sessionStorage.getItem(key)||''; if(v)sessionStorage.setItem(key,v);else sessionStorage.removeItem(key)}catch{}return ''}
export async function api(path,{method='GET',body,token,raw=false,signal}={}){
 const headers={};if(body!==undefined)headers['Content-Type']='application/json';if(token)headers.Authorization=`Bearer ${token}`;
 const res=await fetch(`/api${path}`,{method,body:body===undefined?undefined:JSON.stringify(body),headers,cache:'no-store',signal});
 if(!res.ok){let data;try{data=await res.json()}catch{}const err=new Error(typeof data?.detail==='string'?data.detail:`HTTP ${res.status}`);err.status=res.status;throw err}
 return raw?res.blob():res.json();
}
