import {el,number} from './api.js';
const ns='http://www.w3.org/2000/svg';
function shape(tag,attrs,text=''){const s=document.createElementNS(ns,tag);Object.entries(attrs).forEach(([k,v])=>s.setAttribute(k,v));s.textContent=text;return s}
function frame(label){const s=shape('svg',{viewBox:'0 0 640 295',role:'img','aria-label':label,direction:'ltr'});for(let i=0;i<=10;i++)s.append(shape('line',{x1:25+i*59,y1:20,x2:25+i*59,y2:269,stroke:'#223852'}));for(let i=0;i<=6;i++)s.append(shape('line',{x1:25,y1:20+i*41.5,x2:615,y2:20+i*41.5,stroke:'#223852'}));return s}
export function map(root,devices,history,zones){
 const markers=devices.filter(d=>d.latest.location).map(d=>({...d.latest.location.value,name:d.name,status:d.status}));
 const path=history.filter(r=>r.location).map(r=>r.location);const all=[...markers,...path,...zones];
 if(!all.length){root.replaceChildren(el('p','لا توجد إحداثيات مشاركة بعد.'));return}
 const longitude=all[0].lon,wrap=x=>((x-longitude+540)%360)-180;
 const cos=Math.max(.01,Math.cos(all[0].lat*Math.PI/180));const zx=zones.map(p=>p.radius/111195/cos),zy=zones.map(p=>p.radius/111195);
 const xx=all.map(p=>wrap(p.lon)),yy=all.map(p=>p.lat);zones.forEach((p,i)=>{xx.push(wrap(p.lon)-zx[i],wrap(p.lon)+zx[i]);yy.push(p.lat-zy[i],p.lat+zy[i])});
 const lo=Math.min(...xx),hi=Math.max(...xx),bot=Math.min(...yy),top=Math.max(...yy),sc=Math.min(540/Math.max(hi-lo,.00025)/cos,210/Math.max(top-bot,.00025));
 const x=p=>320+(wrap(p.lon)-(hi+lo)/2)*cos*sc,y=p=>145-(p.lat-(top+bot)/2)*sc;
 const svg=frame('خريطة الإحداثيات من القياسات المستلمة');
 zones.forEach(p=>svg.append(shape('circle',{cx:x(p),cy:y(p),r:p.radius/111195*sc,fill:'#3372ac','fill-opacity':'.2',stroke:'#77a8ff'})));
 if(path.length>1)svg.append(shape('polyline',{points:path.map(p=>`${x(p)},${y(p)}`).join(' '),fill:'none',stroke:'#79adff','stroke-width':3}));
 markers.forEach(p=>{const g=shape('g',{});g.append(shape('title',{},`${p.name} (${p.lat}, ${p.lon})`),shape('circle',{cx:x(p),cy:y(p),r:7,fill:p.status==='online'?'#5ae6c1':'#ffbc80',stroke:'#fff'}),shape('text',{x:x(p)+10,y:y(p)-9,fill:'#e6f4ff','font-size':13},p.name));svg.append(g)});
 svg.append(shape('text',{x:37,y:43,fill:'#dceaff','font-size':16},'N ↑'),shape('text',{x:37,y:257,fill:'#bed3e8','font-size':13},`${number(100/sc*111195,0)} m`),shape('line',{x1:36,y1:264,x2:136,y2:264,stroke:'#bed3e8'}));root.replaceChildren(svg)
}
export function chart(root,rows){const data=rows.filter(r=>r.acceleration).map(r=>[r.at,Math.hypot(...Object.values(r.acceleration))]);if(!data.length){root.replaceChildren(el('p','لا توجد قراءات تسارع.'));return}const s=frame('المقدار الخطي للتسارع عبر الزمن');const max=Math.max(.01,...data.map(r=>r[1])),span=Math.max(1,data.at(-1)[0]-data[0][0]);const pts=data.map(([t,v])=>[35+565*(t-data[0][0])/span,250-206*v/max]);s.append(shape('polyline',{points:pts.map(p=>p.join(',')).join(' '),stroke:'#5ae6c1','stroke-width':3,fill:'none'}));for(const [cx,cy] of pts)s.append(shape('circle',{cx,cy,r:2,fill:'#5ae6c1'}));s.append(shape('text',{x:36,y:34,fill:'#dceaff'},`${number(max,2)} m/s²`),shape('text',{x:36,y:259,fill:'#dceaff'},'0'));root.replaceChildren(s)}
