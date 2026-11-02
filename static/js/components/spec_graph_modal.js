// AISDO Living Spec Graph Modal (JetBrains ThinkRail SDD Parity)

function escapeSpecGraphHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

async function openSpecGraphModal() {
  if (!currentProject) return;
  let modal = document.getElementById('specGraphModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'specGraphModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }

  modal.innerHTML = `
    <div class="modal-card" style="width: 1080px; max-width: 96vw; max-height: 90vh; display: flex; flex-direction: column; gap: 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:8px;">
        <div style="font-size:1.08rem; font-weight:700; color:#2563eb; display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-diagram-project"></i> Đồ Thị Đặc Tả Sống & Truy Vết Hai Chiều (Living Spec Graph)
        </div>
        <button class="btn btn-secondary" onclick="document.getElementById('specGraphModal').style.display='none'">Đóng</button>
      </div>
      <div id="specLoading" style="text-align:center; padding:24px; color:var(--text-secondary);">
        <i class="fa-solid fa-spinner fa-spin"></i> Đang phân tích đồ thị quan hệ REQ &harr; INV &harr; CTR &harr; TSK &harr; TST...
      </div>
      <div id="specContent" style="display:none; flex:1; overflow-y:auto; display:flex; flex-direction:column; gap:12px;"></div>
    </div>
  `;
  modal.style.display = 'flex';

  try {
    const res = await fetch('/api/projects/' + currentProject.id + '/spec-graph');
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    const contentDiv = document.getElementById('specContent');
    const loadingDiv = document.getElementById('specLoading');
    loadingDiv.style.display = 'none';
    contentDiv.style.display = 'flex';

    const m = data.metrics || {};
    const statusColor = m.status === 'SYNCHRONIZED' ? '#107c41' : (m.status === 'IN_PROGRESS' ? '#0078d4' : '#d97706');

    contentDiv.innerHTML = `
      <div style="font-size:0.8rem; color:var(--text-secondary);">
        Triết lý <b>Spec-Driven Development (SDD)</b> theo chuẩn <b>JetBrains ThinkRail</b>: Biến tài liệu đặc tả thành đồ thị sống kết nối chặt chẽ giữa Yêu cầu (REQ), Bất biến (INV), Hợp đồng (CTR), Task (TSK) và Unit Tests (TST), ngăn chặn hiện tượng "bốc hơi ý đồ".
      </div>

      <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap:10px;">
        <div style="background:#eff6ff; border:1px solid #bfdbfe; border-radius:8px; padding:10px 14px;">
          <div style="font-size:0.72rem; color:#1e40af; text-transform:uppercase; font-weight:700;">Độ Phủ Truy Vết (Traceability)</div>
          <div style="font-size:1.6rem; font-weight:700; color:#2563eb; margin-top:2px;">
            ${escapeSpecGraphHtml(m.traceability_pct)}% &nbsp;<span class="badge" style="background:${statusColor}; color:white; font-size:0.7rem; vertical-align:middle;">${escapeSpecGraphHtml(m.status)}</span>
          </div>
        </div>
        <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:10px 14px;">
          <div style="font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;">Yêu Cầu & Bất Biến</div>
          <div style="font-size:1.5rem; font-weight:700; color:var(--primary); margin-top:2px;">
            ${escapeSpecGraphHtml(m.requirements_count)} REQ <span style="font-size:0.85rem; font-weight:400; color:var(--text-secondary);">• ${escapeSpecGraphHtml(m.invariants_count)} INV</span>
          </div>
        </div>
        <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:10px 14px;">
          <div style="font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;">Hợp Đồng & Phân Hệ</div>
          <div style="font-size:1.5rem; font-weight:700; color:#8e24aa; margin-top:2px;">
            ${escapeSpecGraphHtml(m.contracts_count)} CTR
          </div>
        </div>
        <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:10px 14px;">
          <div style="font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;">Tasks & Unit Tests</div>
          <div style="font-size:1.5rem; font-weight:700; color:#107c41; margin-top:2px;">
            ${escapeSpecGraphHtml(m.verified_tasks)}/${escapeSpecGraphHtml(m.tasks_count)} Verified
          </div>
        </div>
      </div>

      <div style="background:#ffffff; border:1px solid var(--border-subtle); border-radius:8px; padding:12px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
          <div style="font-weight:700; font-size:0.88rem; color:#2563eb;"><i class="fa-solid fa-project-diagram"></i> Sơ Đồ Đồ Thị Đặc Tả Sống (Mermaid Spec Graph):</div>
          <div style="display:flex; gap:6px;">
            <button id="copySpecMermaidBtn" class="btn btn-secondary" style="padding:3px 9px; font-size:0.72rem;"><i class="fa-solid fa-copy"></i> Copy Mermaid</button>
          </div>
        </div>
        <div id="specMermaidContainer" style="min-height:200px; display:flex; justify-content:center; align-items:center; background:#fafafa; border-radius:6px; padding:16px;">
          <pre id="specMermaidSource" class="mermaid" style="margin:0; background:transparent;"></pre>
        </div>
      </div>

      <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:12px;">
        <div style="font-weight:700; font-size:0.85rem; color:#2563eb; margin-bottom:6px;"><i class="fa-solid fa-code-pull-request"></i> Đề Xuất Cập Nhật Đặc Tả Ngược Từ Dưới Lên (Bottom-Up Refinement):</div>
        <div style="font-size:0.75rem; color:var(--text-secondary); margin-bottom:8px;">
          Khi Charlie (QA) hoặc Alex (Dev) phát hiện ca biên mới (edge cases) trong quá trình TDD, gửi đề xuất để đồng bộ ngược vào chuỗi Audit Trail SHA-256.
        </div>
        <div style="display:grid; grid-template-columns: 1fr 2fr auto; gap:8px;">
          <input type="text" id="specRefineTitle" class="form-control" placeholder="Tên quy tắc / Invariant mới phát hiện..." style="font-size:0.8rem;">
          <input type="text" id="specRefineDetail" class="form-control" placeholder="Mô tả ràng buộc kỹ thuật hoặc ngoại lệ..." style="font-size:0.8rem;">
          <button class="btn btn-primary" style="font-size:0.78rem; white-space:nowrap;" onclick="submitSpecRefinementUI(this)">
            <i class="fa-solid fa-paper-plane"></i> Ghi Nhận
          </button>
        </div>
      </div>
    `;

    const mermaidCode = String(data.mermaid_code || '');
    const sourceEl = document.getElementById('specMermaidSource');
    sourceEl.textContent = mermaidCode;
    const copyBtn = document.getElementById('copySpecMermaidBtn');
    copyBtn.addEventListener('click', () => copyMermaidCode(copyBtn, mermaidCode));

    if (typeof mermaid !== 'undefined') {
      const mEl = document.getElementById('specMermaidContainer');
      if (mEl) {
        const chartId = 'spec_chart_' + Date.now();
        mermaid.render(chartId, mermaidCode).then(({svg}) => {
          insertSanitizedMermaidSvg(mEl, svg);
        }).catch(e => {
          console.warn("Mermaid spec render err:", e);
        });
      }
    }
  } catch (err) {
    const loading = document.getElementById('specLoading');
    const error = document.createElement('span');
    error.style.color = 'var(--danger)';
    const icon = document.createElement('i');
    icon.className = 'fa-solid fa-circle-exclamation';
    error.append(icon, document.createTextNode(` Lỗi tải Spec Graph: ${err.message}`));
    loading.replaceChildren(error);
  }
}

async function submitSpecRefinementUI(btn) {
  if (!currentProject) return;
  const title = document.getElementById('specRefineTitle').value.trim();
  const detail = document.getElementById('specRefineDetail').value.trim();
  if (!title) {
    showToast('Thiếu Thông Tin', 'Vui lòng nhập tên quy tắc / Invariant mới', 'warning');
    return;
  }
  await withLoading(btn, "Đang Ghi Nhận Vào Audit Trail...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/spec-refinements`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        proposal_title: title,
        details: detail,
        author: "Charlie (QA Lead)"
      })
    });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    showToast('Spec Graph', 'Đã ghi nhận đề xuất vào Audit Hash ' + data.audit_hash.substring(0, 12) + '...', 'success');
    document.getElementById('specRefineTitle').value = '';
    document.getElementById('specRefineDetail').value = '';
    openSpecGraphModal();
  });
}
