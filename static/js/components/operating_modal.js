// Manager status, teams, risks, quarterly trains, and the migration handover pack.

function escapeOperatingHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

function openOperatingModal() {
  if (!currentProject) return;
  let modal = document.getElementById('operatingModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'operatingModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }
  modal.innerHTML = `
    <div class="modal-card" style="width: 860px; max-width: 96vw; max-height: 90vh; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <h3 style="margin:0;">Vận hành dự án</h3>
        <button class="btn btn-secondary" onclick="document.getElementById('operatingModal').style.display='none'">Đóng</button>
      </div>
      <label>Người thao tác <input id="opActor" value="Fox (CTO)" /></label>
      <div id="operatingBody">Đang tải báo cáo...</div>
    </div>`;
  modal.style.display = 'flex';
  loadOperatingReport();
}

async function loadOperatingReport() {
  const body = document.getElementById('operatingBody');
  if (!body || !currentProject) return;
  const res = await fetch('/api/projects/' + currentProject.id + '/status-report');
  if (!res.ok) {
    body.textContent = 'Chưa xem được báo cáo tiến độ.';
    return;
  }
  const data = await res.json();
  const train = data.next_train || {};
  body.innerHTML = `
    <p><strong>${escapeOperatingHtml(data.headline)}</strong></p>
    <pre style="white-space:pre-wrap;">${escapeOperatingHtml(data.markdown || '')}</pre>
    <h4>Team</h4>
    <div style="display:flex; gap:8px; flex-wrap:wrap;">
      <input id="opTeamName" placeholder="Tên team" />
      <button class="btn btn-secondary" onclick="submitOperatingAction('add_team', {name: document.getElementById('opTeamName').value})">Thêm team</button>
    </div>
    <div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:8px;">
      <input id="opTeamId" placeholder="TEAM-01" />
      <input id="opMemberName" placeholder="Tên" />
      <input id="opMemberRole" placeholder="PM" />
      <input id="opMemberSub" placeholder="Phân hệ (để trống nếu cấp dự án)" />
      <button class="btn btn-secondary" onclick="submitOperatingAction('add_team_member', {team_id: document.getElementById('opTeamId').value, name: document.getElementById('opMemberName').value, role: document.getElementById('opMemberRole').value, subsystem_id: document.getElementById('opMemberSub').value})">Thêm thành viên</button>
    </div>
    <h4>Rủi ro</h4>
    <div style="display:flex; gap:8px; flex-wrap:wrap;">
      <input id="opRiskTitle" placeholder="Tiêu đề" />
      <input id="opRiskOwner" placeholder="Chủ" />
      <input id="opRiskDate" placeholder="YYYY-MM-DD" />
      <input id="opRiskMitigation" placeholder="Giảm nhẹ" />
      <button class="btn btn-secondary" onclick="submitOperatingAction('add_risk', {title: document.getElementById('opRiskTitle').value, owner: document.getElementById('opRiskOwner').value, review_date: document.getElementById('opRiskDate').value, mitigation: document.getElementById('opRiskMitigation').value, probability: 'MEDIUM', impact: 'HIGH'})">Thêm rủi ro</button>
    </div>
    <h4>Lịch quý</h4>
    <p>Kế tiếp: ${escapeOperatingHtml(train.id || '—')} ${escapeOperatingHtml(train.quarter || '')} ${escapeOperatingHtml(train.status || '')}</p>
    <div style="display:flex; gap:8px; flex-wrap:wrap;">
      <input id="opQuarter" placeholder="2026-Q1" />
      <input id="opScope" placeholder="Phạm vi" />
      <input id="opFreeze" placeholder="YYYY-MM-DD" />
      <input id="opVersion" placeholder="v1.1.0" />
      <button class="btn btn-secondary" onclick="submitOperatingAction('add_release_train', {quarter: document.getElementById('opQuarter').value, scope: document.getElementById('opScope').value, freeze_date: document.getElementById('opFreeze').value, version: document.getElementById('opVersion').value})">Thêm lịch</button>
    </div>
    <div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:8px;">
      <input id="opTrainId" placeholder="RT-01" />
      <input id="opMilestones" placeholder="MS-01,MS-02" />
      <button class="btn btn-secondary" onclick="submitOperatingAction('bind_release_train', {id: document.getElementById('opTrainId').value, milestone_ids: document.getElementById('opMilestones').value})">Gắn cột mốc</button>
    </div>
    <div style="margin-top:12px;">
      <button class="btn btn-primary" onclick="submitOperatingAction('close_takeover', {})">Đóng tiếp quản và xuất gói bàn giao</button>
    </div>
  `;
}

async function submitOperatingAction(action, payload) {
  if (!currentProject) return;
  const res = await fetch('/api/projects/' + currentProject.id + '/engagement', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({action: action, payload: payload, actor: (document.getElementById('opActor') || {}).value || 'Fox (CTO)'})
  });
  if (!res.ok) {
    showToast('Vận hành', await res.text(), 'warning');
    return;
  }
  showToast('Vận hành', 'Đã lưu ' + action, 'success');
  loadOperatingReport();
}
