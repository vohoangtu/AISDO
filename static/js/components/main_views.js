// AISDO Main Dashboard Views & Stepper Pipeline Controller

let selectedSprintFilter = 'ALL';
let selectedSubsystemFilter = 'ALL';

function renderProject() {
  if (!currentProject) return;

  document.getElementById('projName').textContent = currentProject.name;
  document.getElementById('projType').textContent = (currentProject.project_type || 'enterprise').toUpperCase();
  document.getElementById('projIdea').textContent = currentProject.idea || '';
  
  const privBadge = document.getElementById('projPrivacy');
  privBadge.style.display = 'inline-block';
  privBadge.textContent = currentProject.status || 'ACTIVE';

  const traceBadge = document.getElementById('projTraceBadge');
  if (traceBadge) {
    const tr = currentProject.traceability || {};
    const cov = tr.wbs_coverage_percent !== undefined ? tr.wbs_coverage_percent : 100;
    const totalReqs = tr.total_prd_reqs || 4;
    const invCount = (tr.prd_invariants || []).length || 4;
    const codeSync = tr.code_sync_percent !== undefined ? tr.code_sync_percent : 100;
    const relVer = currentProject.release_version || 'v1.0';
    const spNum = currentProject.sprint_number || 1;
    traceBadge.innerHTML = `<i class="fa-solid fa-sitemap"></i> ${relVer} (Sprint ${spNum}) • RTM: ${cov}% (${totalReqs} REQ / ${invCount} INV) • Code: ${codeSync}%`;
  }

  // Circuit Breaker render
  const cb = currentProject.circuit_breaker || { failure_count: 0, threshold: 3, is_tripped: false, state: 'CLOSED' };
  const cbStatus = document.getElementById('cbStatus');
  const dots = [document.getElementById('cb-dot-1'), document.getElementById('cb-dot-2'), document.getElementById('cb-dot-3')];
  
  dots.forEach((d, idx) => {
    if (idx < cb.failure_count) {
      d.className = 'cb-dot fail';
    } else {
      d.className = 'cb-dot safe';
    }
  });

  if (cb.is_tripped || cb.state === 'OPEN') {
    cbStatus.textContent = `NGẮT MẠCH! (${cb.failure_count}/${cb.threshold} Lỗi lặp) — Yêu cầu can thiệp!`;
    cbStatus.style.color = 'var(--warning)';
  } else {
    cbStatus.textContent = `${cb.failure_count} / ${cb.threshold} Lặp (State: ${cb.state || 'CLOSED'})`;
    cbStatus.style.color = 'var(--success)';
  }

  // Render 9-Stage Pipeline Stepper
  const pBar = document.getElementById('pipelineBar');
  pBar.innerHTML = '';
  const currentWfStage = (currentProject.workflow && currentProject.workflow.current_stage) || 1;

  STAGES.forEach((s, idx) => {
    const step = document.createElement('div');
    const isActive = s.id === selectedPhase;
    const stData = (currentProject.stages && currentProject.stages[String(s.id)]) || {};
    const isCompleted = stData.status === 'COMPLETED' && !stData.needs_execution;
    const isNeedsRerun = stData.status === 'NEEDS_RERUN' || !!stData.needs_execution;
    const isPassed = s.id < currentWfStage && isCompleted;

    let statusClass = '';
    let circleHtml = s.id;
    if (isNeedsRerun && s.id <= currentWfStage) {
      statusClass = 'needs-rerun';
      circleHtml = '<i class="fa-solid fa-rotate-right" title="Bắt buộc thực thi lại"></i>';
    } else if (isPassed) {
      statusClass = 'passed';
      circleHtml = '<i class="fa-solid fa-check"></i>';
    }

    step.className = `phase-step ${isActive ? 'active' : ''} ${statusClass} ${s.gate ? 'has-gate' : ''}`;
    step.onclick = () => selectPhase(s.id);

    let gateBadge = '';
    if (s.gate && currentProject.workflow && currentProject.workflow.gates) {
      const g = currentProject.workflow.gates[s.gate];
      if (g && g.status === 'APPROVED') {
        gateBadge = '<i class="fa-solid fa-check" style="font-size:0.65rem; color:var(--success); margin-left:4px;"></i>';
      } else if (g && g.status === 'PENDING') {
        gateBadge = '<i class="fa-solid fa-clock" style="font-size:0.65rem; color:var(--warning); margin-left:4px;"></i>';
      }
    }

    let rerunBadge = (isNeedsRerun && s.id <= currentWfStage) ? ' <span class="badge" style="background:#fed9cc; color:#d83b01; font-size:0.62rem; padding:1px 4px;">Cần chạy</span>' : '';

    step.innerHTML = `
      <div class="phase-circle">${circleHtml}</div>
      <div class="phase-info">
        <h4>${s.name} ${gateBadge}${rerunBadge}</h4>
        <span>${s.desc}</span>
      </div>
    `;
    pBar.appendChild(step);

    if (idx < STAGES.length - 1) {
      const arr = document.createElement('div');
      arr.className = 'step-arrow';
      arr.innerHTML = '<i class="fa-solid fa-angle-right"></i>';
      pBar.appendChild(arr);
    }
  });

  renderArtifactAndReview();
  renderGateFooter();
  renderAuditLog();
}

function renderArtifactAndReview() {
  const stageKey = String(selectedPhase);
  const stageData = (currentProject.stages && currentProject.stages[stageKey]) || {
    name: STAGES[selectedPhase - 1].name,
    agent: "AI Agent",
    content: `# GIAI ĐOẠN ${STAGES[selectedPhase - 1].name}\n\n*Chưa có dữ liệu cho giai đoạn này.*`,
    review: { overall_score: 9.0, verdict: "APPROVED", scores: {}, critique_points: [], recommendations: [] }
  };

  document.getElementById('artifactTitle').textContent = stageData.name;
  document.getElementById('artifactAuthor').textContent = `Phụ trách: ${stageData.agent}`;
  document.getElementById('reviewPhaseBadge').textContent = `Stage ${selectedPhase}`;

  const vPills = document.getElementById('versionPills');
  if (vPills) {
    vPills.innerHTML = '';
    const versions = stageData.versions || [];
    versions.forEach((v, idx) => {
      const isLatest = (idx === versions.length - 1);
      const isSelectedVer = selectedVersion ? (selectedVersion === v.version) : isLatest;
      const vBtn = document.createElement('button');
      vBtn.className = `btn ${isSelectedVer ? 'btn-primary' : 'btn-secondary'}`;
      vBtn.style.cssText = 'padding: 4px 10px; font-size: 0.76rem;';
      vBtn.title = `${v.label || ''} (${v.author || ''}) — Score: ${v.score || '--'}/10`;
      vBtn.innerHTML = `<i class="fa-solid fa-code-commit"></i> ${v.version} (${v.label || 'Bản lưu'})`;
      vBtn.onclick = () => {
        selectedVersion = v.version;
        selectedSectionKey = null;
        renderArtifactAndReview();
      };
      vPills.appendChild(vBtn);
    });

    if (selectedPhase <= 4) {
      const arbBtn = document.createElement('button');
      arbBtn.className = 'btn btn-secondary';
      arbBtn.style.cssText = 'padding: 5px 11px; font-size: 0.78rem; border-color: var(--review); color: var(--review);';
      arbBtn.innerHTML = `<i class="fa-solid fa-shield-virus"></i> Phản Biện ARB (Stress-Test)`;
      arbBtn.onclick = () => triggerArbStressTest(arbBtn);
      vPills.appendChild(arbBtn);

      const debateBtn = document.createElement('button');
      debateBtn.className = 'btn btn-secondary';
      debateBtn.style.cssText = 'padding: 5px 11px; font-size: 0.78rem; border-color: var(--primary); color: var(--primary); font-weight:600;';
      debateBtn.innerHTML = `<i class="fa-solid fa-comments"></i> Tranh Biện 3 Tác Nhân`;
      debateBtn.title = "Kích hoạt phiên tranh biện chéo giữa Bob (Arch), Charlie (Security) và Alex (Dev)";
      debateBtn.onclick = () => triggerMultiAgentDebate(debateBtn);
      vPills.appendChild(debateBtn);

      const revBtn = document.createElement('button');
      revBtn.className = 'btn btn-secondary';
      revBtn.style.cssText = 'padding: 5px 11px; font-size: 0.78rem;';
      revBtn.innerHTML = `<i class="fa-solid fa-pen-to-square"></i> Chỉ Đạo AI Sửa`;
      revBtn.onclick = () => openReviseModal();
      vPills.appendChild(revBtn);
    }

    if (selectedPhase === 2) {
      const protoBtn = document.createElement('button');
      protoBtn.className = 'btn btn-secondary';
      protoBtn.style.cssText = 'padding: 5px 12px; font-size: 0.78rem; border-color: #3b82f6; color: #60a5fa; font-weight:600; background: #1e3a8a25;';
      protoBtn.innerHTML = `<i class="fa-solid fa-desktop"></i> 👁️ Demo Giao Diện (UI Prototype)`;
      protoBtn.title = "Mở bản mẫu giao diện tương tác mô phỏng 4 trạng thái theo BDD User Stories";
      protoBtn.onclick = () => openPrototypeModal();
      vPills.appendChild(protoBtn);
    }

    const directEditBtn = document.createElement('button');
    directEditBtn.className = 'btn btn-secondary';
    directEditBtn.style.cssText = 'padding: 5px 11px; font-size: 0.78rem; border-color: var(--primary); color: var(--primary);';
    directEditBtn.innerHTML = `<i class="fa-solid fa-file-pen"></i> Sửa Trực Tiếp`;
    directEditBtn.onclick = () => openDirectEditModal();
    vPills.appendChild(directEditBtn);

    if ((stageData.versions || []).length >= 2) {
      const diffBtn = document.createElement('button');
      diffBtn.className = 'btn btn-secondary';
      diffBtn.style.cssText = 'padding: 5px 11px; font-size: 0.78rem; border-color: #107c41; color: #107c41;';
      diffBtn.innerHTML = `<i class="fa-solid fa-code-compare"></i> So Sánh Diff`;
      diffBtn.onclick = () => openVersionDiffModal();
      vPills.appendChild(diffBtn);
    }
  }

  const STAGE_SECTION_SPECS = {
    1: [
      { key: 'problem_scope', title: '1. Bài Toán & Phạm Vi' },
      { key: 'stakeholders_assumptions', title: '2. Giả Định & Ràng Buộc' },
      { key: 'risk_feasibility', title: '3. Ma Trận Rủi Ro' }
    ],
    2: [
      { key: 'overview', title: '1. Tổng Quan & KPIs' },
      { key: 'user_stories', title: '2. User Stories & UI Flow' },
      { key: 'competitors', title: '3. Định Vị Giải Pháp' },
      { key: 'requirements', title: '4. REQ (WHEN-THEN) & Invariants' },
      { key: 'nfr_security', title: '5. NFR & Bảo Mật' },
      { key: 'raci_dod', title: '6. DoD & Ma Trận RACI' }
    ],
    3: [
      { key: 'adr_decisions', title: '1. Quyết Định ADR' },
      { key: 'pattern_diagram', title: '2. Sơ Đồ Kiến Trúc' },
      { key: 'tech_stack', title: '3. Code Blueprint & Sizing' },
      { key: 'data_models', title: '4. SQL DDL, Locks & Migration' },
      { key: 'apis_events', title: '5. REST API Contracts' },
      { key: 'security_circuit', title: '6. STRIDE & Ngắt Mạch' }
    ],
    4: [
      { key: 'rtm_matrix', title: '1. Ma Trận Truy Vết RTM' },
      { key: 'wbs_sprint', title: '2. Phân Rã Sprint WBS' },
      { key: 'uat_test_plan', title: '3. Kế Hoạch Kiểm Thử & UAT' }
    ]
  };

  const sectionsNavBar = document.getElementById('sectionsNavBar');
  const sectionsPills = document.getElementById('sectionsPills');
  const sectionActionBox = document.getElementById('sectionActionBox');
  const specs = STAGE_SECTION_SPECS[selectedPhase] || [];

  if (sectionsNavBar && specs.length > 0) {
    sectionsNavBar.style.display = 'flex';
    sectionsPills.innerHTML = '';

    const allPill = document.createElement('button');
    allPill.className = `btn ${!selectedSectionKey ? 'btn-primary' : 'btn-secondary'}`;
    allPill.style.cssText = 'padding: 5px 11px; font-size: 0.78rem;';
    allPill.innerHTML = `<i class="fa-solid fa-layer-group"></i> Toàn Bộ Tài Liệu`;
    allPill.onclick = () => {
      selectedSectionKey = null;
      renderArtifactAndReview();
    };
    sectionsPills.appendChild(allPill);

    specs.forEach(sp => {
      const pill = document.createElement('button');
      const isSelected = selectedSectionKey === sp.key;
      pill.className = `btn ${isSelected ? 'btn-primary' : 'btn-secondary'}`;
      pill.style.cssText = 'padding: 5px 11px; font-size: 0.78rem;';
      pill.textContent = sp.title;
      pill.onclick = () => {
        selectedSectionKey = sp.key;
        renderArtifactAndReview();
      };
      sectionsPills.appendChild(pill);
    });

    sectionActionBox.style.display = selectedSectionKey ? 'block' : 'none';
  } else if (sectionsNavBar) {
    sectionsNavBar.style.display = 'none';
  }

  let mdToRender = stageData.content || '';
  if (selectedVersion && Array.isArray(stageData.versions)) {
    const verObj = stageData.versions.find(v => v.version === selectedVersion);
    if (verObj && verObj.content) {
      mdToRender = verObj.content;
    }
  }
  if (selectedSectionKey && specs.length > 0) {
    const storedSec = stageData.sections && stageData.sections[selectedSectionKey];
    if (storedSec && storedSec.content && storedSec.content.trim()) {
      mdToRender = storedSec.content;
    } else {
      const idx = specs.findIndex(s => s.key === selectedSectionKey);
      const chunks = (mdToRender || '').split(/\n(?=#{2}\s+\d+\.\s+)/);
      const numbered = chunks.filter(c => /^#{2}\s+\d+\.\s+/.test(c.trim()));
      if (idx >= 0 && idx < numbered.length) {
        mdToRender = numbered[idx];
      }
    }
  }
  renderTaskManagerPanel();
  renderMarkdownWithMermaid(mdToRender);

  if (stageData.review) {
    renderReview(stageData.review);
  } else {
    renderEmptyReview();
  }
}

function renderTaskManagerPanel() {
  const panel = document.getElementById('taskManagerPanel');
  if (!panel || !currentProject) return;

  if (![4, 5, 6].includes(selectedPhase)) {
    panel.style.display = 'none';
    return;
  }
  panel.style.display = 'block';

  const allTasks = currentProject.wbs_tasks || [];
  const subs = currentProject.subsystems || [];
  const contracts = currentProject.contracts || [];

  const sprints = Array.from(new Set(allTasks.map(t => t.sprint_version || 'v1.0')));
  if (selectedSprintFilter !== 'ALL' && !sprints.includes(selectedSprintFilter)) {
    selectedSprintFilter = 'ALL';
  }
  if (selectedSubsystemFilter !== 'ALL' && !subs.some(s => s.subsystem_id === selectedSubsystemFilter)) {
    selectedSubsystemFilter = 'ALL';
  }

  const visibleTasks = allTasks.filter(t => {
    const matchSprint = selectedSprintFilter === 'ALL' || (t.sprint_version || 'v1.0') === selectedSprintFilter;
    const matchSub = selectedSubsystemFilter === 'ALL' || (t.subsystem_id || 'core') === selectedSubsystemFilter;
    return matchSprint && matchSub;
  });

  const filterPillsHtml = [
    `<button class="btn ${selectedSprintFilter === 'ALL' ? 'btn-primary' : 'btn-secondary'}" style="padding:3px 10px; font-size:0.75rem;" onclick="selectedSprintFilter='ALL'; renderTaskManagerPanel();">Tất cả Sprint (${allTasks.length})</button>`,
    ...sprints.map(sp => {
      const cnt = allTasks.filter(t => (t.sprint_version || 'v1.0') === sp).length;
      return `<button class="btn ${selectedSprintFilter === sp ? 'btn-primary' : 'btn-secondary'}" style="padding:3px 10px; font-size:0.75rem;" onclick="selectedSprintFilter='${sp}'; renderTaskManagerPanel();">${sp} (${cnt})</button>`;
    })
  ].join('');

  const subFilterPillsHtml = subs.length > 0 ? [
    `<button class="btn ${selectedSubsystemFilter === 'ALL' ? 'btn-primary' : 'btn-secondary'}" style="padding:3px 10px; font-size:0.75rem;" onclick="selectedSubsystemFilter='ALL'; renderTaskManagerPanel();">Toàn Bộ Phân Hệ</button>`,
    ...subs.map(s => {
      const cnt = allTasks.filter(t => t.subsystem_id === s.subsystem_id).length;
      return `<button class="btn ${selectedSubsystemFilter === s.subsystem_id ? 'btn-primary' : 'btn-secondary'}" style="padding:3px 10px; font-size:0.75rem;" onclick="selectedSubsystemFilter='${s.subsystem_id}'; renderTaskManagerPanel();">${s.prefix} (${cnt})</button>`;
    })
  ].join('') : '';

  const pendingCount = visibleTasks.filter(t => t.status !== 'VERIFIED').length;
  let subBannerHtml = '';
  if (subs.length > 0) {
    subBannerHtml = `
      <div style="background:#eef6ff; border:1px solid #c7dfff; border-radius:6px; padding:8px 12px; margin-bottom:10px; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px;">
        <div style="font-size:0.78rem; color:#005a9e; display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
          <i class="fa-solid fa-cubes"></i> <b>Kiến Trúc Đa Phân Hệ (Bounded Contexts):</b> 
          ${subs.map(s => `<span class="badge" style="background:#0078d4; color:white; margin:0 2px;">${s.prefix}: ${s.name}</span>`).join('')}
        </div>
        <div style="display:flex; align-items:center; gap:8px;">
          <span style="font-size:0.75rem; color:#5c2d91; font-weight:600;"><i class="fa-solid fa-file-contract"></i> ${contracts.length} Interface Contracts Active</span>
          <button class="btn btn-secondary" style="padding:3px 9px; font-size:0.72rem; border-color:#d97706; color:#d97706;" onclick="openAgenticRlModal()"><i class="fa-solid fa-brain"></i> Agentic RL</button>
          <button class="btn btn-secondary" style="padding:3px 9px; font-size:0.72rem; border-color:#8e24aa; color:#8e24aa;" onclick="openTopologyModal()"><i class="fa-solid fa-network-wired"></i> Sơ Đồ Topology</button>
          <button class="btn btn-secondary" style="padding:3px 9px; font-size:0.72rem; border-color:#2563eb; color:#2563eb;" onclick="openSpecGraphModal()"><i class="fa-solid fa-diagram-project"></i> Spec Graph</button>
          <button class="btn btn-secondary" style="padding:3px 9px; font-size:0.72rem; border-color:#5c2d91; color:#5c2d91;" onclick="openContractsModal()"><i class="fa-solid fa-code"></i> Xem Hợp Đồng</button>
          <button class="btn btn-secondary" style="padding:3px 9px; font-size:0.72rem; border-color:#107c41; color:#107c41;" onclick="openMultiRepoModal()"><i class="fa-solid fa-code-branch"></i> Quản Lý Multi-Repo</button>
        </div>
      </div>
    `;
  }

  const rowsHtml = visibleTasks.map(t => {
    const stColor = t.status === 'VERIFIED' ? 'badge-success' : (t.status === 'IMPLEMENTED' ? 'badge-primary' : 'badge-warning');
    const actType = (t.action_type || 'CREATE').toUpperCase();
    const actBadgeStyle = actType === 'CREATE'
      ? 'background:#e5f1fb; color:#0078d4;'
      : (actType === 'BUGFIX' ? 'background:#fde7e9; color:#d13438;' : 'background:#f2eafd; color:#5c2d91;');
    const locInfo = t.loc ? `${t.loc} LOC` : '--';
    const commitInfo = t.git_commit ? `#${t.git_commit}` : '';
    const depBadge = t.depends_on ? `<div style="font-size:0.72rem; color:#5c2d91; margin-top:2px;"><i class="fa-solid fa-diagram-next"></i> Phụ thuộc: <b>${t.depends_on}</b></div>` : '';
    const subBadge = t.subsystem_id ? `<span class="badge" style="background:#eef2ff; color:#3730a3; font-size:0.68rem; margin-right:4px; font-weight:700;">${String(t.subsystem_id).replace(/^sub_/, '').toUpperCase()}</span>` : '';
    const tddBadge = (t.tdd_workflow || 'two_agent') === 'two_agent'
      ? `<span class="badge" style="background:#e0f2fe; color:#0284c7; font-size:0.68rem; margin-left:4px;" title="Two-Agent TDD: Charlie (QA) viết Test trước, Alex (Dev) viết code pass test"><i class="fa-solid fa-flask"></i> Red&rarr;Green</span>`
      : '';
    return `
      <tr>
        <td style="font-weight:700; white-space:nowrap;">${subBadge}${t.task_id}</td>
        <td style="white-space:nowrap;"><span class="badge badge-primary">${t.sprint_version || 'v1.0'}</span></td>
        <td style="white-space:nowrap;"><span class="badge" style="${actBadgeStyle}">${actType}</span>${tddBadge}</td>
        <td>
          <div style="font-weight:600; color:var(--text-main);">${t.title}</div>
          <div style="font-size:0.76rem; color:var(--text-secondary); margin-top:2px;">${t.description || ''}</div>
          ${depBadge}
        </td>
        <td style="font-family:monospace; font-size:0.78rem; color:var(--primary); white-space:nowrap;">src/${t.module_name}.py</td>
        <td style="white-space:nowrap;">
          <span class="badge ${stColor}">${t.status || 'PENDING'}</span>
          <div style="font-size:0.72rem; color:var(--text-tertiary); font-family:monospace; margin-top:2px;">${locInfo} ${commitInfo}</div>
        </td>
        <td style="white-space:nowrap;">
          <div style="display:flex; gap:5px; flex-wrap:wrap;">
            <button class="btn btn-success" style="padding:4px 9px; font-size:0.74rem;" title="AI Code & Chạy Unit Test riêng cho Task này" onclick="runSingleTaskUI('${t.task_id}', this)">
              <i class="fa-solid fa-play"></i> Code & Test
            </button>
            <button class="btn btn-secondary" style="padding:4px 9px; font-size:0.74rem; border-color:var(--primary); color:var(--primary);" title="Mở trình soạn thảo Code & Unit Test trực tiếp của Task này" onclick="openTaskCodeIdeModal('${t.task_id}')">
              <i class="fa-solid fa-laptop-code"></i> IDE
            </button>
            <button class="btn btn-secondary" style="padding:4px 9px; font-size:0.74rem;" title="Chỉnh sửa yêu cầu hoặc đổi sang MODIFY/BUGFIX" onclick="openTaskEditorModal('${t.task_id}')">
              <i class="fa-solid fa-pen"></i> Sửa
            </button>
            <button class="btn btn-secondary" style="padding:4px 9px; font-size:0.74rem; color:#d13438;" title="Bớt / Xóa Task khỏi Backlog" onclick="deleteSingleTaskUI('${t.task_id}', this)">
              <i class="fa-solid fa-trash-can"></i>
            </button>
          </div>
        </td>
      </tr>
    `;
  }).join('') || `<tr><td colspan="7" style="text-align:center; color:var(--text-secondary); padding:14px;">Chưa có task nào trong bộ lọc này. Bấm <b>+ Thêm Task Mới</b> để tạo task.</td></tr>`;

  panel.innerHTML = `
    ${subBannerHtml}
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:10px;">
      <div>
        <div style="font-size:0.95rem; font-weight:700; color:var(--primary); display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-sliders"></i> Bảng Điều Khiển Task & Phát Triển Liên Tục (Interactive Multi-Sprint Backlog)
        </div>
        <div style="font-size:0.78rem; color:var(--text-secondary); margin-top:2px;">
          Thêm/Sửa/Xóa task linh hoạt, chọn chế độ <code>CREATE</code> hoặc <code>MODIFY / BUGFIX / REFACTOR</code>, mở <b>IDE</b> sửa code trực tiếp hoặc chạy từng task theo thứ tự phụ thuộc.
        </div>
      </div>
      <div style="display:flex; flex-direction:column; align-items:flex-end; gap:6px;">
        <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
          ${subFilterPillsHtml}
        </div>
        <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
          ${filterPillsHtml}
          ${pendingCount > 0 ? `<button class="btn btn-success" style="padding:4px 10px; font-size:0.75rem;" onclick="runPendingTasksUI(this)"><i class="fa-solid fa-bolt"></i> Chạy Task Chờ (${pendingCount})</button>` : ''}
          <button class="btn btn-primary" style="padding:4px 10px; font-size:0.75rem;" onclick="openTaskEditorModal(null)">
            <i class="fa-solid fa-plus"></i> Thêm Task Mới
          </button>
        </div>
      </div>
    </div>
    <div style="overflow-x:auto; background:white; border-radius:8px; border:1px solid var(--border-subtle);">
      <table style="width:100%; border-collapse:collapse; font-size:0.82rem;">
        <thead>
          <tr style="background:#f1f4f9; text-align:left; border-bottom:1px solid var(--border-subtle);">
            <th style="padding:8px 10px;">Mã</th>
            <th style="padding:8px 10px;">Sprint</th>
            <th style="padding:8px 10px;">Chế Độ</th>
            <th style="padding:8px 10px;">Nội Dung Công Việc</th>
            <th style="padding:8px 10px;">Module Đích</th>
            <th style="padding:8px 10px;">Trạng Thái</th>
            <th style="padding:8px 10px;">Thao Tác Trực Tiếp</th>
          </tr>
        </thead>
        <tbody>
          ${rowsHtml}
        </tbody>
      </table>
    </div>
  `;
}

function renderReview(rev) {
  document.getElementById('reviewScore').textContent = rev.overall_score || '--';
  const verd = document.getElementById('reviewVerdict');
  verd.textContent = rev.verdict === 'APPROVED' ? 'ĐẠT CHUẨN' : 'CẦN HIỆU CHỈNH';
  verd.className = `verdict-tag ${rev.verdict}`;

  const critBox = document.getElementById('criteriaContainer');
  critBox.innerHTML = '';
  const scores = rev.scores || {};
  for (const [key, val] of Object.entries(scores)) {
    const item = document.createElement('div');
    item.className = 'crit-item';
    item.innerHTML = `
      <div class="crit-label">
        <span>${formatCriteriaName(key)}</span>
        <b>${val}/10</b>
      </div>
      <div class="progress-bar">
        <div class="progress-fill" style="width: ${val * 10}%;"></div>
      </div>
    `;
    critBox.appendChild(item);
  }

  const cl = document.getElementById('critiqueList');
  cl.innerHTML = '';
  const crits = rev.critique_points || [];
  if (crits.length === 0) {
    cl.innerHTML = '<li style="color:var(--success); border-left-color: var(--success);"><i class="fa-solid fa-check"></i> Không có điểm thiếu sót nào!</li>';
  } else {
    crits.forEach(c => {
      const li = document.createElement('li');
      li.textContent = c;
      cl.appendChild(li);
    });
  }

  const rl = document.getElementById('recsList');
  rl.innerHTML = '';
  const recs = rev.recommendations || [];
  if (recs.length === 0) {
    rl.innerHTML = '<li>Tiêu chuẩn được duy trì.</li>';
  } else {
    recs.forEach(r => {
      const li = document.createElement('li');
      li.textContent = r;
      rl.appendChild(li);
    });
  }
}

function renderEmptyReview() {
  document.getElementById('reviewScore').textContent = '--';
  const verd = document.getElementById('reviewVerdict');
  verd.textContent = 'CHƯA CÓ BẢN REVIEW';
  verd.className = 'verdict-tag';
  document.getElementById('criteriaContainer').innerHTML = '<span style="font-size:0.8rem; color:var(--text-secondary);">Chưa có dữ liệu đánh giá</span>';
  document.getElementById('critiqueList').innerHTML = '<li>Chưa có phản hồi.</li>';
  document.getElementById('recsList').innerHTML = '<li>Chưa có khuyến nghị.</li>';
}

function formatCriteriaName(k) {
  const map = {
    completeness: "Độ hoàn thiện (Completeness)",
    feasibility: "Tính khả thi (Feasibility)",
    security: "Bảo mật nguồn (Security)",
    clarity: "Độ rõ ràng & AC (Clarity)",
    scalability: "Khả năng mở rộng (Scalability)",
    resiliency: "Độ kiên cố (Resiliency)",
    task_coverage: "Bao phủ yêu cầu (Coverage)",
    estimation_clarity: "Định lượng Points (Estimation)",
    dependency_mapping: "Phụ thuộc logic (Dependencies)",
    test_pass_rate: "Tỷ lệ test pass",
    code_quality: "Chất lượng mã nguồn",
    circuit_safety: "An toàn Circuit Breaker"
  };
  return map[k] || k;
}

function renderGateFooter() {
  const gateLabel = document.getElementById('gateLabel');
  const gateActions = document.querySelector('.gate-actions');
  if (!currentProject) return;

  const cb = currentProject.circuit_breaker || {};
  if (cb.is_tripped || cb.state === 'OPEN') {
    gateLabel.innerHTML = `
      <i class="fa-solid fa-triangle-exclamation" style="color:#ef4444; font-size:1.2rem; margin-right:8px;"></i>
      <span>
        <b style="color:#ef4444;">Circuit Breaker Đang NGẮT MẠCH (OPEN):</b>
        Hệ thống an toàn tự động dừng sau ${cb.failure_count || 3} lần thất bại liên tiếp.
        ${cb.last_failure_reason ? `<span style="font-size:0.8rem; color:var(--text-secondary); margin-left:6px;">(${cb.last_failure_reason.slice(0, 80)}...)</span>` : ''}
      </span>
    `;
    gateActions.innerHTML = `
      <button class="btn btn-warning" style="background:#f59e0b; color:white; font-weight:700; border:none;" onclick="resetCircuitBreaker(this)">
        <i class="fa-solid fa-rotate-left"></i> Khôi Phục (Reset) Circuit Breaker
      </button>
      <button class="btn btn-secondary" onclick="openWorkspaceModal()">
        <i class="fa-solid fa-code"></i> Can Thiệp Mã Nguồn Workspace
      </button>
    `;
    return;
  }

  const stageId = selectedPhase;
  const wf = currentProject.workflow || { current_stage: 1, status: 'RUNNING', gates: {} };
  const gates = wf.gates || {};
  const currentStage = wf.current_stage || 1;
  const stData = (currentProject.stages && currentProject.stages[String(stageId)]) || {};
  const isCompleted = stData.status === 'COMPLETED' && !stData.needs_execution;
  const isNeedsRerun = stData.status === 'NEEDS_RERUN' || !!stData.needs_execution;

  gateActions.innerHTML = '';

  let statusBadge = '';
  if (isNeedsRerun) {
    statusBadge = `<span class="badge badge-warning" style="background:#fed9cc; color:#d83b01; font-weight:700;"><i class="fa-solid fa-triangle-exclamation"></i> CẦN THỰC THI LẠI</span>`;
  } else if (isCompleted) {
    statusBadge = `<span class="badge badge-success"><i class="fa-solid fa-check"></i> ĐÃ HOÀN TẤT</span>`;
  } else {
    statusBadge = `<span class="badge badge-warning">CHƯA THỰC THI</span>`;
  }

  if (stageId === 2) {
    const g1 = gates.gate_1 || { status: 'PENDING' };
    gateLabel.innerHTML = `<i class="fa-solid fa-stamp" style="color:var(--primary); font-size:1.1rem; margin-right:8px;"></i> <span><b>Gate 1 (PRD Approval):</b> Trạng thái: <span class="badge ${g1.status === 'APPROVED' ? 'badge-success' : 'badge-warning'}">${g1.status}</span> | Hồ sơ: ${statusBadge}</span>`;
    if (g1.status === 'APPROVED') {
      gateActions.innerHTML = `
        <button class="btn btn-secondary" style="border:1px solid #3b82f6; color:#60a5fa; font-weight:600;" onclick="openPrototypeModal()"><i class="fa-solid fa-desktop"></i> 👁️ Xem Demo Giao Diện (UI Prototype)</button>
        <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-wand-magic-sparkles"></i> ⚡ Sinh Lại PRD Bằng AI</button>
        <button class="btn btn-success" onclick="selectPhase(3)"><i class="fa-solid fa-arrow-right"></i> Chuyển Sang Giai Đoạn 03 (Kiến Trúc)</button>
      `;
    } else {
      if (!isCompleted) {
        gateActions.innerHTML = `
          <button class="btn btn-secondary" style="border:1px solid #3b82f6; color:#60a5fa; font-weight:600;" onclick="openPrototypeModal()"><i class="fa-solid fa-desktop"></i> 👁️ Xem Demo Giao Diện (UI Prototype)</button>
          <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-wand-magic-sparkles"></i> ⚡ ${isNeedsRerun ? 'Sinh Lại' : 'Sinh'} PRD Bằng AI</button>
          <button class="btn btn-secondary" disabled style="opacity:0.6; cursor:not-allowed;" title="Bạn cần thực thi sinh PRD trước khi ký duyệt Gate 1"><i class="fa-solid fa-lock"></i> Ký Duyệt Gate 1 (Cần Thực Thi Trước)</button>
        `;
      } else {
        gateActions.innerHTML = `
          <button class="btn btn-secondary" style="border:1px solid #3b82f6; color:#60a5fa; font-weight:600;" onclick="openPrototypeModal()"><i class="fa-solid fa-desktop"></i> 👁️ Xem Demo Giao Diện (UI Prototype)</button>
          <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-wand-magic-sparkles"></i> ⚡ Sinh Lại PRD Bằng AI</button>
          <button class="btn btn-danger" style="background:#d13438; color:white; border:none;" onclick="submitGateDecision('gate_1', 'REJECTED', this)"><i class="fa-solid fa-xmark"></i> Từ Chối</button>
          <button class="btn btn-secondary" onclick="submitGateDecision('gate_1', 'CHANGES_REQUESTED', this)"><i class="fa-solid fa-pen"></i> Yêu Cầu Sửa</button>
          <button class="btn btn-success" onclick="submitGateDecision('gate_1', 'APPROVED', this)"><i class="fa-solid fa-signature"></i> Ký Duyệt Gate 1 (Fox)</button>
        `;
      }
    }
  } else if (stageId === 3) {
    const g2 = gates.gate_2 || { status: 'PENDING' };
    gateLabel.innerHTML = `<i class="fa-solid fa-shield-cat" style="color:var(--primary); font-size:1.1rem; margin-right:8px;"></i> <span><b>Gate 2 (Architecture Approval):</b> Trạng thái: <span class="badge ${g2.status === 'APPROVED' ? 'badge-success' : 'badge-warning'}">${g2.status}</span> | Hồ sơ: ${statusBadge}</span>`;
    if (g2.status === 'APPROVED') {
      gateActions.innerHTML = `
        <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-wand-magic-sparkles"></i> ⚡ Sinh Lại Kiến Trúc Bằng AI</button>
        <button class="btn btn-success" onclick="selectPhase(4)"><i class="fa-solid fa-arrow-right"></i> Chuyển Sang Giai Đoạn 04 (Planning)</button>
      `;
    } else {
      if (!isCompleted) {
        gateActions.innerHTML = `
          <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-wand-magic-sparkles"></i> ⚡ ${isNeedsRerun ? 'Sinh Lại' : 'Sinh'} Kiến Trúc Bằng AI</button>
          <button class="btn btn-secondary" disabled style="opacity:0.6; cursor:not-allowed;" title="Bạn cần thực thi sinh Kiến trúc trước khi ký duyệt Gate 2"><i class="fa-solid fa-lock"></i> Ký Duyệt Gate 2 (Cần Thực Thi Trước)</button>
        `;
      } else {
        gateActions.innerHTML = `
          <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-wand-magic-sparkles"></i> ⚡ Sinh Lại Kiến Trúc Bằng AI</button>
          <button class="btn btn-danger" style="background:#d13438; color:white; border:none;" onclick="submitGateDecision('gate_2', 'REJECTED', this)"><i class="fa-solid fa-xmark"></i> Từ Chối</button>
          <button class="btn btn-secondary" onclick="submitGateDecision('gate_2', 'CHANGES_REQUESTED', this)"><i class="fa-solid fa-pen"></i> Yêu Cầu Sửa</button>
          <button class="btn btn-success" onclick="submitGateDecision('gate_2', 'APPROVED', this)"><i class="fa-solid fa-signature"></i> Ký Duyệt Gate 2 (Fox)</button>
        `;
      }
    }
  } else if (stageId === 7) {
    const g3 = gates.gate_3 || { status: 'PENDING' };
    gateLabel.innerHTML = `<i class="fa-solid fa-rocket" style="color:var(--primary); font-size:1.1rem; margin-right:8px;"></i> <span><b>Gate 3 (Release Approval):</b> Trạng thái: <span class="badge ${g3.status === 'APPROVED' ? 'badge-success' : 'badge-warning'}">${g3.status}</span> | Hồ sơ: ${statusBadge}</span>`;
    if (g3.status === 'APPROVED') {
      gateActions.innerHTML = `
        <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-rotate"></i> ⚡ Đóng Gói Lại Release Artifact</button>
        <button class="btn btn-success" onclick="selectPhase(8)"><i class="fa-solid fa-cloud-arrow-up"></i> Chuyển Sang Giai Đoạn 08 (Deploy)</button>
      `;
    } else {
      if (!isCompleted) {
        gateActions.innerHTML = `
          <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-box"></i> ⚡ ${isNeedsRerun ? 'Đóng Gói Lại' : 'Đóng Gói'} Release Artifact</button>
          <button class="btn btn-secondary" disabled style="opacity:0.6; cursor:not-allowed;" title="Bạn cần thực thi đóng gói Release Artifact trước khi ký duyệt phát hành"><i class="fa-solid fa-lock"></i> Ký Duyệt Phát Hành (Cần Thực Thi Trước)</button>
        `;
      } else {
        gateActions.innerHTML = `
          <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-rotate"></i> ⚡ Đóng Gói Lại Release Artifact</button>
          <button class="btn btn-danger" style="background:#d13438; color:white; border:none;" onclick="submitGateDecision('gate_3', 'REJECTED', this)"><i class="fa-solid fa-xmark"></i> Từ Chối Phát Hành</button>
          <button class="btn btn-secondary" onclick="submitGateDecision('gate_3', 'CHANGES_REQUESTED', this)"><i class="fa-solid fa-rotate-left"></i> Yêu Cầu Sửa</button>
          <button class="btn btn-success" onclick="submitGateDecision('gate_3', 'APPROVED', this)"><i class="fa-solid fa-signature"></i> Ký Duyệt Phát Hành (Fox)</button>
        `;
      }
    }
  } else {
    const stInfo = STAGES[stageId - 1];
    gateLabel.innerHTML = `<i class="fa-solid fa-circle-check" style="color:var(--primary); font-size:1.1rem; margin-right:8px;"></i> <span><b>Giai đoạn ${stInfo.name}:</b> ${stInfo.desc} | Trạng thái: ${statusBadge}</span>`;
    if (stageId < currentStage) {
      gateActions.innerHTML = `
        <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-rotate"></i> ⚡ Thực Thi Lại ${stInfo.name}</button>
        <button class="btn btn-secondary" onclick="selectPhase(${currentStage})"><i class="fa-solid fa-arrow-right"></i> Về Giai Đoạn Hiện Tại (Stage 0${currentStage})</button>
      `;
    } else if (stageId === currentStage) {
      if (isCompleted) {
        gateActions.innerHTML = `
          <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-rotate"></i> ⚡ Thực Thi Lại ${stInfo.name}</button>
          ${stageId < 9 ? '<button class="btn btn-success" onclick="triggerAdvanceStage(this)"><i class="fa-solid fa-arrow-right"></i> Tiến Bước Kế Tiếp</button>' : ''}
        `;
      } else {
        gateActions.innerHTML = `
          <button class="btn btn-primary" onclick="triggerRunStage(this)"><i class="fa-solid fa-play"></i> Thực Thi ${stInfo.name}</button>
          <button class="btn btn-secondary" disabled style="opacity:0.6; cursor:not-allowed;" title="Bạn cần thực thi giai đoạn này trước khi chuyển sang bước kế tiếp"><i class="fa-solid fa-lock"></i> Tiến Bước Kế Tiếp (Cần Thực Thi)</button>
        `;
      }
    } else {
      gateActions.innerHTML = `
        <button class="btn btn-secondary" disabled style="opacity:0.6; cursor:not-allowed;" title="Chưa đến giai đoạn này, vui lòng hoàn tất các giai đoạn trước"><i class="fa-solid fa-lock"></i> Chưa mở khóa (Chờ Stage 0${currentStage})</button>
      `;
    }
  }
}

function renderAuditLog() {
  const at = document.getElementById('auditTimeline');
  if (!at) return;
  at.innerHTML = '';
  const logs = (currentProject && currentProject.audit_log) || [];
  logs.slice().reverse().forEach(l => {
    const item = document.createElement('div');
    item.className = 'audit-item';
    const hashBadge = l.entry_hash
      ? `<span class="badge" style="background:#eef2f7; color:#004578; font-family:monospace; font-size:0.72rem;" title="Prev: ${l.prev_hash || ''} -> Hash: ${l.entry_hash}"><i class="fa-solid fa-link"></i> ${l.entry_hash.slice(0, 10)}</span>`
      : '';
    item.innerHTML = `
      <span class="audit-time">${(l.timestamp || '').slice(11, 19)}</span>
      <span class="audit-actor">${l.actor}</span>
      <span class="audit-action">${l.action}</span>
      <span style="flex:1;">${l.details}</span>
      ${hashBadge}
    `;
    at.appendChild(item);
  });
}

async function verifyAuditChainUI(btn) {
  if (!currentProject) return;
  await withLoading(btn, "Đang Xác Thực...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/audit/verify`);
    const data = await res.json();
    if (data.valid) {
      showToast(
        "Chuỗi Kiểm Toán Toàn Vẹn (VALID)",
        `Đã xác thực ${data.entries_checked} bản ghi nối chuỗi SHA-256 trên SQLite WAL. Head Hash: ${data.head_hash.slice(0, 16)}...`,
        "success"
      );
    } else {
      showToast(
        "Cảnh Báo Toàn Vẹn Kiểm Toán!",
        `Phát hiện sai lệch mã băm tại bản ghi #${data.tampered_seq_id}!`,
        "warning"
      );
    }
  });
}

async function openWorkspaceModal() {
  if (!currentProject) return;
  let modal = document.getElementById('workspaceModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'workspaceModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card" style="width: 960px; max-width: 94vw; max-height: 86vh; display: flex; flex-direction: column; gap: 14px;">
        <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:10px;">
          <div>
            <h3 style="font-size:1.1rem; font-weight:600;"><i class="fa-solid fa-folder-tree" style="color:var(--primary);"></i> Isolated Git Workspace & Code Explorer</h3>
            <div id="wsPathLabel" style="font-size:0.78rem; color:var(--text-secondary); font-family:monospace; margin-top:2px;"></div>
          </div>
          <button class="btn btn-secondary" onclick="document.getElementById('workspaceModal').style.display='none'">Đóng</button>
        </div>
        <div class="ws-explorer-grid">
          <div class="ws-sidebar">
            <div>
              <div style="font-size:0.8rem; font-weight:700; color:var(--text-secondary); margin-bottom:6px;">FILES TRONG WORKSPACE</div>
              <div id="wsFileList" style="display:flex; flex-direction:column; gap:4px;"></div>
            </div>
            <div>
              <div style="font-size:0.8rem; font-weight:700; color:var(--text-secondary); margin-bottom:6px;">LỊCH SỬ GIT COMMIT</div>
              <div id="wsGitLog" style="display:flex; flex-direction:column; gap:6px; font-size:0.78rem;"></div>
            </div>
          </div>
          <div style="display:flex; flex-direction:column; overflow:hidden; background:#1e1e1e; color:#d4d4d4; border-radius:8px; padding:12px;">
            <div id="wsActiveFileHeader" style="font-size:0.8rem; font-family:monospace; color:#9cdcfe; border-bottom:1px solid #333; padding-bottom:8px; margin-bottom:8px;">Chọn một file bên trái để xem mã nguồn thực tế</div>
            <pre id="wsFileContent" style="flex:1; overflow:auto; font-family:'JetBrains Mono', monospace; font-size:0.82rem; line-height:1.5; margin:0; white-space:pre;"></pre>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
  }
  modal.style.display = 'flex';
  const res = await fetch(`/api/projects/${currentProject.id}/workspace`);
  const data = await res.json();
  document.getElementById('wsPathLabel').textContent = data.workspace_path || '';
  const fileListEl = document.getElementById('wsFileList');
  fileListEl.innerHTML = '';
  (data.files || []).forEach((f, idx) => {
    const btn = document.createElement('button');
    btn.className = 'btn btn-secondary';
    btn.style.cssText = 'justify-content:space-between; padding:6px 10px; font-size:0.8rem; font-family:monospace; text-align:left;';
    btn.innerHTML = `<span><i class="fa-regular fa-file-code" style="color:var(--primary); margin-right:6px;"></i>${f.path}</span><span style="color:var(--text-tertiary); font-size:0.72rem;">${f.size_bytes}B</span>`;
    btn.onclick = () => loadWorkspaceFile(f.path);
    fileListEl.appendChild(btn);
    if (idx === 0) loadWorkspaceFile(f.path);
  });
  const gitEl = document.getElementById('wsGitLog');
  gitEl.innerHTML = '';
  (data.git_log || []).forEach(c => {
    const row = document.createElement('div');
    row.style.cssText = 'padding:6px 8px; background:#f8f9fa; border-radius:6px; border:1px solid var(--border-subtle);';
    row.innerHTML = `<div style="font-family:monospace; font-weight:700; color:var(--primary);">#${c.hash} <span style="font-weight:400; color:var(--text-tertiary);">(${c.date})</span></div><div style="color:var(--text-main); margin-top:2px;">${c.message}</div>`;
    gitEl.appendChild(row);
  });
}

async function loadWorkspaceFile(relPath) {
  if (!currentProject) return;
  const res = await fetch(`/api/projects/${currentProject.id}/workspace/file?path=${encodeURIComponent(relPath)}`);
  if (!res.ok) return;
  const data = await res.json();
  document.getElementById('wsActiveFileHeader').textContent = `${data.path} (${data.size_bytes} bytes)`;
  document.getElementById('wsFileContent').textContent = data.content;
}

async function triggerGenerateAllBaseline(btn) {
  if (!currentProject) return;
  if (!confirm(`Bạn có muốn kích hoạt các AI Agents (Alice, Bob, Mike) tự động sinh toàn bộ hồ sơ (Stage 1 Intake -> Stage 2 PRD -> Stage 3 Kiến Trúc -> Stage 4 WBS) cho dự án "${currentProject.name}"?`)) return;
  await withLoading(btn, "AI đang tự động sinh tuần tự 4 giai đoạn hồ sơ (Stage 1-4)...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/generate-baseline`, { method: 'POST' });
    if (!res.ok) throw new Error("Lỗi sinh hồ sơ: " + (await res.text()));
    currentProject = await res.json();
    renderProject();
    alert("Đã hoàn tất sinh toàn bộ 4 giai đoạn hồ sơ bằng AI Engine!");
  });
}

async function triggerRunStage(btn) {
  if (!currentProject) return;
  await withLoading(btn, "Đang Thực Thi & Thẩm Định Giai Đoạn...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/stages/${selectedPhase}/run`, { method: 'POST' });
    if (!res.ok) throw new Error("Lỗi thực thi: " + (await res.text()));
    currentProject = await res.json();
    renderProject();
  });
}

async function triggerAdvanceStage(btn) {
  if (!currentProject) return;
  const currStageData = (currentProject.stages && currentProject.stages[String(selectedPhase)]) || {};
  if (currStageData.status !== 'COMPLETED' || currStageData.needs_execution) {
    alert("Không thể chuyển bước: Bạn cần thực thi hoàn tất giai đoạn này trước khi chuyển sang bước kế tiếp!");
    return;
  }
  await withLoading(btn, "Đang Chuyển Tiếp Bước Kế...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/stages/advance`, { method: 'POST' });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Không thể chuyển bước");
    }
    currentProject = await res.json();
    selectedPhase = (currentProject.workflow && currentProject.workflow.current_stage) || selectedPhase;
    renderProject();
  });
}

async function submitGateDecision(gateKey, decision, btn) {
  if (!currentProject) return;
  if (decision === 'APPROVED') {
    const gateStageMap = { gate_1: "2", gate_2: "3", gate_3: "7" };
    const targetStageId = gateStageMap[gateKey];
    const targetStageData = (currentProject.stages && currentProject.stages[targetStageId]) || {};
    if (targetStageData.status !== 'COMPLETED' || targetStageData.needs_execution) {
      alert("Không thể ký duyệt: Giai đoạn này chưa hoàn tất thực thi hoặc đang cần thực thi lại!");
      return;
    }
  }
  const { actor_name, actor_role } = getActiveActorInfo();
  const comment = prompt(
    `[${actor_name} - Vai trò: ${actor_role}] Nhập ghi chú cho quyết định ${decision} tại ${gateKey.toUpperCase()}:`,
    decision === 'APPROVED' ? `Đã thẩm định và ký duyệt theo thẩm quyền ${actor_role}.` : 'Yêu cầu điều chỉnh bổ sung.'
  );
  if (comment === null) return;

  let gate_pin = '2026';
  if (decision === 'APPROVED') {
    const inputPin = prompt(`🔐 Nhập mã PIN chữ ký số Gate Approval cho ${actor_name} (${actor_role}):`, '2026');
    if (inputPin === null) return;
    gate_pin = inputPin.trim();
  }

  await withLoading(btn, `Đang xử lý ${decision} (${actor_role})...`, async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/gates/${gateKey}/decision`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision, comment, actor_name, actor_role, gate_pin })
    });
    if (!res.ok) {
      let errMsg = await res.text();
      try { errMsg = JSON.parse(errMsg).detail || errMsg; } catch(e) {}
      throw new Error(errMsg);
    }
    currentProject = await res.json();
    selectedPhase = (currentProject.workflow && currentProject.workflow.current_stage) || selectedPhase;
    renderProject();
  });
}

async function resetCircuitBreaker(btn) {
  if (!currentProject) return;
  await withLoading(btn, "Đang Reset...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/circuit-breaker/reset`, { method: 'POST' });
    currentProject = await res.json();
    renderProject();
  });
}
