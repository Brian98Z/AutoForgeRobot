'use strict';
const field=document.getElementById('custom'), form=document.getElementById('compare'), button=document.getElementById('run'), note=document.getElementById('liveNote');
const target=document.getElementById('targetQueue'), interpretation=document.getElementById('interpretation');
let lastResult=null;
function explain(){
 if(!lastResult)return;
 const {base,adapter}=lastResult,expected=target.value;
 const focus=expected||adapter.label,queue=focus==='X'?'Billing':'Delivery';
 const key=focus==='X'?'billing_share':'delivery_share';
 const delta=Number(((adapter[key]-base[key])*100).toFixed(1));
 const shift=delta===0?'unchanged to one decimal place':`${delta>0?'up':'down'} ${Math.abs(delta).toFixed(1)} percentage points`;
 let verdict=base.label===adapter.label?`Route unchanged: ${base.queue}.`:`Route changed: ${base.queue} → ${adapter.queue}.`;
 if(expected){const matched=base.label===expected,now=adapter.label===expected;
  verdict+=' '+(matched===now?(now?'Both match':'Neither matches')+' your expected queue.':now?'Only the adapter matches your expected queue.':'Only the base model matches your expected queue.');}
 interpretation.textContent=`${verdict} ${queue} score: ${shift}.`;interpretation.hidden=false;
}
function clearLive(){lastResult=null;interpretation.hidden=true;interpretation.textContent='';for(const id of ['liveBase','liveAdapter'])document.getElementById(id).textContent='Not run';}
const hosted=location.protocol==='http:'&&location.hostname==='127.0.0.1';
if(!hosted){button.disabled=true;note.textContent='This is the static edition. Start the local inference server and open the live desk below.';document.getElementById('setup').open=true;}
function updateButton(){button.disabled=!hosted||field.readOnly||!field.value.trim();}
field.oninput=()=>{clearLive();updateButton();if(hosted)note.textContent=field.value.trim()?'Ready to compare.':'Enter a ticket to compare.';};
target.onchange=explain;updateButton();
form.onsubmit=async event=>{
 event.preventDefault();if(!hosted||button.disabled||!field.value.trim())return;
 button.disabled=true;target.disabled=true;field.readOnly=true;clearLive();note.textContent='Running two local forward passes. The first request also verifies and loads the checkpoints…';
 try{const response=await fetch('/api/compare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ticket:field.value.trim()})});const r=await response.json();if(!response.ok||r.mode!=='live')throw Error(r.error||'No live inference result.');
  for(const [id,x] of [['liveBase',r.base],['liveAdapter',r.adapter]])document.getElementById(id).textContent=`${x.label} · ${x.queue} | Billing ${(x.billing_share*100).toFixed(1)}% / Delivery ${(x.delivery_share*100).toFixed(1)}% | ${x.elapsed_ms} ms`;
  lastResult=r;explain();note.textContent=`Live result · ${r.prompt_tokens} prompt tokens per pass · 2 forward passes`;
 }catch(error){clearLive();note.textContent='Inference failed. '+error.message+' No recorded answer was substituted.';}finally{field.readOnly=false;target.disabled=false;updateButton();}
};
