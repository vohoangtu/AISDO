// Living engagement dossier: decisions, milestones, onboarding, and migration waves.

function escapeEngagementHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  })[char]);
}

function engagementStatusOptions(current, allowed) {
  return allowed.map(status => {
    const selected = status === current ? ' selected' : '';
    return `<option value="${status}"${selected}>${status}</option>`;
  }).join('');
}

async function openEngagementModal() {
  if (!currentProject) return;
  let modal = document.getElementById('engagementModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'engagementModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }
  modal.innerHTML = `
    <div class="modal-card" style="width: 980px; max-width: 96vw; max-height: 90vh; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:10px;">
        <h3 style="font-size:1.12rem; font-weight:700; margin:0;"><i class="fa-solid fa-route" style="color:#0f6cbd;"></i> Kịch Bản & Bối Cảnh</h3>
        <button class="btn btn-secondary" onclick="document.getElementById('engagementModal').style.display='none'">Đóng</button>
      </div>
      <div id="engagementBody" style="font-size:0.86rem; color:var(--text-secondary);">Đang tải hồ sơ sống...</div>
    </div>
  `;
  modal.style.display = 'flex';
  try {
    const res = await fetch(`/api/projects/${currentProject.id}/engagement`);
    if (!res.ok) throw new Error(await readEngagementError(res));
    paintEngagement(await res.json());
  } catch (err) {
    document.getElementById('engagementBody').textContent = err.message || 'Không tải được bối cảnh.';
  }
}

async function readEngagementError(res) {
  const raw = await res.text();
  try {
    const parsed = JSON.parse(raw);
    if (parsed && parsed.detail) return String(parsed.detail);
  } catch (err) {
    return raw;
  }
  return raw;
}

function paintEngagement(data) {
  const body = document.getElementById('engagementBody');
  if (!body) return;
  const profile = data.profile || {};
  const context = data.context || {};
  const guidance = Object.keys(profile.stage_guidance || {})
    .sort((a, b) => Number(a) - Number(b))
    .map(stage => `<li><b>Giai đoạn ${escapeEngagementHtml(stage)}.</b> ${escapeEngagementHtml(profile.stage_guidance[stage])}</li>`)
    .join('');
  const inferred = data.inferred
    ? '<div style="background:#fff7e8; border:1px solid #f0d7a2; border-radius:8px; padding:8px 10px;">Dự án này chưa gắn kịch bản. Lưu một mục sẽ ghi nhận kịch bản xây mới dài hạn.</div>'
    : '';
  body.innerHTML = `
    ${inferred}
    <div>
      <div style="font-size:1rem; font-weight:700; color:var(--text-primary);">${escapeEngagementHtml(profile.name || data.scenario)}</div>
      <div>${escapeEngagementHtml(profile.tagline || '')}</div>
      <div style="margin-top:4px;">${escapeEngagementHtml(profile.use_when || '')}</div>
      <div style="margin-top:4px;">Hồ sơ sống: <code>${escapeEngagementHtml(data.doc_path || 'docs/ENGAGEMENT/CONTEXT.md')}</code></div>
    </div>
    ${renderWayfinderSummary(data)}
    <details>
      <summary style="cursor:pointer; font-weight:650;">Cách đi 9 giai đoạn</summary>
      <ol style="margin:8px 0 0 18px; line-height:1.45;">${guidance}</ol>
    </details>
    <section>
      <h4 style="margin:0 0 6px;">Cột mốc</h4>
      ${renderEngagementRows(context.milestones, item => `
        <div style="display:flex; gap:8px; align-items:center; margin-bottom:6px; flex-wrap:wrap;">
          <code>${escapeEngagementHtml(item.id)}</code>
          <span style="flex:1; min-width:180px;">${escapeEngagementHtml(item.title)}</span>
          <select class="form-control eng-ms" data-id="${escapeEngagementHtml(item.id)}" style="width:160px;">
            ${engagementStatusOptions(item.status, ['PLANNED', 'IN_PROGRESS', 'DONE', 'BLOCKED'])}
          </select>
        </div>
      `)}
      <button class="btn btn-secondary" onclick="saveEngagementMilestones(this)">Lưu trạng thái cột mốc</button>
    </section>
    <section>
      <h4 style="margin:8px 0 6px;">Quyết định</h4>
      ${(context.decisions || []).map(item => `<div style="margin-bottom:4px;"><code>${escapeEngagementHtml(item.id)}</code> [${escapeEngagementHtml(item.status)}] <b>${escapeEngagementHtml(item.title)}</b> — ${escapeEngagementHtml(item.decision)}</div>`).join('') || '<div>Chưa có quyết định.</div>'}
      <div style="display:grid; grid-template-columns: 1fr 1fr; gap:8px; margin-top:8px;">
        <input id="engDecisionTitle" class="form-control" placeholder="Tiêu đề quyết định">
        <select id="engDecisionStatus" class="form-control">
          ${engagementStatusOptions('PROPOSED', ['PROPOSED', 'ACCEPTED', 'SUPERSEDED'])}
        </select>
        <textarea id="engDecisionBody" class="form-control" placeholder="Nội dung quyết định"></textarea>
        <textarea id="engDecisionWhy" class="form-control" placeholder="Bối cảnh và hệ quả"></textarea>
      </div>
      <button class="btn btn-primary" style="margin-top:8px;" onclick="addEngagementDecision(this)">Ghi quyết định</button>
    </section>
    ${renderScenarioEngagement(data.scenario, context)}
    <section>
      <h4 style="margin:8px 0 6px;">Câu hỏi mở</h4>
      ${(context.open_questions || []).map(item => `<div style="margin-bottom:4px;"><code>${escapeEngagementHtml(item.id)}</code> [${escapeEngagementHtml(item.status)}] ${escapeEngagementHtml(item.question)} ${item.answer ? '— ' + escapeEngagementHtml(item.answer) : ''}</div>`).join('') || '<div>Chưa có câu hỏi.</div>'}
      <div style="display:flex; gap:8px; margin-top:8px;">
        <input id="engQuestion" class="form-control" placeholder="Câu hỏi cần giữ lại">
        <button class="btn btn-secondary" onclick="addEngagementQuestion(this)">Thêm</button>
      </div>
    </section>
    <section>
      <h4 style="margin:8px 0 6px;">Ghi chú</h4>
      <textarea id="engNotes" class="form-control" style="min-height:90px;">${escapeEngagementHtml(context.notes || '')}</textarea>
      <button class="btn btn-secondary" style="margin-top:8px;" onclick="saveEngagementNotes(this)">Lưu ghi chú</button>
    </section>
  `;
}

function renderWayfinderSummary(data) {
  const context = data.context || {};
  const wayfinder = context.wayfinder || {};
  if (!wayfinder.enabled) return '';
  const frontier = (data.frontier || []).map(item =>
    `<li><b>${escapeEngagementHtml(item.title)}</b> <code>${escapeEngagementHtml(item.id)}</code> ${escapeEngagementHtml(item.type)}/${escapeEngagementHtml(item.loop)}</li>`
  ).join('') || '<li>Không có ticket mở, chưa nhận, không bị chặn.</li>';
  const fog = (wayfinder.fog || []).map(item => `<li>${escapeEngagementHtml(item.id)} ${escapeEngagementHtml(item.text)}</li>`).join('') || '<li>Không còn sương mù.</li>';
  const scoped = (wayfinder.out_of_scope || []).map(item => `<li>${escapeEngagementHtml(item.text)}</li>`).join('') || '<li>Chưa loại việc nào.</li>';
  const overdue = (data.overdue_milestones || []).map(item => `<li>${escapeEngagementHtml(item.id)} hạn ${escapeEngagementHtml(item.target)}</li>`).join('');
  const graph = context.code_graph || {};
  const graphLine = graph.available
    ? `Đồ thị ${escapeEngagementHtml(graph.engine)}: ${escapeEngagementHtml(graph.node_count || 0)} nút, chế độ ${escapeEngagementHtml(graph.mode || 'ast')}.`
    : 'Đồ thị mã chưa chạy hoặc graphifyy chưa được cài. AISDO dùng kiểm kê tên file.';
  return `
    <section>
      <h4 style="margin:8px 0 6px;">Bản đồ quyết định</h4>
      <div>${escapeEngagementHtml(wayfinder.destination || '')}</div>
      <div style="margin-top:6px;"><b>Frontier</b><ul style="margin:4px 0 0 18px;">${frontier}</ul></div>
      <div style="margin-top:6px;"><b>Not yet specified</b><ul style="margin:4px 0 0 18px;">${fog}</ul></div>
      <div style="margin-top:6px;"><b>Out of scope</b><ul style="margin:4px 0 0 18px;">${scoped}</ul></div>
      ${overdue ? `<div style="margin-top:6px;"><b>Cột mốc quá hạn</b><ul style="margin:4px 0 0 18px;">${overdue}</ul></div>` : ''}
      <div style="margin-top:6px;">${graphLine}</div>
      <div style="display:grid; grid-template-columns: 1fr 140px auto; gap:8px; margin-top:8px;">
        <input id="engTicketTitle" class="form-control" placeholder="Câu hỏi quyết định">
        <select id="engTicketType" class="form-control">
          <option value="grilling">grilling / HITL</option>
          <option value="research">research / AFK</option>
          <option value="prototype">prototype / HITL</option>
          <option value="task">task / AFK</option>
        </select>
        <button class="btn btn-secondary" onclick="addEngagementTicket(this)">Thêm ticket</button>
      </div>
    </section>
  `;
}

function addEngagementTicket(btn) {
  const type = document.getElementById('engTicketType').value;
  const title = document.getElementById('engTicketTitle').value.trim();
  return postEngagement('add_ticket', {
    title,
    question: title,
    type,
    loop: type === 'task' ? 'AFK' : ''
  }, btn);
}

function renderEngagementRows(items, painter) {
  if (!items || !items.length) return '<div>Chưa có bản ghi.</div>';
  return items.map(painter).join('');
}

function renderScenarioEngagement(scenario, context) {
  if (scenario === 'brownfield') {
    const baseline = context.baseline || {};
    const summary = baseline.summary || {};
    return `
      <section>
        <h4 style="margin:8px 0 6px;">Checklist onboard</h4>
        ${renderEngagementRows(context.onboarding, item => `
          <div style="display:flex; gap:8px; align-items:center; margin-bottom:6px; flex-wrap:wrap;">
            <code>${escapeEngagementHtml(item.id)}</code>
            <span style="flex:1; min-width:180px;">${escapeEngagementHtml(item.title)}</span>
            <select class="form-control eng-ob" data-id="${escapeEngagementHtml(item.id)}" style="width:160px;">
              ${engagementStatusOptions(item.status, ['PLANNED', 'IN_PROGRESS', 'DONE', 'BLOCKED'])}
            </select>
          </div>
        `)}
        <button class="btn btn-secondary" onclick="saveEngagementOnboarding(this)">Lưu checklist</button>
        <div style="margin-top:8px;">Baseline: ${escapeEngagementHtml(summary.file_count || 0)} file, Python đã nhập ${escapeEngagementHtml(baseline.imported_count || 0)}. Marker: ${escapeEngagementHtml((summary.markers || []).join(', ') || 'chưa thấy')}.</div>
        <div style="display:flex; gap:8px; margin-top:8px;">
          <input id="engGapTitle" class="form-control" placeholder="Khoảng trống cần hiểu">
          <button class="btn btn-secondary" onclick="addEngagementGap(this)">Ghi gap</button>
        </div>
        ${(context.gaps || []).map(item => `<div><code>${escapeEngagementHtml(item.id)}</code> [${escapeEngagementHtml(item.severity)}] ${escapeEngagementHtml(item.title)}</div>`).join('')}
      </section>
    `;
  }
  if (scenario === 'migration') {
    const assessment = context.assessment || {};
    return `
      <section>
        <h4 style="margin:8px 0 6px;">Phiếu hiện trạng</h4>
        <div>Nguồn <code>${escapeEngagementHtml(assessment.source_stack || 'chưa xác định')}</code> → đích <code>${escapeEngagementHtml(assessment.target_stack || '')}</code> · phiếu <code>${escapeEngagementHtml(assessment.status || 'DRAFT')}</code></div>
        <textarea id="engAssessment" class="form-control" style="min-height:80px; margin-top:8px;">${escapeEngagementHtml(assessment.summary || '')}</textarea>
        <button class="btn btn-secondary" style="margin-top:8px;" onclick="saveEngagementAssessment(this)">Lưu phiếu hiện trạng</button>
        <h4 style="margin:10px 0 6px;">Wave cắt chuyển</h4>
        ${renderEngagementRows(context.cutover_waves, item => `
          <div style="display:flex; gap:8px; align-items:center; margin-bottom:6px; flex-wrap:wrap;">
            <code>${escapeEngagementHtml(item.id)}</code>
            <span style="flex:1; min-width:180px;">${escapeEngagementHtml(item.title)}</span>
            <select class="form-control eng-wave" data-id="${escapeEngagementHtml(item.id)}" style="width:160px;">
              ${engagementStatusOptions(item.status, ['PLANNED', 'IN_PROGRESS', 'DONE', 'BLOCKED'])}
            </select>
          </div>
        `)}
        <button class="btn btn-secondary" onclick="saveEngagementWaves(this)">Lưu wave</button>
        <div style="display:grid; grid-template-columns: 1fr auto; gap:8px; margin-top:8px;">
          <input id="engGapTitle" class="form-control" placeholder="Khoảng trống">
          <button class="btn btn-secondary" onclick="addEngagementGap(this)">Ghi gap</button>
          <input id="engDebtTitle" class="form-control" placeholder="Nợ kỹ thuật">
          <button class="btn btn-secondary" onclick="addEngagementDebt(this)">Ghi nợ</button>
        </div>
        ${(context.gaps || []).map(item => `<div>Gap <code>${escapeEngagementHtml(item.id)}</code> ${escapeEngagementHtml(item.title)}</div>`).join('')}
        ${(context.tech_debt || []).map(item => `<div>Nợ <code>${escapeEngagementHtml(item.id)}</code> ${escapeEngagementHtml(item.title)}</div>`).join('')}
      </section>
    `;
  }
  return '';
}

async function postEngagement(action, payload, btn) {
  if (!currentProject) return;
  const { actor_name, actor_role } = getActiveActorInfo();
  await withLoading(btn, 'Đang lưu bối cảnh...', async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/engagement`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        action,
        payload,
        actor: `${actor_name} (${actor_role})`
      })
    });
    if (!res.ok) throw new Error(await readEngagementError(res));
    const data = await res.json();
    currentProject.delivery_scenario = data.scenario;
    currentProject.project_context = data.context;
    if (typeof renderProject === 'function') renderProject();
    paintEngagement(data);
  });
}

async function saveEngagementMilestones(btn) {
  const selects = Array.from(document.querySelectorAll('#engagementModal .eng-ms'));
  for (const select of selects) {
    await postEngagement('update_milestone', { id: select.dataset.id, status: select.value }, btn);
  }
}

async function saveEngagementOnboarding(btn) {
  const selects = Array.from(document.querySelectorAll('#engagementModal .eng-ob'));
  for (const select of selects) {
    await postEngagement('update_onboarding', { id: select.dataset.id, status: select.value }, btn);
  }
}

async function saveEngagementWaves(btn) {
  const selects = Array.from(document.querySelectorAll('#engagementModal .eng-wave'));
  for (const select of selects) {
    await postEngagement('update_wave', { id: select.dataset.id, status: select.value }, btn);
  }
}

function addEngagementDecision(btn) {
  const why = document.getElementById('engDecisionWhy').value.trim();
  return postEngagement('add_decision', {
    title: document.getElementById('engDecisionTitle').value.trim(),
    status: document.getElementById('engDecisionStatus').value,
    decision: document.getElementById('engDecisionBody').value.trim(),
    context: why,
    consequences: why
  }, btn);
}

function addEngagementQuestion(btn) {
  return postEngagement('add_question', {
    question: document.getElementById('engQuestion').value.trim()
  }, btn);
}

function saveEngagementNotes(btn) {
  return postEngagement('set_notes', {
    notes: document.getElementById('engNotes').value
  }, btn);
}

function addEngagementGap(btn) {
  return postEngagement('add_gap', {
    title: document.getElementById('engGapTitle').value.trim(),
    detail: document.getElementById('engGapTitle').value.trim(),
    severity: 'P1'
  }, btn);
}

function addEngagementDebt(btn) {
  return postEngagement('add_debt', {
    title: document.getElementById('engDebtTitle').value.trim(),
    detail: document.getElementById('engDebtTitle').value.trim(),
    severity: 'P1'
  }, btn);
}

function saveEngagementAssessment(btn) {
  return postEngagement('set_assessment', {
    summary: document.getElementById('engAssessment').value,
    status: 'IN_REVIEW'
  }, btn);
}
