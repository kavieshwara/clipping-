const views = [
  ['overview', 'Overview'],
  ['ingest', 'Ingestion'],
  ['library', 'Content library'],
  ['clips', 'Clips'],
  ['calendar', 'Calendar'],
  ['queue', 'Publishing queue'],
  ['engagement', 'Engagement'],
  ['analytics', 'Analytics'],
  ['reports', 'Reports'],
  ['settings', 'Settings'],
];

let state = null;
let activeView = 'overview';
let filters = { platform: 'all', status: 'all', campaign: 'all', search: '' };
let selectedVariants = new Set();

const $ = (selector) => document.querySelector(selector);
const viewEl = $('#view');
const titleEl = $('#pageTitle');
const alertsEl = $('#alerts');

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || `Request failed: ${res.status}`);
  }
  return res.json();
}

function escapeHtml(value = '') {
  return String(value).replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;'
  }[char]));
}

function toast(message) {
  const node = $('#toast');
  node.textContent = message;
  node.classList.add('show');
  setTimeout(() => node.classList.remove('show'), 2200);
}

async function loadState() {
  state = await api('/api/ops/state');
  render();
}

function render() {
  renderNav();
  titleEl.textContent = views.find(([id]) => id === activeView)?.[1] || 'Overview';
  $('#connectionBadge').textContent = `${state.settings.provider_mode} providers`;
  renderAlerts();
  const renderers = {
    overview: renderOverview,
    ingest: renderIngest,
    library: renderLibrary,
    clips: renderClips,
    calendar: renderCalendar,
    queue: renderQueue,
    engagement: renderEngagement,
    analytics: renderAnalytics,
    reports: renderReports,
    settings: renderSettings,
  };
  viewEl.innerHTML = renderers[activeView]();
  bindViewEvents();
}

function renderNav() {
  const counts = {
    library: state.content_assets.length,
    clips: state.clips.length,
    calendar: state.scheduled_posts.filter((p) => p.status === 'scheduled').length,
    queue: state.scheduled_posts.length,
    engagement: state.engagement_items.filter((i) => i.status === 'unread').length,
  };
  $('#nav').innerHTML = views.map(([id, label]) => `
    <button class="nav-button ${activeView === id ? 'active' : ''}" data-view="${id}">
      <span>${label}</span><span class="nav-count">${counts[id] || ''}</span>
    </button>
  `).join('');
}

function renderAlerts() {
  const failed = state.scheduled_posts.filter((p) => p.status === 'failed').length;
  const pending = state.clips.filter((c) => c.approval_status === 'pending').length;
  const missingAccounts = Object.entries(state.settings.connected_accounts)
    .filter(([, account]) => ['missing', 'expired'].includes(account.status))
    .map(([platform]) => platform);
  const alerts = [];
  if (pending) alerts.push(`${pending} clips need human approval before publishing.`);
  if (failed) alerts.push(`${failed} posts failed and are ready for retry.`);
  if (missingAccounts.length) alerts.push(`Account attention needed: ${missingAccounts.join(', ')}.`);
  alertsEl.innerHTML = alerts.map((item) => `<div class="alert">${escapeHtml(item)}</div>`).join('');
}

function renderOverview() {
  const published = state.scheduled_posts.filter((p) => p.status === 'published').length;
  const failed = state.scheduled_posts.filter((p) => p.status === 'failed').length;
  const approved = state.clips.filter((c) => c.approval_status === 'approved').length;
  const scheduled = state.scheduled_posts.filter((p) => p.status === 'scheduled').length;
  return `
    <div class="grid cols-4">
      ${stat('Long-form assets', state.content_assets.length, 'Ready for campaigns')}
      ${stat('Generated clips', state.clips.length, `${approved} approved`)}
      ${stat('Scheduled posts', scheduled, `${published} published`)}
      ${stat('Failed posts', failed, failed ? 'Needs retry' : 'No failures')}
    </div>
    <div class="grid cols-2" style="margin-top:14px">
      <section class="panel">
        <h2>Platform capacity</h2>
        ${renderPlatformRows()}
      </section>
      <section class="panel">
        <h2>Next actions</h2>
        <div class="grid">
          <button class="button primary" data-action="go" data-view="ingest">Import new long-form content</button>
          <button class="button good" data-action="approve-pending">Approve first pending clip</button>
          <button class="button" data-action="schedule-approved">Schedule approved variants</button>
          <button class="button warn" data-action="publish-next">Mock publish next scheduled post</button>
        </div>
      </section>
    </div>
    <section class="panel" style="margin-top:14px">
      <h2>Weekly growth snapshot</h2>
      <p class="muted">${escapeHtml(state.analytics.weekly_growth_summary)}</p>
      <div class="grid cols-3">${state.analytics.top_clips.slice(0, 6).map(renderTopClip).join('')}</div>
    </section>
  `;
}

function stat(label, value, detail) {
  return `<section class="panel stat"><span>${label}</span><strong>${value}</strong><div class="metric">${detail}</div></section>`;
}

function renderPlatformRows() {
  return state.analytics.platforms.map((row) => `
    <div style="margin-bottom:12px">
      <div class="row" style="justify-content:space-between">
        <strong>${row.platform}</strong>
        <span class="small muted">${row.followers} / ${row.target_low}</span>
      </div>
      <div class="progress"><div style="width:${row.progress}%"></div></div>
      <p class="small muted">${row.scheduled} scheduled, ${row.published} published, ${row.engagement_rate} engagement</p>
    </div>
  `).join('');
}

function renderTopClip(clip) {
  return `
    <div class="panel">
      <div class="clip-title">${escapeHtml(clip.title)}</div>
      <p class="small muted">${escapeHtml(clip.hook || '')}</p>
      <span class="pill good">${Math.round((clip.performance?.engagement_rate || 0) * 1000) / 10}% ER</span>
    </div>
  `;
}

function renderIngest() {
  return `
    <section class="panel">
      <h2>Add or import content</h2>
      <p class="muted">Use dev-mode mock generation for full workflow tests, or use the real clipper route for YouTube/file processing.</p>
      <form id="ingestForm" class="form-grid">
        ${field('Title', 'title', 'Podcast episode or campaign video')}
        ${field('Source URL', 'source_url', 'https://youtu.be/...')}
        ${field('Campaign', 'campaign', 'May growth sprint')}
        ${field('Creator/source', 'creator', 'Founder podcast')}
        ${field('Duration seconds', 'duration', '3600', 'number')}
        ${field('Mock clip count', 'clip_count', '14', 'number')}
        <label class="field full"><span>Mode</span><select name="source_type"><option value="youtube_url">YouTube URL</option><option value="file_upload">File upload</option><option value="library">Existing media library</option></select></label>
        <label class="row full"><input type="checkbox" name="mock_clips" checked /> Generate realistic dev-mode clips now</label>
        <div class="actions full">
          <button class="button primary" type="submit">Create asset and clips</button>
          <a class="button ghost" href="/clipper">Open real clipper</a>
        </div>
      </form>
    </section>
  `;
}

function field(label, name, placeholder, type = 'text') {
  return `<label class="field"><span>${label}</span><input name="${name}" type="${type}" placeholder="${placeholder}" /></label>`;
}

function renderLibrary() {
  const rows = state.content_assets.map((asset) => `
    <tr>
      <td><strong>${escapeHtml(asset.title)}</strong><div class="small muted">${escapeHtml(asset.source_type)} ${asset.source_url ? ' | ' + escapeHtml(asset.source_url) : ''}</div></td>
      <td>${escapeHtml(asset.campaign)}</td>
      <td>${escapeHtml(asset.creator)}</td>
      <td>${Math.round(asset.duration || 0)}s</td>
      <td><span class="pill info">${escapeHtml(asset.status)}</span></td>
      <td>${state.clips.filter((c) => c.asset_id === asset.id).length}</td>
    </tr>
  `).join('');
  return `<section class="panel"><h2>Long-form content library</h2><div class="table-wrap"><table><thead><tr><th>Asset</th><th>Campaign</th><th>Creator</th><th>Duration</th><th>Status</th><th>Clips</th></tr></thead><tbody>${rows}</tbody></table></div></section>`;
}

function renderClips() {
  const campaigns = ['all', ...new Set(state.content_assets.map((a) => a.campaign))];
  const filtered = filteredClips();
  return `
    <section class="panel">
      <div class="row" style="justify-content:space-between">
        <h2>Clip management</h2>
        <div class="filters">
          <input id="clipSearch" placeholder="Search clips" value="${escapeHtml(filters.search)}" />
          <select id="campaignFilter">${campaigns.map((c) => `<option ${filters.campaign === c ? 'selected' : ''}>${escapeHtml(c)}</option>`).join('')}</select>
          <select id="statusFilter">${['all','pending','approved','rejected','needs_review','scheduled','published','failed'].map((s) => `<option ${filters.status === s ? 'selected' : ''}>${s}</option>`).join('')}</select>
        </div>
      </div>
      <div class="grid">${filtered.map(renderClipCard).join('') || '<p class="muted">No clips match the filters.</p>'}</div>
    </section>
  `;
}

function filteredClips() {
  return state.clips.filter((clip) => {
    const asset = state.content_assets.find((a) => a.id === clip.asset_id);
    const text = `${clip.title} ${clip.hook} ${clip.caption}`.toLowerCase();
    return (filters.status === 'all' || clip.approval_status === filters.status || clip.status === filters.status)
      && (filters.campaign === 'all' || asset?.campaign === filters.campaign)
      && (!filters.search || text.includes(filters.search.toLowerCase()));
  });
}

function renderClipCard(clip) {
  const variants = state.platform_variants.filter((v) => v.clip_id === clip.id);
  return `
    <article class="panel clip-card" data-clip="${clip.id}">
      ${clip.video_url ? `<video controls src="${clip.video_url}"></video>` : '<div class="panel small muted">Mock clip</div>'}
      <div>
        <div class="row" style="justify-content:space-between">
          <div>
            <div class="clip-title">${escapeHtml(clip.title)}</div>
            <div class="small muted">${Math.round(clip.duration || 0)}s | ${escapeHtml(clip.aspect_ratio)} | ${variants.length} variants</div>
          </div>
          <span class="pill ${clip.approval_status === 'approved' ? 'good' : clip.approval_status === 'rejected' ? 'bad' : 'warn'}">${clip.approval_status}</span>
        </div>
        <div class="form-grid" style="margin-top:10px">
          <label class="field"><span>Title</span><input data-field="title" value="${escapeHtml(clip.title)}" /></label>
          <label class="field"><span>Hook</span><input data-field="hook" value="${escapeHtml(clip.hook)}" /></label>
          <label class="field full"><span>Caption</span><textarea data-field="caption">${escapeHtml(clip.caption)}</textarea></label>
          <label class="field"><span>Hashtags</span><input data-field="hashtags" value="${escapeHtml((clip.hashtags || []).join(' '))}" /></label>
          <label class="field"><span>Aspect ratio</span><select data-field="aspect_ratio">${['9:16','1:1','16:9'].map((r) => `<option ${clip.aspect_ratio === r ? 'selected' : ''}>${r}</option>`).join('')}</select></label>
        </div>
        <div class="actions" style="margin-top:10px">
          <button class="button" data-action="save-clip" data-id="${clip.id}">Save metadata</button>
          <button class="button good" data-action="approve-clip" data-id="${clip.id}">Approve</button>
          <button class="button bad" data-action="reject-clip" data-id="${clip.id}">Reject</button>
          <button class="button" data-action="variants" data-id="${clip.id}">Create platform variants</button>
        </div>
      </div>
    </article>
  `;
}

function renderCalendar() {
  const start = new Date();
  const days = [...Array(7)].map((_, i) => new Date(start.getFullYear(), start.getMonth(), start.getDate() + i));
  return `
    <section class="panel">
      <h2>Distribution planner</h2>
      <div class="row">
        <button class="button" data-action="select-approved">Select approved variants</button>
        <button class="button" data-action="select-first-70">Select first 70 variants</button>
        <input id="scheduleStart" type="date" value="${days[0].toISOString().slice(0,10)}" />
        <input id="scheduleDays" type="number" min="1" max="14" value="7" />
        <button class="button primary" data-action="bulk-schedule">Bulk schedule selected</button>
        <span class="small muted">${selectedVariants.size} variants selected</span>
      </div>
    </section>
    <div class="calendar-grid" style="margin-top:14px">
      ${days.map(renderDay).join('')}
    </div>
  `;
}

function renderDay(date) {
  const iso = date.toISOString().slice(0, 10);
  const posts = state.scheduled_posts.filter((p) => p.scheduled_at.startsWith(iso));
  const klass = posts.length > state.capacity.daily_max ? 'bad' : posts.length && posts.length < state.capacity.daily_min ? 'warn' : 'good';
  return `
    <div class="day">
      <div class="day-head"><strong>${iso}</strong><span class="pill ${klass}">${posts.length}</span></div>
      ${posts.slice(0, 12).map((post) => {
        const variant = state.platform_variants.find((v) => v.id === post.variant_id);
        return `<div class="post-mini"><strong>${post.platform}</strong> ${new Date(post.scheduled_at).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}<br><span class="muted">${escapeHtml(variant?.title || '')}</span></div>`;
      }).join('')}
      ${posts.length > 12 ? `<p class="small muted">+${posts.length - 12} more</p>` : ''}
    </div>
  `;
}

function renderQueue() {
  const rows = state.scheduled_posts.map((post) => {
    const variant = state.platform_variants.find((v) => v.id === post.variant_id);
    return `
      <tr>
        <td>${post.platform}</td>
        <td>${escapeHtml(variant?.title || '')}</td>
        <td>${new Date(post.scheduled_at).toLocaleString()}</td>
        <td><span class="pill ${post.status === 'published' ? 'good' : post.status === 'failed' ? 'bad' : 'info'}">${post.status}</span></td>
        <td>${post.attempts}</td>
        <td>${escapeHtml(post.last_error || '')}</td>
        <td class="actions">
          <button class="button" data-action="publish" data-id="${post.id}">Mock publish</button>
          <button class="button warn" data-action="force-fail" data-id="${post.id}">Fail test</button>
          <button class="button good" data-action="retry" data-id="${post.id}">Retry</button>
        </td>
      </tr>
    `;
  }).join('');
  return `<section class="panel"><h2>Publishing queue</h2><div class="table-wrap"><table><thead><tr><th>Platform</th><th>Variant</th><th>Scheduled</th><th>Status</th><th>Attempts</th><th>Error</th><th>Actions</th></tr></thead><tbody>${rows}</tbody></table></div></section>`;
}

function renderEngagement() {
  return `
    <section class="panel">
      <h2>Engagement inbox</h2>
      <div class="grid cols-2">
        ${state.engagement_items.map((item) => `
          <article class="panel">
            <div class="row" style="justify-content:space-between"><strong>${item.platform} ${item.type}</strong><span class="pill info">${item.sentiment}</span></div>
            <p>${escapeHtml(item.text)}</p>
            <p class="small muted">Suggested reply: ${escapeHtml(item.suggested_reply)}</p>
            <div class="actions">
              <button class="button good" data-action="engagement" data-status="replied" data-id="${item.id}">Mark replied</button>
              <button class="button" data-action="engagement" data-status="needs_owner" data-id="${item.id}">Needs owner</button>
              <button class="button ghost" data-action="engagement" data-status="ignored" data-id="${item.id}">Ignore</button>
            </div>
          </article>
        `).join('')}
      </div>
    </section>
  `;
}

function renderAnalytics() {
  return `
    <div class="grid cols-2">
      <section class="panel"><h2>Growth targets</h2>${renderPlatformRows()}</section>
      <section class="panel"><h2>Best hooks</h2>${state.analytics.best_hooks.map((hook) => `<p class="pill info">${escapeHtml(hook)}</p>`).join('')}</section>
    </div>
    <section class="panel" style="margin-top:14px">
      <h2>Platform analytics</h2>
      <div class="table-wrap"><table><thead><tr><th>Platform</th><th>Followers</th><th>Views</th><th>Reach</th><th>Scheduled</th><th>Published</th><th>Failed</th><th>ER</th></tr></thead><tbody>
        ${state.analytics.platforms.map((p) => `<tr><td>${p.platform}</td><td>${p.followers}</td><td>${p.views}</td><td>${p.reach}</td><td>${p.scheduled}</td><td>${p.published}</td><td>${p.failed}</td><td>${p.engagement_rate}</td></tr>`).join('')}
      </tbody></table></div>
    </section>
  `;
}

function renderReports() {
  return `
    <section class="panel">
      <div class="row" style="justify-content:space-between"><h2>Weekly report</h2><button class="button" data-action="copy-report">Copy report</button></div>
      <textarea class="report-box" readonly>${escapeHtml(state.weekly_report.copy_text)}</textarea>
    </section>
  `;
}

function renderSettings() {
  const rules = state.settings.automation_rules;
  const accounts = Object.entries(state.settings.connected_accounts).map(([platform, account]) => `
    <tr><td>${platform}</td><td><span class="pill info">${account.status}</span></td><td>${account.mode}</td><td>${account.last_checked}</td></tr>
  `).join('');
  return `
    <div class="grid cols-2">
      <section class="panel">
        <h2>Automation rules</h2>
        ${Object.entries(rules).map(([key, value]) => `<label class="row"><input type="checkbox" data-rule="${key}" ${value ? 'checked' : ''} /> ${key.replaceAll('_', ' ')}</label>`).join('')}
        <button class="button primary" data-action="save-rules" style="margin-top:12px">Save automation rules</button>
      </section>
      <section class="panel">
        <h2>Brand and providers</h2>
        <label class="field"><span>Brand voice</span><textarea id="brandVoice">${escapeHtml(state.settings.brand_voice)}</textarea></label>
        <label class="field"><span>Provider mode</span><select id="providerMode"><option ${state.settings.provider_mode === 'mock' ? 'selected' : ''}>mock</option><option ${state.settings.provider_mode === 'real' ? 'selected' : ''}>real</option></select></label>
        <button class="button primary" data-action="save-settings">Save settings</button>
      </section>
    </div>
    <section class="panel" style="margin-top:14px"><h2>Connected accounts</h2><div class="table-wrap"><table><thead><tr><th>Platform</th><th>Status</th><th>Mode</th><th>Last checked</th></tr></thead><tbody>${accounts}</tbody></table></div></section>
  `;
}

function bindViewEvents() {
  document.querySelectorAll('[data-view]').forEach((button) => button.addEventListener('click', () => {
    activeView = button.dataset.view;
    render();
  }));
  document.querySelectorAll('[data-action]').forEach((button) => button.addEventListener('click', handleAction));
  $('#refreshBtn').onclick = loadState;
  $('#openIngestBtn').onclick = () => { activeView = 'ingest'; render(); };
  const ingest = $('#ingestForm');
  if (ingest) ingest.addEventListener('submit', submitIngest);
  const search = $('#clipSearch');
  if (search) search.oninput = (e) => { filters.search = e.target.value; render(); };
  const status = $('#statusFilter');
  if (status) status.onchange = (e) => { filters.status = e.target.value; render(); };
  const campaign = $('#campaignFilter');
  if (campaign) campaign.onchange = (e) => { filters.campaign = e.target.value; render(); };
}

async function handleAction(event) {
  const action = event.currentTarget.dataset.action;
  const id = event.currentTarget.dataset.id;
  try {
    if (action === 'go') { activeView = event.currentTarget.dataset.view; render(); return; }
    if (action === 'approve-pending') return approveFirstPending();
    if (action === 'schedule-approved') return scheduleApproved();
    if (action === 'publish-next') return publishNext();
    if (action === 'save-clip') return saveClip(id);
    if (action === 'approve-clip') return patchClip(id, { approval_status: 'approved' });
    if (action === 'reject-clip') return patchClip(id, { approval_status: 'rejected' });
    if (action === 'variants') return createVariants(id);
    if (action === 'select-approved') return selectApprovedVariants();
    if (action === 'select-first-70') return selectFirstVariants(70);
    if (action === 'bulk-schedule') return bulkSchedule();
    if (action === 'publish') return publishPost(id, false);
    if (action === 'force-fail') return publishPost(id, true);
    if (action === 'retry') return retryPost(id);
    if (action === 'engagement') return updateEngagement(id, event.currentTarget.dataset.status);
    if (action === 'copy-report') return copyReport();
    if (action === 'save-rules') return saveRules();
    if (action === 'save-settings') return saveSettings();
  } catch (error) {
    toast(error.message);
  }
}

async function submitIngest(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  const payload = Object.fromEntries(form.entries());
  payload.mock_clips = form.get('mock_clips') === 'on';
  payload.duration = Number(payload.duration || 3600);
  payload.clip_count = Number(payload.clip_count || 14);
  const res = await api('/api/ops/content', { method: 'POST', body: JSON.stringify(payload) });
  state = res.state;
  activeView = 'clips';
  toast('Content imported and clips generated');
  render();
}

async function saveClip(id) {
  const card = document.querySelector(`[data-clip="${id}"]`);
  const patch = {};
  card.querySelectorAll('[data-field]').forEach((input) => {
    patch[input.dataset.field] = input.dataset.field === 'hashtags' ? input.value.split(/\s+/).filter(Boolean) : input.value;
  });
  await patchClip(id, patch, 'Clip metadata saved');
}

async function patchClip(id, patch, message = 'Clip updated') {
  const res = await api(`/api/ops/clips/${id}`, { method: 'PATCH', body: JSON.stringify(patch) });
  state = res.state;
  toast(message);
  render();
}

async function createVariants(id) {
  const res = await api(`/api/ops/clips/${id}/variants`, { method: 'POST', body: JSON.stringify({ platforms: ['instagram','tiktok','youtube','facebook','linkedin','x'] }) });
  state = res.state;
  toast(`${res.variants.length} variants created`);
  render();
}

async function approveFirstPending() {
  const clip = state.clips.find((c) => c.approval_status === 'pending');
  if (!clip) return toast('No pending clips');
  await patchClip(clip.id, { approval_status: 'approved' }, 'First pending clip approved');
}

function selectApprovedVariants() {
  selectedVariants = new Set(state.platform_variants.filter((variant) => {
    const clip = state.clips.find((c) => c.id === variant.clip_id);
    return clip?.approval_status === 'approved';
  }).map((variant) => variant.id));
  toast(`${selectedVariants.size} approved variants selected`);
  render();
}

function selectFirstVariants(limit) {
  selectedVariants = new Set(state.platform_variants.slice(0, limit).map((variant) => variant.id));
  toast(`${selectedVariants.size} variants selected`);
  render();
}

async function scheduleApproved() {
  selectApprovedVariants();
  activeView = 'calendar';
  render();
}

async function bulkSchedule() {
  if (!selectedVariants.size) return toast('Select variants first');
  const startDate = $('#scheduleStart').value;
  const days = Number($('#scheduleDays').value || 7);
  const res = await api('/api/ops/schedule/bulk', {
    method: 'POST',
    body: JSON.stringify({ variant_ids: [...selectedVariants], start_date: `${startDate}T00:00:00+00:00`, days }),
  });
  state = res.state;
  toast(`Scheduled ${res.schedule.created.length} posts`);
  render();
}

async function publishPost(id, forceFail) {
  const res = await api(`/api/ops/posts/${id}/publish`, { method: 'POST', body: JSON.stringify({ force_fail: forceFail }) });
  state = res.state;
  toast(`Publish ${res.job.status}`);
  render();
}

async function retryPost(id) {
  const res = await api(`/api/ops/posts/${id}/retry`, { method: 'POST' });
  state = res.state;
  toast(`Retry ${res.job.status}`);
  render();
}

async function publishNext() {
  const post = state.scheduled_posts.find((p) => p.status === 'scheduled');
  if (!post) return toast('No scheduled post ready');
  await publishPost(post.id, false);
}

async function updateEngagement(id, status) {
  const res = await api(`/api/ops/engagement/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) });
  state = res.state;
  toast('Engagement updated');
  render();
}

async function copyReport() {
  await navigator.clipboard.writeText(state.weekly_report.copy_text);
  toast('Weekly report copied');
}

async function saveRules() {
  const automation_rules = {};
  document.querySelectorAll('[data-rule]').forEach((input) => {
    automation_rules[input.dataset.rule] = input.checked;
  });
  const res = await api('/api/ops/settings', { method: 'PATCH', body: JSON.stringify({ automation_rules }) });
  state = res.state;
  toast('Automation rules saved');
  render();
}

async function saveSettings() {
  const res = await api('/api/ops/settings', {
    method: 'PATCH',
    body: JSON.stringify({ brand_voice: $('#brandVoice').value, provider_mode: $('#providerMode').value }),
  });
  state = res.state;
  toast('Settings saved');
  render();
}

loadState().catch((error) => {
  viewEl.innerHTML = `<section class="panel"><h2>Could not load dashboard</h2><p class="muted">${escapeHtml(error.message)}</p></section>`;
});
