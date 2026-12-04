// AISDO Project Level Modals (Settings, Branches, Diff, Docs Register, Change Requests, AI Engine)

function escapeProjectModalHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  })[char]);
}

function openNewProjectModal() {
  document.getElementById('newProjectModal').style.display = 'flex';
  if (typeof syncNewProjectScenarioFields === 'function') syncNewProjectScenarioFields();
}

const NEW_PROJECT_SCENARIO_HINTS = {
  greenfield: 'Workspace trống. AISDO giữ quyết định kiến trúc và bốn cột mốc suốt nhiều tháng. Không nhập repository có sẵn.',
  brownfield: 'Cần gốc Git của hệ thống đang chạy. AISDO chụp baseline, lập checklist onboard, rồi mới thêm tính năng sau test bảo vệ.',
  migration: 'Cần gốc Git của phần việc dở dang. AISDO lập phiếu hiện trạng, sổ nợ và bốn wave cắt chuyển. Stack đích là tech stack đã chọn.'
};

function syncNewProjectScenarioFields() {
  const scenario = (document.getElementById('npScenario') || {}).value || 'greenfield';
  const hint = document.getElementById('npScenarioHint');
  if (hint) hint.textContent = NEW_PROJECT_SCENARIO_HINTS[scenario] || '';
  const migration = document.getElementById('npMigrationFields');
  if (migration) migration.style.display = scenario === 'migration' ? 'block' : 'none';
  const repo = document.getElementById('npRepoPath');
  const inPlace = document.getElementById('npInPlaceRepo');
  const needsRepo = scenario === 'brownfield' || scenario === 'migration';
  if (repo) {
    repo.disabled = !needsRepo;
    if (!needsRepo) repo.value = '';
  }
  if (inPlace) {
    inPlace.disabled = !needsRepo;
    if (!needsRepo) inPlace.checked = false;
  }
}

function closeNewProjectModal() {
  document.getElementById('newProjectModal').style.display = 'none';
}

async function submitNewProject(btn) {
  const name = document.getElementById('npName').value.trim();
  const idea = document.getElementById('npIdea').value.trim();
  const type = document.getElementById('npType').value;
  const scenario = (document.getElementById('npScenario') && document.getElementById('npScenario').value) || 'greenfield';
  const privacy = document.getElementById('npPrivacy').checked;
  const existing_repo_path = (document.getElementById('npRepoPath') && document.getElementById('npRepoPath').value.trim()) || '';
  const source_stack = (document.getElementById('npSourceStack') && document.getElementById('npSourceStack').value.trim()) || '';
  const takeover_notes = (document.getElementById('npTakeoverNotes') && document.getElementById('npTakeoverNotes').value.trim()) || '';
  const in_place_repo = !!(document.getElementById('npInPlaceRepo') && document.getElementById('npInPlaceRepo').checked);
  const tech_stack = (document.getElementById('npTechStack') && document.getElementById('npTechStack').value) || 'php-laravel13';
  const scale_tier = (document.getElementById('npScaleTier') && document.getElementById('npScaleTier').value) || '1k';
  const test_command = (document.getElementById('npTestCommand') && document.getElementById('npTestCommand').value.trim()) || '';
  const strict_production_mode = !!(document.getElementById('npStrictMode') && document.getElementById('npStrictMode').checked);

  if (!name || !idea) {
    showToast("Thiếu thông tin", "Vui lòng nhập đầy đủ tên và ý tưởng dự án!", "warning");
    return;
  }
  if ((scenario === 'brownfield' || scenario === 'migration') && !existing_repo_path) {
    showToast("Thiếu repository", "Kịch bản này cần đường dẫn gốc của Git repository.", "warning");
    return;
  }

  await withLoading(btn || document.getElementById('btnSubmitNewProject'), "Đang Khởi Tạo & Kích Hoạt AI Agents...", async () => {
    const res = await fetch('/api/projects', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name,
        idea,
        project_type: type,
        delivery_scenario: scenario,
        source_stack,
        takeover_notes,
        privacy_mode: privacy,
        existing_repo_path,
        in_place_repo,
        tech_stack,
        scale_tier,
        test_command,
        strict_production_mode
      })
    });
    if (!res.ok) throw new Error("Lỗi khởi tạo dự án: " + (await res.text()));
    const newProj = await res.json();
    closeNewProjectModal();
    await fetchProjects();
    loadProject(newProj.id);
  });
}

async function openProductionSettingsModal() {
  if (!currentProject) return;
  let modal = document.getElementById('productionSettingsModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'productionSettingsModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="width: 780px; max-width: 95vw; max-height: 88vh; overflow-y: auto; display: flex; flex-direction: column; gap: 14px;">
        <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:10px;">
          <div>
            <h3 style="font-size:1.12rem; font-weight:600;"><i class="fa-solid fa-sliders" style="color:#d83b01;"></i> Cấu Hình Production, Multi-Stack & Quản Trị Nhánh Git</h3>
            <div id="prodModalSub" style="font-size:0.78rem; color:var(--text-secondary); font-family:monospace; margin-top:2px;"></div>
          </div>
          <button class="btn btn-secondary" onclick="document.getElementById('productionSettingsModal').style.display='none'">Đóng</button>
        </div>

        <div style="display:grid; grid-template-columns: 1fr 1fr; gap:12px;">
          <div class="form-group">
            <label>Tech Stack Dự Án</label>
            <select id="psTechStack" class="form-control">
              <option value="python-fastapi">Python 3.12 / FastAPI / SQLite-Postgres</option>
              <option value="node-typescript">Node.js / TypeScript / NestJS / Next.js</option>
              <option value="golang-gin">Golang / Gin / GORM Microservice</option>
              <option value="rust-axum">Rust / Axum / Tokio High-Perf</option>
              <option value="polyglot-enterprise">Polyglot Enterprise Monorepo</option>
            </select>
          </div>
          <div class="form-group">
            <label>Lệnh Chạy Test Tùy Chỉnh (Stage 06 QA Runner)</label>
            <input type="text" id="psTestCommand" class="form-control" placeholder="Mặc định: python3 -m unittest (hoặc pytest -v, npm test)">
          </div>
        </div>

        <div style="display:flex; gap:20px; flex-wrap:wrap; background:#f8fafd; padding:10px 14px; border-radius:8px; border:1px solid var(--border-subtle);">
          <label style="display:flex; align-items:center; gap:8px; font-size:0.84rem; cursor:pointer;">
            <input type="checkbox" id="psStrictMode" style="width:17px; height:17px;">
            <span><b>Strict Production Mode:</b> Cấm sinh code mẫu fallback khi LLM lỗi (báo <code>FAILED</code> trung thực)</span>
          </label>
          <label style="display:flex; align-items:center; gap:8px; font-size:0.84rem; cursor:pointer;">
            <input type="checkbox" id="psPrivacyMode" style="width:17px; height:17px;">
            <span><b>Chế độ riêng tư nguồn:</b> Chỉ dùng LLM loopback và tắt agent CLI bên ngoài. Local gateway có thể tự chuyển tiếp dữ liệu theo cấu hình riêng.</span>
          </label>
        </div>

        <div style="display:flex; justify-content:flex-end;">
          <button class="btn btn-primary" onclick="saveProductionSettingsUI(this)"><i class="fa-solid fa-floppy-disk"></i> Lưu Cấu Hình Production</button>
        </div>

        <hr style="border:none; border-top:1px solid var(--border-subtle); margin:2px 0;">

        <h4 style="font-size:0.95rem; font-weight:700; margin:0;"><i class="fa-solid fa-code-branch" style="color:#107c41;"></i> Quản Trị Nhánh Git (Branching) & Đồng Bộ Remote (GitHub / GitLab)</h4>
        <div style="display:grid; grid-template-columns: 1fr 1fr; gap:12px;">
          <div class="form-group">
            <label>Nhánh Hiện Tại & Danh Sách Nhánh (Branches)</label>
            <div style="display:flex; gap:8px;">
              <select id="psBranchSelect" class="form-control" style="flex:1;"></select>
              <button class="btn btn-secondary" onclick="switchGitBranchUI(false, this)"><i class="fa-solid fa-right-left"></i> Chuyển Nhánh</button>
            </div>
          </div>
          <div class="form-group">
            <label>Tạo & Chuyển Sang Nhánh Mới (Feature / Sprint Branch)</label>
            <div style="display:flex; gap:8px;">
              <input type="text" id="psNewBranchInput" class="form-control" style="flex:1;" placeholder="VD: feat/TSK-05 hoặc sprint/v1.2">
              <button class="btn btn-success" onclick="switchGitBranchUI(true, this)"><i class="fa-solid fa-plus"></i> Tạo Nhánh</button>
            </div>
          </div>
        </div>

        <div class="form-group">
          <label>Git Remote Origin URL (GitHub / GitLab / Gitea của Công ty)</label>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <input type="text" id="psRemoteUrl" class="form-control" style="flex:1; font-family:monospace;" placeholder="VD: git@github.com:my-org/my-repo.git hoặc https://gitlab.com/org/repo.git">
            <button class="btn btn-secondary" onclick="syncGitRemoteUI('status', this)"><i class="fa-solid fa-link"></i> Lưu Remote</button>
            <button class="btn btn-secondary" onclick="syncGitRemoteUI('pull', this)"><i class="fa-solid fa-cloud-arrow-down" style="color:var(--primary);"></i> Git Pull</button>
            <button class="btn btn-primary" onclick="syncGitRemoteUI('push', this)"><i class="fa-solid fa-cloud-arrow-up"></i> Git Push</button>
          </div>
        </div>
        <div id="psGitStatusBox" style="font-family:'JetBrains Mono', monospace; font-size:0.78rem; background:#1e1e1e; color:#d4d4d4; padding:10px 12px; border-radius:6px; white-space:pre-wrap;">Đang tải trạng thái Git...</div>
      </div>
    `;
    document.body.appendChild(modal);
  }
  modal.style.display = 'flex';
  document.getElementById('psTechStack').value = currentProject.tech_stack || 'python-fastapi';
  document.getElementById('psTestCommand').value = currentProject.test_command || '';
  document.getElementById('psStrictMode').checked = !!currentProject.strict_production_mode;
  document.getElementById('psPrivacyMode').checked = currentProject.privacy_mode !== false;

  const gitRes = await fetch(`/api/projects/${currentProject.id}/git`);
  const gitData = await gitRes.json();
  document.getElementById('prodModalSub').textContent = `Workspace: ${gitData.workspace_path} • Chế độ: ${gitData.in_place_repo ? 'IN-PLACE REPO (Trực tiếp)' : 'SANDBOX REPO'} • Nhánh: ${gitData.current_branch}`;
  const bSel = document.getElementById('psBranchSelect');
  bSel.innerHTML = '';
  (gitData.branches || [gitData.current_branch]).forEach(b => {
    const opt = document.createElement('option');
    opt.value = b;
    opt.textContent = b === gitData.current_branch ? `${b} (current)` : b;
    if (b === gitData.current_branch) opt.selected = true;
    bSel.appendChild(opt);
  });
  document.getElementById('psRemoteUrl').value = (gitData.remotes && gitData.remotes.origin) || '';
  document.getElementById('psGitStatusBox').textContent = `Branch: ${gitData.current_branch} | Dirty files: ${(gitData.dirty_files || []).length}\nRemotes: ${JSON.stringify(gitData.remotes || {})}`;
}

async function saveProductionSettingsUI(btn) {
  if (!currentProject) return;
  const { actor_name, actor_role } = getActiveActorInfo();
  const payload = {
    tech_stack: document.getElementById('psTechStack').value,
    test_command: document.getElementById('psTestCommand').value.trim(),
    strict_production_mode: document.getElementById('psStrictMode').checked,
    privacy_mode: document.getElementById('psPrivacyMode').checked,
    actor: `${actor_name} (${actor_role})`
  };
  await withLoading(btn, "Đang Lưu Cấu Hình Production...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/settings`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (!res.ok) throw new Error(await res.text());
    currentProject = await res.json();
    renderProject();
  });
}

async function switchGitBranchUI(createNew, btn) {
  if (!currentProject) return;
  const { actor_name, actor_role } = getActiveActorInfo();
  const branch_name = createNew
    ? document.getElementById('psNewBranchInput').value.trim()
    : document.getElementById('psBranchSelect').value;
  if (!branch_name) {
    showToast("Thiếu tên nhánh", "Vui lòng nhập tên nhánh Git!", "warning");
    return;
  }
  await withLoading(btn, `Đang chuyển nhánh ${branch_name}...`, async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/git/branch`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ branch_name, create_new: createNew, actor: `${actor_name} (${actor_role})` })
    });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    currentProject = data.project;
    document.getElementById('psNewBranchInput').value = '';
    await openProductionSettingsModal();
    renderProject();
  });
}

async function syncGitRemoteUI(action, btn) {
  if (!currentProject) return;
  const { actor_name, actor_role } = getActiveActorInfo();
  const remote_url = document.getElementById('psRemoteUrl').value.trim();
  await withLoading(btn, `Đang thực thi Git Remote (${action})...`, async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/git/remote`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ remote_url, action, actor: `${actor_name} (${actor_role})` })
    });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    currentProject = data.project;
    document.getElementById('psGitStatusBox').textContent = `[${action.toUpperCase()}] Branch: ${data.git.branch}\nOutput: ${data.git.output}`;
    renderProject();
  });
}

async function deleteCurrentProjectUI(btn) {
  if (!currentProject) return;
  if (currentProject.id === 'aisdo') {
    showToast("Dự Án Hệ Thống", "Không thể xóa dự án lõi AISDO Flagship!", "warning");
    return;
  }
  if (!confirm(`Chuyển dự án '${currentProject.name}' (${currentProject.id}) vào thùng rác an toàn (trash)?`)) return;
  await withLoading(btn, "Đang Chuyển Vào Trash...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}`, { method: 'DELETE' });
    if (!res.ok) throw new Error("Không thể xóa dự án: " + (await res.text()));
    currentProject = null;
    await fetchProjects();
  });
}

async function openVersionDiffModal() {
  if (!currentProject) return;
  let modal = document.getElementById('versionDiffModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'versionDiffModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="width: 980px; max-width: 95vw; max-height: 88vh; display: flex; flex-direction: column; gap: 12px;">
        <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:10px;">
          <div>
            <h3 style="font-size:1.1rem; font-weight:600;"><i class="fa-solid fa-code-compare" style="color:var(--success);"></i> So Sánh Thay Đổi Giữa Các Phiên Bản Tài Liệu (Visual Diff)</h3>
            <div id="diffMetaLabel" style="font-size:0.8rem; color:var(--text-secondary); margin-top:2px;"></div>
          </div>
          <button class="btn btn-secondary" onclick="document.getElementById('versionDiffModal').style.display='none'">Đóng</button>
        </div>
        <div id="diffBodyBox" style="flex:1; overflow:auto; background:#1e1e1e; color:#d4d4d4; border-radius:8px; padding:14px; font-family:'JetBrains Mono', monospace; font-size:0.82rem; line-height:1.55;"></div>
      </div>
    `;
    document.body.appendChild(modal);
  }
  modal.style.display = 'flex';
  const res = await fetch(`/api/projects/${currentProject.id}/stages/${selectedPhase}/diff`);
  const data = await res.json();
  document.getElementById('diffMetaLabel').innerHTML = `So sánh <b>${escapeProjectModalHtml(data.from_version)}</b> &rarr; <b>${escapeProjectModalHtml(data.to_version)}</b> • <span style="color:#107c41; font-weight:700;">+${escapeProjectModalHtml(data.added_lines)} dòng thêm</span> / <span style="color:#d13438; font-weight:700;">-${escapeProjectModalHtml(data.removed_lines)} dòng bớt</span>`;
  const escaped = (data.diff_text || '').split('\n').map(line => {
    const safe = line.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    if (safe.startsWith('+') && !safe.startsWith('+++')) {
      return `<div style="background:rgba(16,124,65,0.28); color:#89d185; padding:1px 6px; border-left:3px solid #107c41;">${safe}</div>`;
    }
    if (safe.startsWith('-') && !safe.startsWith('---')) {
      return `<div style="background:rgba(209,52,56,0.28); color:#f48771; padding:1px 6px; border-left:3px solid #d13438;">${safe}</div>`;
    }
    if (safe.startsWith('@@')) {
      return `<div style="color:#569cd6; font-weight:700; margin-top:6px;">${safe}</div>`;
    }
    return `<div style="padding:1px 6px; opacity:0.85;">${safe}</div>`;
  }).join('');
  document.getElementById('diffBodyBox').innerHTML = escaped;
}

function openReviseModal() {
  document.getElementById('reviseModal').style.display = 'flex';
}
function closeReviseModal() {
  document.getElementById('reviseModal').style.display = 'none';
}
async function submitHumanRevision(btn) {
  const feedback = document.getElementById('humanFeedbackText').value.trim();
  if (!feedback) {
    showToast("Thiếu chỉ đạo", "Vui lòng nhập ý kiến góp ý của Fox!", "warning");
    return;
  }
  closeReviseModal();

  await withLoading(btn || document.getElementById('btnSubmitRevise'), "Đang Hiệu Chỉnh & Tự Động Sửa Lại...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/phases/${selectedPhase}/revise`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ feedback })
    });
    if (!res.ok) await throwStageResponseError(res);
    currentProject = await res.json();
    renderProject();
    assertStageCompleted(currentProject, selectedPhase);
  });
}

function openRegenSectionModal() {
  if (!selectedSectionKey) return;
  document.getElementById('regenSectionModalDesc').textContent = `Hệ thống sẽ chỉ sinh lại duy nhất phần đang chọn theo template chuẩn hóa, không ảnh hưởng đến các phần khác.`;
  document.getElementById('regenSectionModal').style.display = 'flex';
}
function closeRegenSectionModal() {
  document.getElementById('regenSectionModal').style.display = 'none';
}
async function submitRegenSection(btn) {
  const feedback = document.getElementById('sectionFeedbackText').value.trim();
  closeRegenSectionModal();

  await withLoading(btn || document.getElementById('btnSubmitRegenSection'), "Đang Sinh Lại Phần Nhỏ Này...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/phases/${selectedPhase}/sections/${selectedSectionKey}/regenerate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ feedback })
    });
    if (!res.ok) await throwStageResponseError(res);
    currentProject = await res.json();
    renderProject();
    assertStageCompleted(currentProject, selectedPhase);
  });
}

async function openDocsRegisterModal() {
  if (!currentProject) return;
  let modal = document.getElementById('docsRegisterModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'docsRegisterModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="width: 1020px; max-width: 95vw; max-height: 86vh; display: flex; flex-direction: column; gap: 14px;">
        <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:10px;">
          <div>
            <h3 style="font-size:1.12rem; font-weight:600;"><i class="fa-solid fa-book-bookmark" style="color:var(--primary);"></i> Sổ Đăng Ký & Kiểm Soát Hồ Sơ Dự Án (Docs-as-Code Register)</h3>
            <div id="docsRegSub" style="font-size:0.8rem; color:var(--text-secondary); margin-top:2px;"></div>
          </div>
          <div style="display:flex; gap:8px;">
            <button class="btn btn-secondary" onclick="openWorkspaceModal(); document.getElementById('docsRegisterModal').style.display='none';"><i class="fa-solid fa-folder-tree"></i> Xem Trong Git</button>
            <button class="btn btn-secondary" onclick="document.getElementById('docsRegisterModal').style.display='none'">Đóng</button>
          </div>
        </div>
        <div style="overflow-y:auto; flex:1; padding-right:4px;" id="docsRegBody">Đang đồng bộ danh mục hồ sơ...</div>
      </div>
    `;
    document.body.appendChild(modal);
  }
  modal.style.display = 'flex';
  const res = await fetch(`/api/projects/${currentProject.id}/documents`);
  const data = await res.json();
  document.getElementById('docsRegSub').textContent = `Chu kỳ hiện tại: ${data.release_version || 'v1.0'} (Sprint ${data.sprint_number || 1}) • Git Commit: #${data.git_commit || 'HEAD'} • Tự động đồng bộ vào workspaces/${currentProject.id}/docs/`;
  const rows = (data.documents || []).map(d => `
    <tr>
      <td><b>${escapeProjectModalHtml(d.doc_id)}</b></td>
      <td style="font-family:monospace; font-size:0.8rem; color:var(--primary);">${escapeProjectModalHtml(d.path)}</td>
      <td>${escapeProjectModalHtml(d.title)}</td>
      <td><span class="badge badge-primary">${escapeProjectModalHtml(d.release_version)} (${escapeProjectModalHtml(d.doc_version)})</span></td>
      <td><span class="badge ${d.status === 'COMPLETED' ? 'badge-success' : 'badge-warning'}">${escapeProjectModalHtml(d.status)}</span></td>
      <td><b>${escapeProjectModalHtml(d.score)}/10</b></td>
      <td style="font-family:monospace; font-size:0.75rem;">${escapeProjectModalHtml(String(d.sha256 || '').slice(0, 14))}...</td>
      <td><button class="btn btn-secondary" style="padding:3px 9px; font-size:0.74rem;" onclick="selectPhase(${Number.isInteger(Number(d.stage_id)) && Number(d.stage_id) >= 1 && Number(d.stage_id) <= 9 ? Number(d.stage_id) : 1}); document.getElementById('docsRegisterModal').style.display='none';">Mở Stage 0${escapeProjectModalHtml(d.stage_id)}</button></td>
    </tr>
  `).join('');

  const crRows = (data.change_requests || []).map(cr => `
    <tr>
      <td><b>${escapeProjectModalHtml(cr.cr_id)}</b></td>
      <td><span class="badge badge-success">${escapeProjectModalHtml(cr.target_version)} (Sprint ${escapeProjectModalHtml(cr.sprint_number)})</span></td>
      <td><b>${escapeProjectModalHtml(cr.title)}</b> — ${escapeProjectModalHtml(cr.description)}</td>
      <td style="font-family:monospace; font-size:0.78rem;">+${escapeProjectModalHtml(cr.req_added)}, +${escapeProjectModalHtml(cr.inv_added)}, +${escapeProjectModalHtml(cr.task_added)}</td>
      <td style="font-family:monospace; font-size:0.78rem;">docs/${escapeProjectModalHtml(cr.filename)}</td>
    </tr>
  `).join('') || `<tr><td colspan="5" style="text-align:center; color:var(--text-secondary);">Dự án đang ở chu kỳ cơ sở (Baseline v1.0). Bấm "+ Change Request (Sprint Mới)" để nâng cấp tính năng liên tục.</td></tr>`;

  document.getElementById('docsRegBody').innerHTML = `
    <div class="markdown-body">
      <h4 style="margin-bottom:8px;">1. Ma Trận 9 Hồ Sơ Giai Đoạn SDLC (Tự Động Lưu Vào Git <code>docs/</code>)</h4>
      <table>
        <thead>
          <tr><th>Mã</th><th>Tệp Git</th><th>Tên Hồ Sơ</th><th>Phiên Bản</th><th>Trạng Thái</th><th>Điểm</th><th>SHA-256</th><th>Thao Tác</th></tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
      <h4 style="margin-top:16px; margin-bottom:8px;">2. Lịch Sử Tiến Hóa & Yêu Cầu Thay Đổi (Project Continuity & Change Requests)</h4>
      <table>
        <thead>
          <tr><th>Mã CR</th><th>Chu Kỳ Đích</th><th>Nội Dung Thay Đổi</th><th>Hạng Mục Cấy Thêm (Delta)</th><th>Hồ Sơ Tác Động</th></tr>
        </thead>
        <tbody>${crRows}</tbody>
      </table>
    </div>
  `;
}

function openChangeRequestModal() {
  if (!currentProject) return;
  let modal = document.getElementById('changeRequestModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'changeRequestModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="width: 580px; max-width: 94vw;">
        <h3 style="font-size:1.12rem; font-weight:600;"><i class="fa-solid fa-code-branch" style="color:var(--success);"></i> Mở Chu Kỳ Mới / Yêu Cầu Thay Đổi (Change Request — CR)</h3>
        <p style="font-size:0.83rem; color:var(--text-secondary); line-height:1.45;">
          Đảm bảo <b>tính liên tục của dự án</b>: Hệ thống sẽ phân tích tác động (Impact Analysis) và <b>cập nhật tăng trưởng (Incremental Delta)</b> thêm REQ mới, Invariant mới, Migration DB và Task Sprint mới mà <b>không xóa hoặc ghi đè</b> các yêu cầu/task đã hoàn thành của chu kỳ trước.
        </p>
        <div class="form-group">
          <label>Tiêu Đề Tính Năng / Yêu Cầu Thay Đổi</label>
          <input type="text" id="crTitleInput" class="form-control" placeholder="Ví dụ: Bổ sung xác thực 2 lớp (2FA) & Webhook cảnh báo">
        </div>
        <div class="form-group">
          <label>Mô Tả Chi Tiết Nghiệp Vụ & Kỹ Thuật Cần Bổ Sung</label>
          <textarea id="crDescInput" class="form-control" placeholder="Mô tả luồng xử lý mới, dữ liệu cần lưu thêm hoặc thay đổi quy tắc nghiệp vụ..."></textarea>
        </div>
        <div class="form-group">
          <label>Phiên Bản Phát Hành Đích (Để trống sẽ tự động tăng v1.1, v1.2...)</label>
          <input type="text" id="crVerInput" class="form-control" placeholder="Ví dụ: v1.1 hoặc v2.0">
        </div>
        <div style="display:flex; justify-content:flex-end; gap:10px; margin-top:8px;">
          <button class="btn btn-secondary" onclick="document.getElementById('changeRequestModal').style.display='none'">Hủy</button>
          <button class="btn btn-success" id="btnSubmitCR" onclick="submitChangeRequestUI(this)"><i class="fa-solid fa-rocket"></i> Phân Tích Tác Động & Nâng Cấp Sprint</button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
  }
  modal.style.display = 'flex';
}

async function submitChangeRequestUI(btn) {
  if (!currentProject) return;
  const title = document.getElementById('crTitleInput').value.trim();
  const description = document.getElementById('crDescInput').value.trim();
  const target_version = document.getElementById('crVerInput').value.trim();
  if (!title || !description) {
    showToast("Thiếu thông tin CR", "Vui lòng nhập tiêu đề và mô tả yêu cầu thay đổi!", "warning");
    return;
  }
  document.getElementById('changeRequestModal').style.display = 'none';
  await withLoading(btn, "Đang Phân Tích Tác Động & Tiến Hóa Đa Sprint...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/change-request`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, description, target_version })
    });
    if (!res.ok) throw new Error("Lỗi tạo Change Request: " + (await res.text()));
    currentProject = await res.json();
    document.getElementById('crTitleInput').value = '';
    document.getElementById('crDescInput').value = '';
    document.getElementById('crVerInput').value = '';
    selectedVersion = null;
    selectedSectionKey = null;
    renderProject();
  });
}

function openDirectEditModal() {
  if (!currentProject) return;
  const stageData = (currentProject.stages && currentProject.stages[String(selectedPhase)]) || {};
  let contentToEdit = cleanMarkdownTags(stageData.content || '');
  if (selectedVersion && Array.isArray(stageData.versions)) {
    const verObj = stageData.versions.find(v => v.version === selectedVersion);
    if (verObj && verObj.content) contentToEdit = cleanMarkdownTags(verObj.content);
  }

  let modal = document.getElementById('directEditModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'directEditModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="width: 920px; max-width: 95vw; max-height: 88vh; display: flex; flex-direction: column; gap: 12px;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <h3 style="font-size:1.1rem; font-weight:600;"><i class="fa-solid fa-file-pen" style="color:var(--primary);"></i> Chỉnh Sửa Trực Tiếp / Khôi Phục Hồ Sơ (Đồng Bộ Git <code>docs/</code>)</h3>
          <button class="btn btn-secondary" onclick="document.getElementById('directEditModal').style.display='none'">Đóng</button>
        </div>
        <textarea id="directEditTextarea" class="form-control" style="flex:1; min-height: 440px; font-family:'JetBrains Mono', monospace; font-size:0.84rem; line-height:1.55;"></textarea>
        <div style="display:flex; justify-content:space-between; align-items:center; gap:12px;">
          <input type="text" id="directEditNote" class="form-control" style="flex:1;" placeholder="Ghi chú phiên bản (VD: Fox tinh chỉnh SLA & bảng REQ)...">
          <button class="btn btn-primary" onclick="submitDirectEditUI(this)"><i class="fa-solid fa-floppy-disk"></i> Lưu Phiên Bản Mới & Commit Git</button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
  }
  document.getElementById('directEditTextarea').value = contentToEdit;
  document.getElementById('directEditNote').value = selectedVersion ? `Khôi phục & chỉnh sửa từ ${selectedVersion}` : 'Chỉnh sửa trực tiếp (Fox)';
  modal.style.display = 'flex';
}

async function submitDirectEditUI(btn) {
  if (!currentProject) return;
  const content = document.getElementById('directEditTextarea').value;
  const commit_note = document.getElementById('directEditNote').value.trim() || 'Chỉnh sửa trực tiếp (Fox)';
  document.getElementById('directEditModal').style.display = 'none';
  await withLoading(btn, "Đang Lưu & Đồng Bộ Vào Git Workspace...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/stages/${selectedPhase}/content`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content, commit_note })
    });
    if (!res.ok) throw new Error("Lỗi lưu tài liệu: " + (await res.text()));
    currentProject = await res.json();
    selectedVersion = null;
    selectedSectionKey = null;
    renderProject();
  });
}

async function openEngineSettingsModal() {
  let modal = document.getElementById('engineSettingsModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'engineSettingsModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="width: 780px; max-width: 95vw; max-height: 90vh; display: flex; flex-direction: column; gap: 14px; overflow-y: auto;">
        <div style="display:flex; justify-content:space-between; align-items:flex-start;">
          <div>
            <h3 style="font-size:1.15rem; font-weight:700; display:flex; align-items:center; gap:8px;">
              <i class="fa-solid fa-microchip" style="color:#8764b8;"></i> Cổng Kết Nối AI Engine (Kiến trúc AgentPersona)
            </h3>
            <div style="font-size:0.8rem; color:var(--text-secondary); margin-top:2px;">
              Điều phối linh hoạt giữa Antigravity CLI (agy cục bộ), Codex CLI, API OpenAI-compatible (Omni Router, Ollama, OpenAI) và Claude CLI.
            </div>
          </div>
          <button class="btn btn-secondary" onclick="document.getElementById('engineSettingsModal').style.display='none'">Đóng</button>
        </div>

        <div class="form-group">
          <label style="font-weight:700;">Chọn Engine Xử Lý Tính Toán Chính (Active Engine):</label>
          <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap:10px; margin-top:6px;">
            <label style="display:flex; align-items:center; gap:10px; padding:12px; border:1px solid var(--border-subtle); border-radius:8px; cursor:pointer; background:#f9f9fb;">
              <input type="radio" name="engineChoice" value="antigravity" onchange="toggleEngineFields('antigravity')">
              <div>
                <div style="font-weight:700; font-size:0.88rem;">⚡ Antigravity Native</div>
                <div style="font-size:0.75rem; color:#107c41;">Chạy trực tiếp qua agy CLI (Khuyên dùng)</div>
              </div>
            </label>
            <label style="display:flex; align-items:center; gap:10px; padding:12px; border:1px solid var(--border-subtle); border-radius:8px; cursor:pointer; background:#f9f9fb;">
              <input type="radio" name="engineChoice" value="openai_compat" onchange="toggleEngineFields('openai_compat')">
              <div>
                <div style="font-weight:700; font-size:0.88rem;">🌐 OpenAI-Compatible API</div>
                <div style="font-size:0.75rem; color:#0078d4;">Omni Router, Ollama, DeepSeek, OpenAI</div>
              </div>
            </label>
            <label style="display:flex; align-items:center; gap:10px; padding:12px; border:1px solid var(--border-subtle); border-radius:8px; cursor:pointer; background:#f9f9fb;">
              <input type="radio" name="engineChoice" value="claude_code" onchange="toggleEngineFields('claude_code')">
              <div>
                <div style="font-weight:700; font-size:0.88rem;">🤖 Claude Code CLI</div>
                <div style="font-size:0.75rem; color:#d83b01;">Gọi qua binary claude -p</div>
              </div>
            </label>
            <label style="display:flex; gap:10px; padding:12px; border:1px solid var(--border-subtle); border-radius:8px; cursor:pointer;">
              <input type="radio" name="engineChoice" value="codex" onchange="toggleEngineFields('codex')">
              <div><b>Codex CLI</b><div style="font-size:0.75rem;">Kết nối Codex đã cài và đăng nhập trên máy chạy AISDO</div></div>
            </label>
          </div>
        </div>

        <div id="panelCodex" style="display:none; flex-direction:column; gap:10px; padding:14px; border:1px solid var(--border-subtle); border-radius:8px;">
          <label>Đường dẫn Codex CLI (để trống để tự tìm):</label>
          <input id="cfgCodexBin" class="form-control" placeholder="codex hoặc đường dẫn tuyệt đối tới binary">
          <label>Model (tùy chọn):</label>
          <input id="cfgCodexModel" class="form-control" placeholder="Để trống để dùng mặc định của Codex CLI" list="cfgCodexModelOptions"><datalist id="cfgCodexModelOptions"></datalist>
          <button type="button" class="btn btn-secondary" onclick="loadEngineModels('codex', this)">Tải danh sách model</button>
          <select id="cfgCodexModelSelect" class="form-control" aria-label="Chọn model khả dụng" onchange="document.getElementById('cfgCodexModel').value=this.value"><option value="">Chọn model sau khi tải danh sách</option></select>
          <div id="cfgCodexModelStatus" role="status" style="font-size:0.8rem;"></div>
          <p>Chạy <code>codex login</code> trên máy chạy AISDO trước khi kiểm tra kết nối. Không nhập token CLI vào form này.</p>
        </div>
        <p style="font-size:0.8rem;">Dự án bật chế độ riêng tư chỉ dùng API trên loopback; muốn dùng Codex CLI hoặc API từ xa, cần tắt chế độ riêng tư của dự án.</p>
        <!-- Antigravity Settings Panel -->
        <div id="panelAntigravity" style="background:#f3f6f9; padding:14px; border-radius:8px; border:1px solid #d2dbe5; display:flex; flex-direction:column; gap:10px;">
          <div style="font-size:0.85rem; font-weight:700; color:#004b87;">
            <i class="fa-solid fa-circle-check" style="color:#107c41;"></i> Antigravity CLI Driver:
          </div>
          <div class="form-group" style="margin-bottom:0;">
            <label style="font-size:0.8rem;">Đường Dẫn Binary <code>agy</code> (Để trống để tự động nhận diện):</label>
            <input type="text" id="cfgAgyBin" class="form-control" style="font-family:monospace; font-size:0.82rem;" placeholder="Mặc định: C:\\Users\\...\\AppData\\Local\\agy\\bin\\agy.EXE">
          </div>
          <div class="form-group" style="margin-bottom:0;">
            <label style="font-size:0.8rem;">Mô Hình Override (Tùy chọn, để trống sẽ dùng model mặc định của agy):</label>
            <input type="text" id="cfgAgyModel" class="form-control" placeholder="Để trống hoặc nhập VD: pro, flash, inherit">
          </div>
        </div>

        <!-- OpenAI-Compatible Settings Panel -->
        <div id="panelOpenAi" style="background:#f3f6f9; padding:14px; border-radius:8px; border:1px solid #d2dbe5; display:none; flex-direction:column; gap:10px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <div style="font-size:0.85rem; font-weight:700; color:#004b87;">
              <i class="fa-solid fa-sliders"></i> Cấu Hình REST Endpoint (OpenAI API Format):
            </div>
            <div style="display:flex; gap:6px;">
              <button type="button" class="btn btn-secondary" style="font-size:0.72rem; padding:3px 8px;" onclick="applyOaiPreset('omni')">Omni Router</button>
              <button type="button" class="btn btn-secondary" onclick="applyOaiPreset('ollama')">Nạp Ollama Local</button>
              <button type="button" class="btn btn-secondary" style="font-size:0.72rem; padding:3px 8px;" onclick="applyOaiPreset('deepseek')">Nạp DeepSeek</button>
              <button type="button" class="btn btn-secondary" style="font-size:0.72rem; padding:3px 8px;" onclick="applyOaiPreset('openai')">Nạp OpenAI</button>
            </div>
          </div>

          <div class="form-group" style="margin-bottom:0;">
            <label style="font-size:0.8rem;">Base URL (gồm /v1, không thêm /chat/completions):</label>
            <input type="text" id="cfgOaiUrl" class="form-control" style="font-family:monospace; font-size:0.82rem;" placeholder="VD: http://localhost:11434/v1 hoặc https://api.openai.com/v1">
          </div>
          <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px;">
            <div class="form-group" style="margin-bottom:0;">
              <label style="font-size:0.8rem;">API Key:</label>
              <input type="password" id="cfgOaiKey" class="form-control" placeholder="sk-... hoặc ollama (nếu dùng local)">
            </div>
            <div class="form-group" style="margin-bottom:0;">
              <label style="font-size:0.8rem;">Model Name:</label>
              <input type="text" id="cfgOaiModel" class="form-control" placeholder="VD: qwen2.5-coder:latest, deepseek-chat, gpt-4o-mini" list="cfgOaiModelOptions"><datalist id="cfgOaiModelOptions"></datalist>
          <button type="button" class="btn btn-secondary" onclick="loadEngineModels('openai_compat', this)">Tải danh sách model</button>
          <select id="cfgOaiModelSelect" class="form-control" aria-label="Chọn model khả dụng" onchange="document.getElementById('cfgOaiModel').value=this.value"><option value="">Chọn model sau khi tải danh sách</option></select>
          <div id="cfgOaiModelStatus" role="status" style="font-size:0.8rem;"></div>
            </div>
          </div>
        </div>

        <!-- Claude CLI Settings Panel -->
        <div id="panelClaude" style="background:#f3f6f9; padding:14px; border-radius:8px; border:1px solid #d2dbe5; display:none; flex-direction:column; gap:10px;">
          <div style="font-size:0.85rem; font-weight:700; color:#004b87;">
            <i class="fa-solid fa-terminal"></i> Claude Code CLI Driver:
          </div>
          <div class="form-group" style="margin-bottom:0;">
            <label style="font-size:0.8rem;">Đường dẫn CLI binary (claude):</label>
            <input type="text" id="cfgClaudeBin" class="form-control" placeholder="Mặc định: claude">
          </div>
        </div>

        <!-- Test Connection Box -->
        <div id="engineTestBox" style="display:none; padding:12px; border-radius:8px; font-family:'JetBrains Mono', monospace; font-size:0.8rem; white-space:pre-wrap; line-height:1.45;"></div>

        <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
          <button class="btn btn-secondary" onclick="testCurrentEngineUI(this)">
            <i class="fa-solid fa-bolt" style="color:#d83b01;"></i> Kiểm Tra Kết Nối (Ping Test)
          </button>
          <button class="btn btn-primary" onclick="saveEngineSettingsUI(this)">
            <i class="fa-solid fa-floppy-disk"></i> Lưu & Áp Dụng Cấu Hình
          </button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
  }

  try {
    const res = await fetch('/api/settings/engine');
    const data = await res.json();
    const cfg = data.config || {};
    const active = data.active_engine || 'antigravity';
    const statusLine = document.getElementById('engineStatusLine');
    if (statusLine) statusLine.textContent = data.message || '';

    const r = modal.querySelector(`input[name="engineChoice"][value="${active}"]`);
    if (r) r.checked = true;
    toggleEngineFields(active);

    document.getElementById('cfgAgyBin').value = (cfg.antigravity && cfg.antigravity.binary_path) || '';
    document.getElementById('cfgAgyModel').value = (cfg.antigravity && cfg.antigravity.model) || '';

    const oai = cfg.openai_compat || {};
    document.getElementById('cfgOaiUrl').value = oai.base_url || 'http://localhost:11434/v1';
    const apiKeyInput = document.getElementById('cfgOaiKey');
    apiKeyInput.value = '';
    apiKeyInput.placeholder = oai.api_key_configured ? 'Đã cấu hình (để trống để giữ nguyên)' : 'API key (nếu cần)';
    document.getElementById('cfgOaiModel').value = oai.model || 'qwen2.5-coder:latest';

    document.getElementById('cfgCodexBin').value = (cfg.codex && cfg.codex.binary_path) || '';
    document.getElementById('cfgCodexModel').value = (cfg.codex && cfg.codex.model) || '';
    document.getElementById('cfgClaudeBin').value = (cfg.claude_code && cfg.claude_code.binary_path) || '';
  } catch (e) {
    console.error('Failed loading engine settings:', e);
  }

  modal.style.display = 'flex';
}

function toggleEngineFields(engine) {
  document.getElementById('panelCodex').style.display = engine === 'codex' ? 'flex' : 'none';
  document.getElementById('panelAntigravity').style.display = (engine === 'antigravity') ? 'flex' : 'none';
  document.getElementById('panelOpenAi').style.display = (engine === 'openai_compat') ? 'flex' : 'none';
  document.getElementById('panelClaude').style.display = (engine === 'claude_code') ? 'flex' : 'none';
}

function applyOaiPreset(type) {
  if (type === 'omni') {
    document.getElementById('cfgOaiUrl').value = '';
    document.getElementById('cfgOaiUrl').placeholder = 'Nhập Base URL của Omni Router, kết thúc bằng /v1';
    document.getElementById('cfgOaiKey').value = '';
    document.getElementById('cfgOaiModel').value = '';
    document.getElementById('cfgOaiModel').placeholder = 'Model hoặc alias đã cấu hình trên Omni Router';
  } else if (type === 'ollama') {
    document.getElementById('cfgOaiUrl').value = 'http://localhost:11434/v1';
    document.getElementById('cfgOaiKey').value = 'ollama';
    document.getElementById('cfgOaiModel').value = 'qwen2.5-coder:latest';
  } else if (type === 'deepseek') {
    document.getElementById('cfgOaiUrl').value = 'https://api.deepseek.com/v1';
    document.getElementById('cfgOaiKey').value = '';
    document.getElementById('cfgOaiModel').value = 'deepseek-chat';
  } else if (type === 'openai') {
    document.getElementById('cfgOaiUrl').value = 'https://api.openai.com/v1';
    document.getElementById('cfgOaiKey').value = '';
    document.getElementById('cfgOaiModel').value = 'gpt-4o-mini';
  }
}

async function testCurrentEngineUI(btn) {
  const box = document.getElementById('engineTestBox');
  box.style.display = 'block';
  box.style.background = '#1e1e1e';
  box.style.color = '#ffd54f';
  box.textContent = '⏳ Đang gửi prompt thử nghiệm đến AI Engine, vui lòng chờ...';

  const selected = document.querySelector('input[name="engineChoice"]:checked');
  const engine_kind = selected ? selected.value : 'antigravity';

  await withLoading(btn, "Đang Kiểm Tra...", async () => {
    try {
      const res = await fetch('/api/settings/engine/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ engine_kind, config: collectEngineSettings() })
      });
      const result = await res.json();
      if (res.ok && result.success) {
        box.style.background = '#0d2818';
        box.style.color = '#4ade80';
        box.textContent = `✅ KẾT NỐI THÀNH CÔNG!\n• Engine: ${result.engine_used}\n• Độ trễ phản hồi: ${result.latency_ms} ms\n• Phản hồi từ AI:\n"${result.response}"`;
      } else {
        box.style.background = '#3b1111';
        box.style.color = '#f87171';
        const reason = typeof result.detail === 'string' ? result.detail : result.error || 'Cấu hình không hợp lệ hoặc không nhận được phản hồi';
        const message = `${result.error_code ? '[' + result.error_code + '] ' : ''}${reason}${result.action ? '\n' + result.action : ''}`;
        box.textContent = `❌ KẾT NỐI THẤT BẠI!\n• Engine: ${result.engine_used || engine_kind}\n• Lỗi: ${message}`;
        throw new Error(message);
      }
    } catch (err) {
      box.style.background = '#3b1111';
      box.style.color = '#f87171';
      box.textContent = `❌ Kiểm tra kết nối thất bại: ${err.message}`;
      throw err;
    }
  });
}

async function loadEngineModels(kind, btn) {
  const field = kind === 'codex' ? 'cfgCodexModel' : 'cfgOaiModel';
  const status = document.getElementById(field + 'Status');
  btn.disabled = true;
  status.textContent = 'Đang tải danh sách model từ kết nối…';
  try {
    const config = collectEngineSettings();
    const response = await fetch('/api/settings/engine/models', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({engine_kind: kind, config})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Không tải được danh sách model.');
    if (!Array.isArray(data.models) || !data.models.length) throw new Error('Không có model khả dụng.');
    const input = document.getElementById(field);
    const select = document.getElementById(field + 'Select');
    const suggestions = document.getElementById(field + 'Options');
    select.replaceChildren();
    suggestions.replaceChildren();
    const placeholder = document.createElement('option');
    placeholder.value = ''; placeholder.textContent = 'Chọn model'; select.appendChild(placeholder);
    for (const model of data.models) {
      const option = document.createElement('option');
      option.value = model; option.textContent = model;
      select.appendChild(option);
      suggestions.appendChild(option.cloneNode(true));
    }
    select.value = data.models.includes(input.value) ? input.value : '';
    status.textContent = `Đã tải ${data.models.length} model. Chọn model rồi kiểm tra kết nối.`;
  } catch (error) {
    status.textContent = error.message;
    document.getElementById(field + 'Select').replaceChildren();
    document.getElementById(field + 'Options').replaceChildren();
    showToast('Không tải được model', error.message, 'error');
  } finally {
    btn.disabled = false;
  }
}

function collectEngineSettings() {
  const active_engine = document.querySelector('input[name="engineChoice"]:checked')?.value || 'antigravity';
  const read = id => document.getElementById(id).value.trim();
  if (active_engine === 'codex') return {active_engine, codex_bin: read('cfgCodexBin'), codex_model: read('cfgCodexModel')};
  if (active_engine === 'openai_compat') return {active_engine, openai_base_url: read('cfgOaiUrl'), openai_api_key: read('cfgOaiKey'), openai_model: read('cfgOaiModel')};
  if (active_engine === 'claude_code') return {active_engine, claude_bin: read('cfgClaudeBin')};
  return {active_engine, antigravity_bin: read('cfgAgyBin'), antigravity_model: read('cfgAgyModel')};
}

async function saveEngineSettingsUI(btn) {
  const payload = collectEngineSettings();

  await withLoading(btn, "Đang Lưu Cấu Hình...", async () => {
    const res = await fetch('/api/settings/engine', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (!res.ok) throw new Error(await res.text());
    showToast("Đã lưu cấu hình AI Engine thành công!");
    document.getElementById('engineSettingsModal').style.display = 'none';
  });
}
