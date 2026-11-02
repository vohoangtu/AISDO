// AISDO WBS Task Management & Live Code IDE Modals
let currentIdeTaskId = null;

function openTaskEditorModal(taskId) {
  if (!currentProject) return;
  const allTasks = currentProject.wbs_tasks || [];
  const existing = taskId ? allTasks.find(t => t.task_id === taskId) : null;
  const existingModules = Array.from(new Set(allTasks.map(t => t.module_name).filter(Boolean)));

  let modal = document.getElementById('taskEditorModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'taskEditorModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="width: 640px; max-width: 95vw;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <h3 id="tskModalTitle" style="font-size:1.1rem; font-weight:600;"></h3>
          <button class="btn btn-secondary" onclick="document.getElementById('taskEditorModal').style.display='none'">Đóng</button>
        </div>
        <div style="display:grid; grid-template-columns: 1fr 1fr 1.2fr 1.4fr; gap:10px;">
          <div class="form-group">
            <label>Mã Task (Để trống = Tự sinh)</label>
            <input type="text" id="tskIdInput" class="form-control" placeholder="VD: TSK-05">
          </div>
          <div class="form-group">
            <label>Chu Kỳ Sprint</label>
            <input type="text" id="tskSprintInput" class="form-control" placeholder="VD: v1.1">
          </div>
          <div class="form-group">
            <label>Loại Tác Vụ</label>
            <select id="tskActionInput" class="form-control">
              <option value="CREATE">CREATE — Tạo mới</option>
              <option value="MODIFY">MODIFY — Nâng cấp</option>
              <option value="BUGFIX">BUGFIX — Vá lỗi</option>
              <option value="REFACTOR">REFACTOR — Tối ưu</option>
            </select>
          </div>
          <div class="form-group">
            <label>Quy Trình TDD</label>
            <select id="tskTddWorkflowInput" class="form-control">
              <option value="two_agent">Two-Agent (Red &rarr; Green)</option>
              <option value="classic">Single-Pass (Đồng thời)</option>
            </select>
          </div>
        </div>
        <div class="form-group">
          <label>Tên Công Việc / Tính Năng</label>
          <input type="text" id="tskTitleInput" class="form-control" placeholder="VD: Bổ sung bộ lọc hạn mức giao dịch & cảnh báo bất thường">
        </div>
        <div style="display:grid; grid-template-columns: 2fr 1.2fr 0.8fr 0.8fr; gap:10px;">
          <div class="form-group">
            <label>Tên Module Python (<code>src/</code>)</label>
            <input type="text" id="tskModuleInput" list="existingModulesList" class="form-control" placeholder="VD: payment_guard">
            <datalist id="existingModulesList"></datalist>
          </div>
          <div class="form-group">
            <label>Phụ Thuộc (Depends On)</label>
            <input type="text" id="tskDependsInput" class="form-control" placeholder="VD: TSK-01">
          </div>
          <div class="form-group">
            <label>Ưu Tiên</label>
            <select id="tskPriorityInput" class="form-control">
              <option value="P0">P0</option>
              <option value="P1">P1</option>
              <option value="P2">P2</option>
            </select>
          </div>
          <div class="form-group">
            <label>Points</label>
            <input type="number" id="tskPointsInput" class="form-control" value="5" min="1" max="21">
          </div>
        </div>
        <div class="form-group">
          <label>Mô Tả Chi Tiết Yêu Cầu Kỹ Thuật</label>
          <textarea id="tskDescInput" class="form-control" style="min-height:70px;" placeholder="Mô tả logic nghiệp vụ, hàm/class cần tạo hoặc nâng cấp..."></textarea>
        </div>
        <div class="form-group">
          <label>Tiêu Chí Nghiệm Thu (Acceptance Criteria & Edge Cases)</label>
          <textarea id="tskAcInput" class="form-control" style="min-height:60px;" placeholder="VD: Pass 100% unit tests, kiểm tra dữ liệu rỗng, bảo toàn tương thích ngược..."></textarea>
        </div>
        <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:6px;">
          <button class="btn btn-secondary" onclick="document.getElementById('taskEditorModal').style.display='none'">Hủy</button>
          <button class="btn btn-primary" onclick="submitTaskEditorUI(false, this)"><i class="fa-solid fa-floppy-disk"></i> Lưu Vào Backlog</button>
          <button class="btn btn-success" onclick="submitTaskEditorUI(true, this)"><i class="fa-solid fa-bolt"></i> Lưu & Chạy Code + Test Ngay</button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
  }

  const dl = document.getElementById('existingModulesList');
  if (dl) {
    dl.replaceChildren(...existingModules.map(moduleName => {
      const option = document.createElement('option');
      option.value = moduleName;
      return option;
    }));
  }

  const taskTitle = document.getElementById('tskModalTitle');
  const titleIcon = document.createElement('i');
  titleIcon.className = existing ? 'fa-solid fa-pen-to-square' : 'fa-solid fa-plus-circle';
  titleIcon.style.color = existing ? 'var(--primary)' : 'var(--success)';
  taskTitle.replaceChildren(
    titleIcon,
    document.createTextNode(existing ? ` Chỉnh Sửa Task ${existing.task_id}` : ' Thêm Task Mới Vào Backlog Dự Án'),
  );

  document.getElementById('tskIdInput').value = existing ? existing.task_id : '';
  document.getElementById('tskIdInput').readOnly = !!existing;
  document.getElementById('tskSprintInput').value = existing ? (existing.sprint_version || 'v1.0') : (currentProject.release_version || 'v1.0');
  document.getElementById('tskActionInput').value = existing ? (existing.action_type || 'CREATE') : 'CREATE';
  document.getElementById('tskTddWorkflowInput').value = existing ? (existing.tdd_workflow || 'two_agent') : 'two_agent';
  document.getElementById('tskTitleInput').value = existing ? (existing.title || '') : '';
  document.getElementById('tskModuleInput').value = existing ? (existing.module_name || '') : '';
  document.getElementById('tskDependsInput').value = existing ? (existing.depends_on || '') : '';
  document.getElementById('tskPriorityInput').value = existing ? (existing.priority || 'P0') : 'P0';
  document.getElementById('tskPointsInput').value = existing ? (existing.points || 5) : 5;
  document.getElementById('tskDescInput').value = existing ? (existing.description || '') : '';
  document.getElementById('tskAcInput').value = existing ? (existing.acceptance_criteria || '') : '';

  modal.style.display = 'flex';
}

async function submitTaskEditorUI(runImmediately, btn) {
  if (!currentProject) return;
  const payload = {
    task_id: document.getElementById('tskIdInput').value.trim(),
    sprint_version: document.getElementById('tskSprintInput').value.trim() || (currentProject.release_version || 'v1.0'),
    action_type: document.getElementById('tskActionInput').value,
    tdd_workflow: document.getElementById('tskTddWorkflowInput').value,
    title: document.getElementById('tskTitleInput').value.trim(),
    module_name: document.getElementById('tskModuleInput').value.trim(),
    depends_on: document.getElementById('tskDependsInput').value.trim(),
    priority: document.getElementById('tskPriorityInput').value,
    points: parseInt(document.getElementById('tskPointsInput').value || '5', 10),
    description: document.getElementById('tskDescInput').value.trim(),
    acceptance_criteria: document.getElementById('tskAcInput').value.trim()
  };
  if (!payload.title) {
    showToast("Thiếu tên Task", "Vui lòng nhập tên công việc / tính năng!", "warning");
    return;
  }
  document.getElementById('taskEditorModal').style.display = 'none';

  await withLoading(btn, runImmediately ? "Đang Lưu & Chạy Code + Test Task..." : "Đang Lưu Task & Đồng Bộ Hồ Sơ Stage 04...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/tasks`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (!res.ok) throw new Error("Lỗi lưu Task: " + (await res.text()));
    currentProject = await res.json();

    if (runImmediately) {
      const savedTasks = currentProject.wbs_tasks || [];
      const targetId = payload.task_id || (savedTasks.length > 0 ? savedTasks[savedTasks.length - 1].task_id : '');
      if (targetId) {
        const runRes = await fetch(`/api/projects/${currentProject.id}/tasks/${encodeURIComponent(targetId)}/run`, { method: 'POST' });
        if (!runRes.ok) throw new Error("Lỗi thực thi Task: " + (await runRes.text()));
        currentProject = await runRes.json();
      }
    }
    if (![4, 5, 6].includes(selectedPhase)) {
      selectedPhase = 4;
    }
    selectedVersion = null;
    selectedSectionKey = null;
    renderProject();
  });
}

async function runPendingTasksUI(btn) {
  if (!currentProject) return;
  const params = new URLSearchParams();
  if (selectedSprintFilter && selectedSprintFilter !== 'ALL') params.set('sprint_version', selectedSprintFilter);
  if (selectedSubsystemFilter && selectedSubsystemFilter !== 'ALL') params.set('subsystem_id', selectedSubsystemFilter);
  const qStr = params.toString() ? `?${params.toString()}` : '';
  await withLoading(btn, "Đang Thực Thi Loạt Task Chờ Theo Thứ Tự Phụ Thuộc...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/tasks/run-pending${qStr}`, { method: 'POST' });
    if (!res.ok) throw new Error("Lỗi chạy loạt Task: " + (await res.text()));
    currentProject = await res.json();
    selectedVersion = null;
    renderProject();
  });
}

async function openTaskCodeIdeModal(taskId) {
  if (!currentProject) return;
  currentIdeTaskId = taskId;
  let modal = document.getElementById('taskCodeIdeModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'taskCodeIdeModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="width: 1080px; max-width: 96vw; max-height: 90vh; display: flex; flex-direction: column; gap: 12px;">
        <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:8px;">
          <div>
            <h3 id="ideModalTitle" style="font-size:1.08rem; font-weight:600;"></h3>
            <div id="ideModalSub" style="font-size:0.78rem; color:var(--text-secondary); font-family:monospace; margin-top:2px;"></div>
          </div>
          <button class="btn btn-secondary" onclick="document.getElementById('taskCodeIdeModal').style.display='none'">Đóng</button>
        </div>
        <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap:12px; flex:1; min-height:360px;">
          <div style="display:flex; flex-direction:column; gap:6px;">
            <label id="ideSrcLabel" style="font-size:0.82rem; font-weight:700; color:var(--primary); font-family:monospace;">src/module.py</label>
            <textarea id="ideSrcTextarea" class="form-control" style="flex:1; min-height:320px; background:#1e1e1e; color:#d4d4d4; font-family:'JetBrains Mono', monospace; font-size:0.82rem; line-height:1.5;"></textarea>
          </div>
          <div style="display:flex; flex-direction:column; gap:6px;">
            <label id="ideTestLabel" style="font-size:0.82rem; font-weight:700; color:#107c41; font-family:monospace;">tests/test_module.py</label>
            <textarea id="ideTestTextarea" class="form-control" style="flex:1; min-height:320px; background:#1e1e1e; color:#d4d4d4; font-family:'JetBrains Mono', monospace; font-size:0.82rem; line-height:1.5;"></textarea>
          </div>
        </div>
        <div id="ideOutputBox" style="display:none; background:#111; color:#a6e22e; font-family:monospace; font-size:0.78rem; padding:10px 12px; border-radius:6px; max-height:130px; overflow-y:auto; white-space:pre-wrap;"></div>
        <div style="display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap;">
          <input type="text" id="ideCommitNote" class="form-control" style="flex:1; min-width:220px;" placeholder="Ghi chú Git Commit (VD: Tinh chỉnh logic nghiệp vụ & bổ sung edge case)...">
          <div style="display:flex; gap:8px;">
            <button class="btn btn-secondary" onclick="runSingleTaskUI(currentIdeTaskId, this); document.getElementById('taskCodeIdeModal').style.display='none';">
              <i class="fa-solid fa-wand-magic-sparkles"></i> Để AI Code Lại Task Này
            </button>
            <button class="btn btn-success" onclick="submitTaskCodeIdeUI(this)">
              <i class="fa-solid fa-vial-circle-check"></i> Lưu, Quét SAST & Chạy Unit Test
            </button>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
  }

  modal.style.display = 'flex';
  document.getElementById('ideOutputBox').style.display = 'none';
  const res = await fetch(`/api/projects/${currentProject.id}/tasks/${encodeURIComponent(taskId)}/code`);
  const data = await res.json();
  const t = data.task || {};
  const ideTitle = document.getElementById('ideModalTitle');
  const ideIcon = document.createElement('i');
  ideIcon.className = 'fa-solid fa-laptop-code';
  ideIcon.style.color = 'var(--primary)';
  ideTitle.replaceChildren(ideIcon, document.createTextNode(` Live Task IDE — ${taskId}: ${t.title || ''}`));
  document.getElementById('ideModalSub').textContent = `Chu kỳ: ${t.sprint_version || 'v1.0'} • Chế độ: ${t.action_type || 'CREATE'} • Trạng thái: ${t.status || 'PENDING'}`;
  document.getElementById('ideSrcLabel').textContent = data.source_path || `src/${data.module_name}.py`;
  document.getElementById('ideTestLabel').textContent = data.test_path || `tests/test_${data.module_name}.py`;
  document.getElementById('ideSrcTextarea').value = data.source_code || `# Chưa có mã nguồn trên đĩa. Bấm "Để AI Code Lại Task Này" hoặc viết trực tiếp tại đây.\n`;
  document.getElementById('ideTestTextarea').value = data.test_code || `import unittest\n\nclass TestModule(unittest.TestCase):\n    pass\n`;
  document.getElementById('ideCommitNote').value = `feat(${data.module_name}): Fox cập nhật & kiểm thử trực tiếp ${taskId}`;
}

async function submitTaskCodeIdeUI(btn) {
  if (!currentProject || !currentIdeTaskId) return;
  const source_code = document.getElementById('ideSrcTextarea').value;
  const test_code = document.getElementById('ideTestTextarea').value;
  const commit_note = document.getElementById('ideCommitNote').value.trim();

  await withLoading(btn, "Đang Lưu, Quét AST SAST & Chạy Unittest...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/tasks/${encodeURIComponent(currentIdeTaskId)}/code`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ source_code, test_code, commit_note })
    });
    if (!res.ok) throw new Error("Lỗi cập nhật code: " + (await res.text()));
    const data = await res.json();
    currentProject = data.project;
    const ver = data.verification || {};
    const outBox = document.getElementById('ideOutputBox');
    outBox.style.display = 'block';
    outBox.style.color = (ver.test_passed && ver.sast_passed) ? '#89d185' : '#f48771';
    outBox.textContent = `[Unit Test: ${ver.test_passed ? 'PASSED' : 'FAILED'}] [AST SAST: ${ver.sast_passed ? 'PASSED' : 'VIOLATION'}] [Commit: #${ver.git_commit}]\n` + (ver.test_output || '');
    renderProject();
  });
}

async function runSingleTaskUI(taskId, btn) {
  if (!currentProject) return;
  await withLoading(btn, `Đang Code & Test ${taskId}...`, async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/tasks/${encodeURIComponent(taskId)}/run`, { method: 'POST' });
    if (!res.ok) throw new Error("Lỗi chạy Task: " + (await res.text()));
    currentProject = await res.json();
    selectedVersion = null;
    renderProject();
  });
}

async function deleteSingleTaskUI(taskId, btn) {
  if (!currentProject) return;
  const tObj = (currentProject.wbs_tasks || []).find(t => t.task_id === taskId);
  if (!confirm(`Xóa Task '${taskId}' (${tObj ? tObj.title : ''}) khỏi Backlog dự án?`)) return;
  const trashFiles = (tObj && tObj.loc > 0)
    ? confirm(`Bạn có muốn chuyển luôn file module 'src/${tObj.module_name}.py' vào Thùng rác (trash) không?\n(Bấm Cancel để giữ lại file mã nguồn trên đĩa)`)
    : false;

  await withLoading(btn, `Đang xóa ${taskId}...`, async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/tasks/${encodeURIComponent(taskId)}?trash_files=${trashFiles}`, { method: 'DELETE' });
    if (!res.ok) throw new Error("Lỗi xóa Task: " + (await res.text()));
    currentProject = await res.json();
    selectedVersion = null;
    renderProject();
  });
}

async function triggerArbStressTest(btn) {
  if (!currentProject) return;
  await withLoading(btn, "Hội Đồng ARB Đang Phản Biện & Stress-Test...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/stages/${selectedPhase}/stress-test`, { method: 'POST' });
    if (!res.ok) throw new Error("Lỗi phản biện ARB: " + (await res.text()));
    currentProject = await res.json();
    selectedVersion = null;
    selectedSectionKey = null;
    renderProject();
  });
}

async function triggerMultiAgentDebate(btn) {
  if (!currentProject) return;
  await withLoading(btn, "3 Tác Nhân Đang Tranh Biện (Bob vs Charlie vs Alex)...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/stages/${selectedPhase}/debate`, { method: 'POST' });
    if (!res.ok) throw new Error("Lỗi tranh biện đa tác nhân: " + (await res.text()));
    currentProject = await res.json();
    selectedVersion = null;
    selectedSectionKey = null;
    renderProject();
    showToast(
      "Đồng Thuận Kỹ Thuật Đạt Chuẩn!",
      `Hội đồng 3 tác nhân đã thống nhất giải pháp cho giai đoạn ${selectedPhase}!`,
      "success"
    );
  });
}

function exportBlueprintUI() {
  if (!currentProject) return;
  window.open(`/api/projects/${currentProject.id}/export-blueprint`, '_blank');
  showToast(
    "Đang Xuất Hồ Sơ Giải Pháp",
    `Đã tổng hợp Executive Solution Blueprint (.md) cho dự án ${currentProject.name}!`,
    "success"
  );
}

function exportCompliancePackUI() {
  if (!currentProject) return;
  window.open(`/api/projects/${currentProject.id}/compliance-pack?format=markdown`, '_blank');
  showToast(
    "Xuất Hồ Sơ Tuân Thủ (Compliance Pack)",
    `Đã tạo Hồ sơ Bàn giao & Kiểm toán Toàn vẹn SHA-256 cho ${currentProject.name}!`,
    "success"
  );
}
