// AISDO Multi-Repo & Subsystem Git Remotes Component

function escapeMultiRepoHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

async function splitReposUI(btn) {
  openMultiRepoModal();
}

async function openMultiRepoModal() {
  if (!currentProject) return;
  let modal = document.getElementById('multiRepoManagerModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'multiRepoManagerModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }
  
  const subs = currentProject.subsystems || [];
  const subItemsHtml = subs.map(s => `
    <div class="multirepo-subsystem-card" style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:12px; margin-bottom:10px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
        <div style="font-weight:700; color:var(--primary); font-size:0.92rem;">
          <span class="badge" style="background:#0078d4; color:white; margin-right:6px;">${escapeMultiRepoHtml(s.prefix)}</span> ${escapeMultiRepoHtml(s.name)}
        </div>
        <span class="badge badge-success">${escapeMultiRepoHtml(s.status || 'ACTIVE')}</span>
      </div>
      <div style="font-size:0.75rem; color:var(--text-secondary); margin-bottom:6px;">
        Thư mục repo độc lập: <code style="background:#e1dfdd; padding:2px 6px; border-radius:4px; font-family:monospace;">workspaces/${escapeMultiRepoHtml(currentProject.id)}__repos/${escapeMultiRepoHtml(s.subsystem_id)}</code>
      </div>
      <div style="display:flex; gap:8px; align-items:center;">
        <input type="text" id="remote_url_${escapeMultiRepoHtml(s.subsystem_id)}" value="${escapeMultiRepoHtml(s.repo_url || '')}" placeholder="Git Remote URL (VD: git@github.com:org/${escapeMultiRepoHtml(s.subsystem_id)}.git)" style="flex:1; padding:6px 10px; font-size:0.8rem; border:1px solid var(--border-subtle); border-radius:4px; font-family:monospace;" />
        <button class="btn btn-secondary" data-subsystem-id="${escapeMultiRepoHtml(s.subsystem_id)}" style="padding:6px 12px; font-size:0.76rem;" onclick="saveSubsystemRemoteUI(this.dataset.subsystemId, this)"><i class="fa-solid fa-floppy-disk"></i> Lưu URL</button>
      </div>
    </div>
  `).join('') || '<div style="text-align:center; padding:20px; color:var(--text-secondary);">Chưa có Bounded Context nào.</div>';

  modal.innerHTML = `
    <div class="modal-card" style="width: 880px; max-width: 95vw; max-height: 85vh; display: flex; flex-direction: column; gap: 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:8px;">
        <div style="font-size:1.05rem; font-weight:700; color:var(--primary); display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-code-branch"></i> Quản Lý Multi-Repo & Đồng Bộ Git Remotes
        </div>
        <button class="btn btn-secondary" onclick="document.getElementById('multiRepoManagerModal').style.display='none'">Đóng</button>
      </div>
      <div style="font-size:0.8rem; color:var(--text-secondary);">
        Tách dự án lớn thành các kho Git độc lập theo Bounded Context (DDD). Mỗi phân hệ sở hữu repo riêng kèm thư mục <code>contracts/</code> dùng chung, sẵn sàng push lên GitHub/GitLab riêng biệt.
      </div>
      <div style="display:flex; gap:8px; flex-wrap:wrap; padding:8px 0; border-bottom:1px solid var(--border-subtle);">
        <button class="btn btn-primary" style="padding:6px 14px; font-size:0.8rem;" onclick="splitReposActionUI(this)"><i class="fa-solid fa-scissors"></i> Tách Lại Multi-Repo (Re-Split)</button>
        <button class="btn btn-secondary" style="padding:6px 14px; font-size:0.8rem; border-color:#0078d4; color:#0078d4;" onclick="generateMonorepoToolingUI(this)"><i class="fa-solid fa-layer-group"></i> Sinh Cấu Hình Monorepo & Git Submodules</button>
        <button class="btn btn-secondary" style="padding:6px 14px; font-size:0.8rem;" onclick="syncReposActionUI('status', this)"><i class="fa-solid fa-circle-info"></i> Kiểm Tra Trạng Thái Git</button>
        <button class="btn btn-success" style="padding:6px 14px; font-size:0.8rem;" onclick="syncReposActionUI('push', this)"><i class="fa-solid fa-cloud-arrow-up"></i> Push Tất Cả Lên Remote</button>
        <button class="btn btn-secondary" style="padding:6px 14px; font-size:0.8rem;" onclick="syncReposActionUI('pull', this)"><i class="fa-solid fa-cloud-arrow-down"></i> Pull Từ Remote</button>
      </div>
      <div style="flex:1; overflow-y:auto; padding-right:4px;">
        ${subItemsHtml}
        <div id="multirepoSyncLogs" style="margin-top:10px; display:none;">
          <div style="font-weight:700; font-size:0.8rem; margin-bottom:4px; color:var(--primary);"><i class="fa-solid fa-terminal"></i> Nhật Ký Git Sync:</div>
          <pre id="multirepoSyncLogsContent" style="background:#1e1e1e; color:#d4d4d4; padding:10px; border-radius:6px; font-size:0.75rem; max-height:180px; overflow:auto; margin:0; font-family:'JetBrains Mono', monospace;"></pre>
        </div>
      </div>
    </div>
  `;
  modal.style.display = 'flex';
}

async function saveSubsystemRemoteUI(subId, btn) {
  if (!currentProject) return;
  const input = document.getElementById('remote_url_' + subId);
  if (!input) return;
  const url = input.value.trim();
  await withLoading(btn, "Đang lưu...", async () => {
    const res = await fetch('/api/projects/' + currentProject.id + '/subsystems/' + subId + '/repo', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({repo_url: url})
    });
    if (!res.ok) throw new Error(await res.text());
    showToast('Git Remote', 'Đã cập nhật remote URL cho phân hệ ' + subId, 'success');
    const s = (currentProject.subsystems || []).find(x => x.subsystem_id === subId);
    if (s) s.repo_url = url;
  });
}

async function splitReposActionUI(btn) {
  if (!currentProject) return;
  await withLoading(btn, "Đang tách repo...", async () => {
    const res = await fetch('/api/projects/' + currentProject.id + '/repos/split', { method: 'POST' });
    if (!res.ok) throw new Error("Lỗi: " + (await res.text()));
    const data = await res.json();
    showToast('Multi-Repo', 'Đã tách ' + data.repos.length + ' repo độc lập tại ' + data.root, 'success');
  });
}

async function syncReposActionUI(action, btn) {
  if (!currentProject) return;
  await withLoading(btn, 'Đang thực hiện ' + action + '...', async () => {
    const res = await fetch('/api/projects/' + currentProject.id + '/repos/sync', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({action: action})
    });
    if (!res.ok) throw new Error("Lỗi: " + (await res.text()));
    const data = await res.json();
    const logsDiv = document.getElementById('multirepoSyncLogs');
    const logsContent = document.getElementById('multirepoSyncLogsContent');
    if (logsDiv && logsContent) {
      logsDiv.style.display = 'block';
      logsContent.textContent = JSON.stringify(data, null, 2);
    }
    showToast('Multi-Repo Git', 'Thao tác ' + action + ' hoàn tất.', 'success');
  });
}

async function generateMonorepoToolingUI(btn) {
  if (!currentProject) return;
  await withLoading(btn, "Đang sinh cấu hình Monorepo & Submodules...", async () => {
    const res = await fetch('/api/projects/' + currentProject.id + '/repos/monorepo-tooling', { method: 'POST' });
    if (!res.ok) throw new Error("Lỗi: " + (await res.text()));
    const data = await res.json();
    const logsDiv = document.getElementById('multirepoSyncLogs');
    const logsContent = document.getElementById('multirepoSyncLogsContent');
    if (logsDiv && logsContent) {
      logsDiv.style.display = 'block';
      logsContent.textContent = "Đã sinh thành công cấu hình Monorepo Workspace tại:\n" + data.monorepo_root + "\n\nDanh mục files:\n" + (data.files || []).map(f => "- " + f).join("\n") + "\n\nLiên kết " + data.subsystems_linked + " submodules.";
    }
    showToast('Monorepo Tooling', `Đã sinh thành công ${data.files.length} manifest monorepo/submodules`, 'success');
  });
}
