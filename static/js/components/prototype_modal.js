// AISDO Interactive UI Prototype Modal (Stage 02 PRD Verification)

let prototypeDeviceMode = 'desktop';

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
    <div class="modal-card" style="width: 96vw; max-width: 1400px; height: 92vh; display: flex; flex-direction: column; gap: 10px; padding: 14px 18px;">
      <!-- MODAL HEADER -->
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:8px;">
        <div style="display:flex; align-items:center; gap:10px;">
          <div style="width:32px; height:32px; border-radius:8px; background:linear-gradient(135deg, #2563eb, #6366f1); display:flex; align-items:center; justify-content:center; color:white; font-size:0.9rem;">
            <i class="fa-solid fa-desktop"></i>
          </div>
          <div>
            <div style="font-size:1.05rem; font-weight:700; color:var(--text-primary); display:flex; align-items:center; gap:8px;">
              Bản Mẫu Giao Diện Tương Tác (Interactive UI Prototype)
              <span class="badge" style="background:#f59e0b20; color:#d97706; border:1px solid #f59e0b40; font-size:0.7rem;">Bước 02: PRD Verification</span>
            </div>
            <div style="font-size:0.76rem; color:var(--text-secondary);">
              Dự án: <b>${escapeHtml(currentProject.name)}</b> &bull; Mô phỏng BDD User Stories & 4 trạng thái giao diện để nghiệm thu trước khi Ký Duyệt Gate 1.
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

          <button class="btn btn-secondary btn-sm" onclick="regeneratePrototype(this)" title="Sinh lại bản mẫu từ PRD"><i class="fa-solid fa-arrows-rotate"></i> Sinh Lại</button>
          <button class="btn btn-secondary btn-sm" onclick="window.open('/api/projects/' + currentProject.id + '/prototype', '_blank')" title="Mở trong tab riêng"><i class="fa-solid fa-up-right-from-square"></i> Tab Mới</button>
          <button class="btn btn-secondary btn-sm" onclick="closePrototypeModal()">Đóng</button>
        </div>
      </div>

      <!-- IFRAME CONTAINER (SIMULATING SCREEN SIZES) -->
      <div id="protoWrapper" style="flex:1; display:flex; justify-content:center; align-items:center; background:#070b14; border-radius:10px; overflow:hidden; position:relative; border:1px solid #1e293b;">
        <div id="protoDeviceFrame" style="width:100%; height:100%; transition:all 0.25s ease; display:flex;">
          <iframe id="prototypeIframe" src="/api/projects/${currentProject.id}/prototype?t=${Date.now()}" style="width:100%; height:100%; border:none; background:#090d16;" allow="fullscreen"></iframe>
        </div>
      </div>

      <!-- FOOTER & GATE 1 ACCEPTANCE ACTION -->
      <div style="display:flex; justify-content:space-between; align-items:center; border-top:1px solid var(--border-subtle); padding-top:8px;">
        <div style="font-size:0.76rem; color:var(--text-secondary); display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-circle-info" style="color:var(--primary);"></i>
          <span><b>Shift-Left Validation:</b> Đánh giá trải nghiệm người dùng, form nhập liệu và các ràng buộc bất biến (Invariants) trực quan trước khi Bob vẽ kiến trúc & Alex viết code.</span>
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
}

function closePrototypeModal() {
  const modal = document.getElementById('prototypeModal');
  if (modal) modal.style.display = 'none';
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
      showToast("Đã sinh lại Interactive UI Prototype thành công!");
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
