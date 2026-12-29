// Local-only directory and leave workflows. Server enforces permissions and preserves history.
navStaff.splice(navStaff.length-1,0,['leave-approvals','◷','Leave approvals']);
const priorRender=render;
render=function(){
  if(user?.role==='staff' && page==='leave-approvals'){
    shell(leaveApprovals(),'Leave approvals','Review staff requests; submission is in the staff workspace.');
    return;
  }
  priorRender();
};
clients=()=>`<section class="card section-card"><div class="section-head"><div><h2>Client directory</h2><p>Archive keeps case files and billing intact. Restore whenever needed.</p></div>${addButton('client','Add client')}</div><div class="table-wrap"><table><thead><tr><th>Client</th><th>Type</th><th>Contact</th><th>Cases</th><th>Status</th><th>Actions</th></tr></thead><tbody>${data.clients.map(c=>{
  const linked=data.cases.some(x=>x.client_id===c.id)||data.invoices.some(x=>x.client_id===c.id)||c.id==='CL-001';
  return `<tr><td><strong>${esc(c.name)}</strong><small>${esc(c.id)}</small></td><td>${esc(c.type)}</td><td>${esc(c.email)}<br><small>${esc(c.phone)}</small></td><td>${data.cases.filter(x=>x.client_id===c.id).length}</td><td>${badge(c.archived?'Archived':'Active')}</td><td><button class="btn secondary small" data-client-status="${c.archived?'restore':'archive'}" data-id="${esc(c.id)}">${c.archived?'Restore':'Archive'}</button> ${!linked?`<button class="btn secondary small" data-client-status="delete" data-id="${esc(c.id)}">Delete</button>`:'<small>Linked records preserved</small>'}</td></tr>`;
}).join('')}</tbody></table></div></section>`;
const teamBeforeControls=team;
team=function(){
  let html=teamBeforeControls();
  if(selectedTeamName){
    const member=data.staff.find(s=>s.name===selectedTeamName);
    if(!member)return html;
    if(member.inactive) html=html.replace(/<button class="btn secondary small" data-invite-member="[^"]*">Create staff invitation<\/button>/,'<span class="badge gray">Inactive</span>');
    const eligibility=data.team_delete_eligibility?.[member.name];
    const blockers=member.inactive?(Array.isArray(eligibility)?eligibility:['Deletion eligibility could not be checked. Refresh and try again.']):[];
    const deletion=member.inactive?` <button class="btn secondary small" data-team-delete="${esc(member.name)}" ${blockers.length?'disabled aria-describedby="team-delete-reason"':''}>Permanently delete</button>${blockers.length?`<p class="hint" id="team-delete-reason" role="status">Cannot permanently delete: ${blockers.map(esc).join(' ')}</p>`:'<p class="hint">This inactive member has no protected links. Permanent deletion removes the directory profile and sign-in; it cannot be undone. Confirmation is required.</p>'}`:'<p class="hint">Deactivate this member before checking whether permanent deletion is available.</p>';
    return html.replace('<nav aria-label="Team member profile tabs"',`<div style="margin-top:12px">${badge(member.inactive?'Inactive':'Active')} <button class="btn secondary small" data-team-status="${member.inactive?'reactivate':'deactivate'}" data-name="${esc(member.name)}">${member.inactive?'Reactivate':'Deactivate'}</button>${deletion}</div><nav aria-label="Team member profile tabs"`);
  }
  return html.replace('<th>Profile</th>','<th>Status</th><th>Profile</th>').replace(/<td><button class="btn secondary small" data-team-profile="([^"]*)">View profile →<\/button><\/td>/g,(all,name)=>{const s=data.staff.find(x=>esc(x.name)===name);return `<td>${badge(s?.inactive?'Inactive':'Active')}</td>${all}`});
};
function leaveList(requests,admin){
  if(!requests.length)return '<div class="empty">No leave requests yet.</div>';
  return requests.map(r=>`<div class="update"><div class="detail-top"><div><h3>${admin?esc(r.staff)+' · ':''}${esc(r.type)}</h3><small class="muted">${fmt(r.start)} – ${fmt(r.end)} · submitted ${fmt(r.submitted)}</small></div>${badge(r.status)}</div>${r.reason?`<p>${esc(r.reason)}</p>`:''}${r.reviewed?`<small class="muted">${esc(r.status)} on ${fmt(r.reviewed)}</small>`:''}${admin&&r.status==='Pending'?`<div style="display:flex;gap:8px;margin-top:10px"><button class="btn small" data-leave-review="Approved" data-id="${esc(r.id)}">Approve</button><button class="btn secondary small" data-leave-review="Declined" data-id="${esc(r.id)}">Decline</button></div>`:''}</div>`).join('');
}
function leaveApprovals(){return `<section class="card section-card"><div class="section-head"><div><h2>Staff leave requests</h2><p>Approve or decline pending requests. No messages are sent.</p></div></div>${leaveList(data.leave_requests||[],true)}</section>`}
function employeeLeave(){return `<div class="grid"><section class="card section-card"><div class="section-head"><div><h2>Request leave</h2><p>Requests go to the Main Admin for a decision.</p></div></div><form id="leave-request-form"><div class="field"><label for="leave-type">Leave type</label><select id="leave-type" name="type" required><option>Annual leave</option><option>Sick leave</option><option>Personal leave</option><option>Other</option></select></div><div class="form-grid"><div class="field"><label for="leave-start">Start date</label><input id="leave-start" type="date" name="start" required></div><div class="field"><label for="leave-end">End date</label><input id="leave-end" type="date" name="end" required></div></div><div class="field"><label for="leave-reason">Note (optional)</label><textarea id="leave-reason" name="reason" maxlength="1000"></textarea></div><button class="btn">Submit request</button><p class="hint">Local demo only; no notification is sent.</p></form></section><section class="card section-card"><div class="section-head"><div><h2>My requests</h2><p>Pending, approved and declined requests</p></div></div>${leaveList(data.leave_requests||[],false)}</section></div>`}
function confirmWorkflow(title,description,endpoint,body,label){
  showModal(title,`<p>${description}</p><div class="modal-actions"><button type="button" class="btn secondary" data-action="close-modal">Cancel</button><button type="button" class="btn" id="workflow-confirm">${esc(label)}</button></div>`);
  document.querySelector('#workflow-confirm').addEventListener('click',async e=>{e.currentTarget.disabled=true;try{await api(endpoint,body);modalRoot.innerHTML='';await refresh();notify('Change saved on this computer.')}catch(err){e.currentTarget.disabled=false;notify(err.message)}});
}
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b||!user)return;
  if(b.dataset.clientStatus&&user.role==='staff'){
    const c=data.clients.find(x=>x.id===b.dataset.id);if(!c)return;const action=b.dataset.clientStatus;
    const desc=action==='delete'?`Permanently delete <b>${esc(c.name)}</b>? This cannot be undone. Deletion is allowed only when no records or portal access are linked.`:action==='archive'?`Archive <b>${esc(c.name)}</b>? Their case files and billing stay intact. They will not be offered for new cases or invoices.`:`Restore <b>${esc(c.name)}</b> to the active client list?`;
    confirmWorkflow(action==='delete'?'Delete client':action==='archive'?'Archive client':'Restore client',desc,'client/status',{id:c.id,action,confirmed:action==='delete'},action==='delete'?'Delete permanently':action==='archive'?'Archive':'Restore');
  }
  if(b.dataset.teamStatus&&user.role==='staff'){
    const s=data.staff.find(x=>x.name===b.dataset.name);if(!s)return;const action=b.dataset.teamStatus;
    confirmWorkflow(action==='deactivate'?'Deactivate staff member':'Reactivate staff member',action==='deactivate'?`Deactivate <b>${esc(s.name)}</b>? Their sign-in and active sessions stop working; assigned cases and other history remain. Reassign their cases as needed.`:`Reactivate <b>${esc(s.name)}</b>? Their existing account can sign in again.`, 'team/status',{name:s.name,action},action==='deactivate'?'Deactivate':'Reactivate');
  }
  if(b.dataset.teamDelete&&user.role==='staff'){
    const s=data.staff.find(x=>x.name===b.dataset.teamDelete), eligibility=s&&data.team_delete_eligibility?.[s.name];if(!s||!s.inactive||!Array.isArray(eligibility)||eligibility.length)return;
    showModal('Permanently delete team member',`<form id="permanent-team-delete-form"><p>Permanently delete <b>${esc(s.name)}</b>? Their directory profile and staff sign-in will be removed. This cannot be undone.</p><div class="field"><label for="delete-team-confirm">Type ${esc(s.name)} to confirm</label><input id="delete-team-confirm" name="confirm_name" autocomplete="off" required></div><input type="hidden" name="name" value="${esc(s.name)}"><div class="modal-actions"><button type="button" class="btn secondary" data-action="close-modal">Cancel</button><button class="btn">Permanently delete</button></div></form>`);
  }
  if(b.dataset.leaveReview&&user.role==='staff'){
    const r=(data.leave_requests||[]).find(x=>x.id===b.dataset.id);if(!r)return;const decision=b.dataset.leaveReview;
    confirmWorkflow(decision==='Approved'?'Approve leave':'Decline leave',`${decision==='Approved'?'Approve':'Decline'} ${esc(r.staff)}’s ${esc(r.type.toLowerCase())} request for ${fmt(r.start)} – ${fmt(r.end)}?`,'leave/review',{id:r.id,decision},decision==='Approved'?'Approve':'Decline');
  }
});
document.addEventListener('submit',async e=>{if(e.target.id!=='permanent-team-delete-form'||user?.role!=='staff')return;e.preventDefault();const f=e.target,fd=new FormData(f),button=f.querySelector('button[type="submit"],button:not([type])');if(button)button.disabled=true;try{await api('team/delete',{name:fd.get('name'),confirm_name:fd.get('confirm_name')});modalRoot.innerHTML='';selectedTeamName=null;await refresh();notify('Team member permanently deleted.')}catch(err){if(button)button.disabled=false;notify(err.message)}});
document.addEventListener('submit',async e=>{if(e.target.id!=='leave-request-form'||user?.role!=='employee')return;e.preventDefault();const form=e.target,fd=new FormData(form),button=form.querySelector('button');button.disabled=true;try{await api('leave/request',Object.fromEntries(fd.entries()));await refresh();notify('Leave request submitted for review.')}catch(err){button.disabled=false;notify(err.message)}});
