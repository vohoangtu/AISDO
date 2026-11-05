// AISDO Spec Clarification Dialogue Modal (GitHub Spec Kit SDD Parity)

function escapeClrHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

async function openClarificationModal() {
  if (!currentProject) return;
  let modal = document.getElementById('clarificationModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'clarificationModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }

  modal.innerHTML = `
    <div class="modal-card" style="width: 960px; max-width: 96vw; max-height: 90vh; display: flex; flex-direction: column; gap: 14px;">
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:10px;">
        <div style="font-size:1.15rem; font-weight:700; color:#10b981; display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-comments-question-check"></i> Đối Thoại Làm Rõ Đặc Tả Spec (Spec Clarification Dialogue)
        </div>
        <button class="btn btn-secondary" onclick="document.getElementById('clarificationModal').style.display='none'">Đóng</button>
      </div>
      <div style="font-size:0.88rem; color:var(--text-secondary); line-height:1.4;">
        Lấy cảm hứng từ <code>/speckit-clarify</code> của GitHub Spec Kit: AI Agent đã tự động quét PRD để phát hiện các tiêu chí định tính mơ hồ, lỗ hổng kịch bản lỗi (Edge-cases) và giả định bảo mật. Câu trả lời của bạn sẽ được khóa vào hồ sơ Gate 1 và chuyển giao cho Architect Bob.
      </div>
      <div id="clrLoading" style="text-align:center; padding:24px; color:var(--text-secondary);">
        <i class="fa-solid fa-spinner fa-spin"></i> Đang tải danh sách câu hỏi làm rõ...
      </div>
      <div id="clrContent" style="display:none; flex:1; overflow-y:auto; display:flex; flex-direction:column; gap:16px; padding-right:4px;"></div>
    </div>
  `;
  modal.style.display = 'flex';

  try {
    const res = await fetch('/api/projects/' + currentProject.id + '/clarifications');
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    const clrs = data.clarifications || [];
    const contentDiv = document.getElementById('clrContent');
    const loadingDiv = document.getElementById('clrLoading');
    loadingDiv.style.display = 'none';
    contentDiv.style.display = 'flex';

    if (clrs.length === 0) {
      contentDiv.innerHTML = `
        <div style="text-align:center; padding:32px; background:rgba(16,185,129,0.08); border:1px solid #10b981; border-radius:8px;">
          <i class="fa-solid fa-circle-check" style="color:#10b981; font-size:2rem; margin-bottom:8px;"></i>
          <div style="font-weight:700; color:#10b981; font-size:1rem;">Đặc tả PRD đạt độ chuẩn xác cao!</div>
          <div style="font-size:0.85rem; color:var(--text-secondary); margin-top:4px;">Không phát hiện từ ngữ mơ hồ hoặc giả định ngầm nghiêm trọng. Bạn có thể an tâm ký duyệt Gate 1.</div>
        </div>
      `;
      return;
    }

    renderClarificationItems(clrs, contentDiv);
  } catch (err) {
    document.getElementById('clrLoading').innerHTML = `<span style="color:#ef4444;"><i class="fa-solid fa-triangle-exclamation"></i> Lỗi: ${escapeClrHtml(err.message)}</span>`;
  }
}

function renderClarificationItems(clrs, container) {
  container.innerHTML = clrs.map(c => {
    const isResolved = c.status === 'RESOLVED';
    const badgeColor = c.category === 'SECURITY_ASSUMPTION' ? '#ef4444' : (c.category === 'EDGE_CASE' ? '#3b82f6' : '#f59e0b');
    const statusBadge = isResolved
      ? `<span class="badge badge-success" style="background:#10b981; color:white;"><i class="fa-solid fa-check"></i> ĐÃ LÀM RÕ</span>`
      : `<span class="badge badge-warning" style="background:#fef3c7; color:#b45309;"><i class="fa-solid fa-clock"></i> CHỜ XÁC NHẬN</span>`;

    const optionsHtml = (c.suggested_options || []).map(opt => `
      <button class="btn btn-sm btn-secondary" style="font-size:0.78rem; text-align:left; background:var(--bg-tertiary); margin-bottom:4px;" onclick="selectQuickClarificationOption('${escapeClrHtml(c.id)}', '${escapeClrHtml(opt.replace(/'/g, "\\'"))}')">
        👉 ${escapeClrHtml(opt)}
      </button>
    `).join('');

    return `
      <div style="border:1px solid ${isResolved ? '#10b981' : 'var(--border-subtle)'}; background:var(--bg-card); border-radius:8px; padding:14px; display:flex; flex-direction:column; gap:8px;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <div style="display:flex; align-items:center; gap:8px;">
            <span style="font-weight:700; font-family:monospace; color:${badgeColor};">[${escapeClrHtml(c.id)}] ${escapeClrHtml(c.label || c.category)}</span>
            ${statusBadge}
          </div>
          <span style="font-size:0.75rem; color:var(--text-secondary);">${c.resolved_at ? 'Xác nhận: ' + escapeClrHtml(c.resolved_at.slice(0, 19)) : ''}</span>
        </div>

        <div style="font-weight:600; font-size:0.92rem; color:var(--text-primary);">
          ${escapeClrHtml(c.question)}
        </div>

        ${c.target_snippet ? `<div style="font-size:0.8rem; background:var(--bg-secondary); padding:6px 10px; border-radius:4px; font-style:italic; color:var(--text-secondary); border-left:3px solid ${badgeColor};">${escapeClrHtml(c.target_snippet)}</div>` : ''}

        ${!isResolved ? `
          <div style="margin-top:6px;">
            <div style="font-size:0.8rem; font-weight:600; color:var(--text-secondary); margin-bottom:4px;">Gợi ý giải pháp nhanh (Click để chọn):</div>
            <div style="display:flex; flex-direction:column;">
              ${optionsHtml}
            </div>
            <div style="display:flex; gap:8px; margin-top:8px;">
              <input type="text" id="input_clr_${escapeClrHtml(c.id)}" placeholder="Nhập chỉ đạo hoặc tinh chỉnh câu trả lời..." class="form-control" style="flex:1; font-size:0.85rem;" value="${escapeClrHtml(c.recommendation || '')}">
              <button class="btn btn-primary" onclick="submitClarificationResolution('${escapeClrHtml(c.id)}')">
                <i class="fa-solid fa-floppy-disk"></i> Lưu Làm Rõ
              </button>
            </div>
          </div>
        ` : `
          <div style="background:rgba(16,185,129,0.06); border:1px solid #10b981; border-radius:6px; padding:8px 12px; margin-top:4px;">
            <div style="font-size:0.8rem; font-weight:700; color:#10b981;">Chỉ đạo của Fox / PO:</div>
            <div style="font-size:0.86rem; color:var(--text-primary); margin-top:2px;">${escapeClrHtml(c.user_resolution)}</div>
          </div>
        `}
      </div>
    `;
  }).join('');
}

function selectQuickClarificationOption(clrId, optionText) {
  const input = document.getElementById('input_clr_' + clrId);
  if (input) {
    input.value = optionText;
    input.focus();
  }
}

async function submitClarificationResolution(clrId) {
  const input = document.getElementById('input_clr_' + clrId);
  if (!input || !input.value.trim()) {
    alert('Vui lòng nhập nội dung giải pháp làm rõ!');
    return;
  }
  const resolution = input.value.trim();
  try {
    const res = await fetch(`/api/projects/${currentProject.id}/clarifications/${clrId}/resolve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ resolution })
    });
    if (!res.ok) throw new Error(await res.text());
    // Reload modal
    await openClarificationModal();
  } catch (err) {
    alert('Không thể lưu làm rõ: ' + err.message);
  }
}
