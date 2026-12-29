// Matter workspaces: private to Main Admin and currently assigned staff.
let selectedMatter=null;
const originalAdminCases=cases;
cases=()=>{
  if(selectedMatter){const c=data.cases.find(x=>x.id===selectedMatter);if(c)return matterWorkspace(c);selectedMatter=null}
  return originalAdminCases().replace(/(<button class="btn secondary small" data-case-docs="([^"]+)">Documents & links<\/button>)/g,'$1<button class="btn secondary small" data-matter-open="$2">Open working area</button>');
};
employeeCases=()=>{
  if(selectedMatter){const c=data.cases.find(x=>x.id===selectedMatter);if(c)return matterWorkspace(c);selectedMatter=null}
  return data.cases.map(c=>`<section class="card section-card" style="margin-bottom:18px"><div class="detail-top"><div><div class="eyebrow">${esc(c.id)} · ${esc(c.area)}</div><h2>${esc(c.title)}</h2><p class="muted">${esc(data.clients.find(x=>x.id===c.client_id)?.name||'Client')}</p></div>${matterStatus(c)}</div><div class="meta"><div><span>Next milestone</span><b>${esc(c.next)}</b></div><div><span>Matter deadline</span><b>${fmt(matterDeadline(c))}</b></div></div><button class="btn" data-matter-open="${esc(c.id)}">Open working area →</button></section>`).join('')||'<section class="card section-card"><div class="empty">No cases are assigned to you yet. Ask the Main Admin when a matter is ready to be assigned.</div></section>';
};
function matterDeadline(c){return c.matter_deadline??c.due??''}
function matterStatus(c){
 const statuses=['Not started','In progress','Completed'],current=matterStatusValue(c);
 return `<label class="field" style="min-width:150px"><span>Matter status</span><select aria-label="Matter status for ${esc(c.title)}" data-matter-status="${esc(c.id)}">${current?'':'<option value="" selected disabled>Choose status</option>'}${statuses.map(s=>`<option value="${esc(s)}" ${s===current?'selected':''}>${esc(s)}</option>`).join('')}</select></label>`;
}
function employeeDocuments(){
 const ids=new Set(data.cases.map(c=>c.id));
 const entries=[...(data.matter_documents||[]).filter(d=>ids.has(d.case_id)).map(d=>({d,privateFile:true})),...(data.documents||[]).filter(d=>ids.has(d.case_id)&&!d.invoice_id).map(d=>({d,privateFile:false}))];
 return `<section class="card section-card"><div class="section-head"><div><h2>Documents from your matters</h2><p>Only documents on matters currently assigned to you are listed.</p></div></div>${entries.map(({d,privateFile})=>{const c=data.cases.find(c=>c.id===d.case_id);const href=privateFile?`/api/matter-document/${encodeURIComponent(d.id)}`:d.url||`/api/document/${encodeURIComponent(d.id)}`;return `<div class="update"><div class="detail-top"><div><h3>${esc(d.name)}</h3><small class="muted">${esc(c.title)} · ${esc(c.id)}${privateFile?` · Uploaded by ${matterBy(d)}`:d.date?` · ${fmt(d.date)}`:''}</small></div><a class="link" href="${esc(href)}" ${d.url?'target="_blank" rel="noopener noreferrer"':''}>${d.url?'Open link ↗':'Download ↓'}</a></div></div>`}).join('')||'<div class="empty">No documents on your assigned matters yet.</div>'}</section>`;
}
employeeTasks=()=>{const matters=data.cases.filter(c=>matterDeadline(c)).sort((a,b)=>matterDeadline(a).localeCompare(matterDeadline(b)));return `<div class="portal-banner"><b>In-app deadlines</b> · No email or calendar alerts are sent.</div><section class="card section-card"><h2>Matter deadlines</h2><p class="muted">Set by Main Admin for your assigned matters.</p>${matters.map(c=>`<div class="update"><div class="detail-top"><div><h3>${esc(c.title)}</h3><p>${esc(c.id)} · ${fmt(matterDeadline(c))}</p></div><button class="btn secondary small" data-deadline-matter="${esc(c.id)}">Open matter →</button></div></div>`).join('')||'<div class="empty">No matter deadlines yet.</div>'}</section><section class="card section-card" style="margin-top:18px"><h2>Reminders on assigned cases</h2>${data.tasks.map(t=>`<div class="update"><div class="detail-top"><div><h3>${esc(t.title)}</h3><p>${esc(t.case_id)} · ${fmt(t.due)} · ${esc(t.assignee)}</p></div><button class="btn secondary small" data-task="${esc(t.id)}">${t.done?'Reopen':'Mark complete'}</button></div></div>`).join('')||'<div class="empty">No reminders yet.</div>'}</section>`};
function matterWhen(stamp){if(!stamp)return 'date not recorded';let d=new Date(stamp);return isNaN(d)?esc(stamp):esc(d.toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'}));}
function matterBy(item){return `${esc(item.added_by||'Unknown')} · ${matterWhen(item.added_at)}`}
function matterWorkspace(c){
 const docs=(data.matter_documents||[]).filter(d=>d.case_id===c.id);
 const oldDocs=(data.documents||[]).filter(d=>d.case_id===c.id&&!d.invoice_id);
 const notes=(data.matter_notes||[]).filter(n=>n.case_id===c.id);
 const tasks=(data.matter_tasks||[]).filter(t=>t.case_id===c.id);
 const updates=(data.updates||[]).filter(u=>u.case_id===c.id);
 const legacy=oldDocs.map(d=>`<div class="update"><div class="detail-top"><div><h3>${esc(d.name)}</h3><small class="muted">Earlier document · ${d.date?fmt(d.date):'date not recorded'} · uploader not recorded</small></div>${d.url?`<a class="link" href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">Open link ↗</a>`:`<a class="link" href="/api/document/${encodeURIComponent(d.id)}">Download ↓</a>`}</div></div>`).join('');
 return `<button class="link" data-matter-back>← Back to case files</button><section class="card section-card" style="margin:14px 0 18px"><div class="detail-top"><div><div class="eyebrow">${esc(c.id)} · ${esc(c.area||'Matter')}</div><h2 style="margin-top:7px">${esc(c.title)}</h2><p class="muted">${esc(data.clients.find(x=>x.id===c.client_id)?.name||'Client')} · Assigned to ${esc(c.staff)}</p></div>${matterStatus(c)}</div><div class="meta"><div><span>Next milestone</span><b>${esc(c.next||'Not set')}</b></div><div><span>Matter deadline</span><b>${fmt(matterDeadline(c))}</b></div></div>${user.role==='staff'?`<button class="btn secondary small" data-assign="${esc(c.id)}">Edit assignment & deadline</button>`:''}<div class="internal"><b>Existing internal note</b><br>${esc(c.internal||'None')}</div><p class="hint">This working area is private to the Main Admin and the currently assigned staff member. It is not shared with the client.</p></section>
 <div class="grid"><section class="card section-card"><div class="section-head"><div><h2>Documents</h2><p>Stored locally; available to assigned staff and Main Admin.</p></div></div>${docs.map(d=>`<div class="update"><div class="detail-top"><div><h3>${esc(d.name)}</h3><small class="muted">Uploaded by ${matterBy(d)}</small></div><a class="link" href="/api/matter-document/${encodeURIComponent(d.id)}">Download ↓</a></div></div>`).join('')}${legacy||''}${!docs.length&&!oldDocs.length?'<div class="empty">No documents for this matter yet.</div>':''}<form id="matter-upload-form"><input type="hidden" name="case_id" value="${esc(c.id)}"><div class="field"><label for="matter-file">Upload a document</label><input id="matter-file" type="file" name="document" accept=".pdf,.doc,.docx,.xlsx,.txt,.png,.jpg,.jpeg" required><span class="hint">PDF, Word, Excel, UTF-8 text, PNG or JPEG; maximum 3 MB.</span></div><button class="btn small">Upload document</button></form></section>
 <section class="card section-card"><div class="section-head"><div><h2>Matter checklist</h2><p>Track the work within this matter.</p></div></div>${tasks.map(t=>`<div class="update"><div class="detail-top"><div><h3>${t.done?'✓ ':''}${esc(t.title)}</h3><small class="muted">Added by ${matterBy(t)}${t.changed_at?`<br>${t.done?'Completed':'Reopened'} by ${esc(t.changed_by)} · ${matterWhen(t.changed_at)}`:''}</small></div><button class="btn secondary small" data-matter-task-id="${esc(t.id)}" data-done="${t.done?'false':'true'}">${t.done?'Reopen':'Mark complete'}</button></div></div>`).join('')||'<div class="empty">No checklist items yet.</div>'}<form id="matter-task-form"><input type="hidden" name="case_id" value="${esc(c.id)}"><div class="field"><label for="matter-task">New task</label><input id="matter-task" name="title" required maxlength="200" placeholder="What needs doing?"></div><button class="btn small">Add task</button></form></section></div>
 <section class="card section-card" style="margin-top:18px"><div class="section-head"><div><h2>Internal progress notes</h2><p>Private working notes; these are not client updates.</p></div></div>${notes.map(n=>`<div class="update"><small class="muted">Added by ${matterBy(n)}</small><p style="white-space:pre-wrap">${esc(n.body)}</p></div>`).join('')||'<div class="empty">No progress notes yet.</div>'}<form id="matter-note-form"><input type="hidden" name="case_id" value="${esc(c.id)}"><div class="field"><label for="matter-note">Add a progress note</label><textarea id="matter-note" name="body" maxlength="2000" required></textarea></div><button class="btn small">Save note</button></form></section>
 <section class="card section-card" style="margin-top:18px"><div class="section-head"><div><h2>Client updates</h2><p>Only updates approved by Main Admin appear in the client portal.</p></div>${user.role==='employee'?`<button class="btn secondary small" data-employee-update="${esc(c.id)}">+ Add client update</button>`:`<button class="btn secondary small" data-new-update="${esc(c.id)}">+ Add client update</button>`}</div>${updates.map(u=>`<div class="update"><h3>${esc(u.title)} ${badge(u.approved?'Approved':'Pending approval')}</h3><p>${esc(u.body)}</p></div>`).join('')||'<div class="empty">No client updates yet.</div>'}</section>`;
}
document.addEventListener('click',async e=>{
 const b=e.target.closest('button');if(!b||!user)return;
 if((b.dataset.page==='cases'||b.dataset.openCase||b.dataset.employeePage==='cases')&&selectedMatter){selectedMatter=null;render();return}
 if(b.dataset.deadlineMatter&&user.role==='employee'&&data.cases.some(c=>c.id===b.dataset.deadlineMatter)){employeePage='cases';selectedMatter=b.dataset.deadlineMatter;render();return}
 if(b.hasAttribute('data-matter-back')){selectedMatter=null;render();return}
 if(b.dataset.matterOpen&&['staff','employee'].includes(user.role)&&data.cases.some(c=>c.id===b.dataset.matterOpen)){selectedMatter=b.dataset.matterOpen;render();return}
 if(b.dataset.matterTaskId&&['staff','employee'].includes(user.role)){
  b.disabled=true;try{await api('matter/task-status',{id:b.dataset.matterTaskId,done:b.dataset.done==='true'});await refresh();notify('Checklist updated.')}catch(err){b.disabled=false;notify(err.message)}
 }
});
document.addEventListener('change',async e=>{
 const select=e.target;if(!select.dataset.matterStatus||!['staff','employee'].includes(user?.role))return;
 select.disabled=true;try{await api('matter/status',{case_id:select.dataset.matterStatus,status:select.value});await refresh();notify('Matter status saved.')}catch(err){notify(err.message);await refresh()}
});
document.addEventListener('submit',async e=>{
 const f=e.target;if(!['matter-upload-form','matter-task-form','matter-note-form'].includes(f.id)||!['staff','employee'].includes(user?.role))return;
 e.preventDefault();const fd=new FormData(f),button=f.querySelector('button');button.disabled=true;
 try{
  let body={case_id:fd.get('case_id')},endpoint;
  if(f.id==='matter-upload-form'){const file=fd.get('document');if(!file||!file.size||file.size>3*1024*1024)throw Error('Choose a non-empty file of at most 3 MB.');body.name=file.name;body.content=(await readFile(file)).split(',')[1];endpoint='matter/document'}
  else if(f.id==='matter-task-form'){body.title=fd.get('title');endpoint='matter/task'}
  else{body.body=fd.get('body');endpoint='matter/note'}
  await api(endpoint,body);await refresh();notify('Saved to this matter.');
 }catch(err){button.disabled=false;notify(err.message)}
});

// In-app notifications are computed and re-authorized by the local server.
let notificationItems=[], notificationOwner='', notificationOpen=false, notificationLoading=false, notificationError=false, notificationRequest=0;
const beforeNotificationRender=render;
function notificationIdentity(){return user?`${user.role}:${user.username}`:''}
function notificationPaint(){
 const header=document.querySelector('.topbar');if(!header||!user)return;
 let host=header.querySelector('.notification-wrap');
 if(!host){host=document.createElement('div');host.className='notification-wrap';const signout=header.querySelector('[data-action="logout"]');if(!signout)return;signout.before(host)}
 const active=host.contains(document.activeElement)?document.activeElement:null;
 const focusSelector=active?.hasAttribute('data-notification-toggle')?'[data-notification-toggle]':active?.hasAttribute('data-notification-close')?'[data-notification-close]':active?.dataset.notificationRead?`[data-notification-read="${active.dataset.notificationRead}"]`:active?.dataset.notificationOpen?`[data-notification-open="${active.dataset.notificationOpen}"]`:'';
 const unread=notificationItems.filter(n=>!n.read).length;
 host.innerHTML=`<button type="button" class="notification-bell" data-notification-toggle aria-expanded="${notificationOpen}" aria-controls="notification-panel" aria-label="Notifications, ${unread} unread"><span aria-hidden="true">🔔</span>${unread?`<span class="notification-count" aria-hidden="true">${unread>99?'99+':unread}</span>`:''}</button><section class="notification-panel" id="notification-panel" aria-label="Notifications" ${notificationOpen?'':'hidden'}><div class="notification-heading"><h2>Notifications</h2><button type="button" class="link" data-notification-close aria-label="Close notifications">Close</button></div><p class="hint">In-app only · current items for your account</p>${notificationError?'<p role="status">Notifications unavailable. Try again.</p>':notificationLoading&&!notificationItems.length?'<p role="status">Loading notifications…</p>':notificationItems.length?`<ul class="notification-list">${notificationItems.map(n=>`<li class="notification-item ${n.read?'':'unread'}"><button type="button" class="notification-link" data-notification-open="${esc(n.id)}"><strong>${esc(n.title)}</strong><span>${esc(n.detail)}</span><small>${n.read?'Read':'Unread'} · Open →</small></button>${n.read?'':`<button type="button" class="link notification-read" data-notification-read="${esc(n.id)}" aria-label="Mark ${esc(n.title)} as read">Mark read</button>`}</li>`).join('')}</ul>`:'<p class="notification-empty">No notifications right now.</p>'}</section>`;
 if(focusSelector)host.querySelector(focusSelector)?.focus();
}
async function syncNotifications(){
 const owner=notificationIdentity();if(!owner)return;
 if(owner!==notificationOwner){notificationOwner=owner;notificationItems=[];notificationOpen=false;notificationError=false}
 const request=++notificationRequest;notificationLoading=true;notificationPaint();
 try{const result=await api('notifications');if(owner!==notificationIdentity()||request!==notificationRequest)return;notificationItems=result.notifications;notificationError=false}
 catch(err){if(owner!==notificationIdentity()||request!==notificationRequest)return;notificationItems=[];notificationError=true}
 finally{if(owner===notificationIdentity()&&request===notificationRequest){notificationLoading=false;notificationPaint()}}
}
render=function(){beforeNotificationRender();if(user){if(notificationIdentity()!==notificationOwner){notificationOwner=notificationIdentity();notificationItems=[];notificationOpen=false;notificationError=false;notificationRequest++}notificationPaint();syncNotifications()}else{notificationOwner='';notificationItems=[];notificationOpen=false;notificationRequest++}};
document.addEventListener('click',async e=>{
 const button=e.target.closest('button');if(!user)return;
 if(button?.hasAttribute('data-notification-toggle')){notificationOpen=!notificationOpen;notificationPaint();if(notificationOpen){syncNotifications();document.querySelector('[data-notification-close]')?.focus()}return}
 if(button?.hasAttribute('data-notification-close')){notificationOpen=false;notificationPaint();document.querySelector('[data-notification-toggle]')?.focus();return}
 if(button?.dataset.notificationRead){button.disabled=true;try{await api('notifications/read',{id:button.dataset.notificationRead});await syncNotifications();document.querySelector('[data-notification-close]')?.focus()}catch(err){notify(err.message);await syncNotifications()}return}
 if(button?.dataset.notificationOpen){
  button.disabled=true;try{
   const result=await api('notifications/open',{id:button.dataset.notificationOpen});await refresh();const target=result.target;
   if(user.role==='staff'&&['updates','leave-approvals'].includes(target.page)){page=target.page}
   else if(user.role==='employee'&&target.page==='matter'&&data.cases.some(c=>c.id===target.case_id)){employeePage='cases';selectedMatter=target.case_id}
   else if(user.role==='employee'&&['tasks','leave','appraisals'].includes(target.page)){employeePage=target.page;selectedMatter=null}
   else if(user.role==='client'&&['mycases','questions'].includes(target.page)){page=target.page}
   else throw Error('This item is no longer available to your account.');
   notificationOpen=false;render();document.querySelector('.content h1')?.setAttribute('tabindex','-1');document.querySelector('.content h1')?.focus();
  }catch(err){notify(err.message);await syncNotifications()}return;
 }
 if(notificationOpen&&!e.target.closest('.notification-wrap')){notificationOpen=false;notificationPaint()}
});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&notificationOpen){notificationOpen=false;notificationPaint();document.querySelector('[data-notification-toggle]')?.focus()}});
setInterval(()=>{if(user&&!document.hidden)syncNotifications()},30000);
// The initial state can arrive while later deferred scripts are still loading.
if(user&&data&&Array.isArray(data.cases))render();

