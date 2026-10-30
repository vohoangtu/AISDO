// AISDO Universal UI Prototype Modal (Stage 02 PRD Verification)

let prototypeDeviceMode = 'desktop';
let isInspectorOpen = false;

function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

async function openPrototypeModal() {
  if (!currentProject) {
    alert("Vui lòng chọn một dự án!");
    return;
  }

  let modal = document.getElementById('prototypeModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'prototypeModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }

  const g1 = (currentProject.workflow && currentProject.workflow.gates && currentProject.workflow.gates.gate_1) || { status: 'PENDING' };
  const isApproved = g1.status === 'APPROVED';

  modal.innerHTML = `
    <div class="modal-card" style="width: 98vw; max-width: 1560px; height: 94vh; display: flex; flex-direction: column; gap: 10px; padding: 14px 18px;">
      <!-- MODAL HEADER -->
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:8px;">
        <div style="display:flex; align-items:center; gap:10px;">
          <div style="width:34px; height:34px; border-radius:10px; background:linear-gradient(135deg, #2563eb, #6366f1); display:flex; align-items:center; justify-content:center; color:white; font-size:1rem; box-shadow:0 4px 12px rgba(37,99,235,0.3);">
            <i class="fa-solid fa-cube"></i>
          </div>
          <div>
            <div style="font-size:1.05rem; font-weight:700; color:var(--text-primary); display:flex; align-items:center; gap:8px;">
              Bản Mẫu Giao Diện Tương Tác Độc Lập (Standalone UI Prototype)
              <span class="badge" style="background:#f59e0b20; color:#d97706; border:1px solid #f59e0b40; font-size:0.7rem;">Bước 02: PRD Verification</span>
            </div>
            <div style="font-size:0.76rem; color:var(--text-secondary);">
              Dự án: <b>${escapeHtml(currentProject.name)}</b> &bull; Ứng dụng web độc lập, không gắn nhãn BDD vào giao diện sản phẩm.
            </div>
          </div>
        </div>

        <!-- CONTROLS: DEVICE SWITCHER & ACTIONS -->
        <div style="display:flex; align-items:center; gap:8px;">
          <!-- Device Switcher -->
          <div style="display:flex; background:var(--bg-tertiary); border:1px solid var(--border-subtle); border-radius:8px; padding:2px;">
            <button id="proto-dev-desktop" onclick="setPrototypeDevice('desktop')" class="btn btn-sm" style="background:var(--primary); color:white; border:none; padding:4px 8px; font-size:0.75rem;" title="Desktop Full"><i class="fa-solid fa-desktop"></i> Desktop</button>
            <button id="proto-dev-tablet" onclick="setPrototypeDevice('tablet')" class="btn btn-sm" style="background:transparent; color:var(--text-secondary); border:none; padding:4px 8px; font-size:0.75rem;" title="Tablet (768px)"><i class="fa-solid fa-tablet-screen-button"></i> Tablet</button>
            <button id="proto-dev-mobile" onclick="setPrototypeDevice('mobile')" class="btn btn-sm" style="background:transparent; color:var(--text-secondary); border:none; padding:4px 8px; font-size:0.75rem;" title="Mobile (390px)"><i class="fa-solid fa-mobile-screen-button"></i> Mobile</button>
          </div>

          <button class="btn btn-secondary btn-sm" onclick="scaffoldReactApp(this)" style="border-color:#3b82f640; color:#60a5fa;" title="Tạo trọn vẹn dự án mã nguồn React (Vite) trong workspace/frontend"><i class="fa-brands fa-react"></i> Xuất Mã Nguồn React</button>
          <button id="btnToggleInspector" class="btn btn-secondary btn-sm" onclick="toggleBddInspector()" title="Bật/Tắt khung đối soát PRD & Invariants"><i class="fa-solid fa-list-check"></i> Đối Soát PRD</button>
          <button class="btn btn-secondary btn-sm" onclick="regeneratePrototype(this)" title="Sinh lại bản mẫu từ PRD"><i class="fa-solid fa-arrows-rotate"></i> Sinh Lại</button>
          <button class="btn btn-secondary btn-sm" onclick="window.open('/api/projects/' + currentProject.id + '/prototype', '_blank')" title="Mở trong tab riêng"><i class="fa-solid fa-up-right-from-square"></i> Tab Mới</button>
          <button class="btn btn-secondary btn-sm" onclick="closePrototypeModal()">Đóng</button>
        </div>
      </div>

      <!-- MAIN WORKSPACE: IFRAME + COLLAPSIBLE INSPECTOR -->
      <div style="flex:1; display:flex; gap:10px; min-height:0; overflow:hidden;">
        <!-- IFRAME CONTAINER (CLEAN PRODUCT UI) -->
        <div id="protoWrapper" style="flex:1; display:flex; justify-content:center; align-items:center; background:#070b14; border-radius:10px; overflow:hidden; position:relative; border:1px solid #1e293b;">
          <div id="protoDeviceFrame" style="width:100%; height:100%; transition:all 0.25s ease; display:flex;">
            <iframe id="prototypeIframe" src="/api/projects/${currentProject.id}/prototype?t=${Date.now()}" style="width:100%; height:100%; border:none; background:#070b14;" allow="fullscreen"></iframe>
          </div>
        </div>

        <!-- EXTERNAL BDD INSPECTOR DRAWER (OFF-DOM FROM THE PRODUCT) -->
        <div id="bddInspectorDrawer" style="display:none; width:360px; background:var(--bg-secondary); border:1px solid var(--border-subtle); border-radius:10px; flex-direction:column; overflow:hidden; animation:fadeIn 0.2s ease;">
          <div style="padding:10px 14px; border-bottom:1px solid var(--border-subtle); background:var(--bg-tertiary); display:flex; justify-content:space-between; align-items:center;">
            <div style="font-weight:700; font-size:0.85rem; color:var(--text-primary); display:flex; align-items:center; gap:6px;">
              <i class="fa-solid fa-clipboard-check" style="color:var(--primary);"></i> Đối Soát Nghiệp Vụ PRD
            </div>
            <button onclick="toggleBddInspector()" class="btn btn-sm" style="padding:2px 6px; font-size:0.75rem; background:transparent; border:none; color:var(--text-secondary);"><i class="fa-solid fa-xmark"></i></button>
          </div>

          <!-- Simulation Triggers for Reviewer -->
          <div style="padding:10px 12px; border-bottom:1px solid var(--border-subtle); background:#0f172a50;">
            <div style="font-size:0.72rem; color:var(--text-secondary); margin-bottom:6px; font-weight:600;">MÔ PHỎNG 4 TRẠNG THÁI GIAO DIỆN (BDD):</div>
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:6px;">
              <button onclick="setIframeSimulationState('success')" class="btn btn-sm" style="background:#10b98120; color:#34d399; border:1px solid #10b98140; font-size:0.72rem; padding:4px;"><i class="fa-solid fa-circle-check"></i> Thành Công</button>
              <button onclick="setIframeSimulationState('loading')" class="btn btn-sm" style="background:#3b82f620; color:#60a5fa; border:1px solid #3b82f640; font-size:0.72rem; padding:4px;"><i class="fa-solid fa-spinner fa-spin"></i> Đang Tải</button>
              <button onclick="setIframeSimulationState('empty')" class="btn btn-sm" style="background:#f59e0b20; color:#fbbf24; border:1px solid #f59e0b40; font-size:0.72rem; padding:4px;"><i class="fa-solid fa-folder-open"></i> Dữ Liệu Rỗng</button>
              <button onclick="setIframeSimulationState('error')" class="btn btn-sm" style="background:#ef444420; color:#f87171; border:1px solid #ef444440; font-size:0.72rem; padding:4px;"><i class="fa-solid fa-triangle-exclamation"></i> Báo Lỗi</button>
            </div>
          </div>

          <!-- Tab Content (Stories & Invariants) -->
          <div id="inspectorContent" style="flex:1; overflow-y:auto; padding:12px; font-size:0.75rem; display:flex; flex-direction:column; gap:10px;">
            <div style="text-align:center; color:var(--text-secondary); padding:20px 0;">
              <i class="fa-solid fa-circle-notch fa-spin"></i> Đang đọc đặc tả từ PRD...
            </div>
          </div>
        </div>
      </div>

      <!-- FOOTER & GATE 1 ACCEPTANCE ACTION -->
      <div style="display:flex; justify-content:space-between; align-items:center; border-top:1px solid var(--border-subtle); padding-top:8px;">
        <div style="font-size:0.76rem; color:var(--text-secondary); display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-circle-info" style="color:var(--primary);"></i>
          <span><b>Shift-Left Validation:</b> Xem trước giao diện người dùng độc lập để đối soát các kịch bản nghiệp vụ trước khi Bob thiết kế kiến trúc và Alex viết code.</span>
        </div>

        <div style="display:flex; align-items:center; gap:10px;">
          ${!isApproved ? `
            <button class="btn btn-success" style="background:#107c41; color:white; font-weight:600; font-size:0.85rem;" onclick="acceptUiAndSignGate1(this)">
              <i class="fa-solid fa-signature"></i> Đã Nghiệm Thu UI & Ký Duyệt Gate 1 (Fox)
            </button>
          ` : `
            <span class="badge badge-success" style="font-size:0.8rem; padding:6px 12px;"><i class="fa-solid fa-check"></i> Gate 1 Đã Phê Duyệt</span>
          `}
        </div>
      </div>
    </div>
  `;

  modal.style.display = 'flex';
  setPrototypeDevice('desktop');
  loadInspectorData();
}

function closePrototypeModal() {
  const modal = document.getElementById('prototypeModal');
  if (modal) modal.style.display = 'none';
}

function toggleBddInspector() {
  isInspectorOpen = !isInspectorOpen;
  const drawer = document.getElementById('bddInspectorDrawer');
  const btn = document.getElementById('btnToggleInspector');
  if (drawer) {
    drawer.style.display = isInspectorOpen ? 'flex' : 'none';
  }
  if (btn) {
    btn.style.background = isInspectorOpen ? 'var(--primary)' : '';
    btn.style.color = isInspectorOpen ? 'white' : '';
  }
}

function loadInspectorData() {
  const iframe = document.getElementById('prototypeIframe');
  if (!iframe) return;

  iframe.onload = () => {
    try {
      const doc = iframe.contentDocument || iframe.contentWindow.document;
      const specScript = doc.getElementById('spec-data');
      if (specScript) {
        const spec = JSON.parse(specScript.textContent);
        renderInspectorPanel(spec);
      }
    } catch (e) {
      console.warn("Could not read iframe spec data directly:", e);
    }
  };
}

function renderInspectorPanel(spec) {
  const container = document.getElementById('inspectorContent');
  if (!container || !spec) return;

  const storiesHtml = (spec.stories || []).map(s => `
    <div style="padding:8px; border-radius:6px; background:var(--bg-tertiary); border:1px solid var(--border-subtle); margin-bottom:8px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
        <span style="font-weight:700; color:#60a5fa; font-family:monospace;">${escapeHtml(s.id)}</span>
        <span style="font-size:0.68rem; color:var(--text-secondary);">${escapeHtml(s.persona)}</span>
      </div>
      <div style="font-weight:600; color:var(--text-primary); margin-bottom:4px;">${escapeHtml(s.title)}</div>
      <div style="color:var(--text-secondary); font-size:0.7rem; line-height:1.4;">${escapeHtml(s.intent)}</div>
    </div>
  `).join('');

  const invsHtml = (spec.invariants || []).map(inv => `
    <div style="padding:8px; border-radius:6px; background:#581c8720; border:1px solid #7e22ce40; margin-bottom:8px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
        <span style="font-weight:700; color:#c084fc; font-family:monospace;">${escapeHtml(inv.id)}</span>
        <span style="font-size:0.68rem; color:#d8b4fe;">${escapeHtml(inv.name || 'Bất Biến')}</span>
      </div>
      <div style="color:var(--text-primary); font-size:0.7rem; line-height:1.4; margin-bottom:4px;">${escapeHtml(inv.rule)}</div>
      <div style="font-size:0.66rem; color:#fbbf24; background:#451a0340; padding:2px 4px; border-radius:4px;">Cưỡng chế: ${escapeHtml(inv.enforcement || 'Database Constraint')}</div>
    </div>
  `).join('');

  container.innerHTML = `
    <div>
      <div style="font-weight:700; font-size:0.76rem; color:var(--text-primary); margin-bottom:6px; display:flex; align-items:center; gap:6px;">
        <i class="fa-solid fa-book-bookmark" style="color:#60a5fa;"></i> User Stories (${(spec.stories || []).length})
      </div>
      ${storiesHtml || '<div style="color:var(--text-secondary);">Chưa có stories</div>'}
    </div>
    <div style="margin-top:10px;">
      <div style="font-weight:700; font-size:0.76rem; color:var(--text-primary); margin-bottom:6px; display:flex; align-items:center; gap:6px;">
        <i class="fa-solid fa-shield-halved" style="color:#c084fc;"></i> Invariants (${(spec.invariants || []).length})
      </div>
      ${invsHtml || '<div style="color:var(--text-secondary);">Chưa có invariants</div>'}
    </div>
  `;
}

function setIframeSimulationState(state) {
  const iframe = document.getElementById('prototypeIframe');
  if (!iframe) return;

  try {
    const doc = iframe.contentDocument || iframe.contentWindow.document;
    doc.querySelectorAll('.state-loading').forEach(el => el.classList.toggle('hidden', state !== 'loading'));
    doc.querySelectorAll('.state-empty').forEach(el => el.classList.toggle('hidden', state !== 'empty'));
    doc.querySelectorAll('.state-error').forEach(el => el.classList.toggle('hidden', state !== 'error'));
    doc.querySelectorAll('.state-success').forEach(el => el.classList.toggle('hidden', state !== 'success'));

    if (typeof showToast === 'function') {
      showToast("Đang mô phỏng trạng thái giao diện: " + state.toUpperCase());
    }
  } catch (e) {
    console.warn("Could not set simulation state inside iframe:", e);
  }
}

function setPrototypeDevice(device) {
  prototypeDeviceMode = device;
  const frame = document.getElementById('protoDeviceFrame');
  const btnDesktop = document.getElementById('proto-dev-desktop');
  const btnTablet = document.getElementById('proto-dev-tablet');
  const btnMobile = document.getElementById('proto-dev-mobile');

  if (!frame) return;

  [btnDesktop, btnTablet, btnMobile].forEach(b => {
    if (b) {
      b.style.background = 'transparent';
      b.style.color = 'var(--text-secondary)';
    }
  });

  if (device === 'mobile') {
    frame.style.width = '390px';
    frame.style.height = '844px';
    frame.style.maxHeight = '98%';
    frame.style.boxShadow = '0 0 25px rgba(0,0,0,0.7)';
    frame.style.borderRadius = '24px';
    frame.style.border = '8px solid #1e293b';
    if (btnMobile) {
      btnMobile.style.background = 'var(--primary)';
      btnMobile.style.color = 'white';
    }
  } else if (device === 'tablet') {
    frame.style.width = '768px';
    frame.style.height = '100%';
    frame.style.boxShadow = '0 0 20px rgba(0,0,0,0.5)';
    frame.style.borderRadius = '16px';
    frame.style.border = '4px solid #1e293b';
    if (btnTablet) {
      btnTablet.style.background = 'var(--primary)';
      btnTablet.style.color = 'white';
    }
  } else {
    frame.style.width = '100%';
    frame.style.height = '100%';
    frame.style.boxShadow = 'none';
    frame.style.borderRadius = '0';
    frame.style.border = 'none';
    if (btnDesktop) {
      btnDesktop.style.background = 'var(--primary)';
      btnDesktop.style.color = 'white';
    }
  }
}

async function scaffoldReactApp(btn) {
  if (!currentProject) return;
  const oldText = btn ? btn.innerHTML : '';
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang khởi tạo...';
  }

  try {
    const res = await fetch(`/api/projects/${currentProject.id}/prototype/scaffold-react`, { method: 'POST' });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    alert(`🎉 ĐÃ KHỞI TẠO MÃ NGUỒN REACT (VITE) THÀNH CÔNG!\n\nThư mục: ${data.frontend_dir}\n\nCách chạy thử:\n1. cd ${data.frontend_dir}\n2. npm install\n3. npm run dev\n\nỨng dụng React đã sẵn sàng cho giai đoạn phát triển tiếp theo.`);
    if (typeof showToast === 'function') {
      showToast("Đã khởi tạo dự án React (Vite + Tailwind) trong workspace!");
    }
  } catch (err) {
    alert("Lỗi khi khởi tạo dự án React: " + err.message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = oldText;
    }
  }
}

async function regeneratePrototype(btn) {
  if (!currentProject) return;
  const oldText = btn ? btn.innerHTML : '';
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang sinh...';
  }

  try {
    const res = await fetch(`/api/projects/${currentProject.id}/prototype/generate`, { method: 'POST' });
    if (!res.ok) throw new Error(await res.text());
    const iframe = document.getElementById('prototypeIframe');
    if (iframe) {
      iframe.src = `/api/projects/${currentProject.id}/prototype?t=${Date.now()}`;
    }
    if (typeof showToast === 'function') {
      showToast("Đã sinh lại Standalone UI Prototype thành công!");
    }
  } catch (err) {
    alert("Lỗi khi sinh lại Prototype: " + err.message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = oldText;
    }
  }
}

async function acceptUiAndSignGate1(btn) {
  closePrototypeModal();
  if (typeof submitGateDecision === 'function') {
    await submitGateDecision('gate_1', 'APPROVED', btn);
  }
}
