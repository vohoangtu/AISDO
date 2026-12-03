// Pre-code analysis board: stage by item type, with the code-readiness gate.

function escapeAnalysisHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

function openAnalysisModal() {
  if (!currentProject) return;
  let modal = document.getElementById('analysisModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'analysisModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }
  modal.innerHTML = `
    <div class="modal-card" style="width: 980px; max-width: 96vw; max-height: 90vh; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <h3 style="margin:0;">Bảng Phân Tích Trước Code</h3>
        <button class="btn btn-secondary" onclick="document.getElementById('analysisModal').style.display='none'">Đóng</button>
      </div>
      <label>Người thao tác <input id="analysisActor" value="Fox (CTO)" /></label>
      <div id="analysisBody">Đang tải bảng...</div>
    </div>`;
  modal.style.display = 'flex';
  loadAnalysisBoard();
}

async function loadAnalysisBoard() {
  const body = document.getElementById('analysisBody');
  if (!body || !currentProject) return;
  const res = await fetch('/api/projects/' + currentProject.id + '/analysis-board');
  if (!res.ok) {
    body.textContent = 'Chưa xem được bảng phân tích.';
    return;
  }
  const data = await res.json();
  const kinds = data.kinds || [];
  const head = kinds.map(kind => `<th>${escapeAnalysisHtml(kind.name)}</th>`).join('');
  const matrix = (data.matrix || []).map(row => {
    const cells = kinds.map(kind => {
      const cell = (row.cells || {})[kind.id] || {};
      const mark = cell.blocking ? ` (${cell.blocking} chặn)` : '';
      return `<td>${escapeAnalysisHtml(cell.count || 0)}${escapeAnalysisHtml(mark)}</td>`;
    }).join('');
    return `<tr><th>${escapeAnalysisHtml(row.name)}</th>${cells}</tr>`;
  }).join('');
  const blockers = (data.readiness || {}).blockers || [];
  const blockerRows = blockers.map(item => `<li>${escapeAnalysisHtml(item.id)} [${escapeAnalysisHtml(item.severity)}] ${escapeAnalysisHtml(item.title)} — chủ ${escapeAnalysisHtml(item.owner_role || 'chưa giao')} (nên ${escapeAnalysisHtml(item.suggested_role)})</li>`).join('');
  body.innerHTML = `
    <p><strong>${escapeAnalysisHtml((data.readiness || {}).summary || '')}</strong></p>
    <table style="width:100%; border-collapse:collapse;">
      <thead><tr><th>Giai đoạn</th>${head}</tr></thead>
      <tbody>${matrix}</tbody>
    </table>
    <h4>Việc đang chặn</h4>
    <ul>${blockerRows || '<li>Không còn việc chặn.</li>'}</ul>
    <h4>Thêm việc</h4>
    <div style="display:flex; gap:8px; flex-wrap:wrap;">
      <input id="anStage" placeholder="1, 2, 3, 4 hoặc discovery" />
      <input id="anKind" placeholder="question" />
      <input id="anTitle" placeholder="Tiêu đề" />
      <input id="anSeverity" placeholder="P1" />
      <button class="btn btn-secondary" onclick="submitAnalysisAction('add_analysis_item', {stage: document.getElementById('anStage').value, kind: document.getElementById('anKind').value, title: document.getElementById('anTitle').value, severity: document.getElementById('anSeverity').value, blocking: 'true'})">Thêm</button>
    </div>
    <div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:8px;">
      <input id="anId" placeholder="Mã việc" />
      <input id="anOwner" placeholder="PM" />
      <button class="btn btn-secondary" onclick="submitAnalysisAction('assign_analysis_item', {id: document.getElementById('anId').value, owner_role: document.getElementById('anOwner').value})">Giao</button>
      <input id="anResolution" placeholder="Cách giải quyết" />
      <button class="btn btn-primary" onclick="submitAnalysisAction('resolve_analysis_item', {id: document.getElementById('anId').value, resolution: document.getElementById('anResolution').value})">Giải quyết</button>
    </div>
  `;
}

async function submitAnalysisAction(action, payload) {
  if (!currentProject) return;
  const actor = (document.getElementById('analysisActor') || {}).value || 'Fox (CTO)';
  const res = await fetch('/api/projects/' + currentProject.id + '/engagement', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({action: action, payload: payload, actor: actor})
  });
  if (!res.ok) {
    showToast('Phân tích', await res.text(), 'warning');
    return;
  }
  showToast('Phân tích', 'Đã lưu ' + action, 'success');
  loadAnalysisBoard();
}
