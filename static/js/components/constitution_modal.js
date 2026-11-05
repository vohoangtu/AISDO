// AISDO Project Constitution Modal (Spec Kit Constitution Parity)

function escapeConstHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

async function openConstitutionModal() {
  if (!currentProject) return;
  let modal = document.getElementById('constitutionModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'constitutionModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }

  modal.innerHTML = `
    <div class="modal-card" style="width: 1000px; max-width: 96vw; max-height: 90vh; display: flex; flex-direction: column; gap: 14px;">
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:10px;">
        <div style="font-size:1.15rem; font-weight:700; color:#8b5cf6; display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-scroll"></i> Hiến Pháp Dự Án (Project Constitution — Spec Kit SDD)
        </div>
        <button class="btn btn-secondary" onclick="document.getElementById('constitutionModal').style.display='none'">Đóng</button>
      </div>
      <div style="font-size:0.88rem; color:var(--text-secondary); line-height:1.4;">
        Hiến pháp dự án quy định các bất biến (Invariants) về kiến trúc, bảo mật zero-trust và chuẩn kiểm thử TDD. Mọi AI Agent (PM, Architect, Dev, QA, Ops) đều chịu ràng buộc bởi Hiến pháp này. Tài liệu được tự động đồng bộ vào <code>.specify/memory/constitution.md</code> và <code>docs/00_CONSTITUTION.md</code>.
      </div>
      <div id="constLoading" style="text-align:center; padding:24px; color:var(--text-secondary);">
        <i class="fa-solid fa-spinner fa-spin"></i> Đang tải Hiến pháp...
      </div>
      <div id="constEditorArea" style="display:none; flex:1; flex-direction:column; gap:10px;">
        <textarea id="constEditor" class="form-control" style="flex:1; min-height:420px; font-family:monospace; font-size:0.88rem; line-height:1.5; resize:none; padding:12px;"></textarea>
        <div style="display:flex; justify-content:space-between; align-items:center; padding-top:6px;">
          <span style="font-size:0.8rem; color:var(--text-secondary);">Thay đổi sẽ được băm SHA-256 lưu vào Audit Hash Chain.</span>
          <button class="btn btn-primary" onclick="saveProjectConstitution()" style="background:#8b5cf6; border-color:#8b5cf6;">
            <i class="fa-solid fa-cloud-arrow-up"></i> Lưu Hiến Pháp & Sync Workspace
          </button>
        </div>
      </div>
    </div>
  `;
  modal.style.display = 'flex';

  try {
    const res = await fetch(`/api/projects/${currentProject.id}/constitution`);
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    document.getElementById('constLoading').style.display = 'none';
    const editorArea = document.getElementById('constEditorArea');
    editorArea.style.display = 'flex';
    document.getElementById('constEditor').value = data.constitution || '';
  } catch (err) {
    document.getElementById('constLoading').innerHTML = `<span style="color:#ef4444;"><i class="fa-solid fa-triangle-exclamation"></i> Lỗi: ${escapeConstHtml(err.message)}</span>`;
  }
}

async function saveProjectConstitution() {
  const content = document.getElementById('constEditor').value;
  try {
    const res = await fetch(`/api/projects/${currentProject.id}/constitution`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ constitution: content })
    });
    if (!res.ok) throw new Error(await res.text());
    alert('Đã cập nhật Hiến pháp dự án và đồng bộ vào .specify/memory/constitution.md!');
  } catch (err) {
    alert('Không thể lưu Hiến pháp: ' + err.message);
  }
}
