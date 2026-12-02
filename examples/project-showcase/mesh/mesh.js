'use strict';
const $=id=>document.getElementById(id), view=$('view'), faces=[[1,2,3],[4,6,5],[1,5,2],[1,4,5],[1,3,6],[1,6,4],[2,6,3],[2,5,6]];
function render(){
 const [w,d,h]=['w','d','h'].map(id=>$(id).valueAsNumber);view.replaceChildren();
 if(![w,d,h].every(x=>Number.isFinite(x)&&x>=.01&&x<=500)){$('info').textContent='Enter three dimensions between 0.01 and 500 mm.';$('obj').removeAttribute('href');return}
 const v=[[0,0,0],[w,0,0],[0,0,h],[0,d,0],[w,d,0],[0,d,h]],a=Number($('angle').value)*Math.PI/180,scale=215/Math.max(55,Math.hypot(w,d,h));
 const pts=v.map(([x,y,z])=>{x-=w/2;y-=d/2;z-=h/2;const depth=x*Math.sin(a)+y*Math.cos(a);return [200+scale*(x*Math.cos(a)-y*Math.sin(a)),135+scale*(depth*.45-z*.893),depth*.893+z*.45]});
 const polygons=faces.map((f,i)=>({p:f.map(j=>pts[j-1]),color:['#749e92','#99c4b8','#718c89','#718c89','#9cbaaf','#9cbaaf','#437c72','#437c72'][i]}));const depth=o=>o.p.reduce((sum,p)=>sum+p[2],0);
 for(const {p,color} of polygons.sort((a,b)=>depth(a)-depth(b))){const el=document.createElementNS('http://www.w3.org/2000/svg','polygon');el.setAttribute('points',p.map(pt=>pt.slice(0,2).join(',')).join(' '));el.setAttribute('fill',color);el.setAttribute('stroke','#29483f');el.setAttribute('stroke-width','1.2');view.append(el)}
 const obj=v.map(p=>'v '+p.map(x=>x.toFixed(6)).join(' ')).concat(faces.map(f=>'f '+f.join(' '))).join('\n')+'\n';$('obj').href='data:text/plain;charset=utf-8,'+encodeURIComponent(obj);$('info').textContent=`${w} × ${d} × ${h} mm · Volume ${(w*d*h/2).toLocaleString('en-US',{maximumSignificantDigits:8})} mm³`;
}
for(const id of ['w','d','h','angle'])$(id).oninput=render;
function preset(vals){['w','d','h'].forEach((id,i)=>$(id).value=vals[i]);render()}
$('standard').onclick=()=>preset([42,25,18]);$('mini').onclick=()=>preset([13.5,7,8.25]);let start=null;
view.onpointerdown=e=>{view.setPointerCapture(e.pointerId);start=[e.clientX,Number($('angle').value)]};view.onpointermove=e=>{if(start){$('angle').value=((start[1]+(e.clientX-start[0])*.7+540)%360)-180;render()}};view.onlostpointercapture=()=>start=null;render();
