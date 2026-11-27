import {$,api,storage,el,message,number} from './api.js';
export const labels={online:'متصل',offline:'غير متصل',stale:'نبض قديم',pending:'بانتظار القبول',paused:'المشاركة موقوفة',waiting:'بانتظار أول نبض',disabled:'معطل',rejected:'مرفوض',active:'قراءة فعلية',off:'غير مشارك',awaiting:'بانتظار قراءة',denied:'رفض الإذن',unavailable:'غير متاح',error:'تعذر الحصول على قراءة',location:'الموقع',acceleration:'التسارع الخطي',orientation:'الاتجاه',rotation:'معدل الدوران',battery:'البطارية'};
const keys=['presence','location','motion','battery'];
let credential=storage('sv-device'),d=null,watch=null,queue=[],latest={},cap={},active=false,epoch=0,timer=0,busy=false,delay=2500,offFn=[],ack=0,drops=0,intent=false;
const call=(path,opt={})=>api(path,{...opt,token:credential});
const clearInput=()=>keys.forEach(k=>{$(k).checked=false});
function pause(clear=true){active=false;epoch++;clearTimeout(timer);if(watch!==null)navigator.geolocation.clearWatch(watch);watch=null;for(const f of offFn)f();offFn=[];latest={};if(clear)queue=[]}
function state(){
 $('join-form').hidden=!!credential;$('phone-control').hidden=!credential;
 $('phone-state').textContent=d?`${d.name} · ${labels[d.state]||d.state} · ${d.id}`:'جارٍ التحقق من التسجيل';$('sensor-choice').disabled=!d||d.state!=='approved';
 $('secure').textContent=isSecureContext?'السياق آمن؛ دعم المستشعرات يعتمد على المتصفح والجهاز.':'السياق غير آمن؛ استخدم HTTPS موثوقًا.';
 $('phone-caps').replaceChildren(...Object.entries(cap).map(([k,v])=>el('span',`${labels[k]}: ${labels[v]}`,`pill ${v}`)));
}
export async function loadPhone(){
 if(!credential){state();return}
 try{d=await call('/device');if(d.state!=='approved'&&active){pause();intent=false;clearInput()} state();if(storage('sv-revoke'))await revoke(true)}catch(e){if(e.status===401){credential='';storage('sv-device','');storage('sv-revoke','');d=null;pause();state()}else message('تعذر تحديث الهاتف: '+e.message)}
}
function trackEvent(kind,fn){addEventListener(kind,fn);offFn.push(()=>removeEventListener(kind,fn))}
function axes(x,y,z){return [x,y,z].every(v=>typeof v==='number'&&Number.isFinite(v)&&Math.abs(v)<=20000)?{x,y,z}:null}
function update(k,v){if(v==null||!active||document.hidden)return;cap[k]='active';latest[k]={v,at:Date.now()/1000};}
function permission(type,enable){if(!enable)return Promise.resolve('off');if(!isSecureContext||!type)return Promise.resolve('unavailable');try{return Promise.resolve(type.requestPermission?.()||'granted').catch(()=> 'denied')}catch{return Promise.resolve('denied')}}
function geoError(e){cap.location=e.code===1?'denied':'error';delete latest.location;if(e.code===1)queue=queue.map(({location,...r})=>r).filter(r=>Object.keys(r).length>2);state()}
function capture(){if(!active||document.hidden)return;const at=Date.now()/1000, row={id:crypto.randomUUID(),at};for(const [k,q] of Object.entries(latest))if(at-q.at<12){row[k]=q.v;delete latest[k]}if(Object.keys(row).length>2){queue.push(row);if(queue.length>120){queue.shift();drops++}}}
function schedule(ms=delay){clearTimeout(timer);if(active)timer=setTimeout(send,ms)}
async function send(){if(!active||document.hidden)return;if(busy){schedule();return}capture();busy=true;const generation=epoch;const samples=queue.slice(0,24),sentIds=new Set(samples.map(r=>r.id)),start=performance.now();try{
 const resp=await call('/telemetry',{method:'POST',body:{rev:d.rev,cap,samples},signal:AbortSignal.timeout(8000)});if(generation!==epoch)return;
 queue=queue.filter(r=>!sentIds.has(r.id));ack+=resp.accepted;drops+=resp.discarded;delay=2500;
 $('phone-metrics').textContent=`محفوظة في هذه الجلسة: ${ack} · في الطابور: ${queue.length} · متروكة: ${drops} · ذهاب وإياب HTTP: ${number(performance.now()-start,0)} ms`;
 }catch(e){if(generation!==epoch)return;if([401,403,409,422].includes(e.status)){pause();intent=false;$('phone-metrics').textContent='توقفت المشاركة. حدّث الحالة وتحقق من الموافقة وساعة الجهاز.';await loadPhone();return} delay=Math.min(20000,delay*1.7);$('phone-metrics').textContent=`محاولة إعادة الاتصال · ${queue.length} في الذاكرة · متروكة: ${drops}`;
 }finally{busy=false;if(generation===epoch){state();schedule()}}
}
function begin(p,pm,po){active=true;cap={location:p.location?(isSecureContext&&navigator.geolocation?'awaiting':'unavailable'):'off',acceleration:pm==='granted'?'awaiting':pm,rotation:pm==='granted'?'awaiting':pm,orientation:po==='granted'?'awaiting':po,battery:p.battery?(isSecureContext&&navigator.getBattery?'awaiting':'unavailable'):'off'};
 if(cap.location==='awaiting')watch=navigator.geolocation.watchPosition(({coords:c})=>update('location',{lat:c.latitude,lon:c.longitude,accuracy:c.accuracy,speed:c.speed>=0&&c.speed<=500?c.speed:null,heading:c.heading>=0&&c.heading<360?c.heading:null}),geoError,{enableHighAccuracy:true,timeout:12000,maximumAge:0});
 if(pm==='granted')trackEvent('devicemotion',e=>{if(e.acceleration)update('acceleration',axes(e.acceleration.x,e.acceleration.y,e.acceleration.z));if(e.rotationRate)update('rotation',axes(e.rotationRate.alpha,e.rotationRate.beta,e.rotationRate.gamma))});
 if(po==='granted')trackEvent('deviceorientation',e=>update('orientation',axes(e.alpha,e.beta,e.gamma)));
 if(cap.battery==='awaiting'){const gen=epoch;navigator.getBattery().then(b=>{if(gen!==epoch)return;const fn=()=>update('battery',b.level);fn();b.addEventListener('levelchange',fn);offFn.push(()=>b.removeEventListener('levelchange',fn))}).catch(()=>{if(gen===epoch)cap.battery='error'})}
 const t=setTimeout(()=>{for(const k of ['acceleration','rotation','orientation'])if(cap[k]==='awaiting')cap[k]='unavailable';state()},12000);offFn.push(()=>clearTimeout(t));delay=2500;state();if(isSecureContext)schedule(0);
}
async function revoke(silent=false){pause();intent=false;clearInput();cap={};state();storage('sv-revoke','1');if(!silent)$('phone-metrics').textContent='توقفت المشاركة على الهاتف؛ جارٍ تأكيد السحب.';try{d=await call('/device/consent',{method:'PUT',body:Object.fromEntries(keys.map(k=>[k,false]))});storage('sv-revoke','');$('phone-metrics').textContent='تم السحب على الخادم.';state()}catch(e){$('phone-metrics').textContent='توقفت المشاركة محليًا؛ لم يؤكد الخادم الطلب بعد. أعد الاتصال.'}}
export function initPhone(onJoin){
 $('join-form').onsubmit=async e=>{e.preventDefault();try{const v=await api('/join',{method:'POST',body:{name:$('device-name').value,owner:$('owner').value,code:$('code').value}});credential=v.token;storage('sv-device',credential);$('code').value='';await loadPhone();message('أُرسل الطلب، اطلب من المسؤول الموافقة.')}catch(x){message('تعذر التسجيل: '+x.message)}};
 $('consent-form').onsubmit=async e=>{e.preventDefault();const p=Object.fromEntries(keys.map(k=>[k,$(k).checked]));if(!isSecureContext||!crypto.randomUUID){message('يلزم سياق HTTPS موثوق على الهاتف.');return}if(!p.presence&&(p.location||p.motion||p.battery)){message('مشاركة نبض الاتصال مطلوبة.');return}if(!p.presence){await revoke();return}pause();const gen=epoch;
 const m=permission(window.DeviceMotionEvent,p.motion),o=permission(window.DeviceOrientationEvent,p.motion);
 try{const [pm,po]=await Promise.all([m,o]);if(gen!==epoch)return;const next=await call('/device/consent',{method:'PUT',body:p});if(gen!==epoch)return;d=next;intent=true;storage('sv-revoke','');begin(p,pm,po);message('المشاركة مفعلة ما دامت الصفحة نشطة.')}catch(x){message('تعذر حفظ الموافقة: '+x.message)} };
 $('stop').onclick=()=>revoke();$('phone-refresh').onclick=loadPhone;
 $('self-delete').onclick=async()=>{if(!confirm('حذف التسجيل وجميع بياناته من قاعدة التطبيق؟'))return;pause();intent=false;try{await call('/device',{method:'DELETE'});d=null;credential='';storage('sv-device','');storage('sv-revoke','');state();message('تم حذف الجهاز.')}catch(e){message('لم يؤكد الخادم الحذف: '+e.message)}};
 addEventListener('visibilitychange',()=>{if(document.hidden){clearTimeout(timer);latest={}}else if(active)schedule(0)});
 addEventListener('online',()=>{if(credential&&storage('sv-revoke'))revoke(true);else if(active)schedule(0)});
 setInterval(capture,2500); setInterval(()=>{if(!$('phone').hidden&&credential&&(!d||d.state!=='approved'||storage('sv-revoke')))loadPhone()},5000);
 function invite(){if(location.hash.startsWith('#join=')){const code=location.hash.slice(6);history.replaceState(null,'',location.pathname);if(/^[\w-]{32,128}$/.test(code))$('code').value=code;onJoin()}}addEventListener('hashchange',invite);invite();state();
}
