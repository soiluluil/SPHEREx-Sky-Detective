const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let currentUser = null;
let permissionCatalog = [];

async function api(path, options = {}) {
  const response = await fetch(`/api/v1/admin${path}`, { credentials: 'same-origin', ...options, headers: { ...(options.body && typeof options.body === 'string' ? {'Content-Type':'application/json'} : {}), ...(options.headers || {}) } });
  const body = response.status === 204 ? {} : await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status}).`);
  return body;
}
function notice(message, error = false, target = 'app-notice') { const node = $(target); node.textContent = message; node.className = `notice${error ? ' error' : ''}`; node.hidden = false; }
function bytes(n) { const value = Number(n || 0); if (value < 1024) return `${value} B`; if (value < 1048576) return `${(value / 1024).toFixed(1)} KB`; if (value < 1073741824) return `${(value / 1048576).toFixed(1)} MB`; return `${(value / 1073741824).toFixed(2)} GB`; }
function date(value) { return value ? new Date(value).toLocaleString([], {dateStyle:'medium',timeStyle:'short',timeZone:'UTC'})+' UTC' : '—'; }
function showOnly(id) { for (const key of ['setup','login-panel','activate-panel','app-panel']) $(key).hidden = key !== id; }
function enterMfaEnrollment() {
  showOnly('app-panel');
  document.querySelector('.page-heading').hidden = true;
  document.querySelector('.admin-nav').hidden = true;
  document.querySelectorAll('.admin-view').forEach((view) => view.hidden = true);
  document.querySelector('.mfa-panel').hidden = false;
  $('mfa-state').textContent = 'Required setup';
  $('mfa-setup').hidden = false;
  $('logout').hidden = false;
  notice('Authenticator enrollment is required before any admin data or actions are available.');
}
function renderPermissions() {
  $('permission-list').innerHTML = permissionCatalog.filter((p) => p !== 'users:invite' && p !== 'users:edit').map((p) => `<label><input type="checkbox" value="${esc(p)}"> ${esc(p.replace(':', ' · '))}</label>`).join('');
}
async function loadOverview() {
  const body = await api('/overview');
  currentUser = body.user;
  $('logout').hidden = false;
  $('welcome').textContent = `${currentUser.email} · ${currentUser.role === 'superadmin' ? 'all modules enabled' : `${currentUser.permissions.length} assigned permissions`}`;
  $('role-chip').textContent = currentUser.role === 'superadmin' ? 'Super Admin' : 'Administrator';
  $('mfa-state').textContent=currentUser.mfa_configured?'Enabled':'Not enabled';
  permissionCatalog = (body.permissions_catalog || []).filter((p) => p === 'dashboard:view' || p.startsWith('datasets:'));
  for (const el of document.querySelectorAll('[data-superadmin-only]')) el.hidden = currentUser.role !== 'superadmin';
  for (const tab of document.querySelectorAll('.tab[data-view="datasets"]')) tab.hidden = currentUser.role !== 'superadmin' && !currentUser.permissions.includes('datasets:view');
  $('upload-form').hidden = currentUser.role !== 'superadmin' && !currentUser.permissions.includes('datasets:upload');
  const c = body.counts;
  const stats = [['Uploaded datasets',c.uploaded_datasets],['FITS files',c.fits_files],['Administrators',c.administrators],['Pending review',c.pending_review],['Published records',c.published],['Storage used',bytes(c.storage_bytes)]];
  $('stats').innerHTML = stats.map(([label,value]) => `<article class="stat-card"><span>${esc(label)}</span><strong>${esc(value)}</strong></article>`).join('');
  const checks = [['Application',body.health.application],['Database',body.health.database],['Upload storage',body.health.storage_exists ? 'ready' : 'created on upload']];
  $('health').innerHTML = checks.map(([name,value]) => `<div class="health-cell"><span>${esc(name)}</span><b>${esc(value)}</b></div>`).join('');
  $('recent-activity').innerHTML = body.recent_activity.length ? body.recent_activity.map((e) => `<div class="activity-row"><b>${esc(e.action.replaceAll('_',' '))}</b><small>${esc(date(e.created_at))}</small><span>${esc(e.actor)} · ${esc(e.target)} · ${esc(e.outcome)}</span></div>`).join('') : '<p class="muted">No administrative activity recorded yet.</p>';
  renderPermissions();
}
async function loadDatasets() {
  const {datasets} = await api('/datasets');
  $('datasets-body').innerHTML = datasets.length ? datasets.map((d) => {
    const action = d.status === 'published' ? `<button class="action" data-dataset-action="archived" data-id="${esc(d.id)}">Archive</button>` : d.status === 'archived' ? `<button class="action" data-dataset-action="pending_review" data-id="${esc(d.id)}">Restore</button>` : `<button class="action" data-dataset-action="published" data-id="${esc(d.id)}">Approve &amp; publish</button>`;
    const validation = d.validation || {};
    return `<tr><td><div class="td-main">${esc(d.metadata.title || d.filename)}</div><div class="td-sub">${esc(d.filename)} · ${esc(d.id)}<br>SHA-256 ${esc(d.sha256)}</div></td><td><span class="status-pill ${esc(d.status)}">${esc(d.status.replaceAll('_',' '))}</span></td><td>${esc(bytes(d.size))}</td><td>${esc(validation.format || '—')}<div class="td-sub">${esc(validation.note || '')}</div></td><td><div class="actions">${currentUser.role === 'superadmin' || currentUser.permissions.includes('datasets:edit') ? `<button class="action" data-dataset-edit="${esc(d.id)}" data-metadata="${esc(encodeURIComponent(JSON.stringify(d.metadata)))}">Edit metadata</button>` : ''} ${currentUser.role === 'superadmin' || currentUser.permissions.includes('datasets:publish') ? action : '—'} ${currentUser.role === 'superadmin' || currentUser.permissions.includes('datasets:archive') ? `<button class="action danger" data-dataset-action="rejected" data-id="${esc(d.id)}">Reject</button>` : ''}</div></td></tr>`;
  }).join('') : '<tr><td colspan="5" class="empty-row">No datasets uploaded yet.</td></tr>';
}
async function loadAdmins() {
  const {admins} = await api('/admins');
  $('admins-body').innerHTML = admins.length ? admins.map((a) => `<tr><td><div class="td-main">${esc(a.email)}</div><div class="td-sub">Last sign in ${esc(date(a.last_login))}</div></td><td><span class="status-pill ${a.active ? '' : 'archived'}">${a.active ? (a.invited ? 'invited' : 'active') : 'disabled'}</span></td><td><details><summary>${esc(a.permissions.length)} permissions</summary><div class="permission-list row-permissions">${permissionCatalog.filter((p) => p !== 'users:invite' && p !== 'users:edit').map((p) => `<label><input type="checkbox" data-admin-permission="${esc(p)}" data-email="${esc(a.email)}" ${a.permissions.includes(p) ? 'checked' : ''}> ${esc(p.replace(':',' · '))}</label>`).join('')}<button class="action" data-admin-save="${esc(a.email)}">Save permissions</button></div></details></td><td><div class="actions"><button class="action" data-admin-active="${a.active ? 'false' : 'true'}" data-email="${esc(a.email)}">${a.active ? 'Disable' : 'Reactivate'}</button></div></td></tr>`).join('') : '<tr><td colspan="4" class="empty-row">No administrator accounts yet.</td></tr>';
}
async function loadAudit() {
  const {events} = await api('/audit?limit=250');
  $('audit-body').innerHTML = events.length ? events.map((e) => `<tr><td>${esc(date(e.created_at))}</td><td>${esc(e.actor)}</td><td>${esc(e.action.replaceAll('_',' '))}</td><td>${esc(e.target)}</td><td>${esc(e.outcome)}</td><td>${esc(JSON.stringify(e.details))}</td></tr>`).join('') : '<tr><td colspan="6" class="empty-row">No events recorded.</td></tr>';
}
function activateFromLink() {
  const token = new URLSearchParams(location.hash.slice(1)).get('invite');
  if (!token) return false;
  showOnly('activate-panel');
  $('activate-form').addEventListener('submit', async (event) => {
    event.preventDefault(); const button = event.currentTarget.querySelector('button'); button.disabled = true;
    try { await api('/activate', {method:'POST',body:JSON.stringify({token,password:$('activate-password').value})}); history.replaceState(null,'',location.pathname); showOnly('login-panel'); notice('Account activated. Sign in with your email and new password.',false,'login-notice'); $('login-email').focus(); }
    catch (error) { notice(error.message,true,'activate-notice'); } finally { button.disabled = false; }
  });
  return true;
}
async function initialize() {
  if (activateFromLink()) return;
  const state = await api('/session');
  if (state.setup_required) { showOnly('setup'); return; }
  if (!state.authenticated) { showOnly('login-panel'); $('sso-login').hidden = !state.sso_enabled; $('login-form').hidden = state.auth_mode === 'sso'; return; }
  if (state.mfa_enrollment_required || (state.mfa_required && !state.mfa_configured)) { enterMfaEnrollment(); return; }
  currentUser = state.user; showOnly('app-panel');
  $('mfa-state').textContent = currentUser?.mfa_configured ? 'Enabled' : 'Not enabled';
  $('mfa-recovery-manage').hidden = !currentUser?.mfa_configured || Boolean(currentUser?.sso);
  await loadOverview();
}
$('login-form').addEventListener('submit', async (event) => {
  event.preventDefault(); const button = event.currentTarget.querySelector('button'); button.disabled = true;
  try { const result=await api('/login', {method:'POST',body:JSON.stringify({email:$('login-email').value,password:$('login-password').value,totp:$('login-totp').value})}); if(result.mfa_enrollment_required){enterMfaEnrollment();}else{showOnly('app-panel'); await loadOverview();} }
  catch (error) { notice(error.message,true,'login-notice'); } finally { button.disabled = false; }
});
$('logout').addEventListener('click', async () => { try { await api('/logout',{method:'POST'}); location.reload(); } catch (error) { notice(error.message,true); } });
document.querySelectorAll('.tab').forEach((tab) => tab.addEventListener('click', async () => {
  document.querySelectorAll('.tab').forEach((x) => x.classList.toggle('active', x === tab));
  document.querySelectorAll('.admin-view').forEach((x) => x.hidden = x.id !== `view-${tab.dataset.view}`);
  try { if (tab.dataset.view === 'datasets') await loadDatasets(); if (tab.dataset.view === 'admins') await loadAdmins(); if (tab.dataset.view === 'audit') await loadAudit(); }
  catch (error) { notice(error.message,true); }
}));
$('refresh-datasets').addEventListener('click', () => loadDatasets().catch((e) => notice(e.message,true)));
$('refresh-admins').addEventListener('click', () => loadAdmins().catch((e) => notice(e.message,true)));
$('refresh-audit').addEventListener('click', () => loadAudit().catch((e) => notice(e.message,true)));
$('upload-form').addEventListener('submit', async (event) => {
  event.preventDefault(); const file = $('upload-file').files[0]; if (!file) return;
  const button = event.currentTarget.querySelector('button'); button.disabled = true; $('upload-progress').hidden = false; $('upload-progress').textContent = `Validating ${file.name}…`;
  const metadata = {title:$('dataset-title').value,observation_date:$('dataset-date').value,ra:$('dataset-ra').value,dec:$('dataset-dec').value,wavelength_um:$('dataset-wave').value,detector:$('dataset-detector').value,release:$('dataset-release').value,source:$('dataset-source').value,description:$('dataset-description').value};
  try { const result = await api(`/datasets?filename=${encodeURIComponent(file.name)}&metadata=${encodeURIComponent(JSON.stringify(metadata))}`,{method:'POST',headers:{'Content-Type':file.type || 'application/octet-stream'},body:file}); $('upload-form').reset(); $('upload-progress').textContent = `Submitted for review · ID ${result.dataset_id} · SHA-256 ${result.sha256}`; notice('Dataset validated and added to the review queue. It is not public until approved.',false); await loadOverview(); await loadDatasets(); }
  catch (error) { $('upload-progress').textContent = error.message; notice(error.message,true); } finally { button.disabled = false; }
});
$('datasets-body').addEventListener('click', async (event) => {
  const edit = event.target.closest('[data-dataset-edit]');
  if (edit) { const initial = decodeURIComponent(edit.dataset.metadata || '%7B%7D'); const raw = window.prompt('Edit dataset metadata as JSON. Allowed fields: title, description, ra, dec, observation_date, wavelength_um, detector, release, source, quality.', JSON.stringify(JSON.parse(initial),null,2)); if (raw === null) return; edit.disabled = true; try { const metadata = JSON.parse(raw); await api(`/datasets/${encodeURIComponent(edit.dataset.datasetEdit)}`,{method:'PATCH',body:JSON.stringify({metadata})}); notice('Dataset metadata updated.'); await loadDatasets(); await loadOverview(); } catch (error) { notice(error instanceof SyntaxError ? 'Metadata must be valid JSON.' : error.message,true); } finally { edit.disabled = false; } return; }
  const button = event.target.closest('[data-dataset-action]'); if (!button) return; button.disabled = true;
  try { await api(`/datasets/${encodeURIComponent(button.dataset.id)}`,{method:'PATCH',body:JSON.stringify({status:button.dataset.datasetAction})}); notice(`Dataset status changed to ${button.dataset.datasetAction.replaceAll('_',' ')}.`); await loadDatasets(); await loadOverview(); }
  catch (error) { notice(error.message,true); } finally { button.disabled = false; }
});
$('invite-form').addEventListener('submit', async (event) => {
  event.preventDefault(); const permissions = [...document.querySelectorAll('#permission-list input:checked')].map((x) => x.value);
  try { const result = await api('/admins/invitations',{method:'POST',body:JSON.stringify({email:$('invite-email').value,permissions})}); if(result.email_sent){$('invite-result').textContent=`Invitation email sent to ${result.email}.`; $('invite-result').hidden=false;} else {const url = `${location.origin}/superadmin#invite=${encodeURIComponent(result.activation_token)}`; $('invite-result').innerHTML = `Invitation created for <b>${esc(result.email)}</b>. ${esc(result.email_error||'Copy this activation link and share it directly:')}<br><code>${esc(url)}</code> <button class="quiet" id="copy-invite">Copy link</button>`; $('invite-result').hidden = false; $('invite-result').querySelector('#copy-invite').addEventListener('click', async () => { try { await navigator.clipboard.writeText(url); notice('Invitation link copied. Share it only with the invited administrator.'); } catch { notice(url); } });} await loadAdmins(); await loadOverview(); }
  catch (error) { notice(error.message,true); }
});
$('admins-body').addEventListener('click', async (event) => {
  const save = event.target.closest('[data-admin-save]');
  if (save) { save.disabled = true; try { const email = save.dataset.adminSave; const permissions = [...document.querySelectorAll(`[data-admin-permission][data-email="${CSS.escape(email)}"]:checked`)].map((x) => x.dataset.adminPermission); await api(`/admins/${encodeURIComponent(email)}`,{method:'PATCH',body:JSON.stringify({permissions})}); notice(`Permissions updated for ${email}.`); await loadAdmins(); await loadOverview(); } catch (error) { notice(error.message,true); } finally { save.disabled = false; } return; }
  const button = event.target.closest('[data-admin-active]'); if (!button) return; button.disabled = true;
  try { await api(`/admins/${encodeURIComponent(button.dataset.email)}`,{method:'PATCH',body:JSON.stringify({active:button.dataset.adminActive === 'true'})}); notice(`Administrator ${button.dataset.adminActive === 'true' ? 'reactivated' : 'disabled'}.`); await loadAdmins(); await loadOverview(); }
  catch (error) { notice(error.message,true); } finally { button.disabled = false; }
});
initialize().catch((error) => { showOnly('login-panel'); notice(error.message,true,'login-notice'); });
$('mfa-setup').addEventListener('click',async()=>{try{const result=await api('/mfa/setup',{method:'POST'});$('mfa-secret').textContent=`Authenticator secret: ${result.secret}`;$('mfa-uri').textContent=result.provisioning_uri;$('mfa-enrollment').hidden=false;}catch(error){notice(error.message,true);}});
function displayMfaRecoveryCodes(result) {
  const list = $('mfa-recovery-list'); list.replaceChildren();
  for (const code of result.recovery_codes || []) {
    const item = document.createElement('li'); item.textContent = code; list.append(item);
  }
  $('mfa-recovery-notice').textContent = result.recovery_codes_notice || 'Save these codes securely. Each code works once.';
  $('mfa-recovery-display').hidden = false;
}
$('mfa-enable').addEventListener('click',async()=>{try{const result=await api('/mfa/enable',{method:'POST',body:JSON.stringify({code:$('mfa-code').value})});$('mfa-state').textContent='Enabled';$('mfa-enrollment').hidden=true;displayMfaRecoveryCodes(result);$('mfa-recovery-manage').hidden=false;notice('Authenticator MFA is enabled. Save the recovery codes before leaving this page.');if(!currentUser?.email){$('mfa-recovery-continue').hidden=false;}else{currentUser.mfa_configured=true;}}catch(error){notice(error.message,true);}});
$('mfa-recovery-continue').addEventListener('click',()=>location.reload());
$('mfa-recovery-copy').addEventListener('click',async()=>{try{const codes=[...$('mfa-recovery-list').querySelectorAll('li')].map(item=>item.textContent).join('\\n');await navigator.clipboard.writeText(codes);notice('Recovery codes copied. Store them in a secure password manager.');}catch(error){notice('Clipboard access was unavailable. Select and copy the codes manually.',true);}});
$('mfa-recovery-regenerate').addEventListener('click',async()=>{const button=$('mfa-recovery-regenerate');button.disabled=true;try{const result=await api('/mfa/recovery-codes/regenerate',{method:'POST',body:JSON.stringify({code:$('mfa-recovery-totp').value})});displayMfaRecoveryCodes(result);$('mfa-recovery-totp').value='';notice('Recovery codes replaced. All previous codes are now invalid.');}catch(error){notice(error.message,true);}finally{button.disabled=false;}});
