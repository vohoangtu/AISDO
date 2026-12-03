// CMS blueprint: subsystems, locales, stacks, and the product quality gate.

function escapeCmsHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

function openCmsModal() {
  if (!currentProject) return;
  let modal = document.getElementById('cmsModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'cmsModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }
  modal.innerHTML = `
    <div class="modal-card" style="width: 860px; max-width: 96vw; max-height: 90vh; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <h3 style="margin:0;">Dự Án CMS</h3>
        <button class="btn btn-secondary" onclick="document.getElementById('cmsModal').style.display='none'">Đóng</button>
      </div>
      <label>Người thao tác <input id="cmsActor" value="Fox (CTO)" /></label>
      <div id="cmsBody">Đang tải...</div>
    </div>`;
  modal.style.display = 'flex';
  loadCmsPanel();
}

async function loadCmsPanel() {
  const body = document.getElementById('cmsBody');
  if (!body || !currentProject) return;
  const res = await fetch('/api/projects/' + currentProject.id + '/status-report');
  if (!res.ok) {
    body.textContent = 'Chưa xem được cổng sản phẩm.';
    return;
  }
  const data = await res.json();
  const stacks = (data.product_stacks || []).join(', ') || 'chưa chọn';
  const blockers = (data.product_blockers || []).join(', ') || 'không';
  body.innerHTML = `
    <p><strong>${data.product_enabled ? (data.product_ready ? 'Cổng sản phẩm đang xanh.' : 'Cổng sản phẩm chưa xanh.') : 'Chưa áp dụng khung CMS.'}</strong></p>
    <p>Stack: ${escapeCmsHtml(stacks)}</p>
    <p>Việc chưa xanh: ${escapeCmsHtml(blockers)}</p>
    <div style="display:flex; gap:8px; flex-wrap:wrap;">
      <input id="cmsStacks" value="php,typescript,python" />
      <button class="btn btn-secondary" onclick="submitCmsAction('apply_cms_blueprint', {stacks: document.getElementById('cmsStacks').value})">Áp dụng khung CMS</button>
      <button class="btn btn-secondary" onclick="submitCmsAction('set_product_stacks', {stacks: document.getElementById('cmsStacks').value})">Đổi stack</button>
      <button class="btn btn-primary" onclick="submitCmsAction('run_product_gates', {})">Chạy cổng chất lượng</button>
    </div>
    <div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:8px;">
      <input id="cmsLocale" value="en" />
      <input id="cmsKey" value="cms.publish" />
      <input id="cmsValue" placeholder="Bản dịch" />
      <button class="btn btn-secondary" onclick="submitCmsAction('set_locale_string', {locale: document.getElementById('cmsLocale').value, key: document.getElementById('cmsKey').value, value: document.getElementById('cmsValue').value})">Sửa câu dịch</button>
    </div>
  `;
}

async function submitCmsAction(action, payload) {
  if (!currentProject) return;
  const actor = (document.getElementById('cmsActor') || {}).value || 'Fox (CTO)';
  const res = await fetch('/api/projects/' + currentProject.id + '/engagement', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({action: action, payload: payload, actor: actor})
  });
  if (!res.ok) {
    showToast('CMS', await res.text(), 'warning');
    return;
  }
  showToast('CMS', 'Đã lưu ' + action, 'success');
  loadCmsPanel();
}
