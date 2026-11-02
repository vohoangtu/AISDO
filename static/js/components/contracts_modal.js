// AISDO Interface Contracts Modal (OpenAPI & Event Schemas Guard)

function escapeContractHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

function openContractsModal() {
  if (!currentProject) return;
  let modal = document.getElementById('contractsInspectorModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'contractsInspectorModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }
  const contracts = currentProject.contracts || [];
  const contractsHtml = contracts.map(c => `
    <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:12px; margin-bottom:12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
        <div style="font-weight:700; color:var(--primary); font-size:0.92rem;">
          <span class="badge badge-primary" style="margin-right:6px;">${escapeContractHtml(c.contract_id)}</span> ${escapeContractHtml(c.title)}
        </div>
        <span class="badge" style="background:#eef2ff; color:#3730a3; font-weight:700;">${escapeContractHtml(c.contract_type)}</span>
      </div>
      <div style="font-size:0.78rem; color:var(--text-secondary); margin-bottom:8px;">
        Provider: <b>${escapeContractHtml(c.provider_subsystem)}</b> &nbsp;→&nbsp; Consumer: <b>${escapeContractHtml(c.consumer_subsystem)}</b>
      </div>
      <pre style="background:#1e1e1e; color:#d4d4d4; padding:10px; border-radius:6px; font-size:0.76rem; max-height:220px; overflow:auto; margin:0; font-family:'JetBrains Mono', monospace;">${escapeContractHtml(JSON.stringify(c.schema || {}, null, 2))}</pre>
    </div>
  `).join('') || '<div style="text-align:center; padding:20px; color:var(--text-secondary);">Chưa có Interface Contract nào được tạo.</div>';

  modal.innerHTML = `
    <div class="modal-card" style="width: 880px; max-width: 95vw; max-height: 85vh; display: flex; flex-direction: column; gap: 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:8px;">
        <div style="font-size:1.05rem; font-weight:700; color:var(--primary); display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-file-contract"></i> Danh Mục Hợp Đồng Giao Tiếp Liên Phân Hệ (Interface Contracts)
        </div>
        <div style="display:flex; gap:8px;">
          <button class="btn btn-primary" style="padding:5px 12px; font-size:0.78rem;" onclick="auditContractBreakingChangesUI(this)"><i class="fa-solid fa-shield-halved"></i> Kiểm Tra Breaking Changes (Sentinel)</button>
          <button class="btn btn-secondary" onclick="document.getElementById('contractsInspectorModal').style.display='none'">Đóng</button>
        </div>
      </div>
      <div style="font-size:0.8rem; color:var(--text-secondary);">
        Các phân hệ (Bounded Contexts) giao tiếp với nhau độc lập thông qua các Interface Contracts (OpenAPI & Event Schemas). Sentinel tự động giám sát mọi thay đổi để bảo vệ tương thích ngược.
      </div>
      <div id="contractSentinelResults" style="display:none; border-radius:6px; padding:10px;"></div>
      <div style="flex:1; overflow-y:auto; padding-right:4px;">
        ${contractsHtml}
      </div>
    </div>
  `;
  modal.style.display = 'flex';
}

async function auditContractBreakingChangesUI(btn) {
  if (!currentProject) return;
  await withLoading(btn, "Đang audit Breaking Changes...", async () => {
    const res = await fetch('/api/projects/' + currentProject.id + '/contracts/audit', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({})
    });
    if (!res.ok) throw new Error("Lỗi: " + (await res.text()));
    const data = await res.json();
    const resDiv = document.getElementById('contractSentinelResults');
    if (resDiv) {
      resDiv.style.display = 'block';
      if (!data.has_breaking_changes) {
        resDiv.style.background = '#f6ffed';
        resDiv.style.border = '1px solid #b7eb8f';
        resDiv.innerHTML = `
          <div style="color:#389e0d; font-weight:700; font-size:0.85rem;"><i class="fa-solid fa-circle-check"></i> Tương Thích Ngược 100% (SemVer Safe)</div>
          <div style="font-size:0.78rem; color:#52c41a; margin-top:3px;">Đã kiểm tra ${escapeContractHtml(data.total_contracts_checked)} hợp đồng. Không phát hiện bất kỳ thay đổi nào làm phá vỡ các Bounded Contexts tiêu thụ.</div>
        `;
      } else {
        resDiv.style.background = '#fff1f0';
        resDiv.style.border = '1px solid #ffa39e';
        const findingsHtml = data.reports.flatMap(r => (r.findings || []).map(f => `
          <li style="margin-bottom:3px;">
            <span class="badge ${f.severity === 'CRITICAL' ? 'badge-danger' : 'badge-warning'}">${escapeContractHtml(f.severity)}</span>
            <b>${escapeContractHtml(f.location)}</b>: ${escapeContractHtml(f.description)}
            <div style="font-size:0.74rem; color:#8c1d18;">Khắc phục: ${escapeContractHtml(f.suggested_fix || 'Nâng Major Version')}</div>
          </li>
        `)).join('');
        resDiv.innerHTML = `
          <div style="color:#cf1322; font-weight:700; font-size:0.85rem;"><i class="fa-solid fa-triangle-exclamation"></i> Phát Hiện ${escapeContractHtml(data.breaking_contracts_count)} Hợp Đồng Vi Phạm Tương Thích (Breaking Changes)!</div>
          <div style="font-size:0.78rem; color:#a8071a; margin:4px 0;">Bắt buộc nâng phiên bản lên <b>MAJOR (v2.0)</b> để tránh crash runtime của các phân hệ phụ thuộc.</div>
          <ul style="margin:6px 0 0 16px; padding:0; font-size:0.78rem; color:#434343;">${findingsHtml}</ul>
        `;
      }
    }
    showToast('Sentinel Audit', `Đã audit ${data.total_contracts_checked} hợp đồng (${data.breaking_contracts_count} breaking)`, data.has_breaking_changes ? 'warning' : 'success');
  });
}
