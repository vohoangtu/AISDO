// AISDO Universal UI Prototype Modal (Stage 02 PRD Verification & Open-Design Bridge)

let prototypeDeviceMode = 'desktop';
let isInspectorOpen = false;
let isVisualInspectActive = false;
let selectedElementInfo = null;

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
  const projectId = currentProject.id;
  const projectName = currentProject.name;

  try {
    const response = await fetch(`/api/projects/${encodeURIComponent(projectId)}/prototype/ensure`, { method: 'POST' });
    if (!response.ok) throw new Error(await response.text());
  } catch (err) {
    showToast('Prototype', `Không thể chuẩn bị bản mẫu: ${err.message}`, 'error');
    return;
  }
  if (!currentProject || currentProject.id !== projectId) return;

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
    <div class="modal-card" style="width: 98vw; max-width: 1560px; height: 94vh; display: flex; flex-direction: column; gap: 10px; padding: 14px 18px; position: relative;">
      <!-- MODAL HEADER -->
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:8px;">
        <div style="display:flex; align-items:center; gap:10px;">
          <div style="width:34px; height:34px; border-radius:10px; background:linear-gradient(135deg, #2563eb, #6366f1); display:flex; align-items:center; justify-content:center; color:white; font-size:1rem; box-shadow:0 4px 12px rgba(37,99,235,0.3);">
            <i class="fa-solid fa-cube"></i>
          </div>
          <div>
            <div style="font-size:1.05rem; font-weight:700; color:var(--text-primary); display:flex; align-items:center; gap:8px;">
              Bản Mẫu Giao Diện Tương Tác Độc Lập (Standalone UI Prototype)
              <span class="badge" style="background:#f59e0b20; color:#d97706; border:1px solid #f59e0b40; font-size:0.7rem;">Bước 02: PRD Verification & Open-Design</span>
            </div>
            <div style="font-size:0.76rem; color:var(--text-secondary);">
              Dự án: <b>${escapeHtml(projectName)}</b> &bull; Tuân thủ quy chuẩn <code>DESIGN.md</code>, hỗ trợ Visual Inspect & tinh chỉnh phản hồi trực quan.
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

          <!-- Open-Design Visual Refine Feature -->
          <button id="btnInspectVisual" class="btn btn-secondary btn-sm" onclick="toggleVisualInspect()" style="border-color:#38bdf850; color:#38bdf8;" title="Bật/Tắt chế độ Visual Inspect chọn phần tử để AI tinh chỉnh trực quan (Open-Design Pattern)"><i class="fa-solid fa-crosshairs"></i> Visual Inspect</button>
          <button class="btn btn-secondary btn-sm" onclick="scaffoldReactApp(this)" style="border-color:#3b82f640; color:#60a5fa;" title="Tạo trọn vẹn dự án mã nguồn React (Vite) trong workspace/frontend"><i class="fa-brands fa-react"></i> Xuất Mã Nguồn React</button>
          <button id="btnToggleInspector" class="btn btn-secondary btn-sm" onclick="toggleBddInspector()" title="Bật/Tắt khung đối soát PRD & Invariants"><i class="fa-solid fa-list-check"></i> Đối Soát PRD</button>
          <button class="btn btn-secondary btn-sm" onclick="regeneratePrototype(this)" title="Sinh lại bản mẫu từ PRD"><i class="fa-solid fa-arrows-rotate"></i> Sinh Lại</button>
          <button class="btn btn-secondary btn-sm" onclick="window.open('/api/projects/' + encodeURIComponent(currentProject.id) + '/prototype', '_blank', 'noopener')" title="Mở trong tab riêng"><i class="fa-solid fa-up-right-from-square"></i> Tab Mới</button>
          <button class="btn btn-secondary btn-sm" onclick="closePrototypeModal()">Đóng</button>
        </div>
      </div>

      <!-- MAIN WORKSPACE: IFRAME + COLLAPSIBLE INSPECTOR -->
      <div style="flex:1; display:flex; gap:10px; min-height:0; overflow:hidden; position:relative;">
        <!-- IFRAME CONTAINER (CLEAN PRODUCT UI) -->
        <div id="protoWrapper" style="flex:1; display:flex; justify-content:center; align-items:center; background:#070b14; border-radius:10px; overflow:hidden; position:relative; border:1px solid #1e293b;">
          <div id="protoDeviceFrame" style="width:100%; height:100%; transition:all 0.25s ease; display:flex;">
          <iframe id="prototypeIframe" sandbox="allow-scripts" src="/api/projects/${encodeURIComponent(projectId)}/prototype?t=${Date.now()}" style="width:100%; height:100%; border:none; background:#070b14;" allow="fullscreen"></iframe>
          </div>

          <!-- FLOATING VISUAL REFINEMENT POPUP (OPEN-DESIGN CLICK-TO-REFINE) -->
          <div id="visualFeedbackBox" style="display:none; position:absolute; bottom:16px; left:50%; transform:translateX(-50%); width:92%; max-width:620px; background:#0f172a; border:2px solid #38bdf8; border-radius:14px; box-shadow:0 16px 36px rgba(0,0,0,0.85); z-index:100; padding:14px 18px; color:white;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
              <div style="display:flex; align-items:center; gap:8px;">
                <span class="badge" style="background:#0284c720; color:#38bdf8; border:1px solid #0284c750; font-size:0.75rem; font-family:monospace;" id="vfSelector">button.px-3</span>
                <span style="font-size:0.75rem; color:#94a3b8; max-width:320px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" id="vfPreview">"Thêm Mới"</span>
              </div>
              <button onclick="closeVisualFeedbackBox()" class="btn btn-sm" style="background:transparent; border:none; color:#94a3b8; font-size:0.85rem;"><i class="fa-solid fa-xmark"></i></button>
            </div>
            <div style="display:flex; gap:8px;">
              <input id="vfFeedbackInput" type="text" placeholder="Góp ý chỉnh sửa cho phần tử này (ví dụ: đổi màu cam, thêm cột, căn lề trái)..." style="flex:1; background:#020617; border:1px solid #334155; border-radius:8px; padding:8px 12px; font-size:0.8rem; color:white; outline:none;" onkeydown="if(event.key==='Enter') submitVisualRefinement()">
              <button id="vfSubmitBtn" onclick="submitVisualRefinement()" class="btn btn-sm" style="background:#0284c7; color:white; font-weight:600; padding:8px 14px; border:none; border-radius:8px; font-size:0.8rem; white-space:nowrap;">
                <i class="fa-solid fa-wand-magic-sparkles"></i> AI Tinh Chỉnh
              </button>
            </div>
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
  setupHostBridgeListener();
}

function closePrototypeModal() {
  const modal = document.getElementById('prototypeModal');
  if (modal) modal.style.display = 'none';
  if (isVisualInspectActive) toggleVisualInspect();
}

// =========================================================================
// OPEN-DESIGN HOST BRIDGE INTEGRATION
// =========================================================================

function setupHostBridgeListener() {
  window.removeEventListener('message', handleHostBridgeMessage);
  window.addEventListener('message', handleHostBridgeMessage);
}

function handleHostBridgeMessage(event) {
  const iframe = document.getElementById('prototypeIframe');
  if (!iframe || event.source !== iframe.contentWindow || event.origin !== 'null') return;
  const data = event.data;
  if (!data || typeof data !== 'object') return;

  if (data.type === 'AISDO_SPEC_DATA') {
    if (data.spec && Array.isArray(data.spec.stories) && Array.isArray(data.spec.invariants)) {
      renderInspectorPanel(data.spec);
    }
    return;
  }

  if (data.type === 'AISDO_ELEMENT_SELECTED' && typeof data.selector === 'string' && typeof data.preview === 'string') {
    selectedElementInfo = {
      selector: data.selector.slice(0, 300),
      tag: typeof data.tag === 'string' ? data.tag.slice(0, 40) : '',
      preview: data.preview.slice(0, 200)
    };
    const box = document.getElementById('visualFeedbackBox');
    const selEl = document.getElementById('vfSelector');
    const prevEl = document.getElementById('vfPreview');
    const inputEl = document.getElementById('vfFeedbackInput');

    if (box && selEl && prevEl) {
      selEl.innerText = data.selector || data.tag;
      prevEl.innerText = data.preview ? `"${data.preview}"` : '';
      box.style.display = 'block';
      if (inputEl) {
        inputEl.value = '';
        inputEl.focus();
      }
    }
  }
}

function toggleVisualInspect() {
  isVisualInspectActive = !isVisualInspectActive;
  const btn = document.getElementById('btnInspectVisual');
  const iframe = document.getElementById('prototypeIframe');

  if (btn) {
    if (isVisualInspectActive) {
      btn.style.background = '#0284c7';
      btn.style.color = '#ffffff';
      btn.innerHTML = '<i class="fa-solid fa-crosshairs fa-spin"></i> Đang Inspect (Click phần tử)';
      if (typeof showToast === 'function') {
        showToast("Chế độ Visual Inspect: Hãy click vào bất kỳ thành phần nào trên trang để góp ý sửa.");
      }
    } else {
      btn.style.background = '';
      btn.style.color = '#38bdf8';
      btn.innerHTML = '<i class="fa-solid fa-crosshairs"></i> Visual Inspect';
      closeVisualFeedbackBox();
    }
  }

  if (iframe && iframe.contentWindow) {
    iframe.contentWindow.postMessage({
      type: 'AISDO_TOGGLE_INSPECT',
      enabled: isVisualInspectActive
    }, '*');
  }
}

function closeVisualFeedbackBox() {
  const box = document.getElementById('visualFeedbackBox');
  if (box) box.style.display = 'none';
}

async function submitVisualRefinement() {
  if (!currentProject || !selectedElementInfo) return;
  const inputEl = document.getElementById('vfFeedbackInput');
  const btn = document.getElementById('vfSubmitBtn');
  const feedback = inputEl ? inputEl.value.trim() : '';

  if (!feedback) {
    alert("Vui lòng nhập góp ý chỉnh sửa cho phần tử này!");
    return;
  }

  const promptText = `Chỉnh sửa phần tử [${selectedElementInfo.selector}] (Nội dung: "${selectedElementInfo.preview}"): ${feedback}`;
  const oldText = btn ? btn.innerHTML : '';
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang chỉnh sửa...';
  }

  try {
    const res = await fetch(`/api/projects/${currentProject.id}/prototype/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ custom_feedback: promptText })
    });
    if (!res.ok) throw new Error(await res.text());

    const iframe = document.getElementById('prototypeIframe');
    if (iframe) {
      iframe.src = `/api/projects/${encodeURIComponent(currentProject.id)}/prototype?t=${Date.now()}`;
    }
    closeVisualFeedbackBox();
    if (isVisualInspectActive) toggleVisualInspect();

    if (typeof showToast === 'function') {
      showToast("Đã tinh chỉnh thành công theo góp ý trực quan!");
    }
  } catch (err) {
    alert("Lỗi khi AI tinh chỉnh: " + err.message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = oldText;
    }
  }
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
  if (!iframe || !iframe.contentWindow) return;

  iframe.contentWindow.postMessage({
    type: 'AISDO_SET_STATE',
    state: state
  }, '*');

  if (typeof showToast === 'function') {
    showToast("Đang mô phỏng trạng thái giao diện: " + state.toUpperCase());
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
      iframe.src = `/api/projects/${encodeURIComponent(currentProject.id)}/prototype?t=${Date.now()}`;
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
