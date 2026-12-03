// Review subsystems and wave assignment before a migration cutover materializes repos.

function escapeCutoverHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

let cutoverPreviewKey = '';

function openCutoverReviewModal() {
  if (!currentProject) return;
  let modal = document.getElementById('cutoverReviewModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'cutoverReviewModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }
  cutoverPreviewKey = '';
  modal.innerHTML = `
    <div class="modal-card" style="width: 920px; max-width: 96vw; max-height: 90vh; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:10px;">
        <h3 style="font-size:1.12rem; font-weight:700; margin:0;"><i class="fa-solid fa-scissors" style="color:#107c41;"></i> Chọn phân hệ cắt chuyển</h3>
        <button class="btn btn-secondary" onclick="document.getElementById('cutoverReviewModal').style.display='none'">Đóng</button>
      </div>
      <div id="cutoverReviewBody" style="font-size:0.86rem; color:var(--text-secondary);">Đang tải kế hoạch...</div>
    </div>
  `;
  modal.style.display = 'flex';
  loadCutoverReview();
}

async function loadCutoverReview() {
  const body = document.getElementById('cutoverReviewBody');
  if (!body || !currentProject) return;
  const res = await fetch('/api/projects/' + currentProject.id + '/cutover/preview');
  if (!res.ok) {
    body.textContent = 'Chưa xem được kế hoạch cắt chuyển. Màn hình này dùng cho kịch bản tiếp quản đã có phân hệ.';
    return;
  }
  const data = await res.json();
  const waves = data.waves || [];
  const rows = (data.subsystems || []).map(sub => {
    const sid = sub.subsystem_id;
    const options = waves.map(wave => {
      const selected = wave.id === (sub.cutover_wave || '') ? ' selected' : '';
      return `<option value="${escapeCutoverHtml(wave.id)}"${selected}>${escapeCutoverHtml(wave.id)}</option>`;
    }).join('');
    return `
      <tr>
        <td><input type="checkbox" class="cutover-pick" data-subsystem-id="${escapeCutoverHtml(sid)}" onchange="invalidateCutoverPreview()"></td>
        <td><code>${escapeCutoverHtml(sid)}</code></td>
        <td>${escapeCutoverHtml(sub.name || sid)}</td>
        <td><select class="cutover-wave" data-subsystem-id="${escapeCutoverHtml(sid)}" onchange="invalidateCutoverPreview()">${options}</select></td>
      </tr>
    `;
  }).join('');
  body.innerHTML = `
    <p>Chọn phân hệ và wave. Xem trước file sẽ được tạo, rồi bấm xác nhận để tách đúng các repo đã chọn.</p>
    <table style="width:100%; border-collapse:collapse;">
      <thead><tr><th></th><th>Mã</th><th>Phân hệ</th><th>Wave</th></tr></thead>
      <tbody>${rows || '<tr><td colspan="4">Chưa có phân hệ.</td></tr>'}</tbody>
    </table>
    <div style="display:flex; gap:8px; margin-top:12px;">
      <button class="btn btn-secondary" onclick="previewCutoverSelection(this)">Xem trước repo sẽ tạo</button>
      <button class="btn btn-primary" id="cutoverConfirmButton" disabled onclick="confirmCutoverSelection(this)">Xác nhận tách repo</button>
    </div>
    <div id="cutoverPreviewPanel" style="margin-top:12px;"></div>
  `;
}

function cutoverSelectionPayload() {
  const ids = [];
  const waves = {};
  document.querySelectorAll('.cutover-pick').forEach(box => {
    const sid = box.dataset.subsystemId;
    const wave = document.querySelector('.cutover-wave[data-subsystem-id="' + sid + '"]');
    if (box.checked) {
      ids.push(sid);
      if (wave && wave.value) waves[sid] = wave.value;
    }
  });
  ids.sort();
  return {subsystem_ids: ids, wave_assignments: waves, actor: 'Fox (CTO)'};
}

function invalidateCutoverPreview() {
  cutoverPreviewKey = '';
  const button = document.getElementById('cutoverConfirmButton');
  if (button) button.disabled = true;
}

async function previewCutoverSelection(btn) {
  if (!currentProject) return;
  const payload = cutoverSelectionPayload();
  await withLoading(btn, 'Đang xem trước...', async () => {
    const res = await fetch('/api/projects/' + currentProject.id + '/cutover', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({...payload, materialize: false, confirm: false})
    });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    const panel = document.getElementById('cutoverPreviewPanel');
    const blocks = (data.preview || []).map(row => `
      <div style="margin-bottom:8px;">
        <strong>${escapeCutoverHtml(row.repo_name)}</strong> — ${escapeCutoverHtml(row.wave_id)}
        <div><code>${(row.paths || []).map(escapeCutoverHtml).join('</code>, <code>')}</code></div>
      </div>
    `).join('') || '<div>Chưa chọn phân hệ nào.</div>';
    if (panel) panel.innerHTML = blocks;
    cutoverPreviewKey = JSON.stringify(payload);
    const button = document.getElementById('cutoverConfirmButton');
    if (button) button.disabled = payload.subsystem_ids.length === 0;
  });
}

async function confirmCutoverSelection(btn) {
  if (!currentProject) return;
  const payload = cutoverSelectionPayload();
  if (JSON.stringify(payload) !== cutoverPreviewKey) {
    showToast('Cắt chuyển', 'Lựa chọn đã đổi. Hãy xem trước lại trước khi xác nhận.', 'warning');
    return;
  }
  await withLoading(btn, 'Đang tách repo...', async () => {
    const res = await fetch('/api/projects/' + currentProject.id + '/cutover', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({...payload, materialize: true, confirm: true})
    });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    showToast('Cắt chuyển', 'Đã tách ' + (data.preview || []).length + ' repo đã chọn.', 'success');
    document.getElementById('cutoverReviewModal').style.display = 'none';
  });
}
