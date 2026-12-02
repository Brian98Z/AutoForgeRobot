'use strict';
const el=id=>document.getElementById(id);
const labels={registered:'Registered',pending:'Pending approval',approved:'Approved, awaiting receipt',rejected:'Rejected',received:'Received'};
const errors={duplicate:'Ticket already exists. Look it up or choose another ID.',not_found:'Ticket not found in this version.',invalid_state:'This action is not allowed in the current state. The ticket is unchanged.',forbidden:'This role cannot perform that action. Switch to the appropriate role.',unsupported:'The original version does not support this operation.'};
const books={legacy:{rows:new Map(),log:[]},current:{rows:new Map(),log:[]}};
const current=()=>books[el('version').value];
let action='';
function message(text,bad=false){el('feedback').textContent=text;el('feedback').classList.toggle('bad',bad)}
function display(){
 const book=current(),rows=el('rows');rows.replaceChildren();
 if(!book.rows.size)rows.textContent='No tickets yet. Enter an ID and a reason, then register the ticket.';
 for(const [ticket,r] of book.rows){const b=document.createElement('button');b.textContent=`${ticket} · ${labels[r.status]} · ${r.issue}`;b.setAttribute('aria-pressed',String(ticket===el('ticket').value.trim()));b.onclick=()=>{el('ticket').value=ticket;el('issue').value=r.issue;perform('get')};rows.append(b)}
 el('log').replaceChildren(...book.log.map(text=>{const li=document.createElement('li');li.textContent=text;return li}));
}
function versionChanged(){const legacy=el('version').value==='legacy';el('flow').hidden=legacy;el('role').disabled=legacy;el('role').value='support';el('guide').textContent=legacy?'The original register can create and look up tickets only.':'Support submits; a supervisor decides; the warehouse receives approved returns.';message('Select a ticket or register a new one.');display()}
function perform(op){const ticket=el('ticket').value.trim(),issue=el('issue').value.trim();if(!ticket||(!issue&&op==='register')){message('Enter a ticket ID. Registration also requires a reason.',true);el(!ticket?'ticket':'issue').focus();return}action=document.querySelector(`[data-op="${op}"]`).textContent;window.runReturns(el('version').value,op,ticket,issue,el('role').value)}
window.showReply=(error,status,issue)=>{const book=current(),ticket=el('ticket').value.trim();if(!error){book.rows.set(ticket,{status,issue});el('issue').value=issue}const text=error?errors[error]:`${action}: ${labels[status]}`;message(text,Boolean(error));book.log.unshift(`${ticket} · ${el('role').selectedOptions[0].text} · ${action}: ${error?text:labels[status]}`);book.log.length=Math.min(30,book.log.length);display()};
window.demoReady=()=>{el('desk').disabled=false;versionChanged()};
el('version').onchange=versionChanged;document.querySelectorAll('[data-op]').forEach(b=>b.onclick=()=>perform(b.dataset.op));
el('ticket').oninput=display;
setTimeout(()=>{if(el('desk').disabled)message('Local application did not load. Extract the entire ZIP before opening returns/index.html.',true)},8000);
