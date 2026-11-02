// AISDO Persistent Agent Seats & OpenRig Pods Modal

let _currentTmuxSession = '';
let _tmuxPollInterval = null;

function escapeTmuxHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

async function openTmuxSeatsModal() {
  let modal = document.getElementById('tmuxSeatsModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'tmuxSeatsModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }

  const projId = (typeof currentProject !== 'undefined' && currentProject) ? currentProject.id : '';

  modal.innerHTML = `
    <div class="modal-card" style="width: 1040px; max-width: 95vw; max-height: 88vh; display: flex; flex-direction: column; gap: 12px;">
      <!-- Header -->
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:10px;">
        <div style="font-size:1.15rem; font-weight:700; color:var(--primary); display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-terminal" style="color:#107c41;"></i>
          <span>Điều Phối Phiên Agent Thường Trực (Persistent Tmux Seats & OpenRig Pods)</span>
        </div>
        <div style="display:flex; gap:8px;">
          <button class="btn btn-secondary" style="font-size:0.8rem;" onclick="exportOpenRigSpecUI()">
            <i class="fa-solid fa-file-code" style="color:#0078d4;"></i> Xuất rig.yaml (OpenRig)
          </button>
          <button class="btn btn-secondary" style="font-size:0.8rem;" onclick="snapshotTmuxSeatsUI(this)">
            <i class="fa-solid fa-camera" style="color:#8764b8;"></i> Chụp Snapshot
          </button>
          <button class="btn btn-secondary" onclick="closeTmuxModal()">Đóng</button>
        </div>
      </div>

      <!-- Info Banner -->
      <div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:8px; padding:8px 12px; font-size:0.82rem; color:#166534; display:flex; justify-content:space-between; align-items:center;">
        <div>
          <i class="fa-solid fa-circle-check" style="margin-right:6px;"></i>
          <b>Hạ Tầng Multiplexer Bền Bỉ (OpenRig Architecture):</b> Mỗi Agent sở hữu một Session Tmux riêng biệt chạy nền. Tiến trình mã nguồn không bao giờ bị gián đoạn khi tắt trình duyệt hay rớt kết nối. Bạn có thể mở Terminal ngoài gõ <code>tmux attach -t &lt;session&gt;</code> để tương tác trực tiếp.
        </div>
        <button class="btn btn-secondary" style="background:#fff; font-size:0.75rem; padding:3px 10px;" onclick="refreshTmuxSeatsUI()">
          <i class="fa-solid fa-rotate"></i> Làm mới
        </button>
      </div>

      <!-- Main Layout: 2 Columns (Left: Seats Matrix, Right: Live Terminal Viewer) -->
      <div style="display:flex; gap:14px; flex:1; min-height:420px; overflow:hidden;">
        <!-- Left: Seats List -->
        <div style="width:380px; display:flex; flex-direction:column; gap:8px; overflow-y:auto; padding-right:4px;" id="tmuxSeatsList">
          <div style="text-align:center; padding:30px; color:var(--text-secondary);">Đang nạp trạng thái seats...</div>
        </div>

        <!-- Right: Terminal Output Pane -->
        <div style="flex:1; display:flex; flex-direction:column; background:#1e1e1e; border-radius:8px; border:1px solid #333; overflow:hidden;">
          <div style="display:flex; justify-content:space-between; align-items:center; background:#2d2d2d; padding:6px 12px; border-bottom:1px solid #404040;">
            <div style="font-family:'JetBrains Mono', monospace; font-size:0.78rem; color:#e0e0e0; display:flex; align-items:center; gap:8px;">
              <span id="terminalSessionBadge" class="badge" style="background:#107c41; color:#fff; font-size:0.7rem;">CHƯA CHỌN SEAT</span>
              <span id="terminalAttachTip" style="color:#aaa;">Bấm "Xem Live" trên một Seat để quan sát</span>
            </div>
            <div style="display:flex; gap:6px;">
              <button class="btn btn-secondary" style="background:#3a3a3a; border-color:#555; color:#fff; font-size:0.72rem; padding:2px 8px;" onclick="refreshTerminalPaneUI()">
                <i class="fa-solid fa-arrows-rotate"></i> Reload
              </button>
              <button class="btn btn-secondary" style="background:#3a3a3a; border-color:#555; color:#fff; font-size:0.72rem; padding:2px 8px;" onclick="copyAttachCommandUI()">
                <i class="fa-solid fa-copy"></i> Copy Attach Cmd
              </button>
            </div>
          </div>

          <!-- Terminal Content -->
          <pre id="tmuxTerminalBuffer" style="flex:1; margin:0; padding:12px; color:#d4d4d4; background:#181818; font-family:'JetBrains Mono', Consolas, monospace; font-size:0.78rem; line-height:1.45; overflow-y:auto; white-space:pre-wrap; word-break:break-all;">[AISDO Tmux Monitor] Chọn một Agent Seat bên trái để xem live terminal buffer...</pre>

          <!-- Terminal Quick Input Bar -->
          <div style="display:flex; gap:6px; padding:6px 10px; background:#252526; border-top:1px solid #333;">
            <input type="text" id="tmuxCommandInput" placeholder="Gõ lệnh hoặc chỉ đạo vào terminal của Agent (nhấn Enter để gửi)..."
              style="flex:1; background:#1e1e1e; border:1px solid #444; color:#fff; font-family:'JetBrains Mono', monospace; font-size:0.78rem; padding:5px 10px; border-radius:4px;"
              onkeydown="if(event.key==='Enter') sendInputToSeatUI()">
            <button class="btn btn-primary" style="padding:4px 12px; font-size:0.76rem;" onclick="sendInputToSeatUI()">
              <i class="fa-solid fa-paper-plane"></i> Gửi
            </button>
          </div>
        </div>
      </div>
    </div>
  `;

  modal.style.display = 'flex';
  await refreshTmuxSeatsUI();
}

function closeTmuxModal() {
  clearInterval(_tmuxPollInterval);
  _tmuxPollInterval = null;
  const m = document.getElementById('tmuxSeatsModal');
  if (m) m.style.display = 'none';
}

async function refreshTmuxSeatsUI() {
  const container = document.getElementById('tmuxSeatsList');
  if (!container) return;

  const projId = (typeof currentProject !== 'undefined' && currentProject) ? currentProject.id : '';
  try {
    const res = await fetch(`/api/tmux/status?project_id=${encodeURIComponent(projId)}`);
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();

    const seats = data.seats || [];
    if (!seats.length) {
      container.innerHTML = `<div style="color:var(--text-secondary); text-align:center; padding:20px;">Không có Agent Seat nào.</div>`;
      return;
    }

    container.innerHTML = seats.map(s => {
      const isRunning = s.is_running;
      return `
        <div style="background:#fff; border:1px solid ${isRunning ? '#86efac' : 'var(--border-subtle)'}; border-left:4px solid ${isRunning ? '#22c55e' : '#cbd5e1'}; border-radius:6px; padding:10px; display:flex; flex-direction:column; gap:6px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <div style="font-weight:700; font-size:0.88rem; color:var(--primary); display:flex; align-items:center; gap:6px;">
              <span class="badge ${isRunning ? 'badge-primary' : ''}" style="background:${isRunning ? '#dcfce7' : '#f1f5f9'}; color:${isRunning ? '#15803d' : '#64748b'}; font-size:0.7rem; font-weight:700;">
                ${isRunning ? '● RUNNING' : '○ IDLE'}
              </span>
              <span>${escapeTmuxHtml(s.name)} (${escapeTmuxHtml(s.role)})</span>
            </div>
            <span style="font-size:0.7rem; color:var(--text-secondary); font-family:'JetBrains Mono', monospace;">
              ${escapeTmuxHtml(s.default_harness)}
            </span>
          </div>

          <div style="font-size:0.74rem; color:var(--text-secondary); line-height:1.35;">
            ${escapeTmuxHtml(s.description)}
          </div>

          <div style="font-family:'JetBrains Mono', monospace; font-size:0.7rem; color:#475569; background:#f8fafc; padding:3px 6px; border-radius:4px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">
            <code>${escapeTmuxHtml(s.session_name)}</code>
          </div>

          <div style="display:flex; gap:6px; margin-top:2px;">
            ${!isRunning ? `
              <button class="btn btn-primary" data-seat-id="${escapeTmuxHtml(s.seat_id)}" data-project-id="${escapeTmuxHtml(projId)}" style="padding:3px 8px; font-size:0.72rem;" onclick="startSeatSessionUI(this.dataset.seatId, this.dataset.projectId)">
                <i class="fa-solid fa-play"></i> Bật Seat
              </button>
            ` : `
              <button class="btn btn-secondary" data-session-name="${escapeTmuxHtml(s.session_name)}" style="padding:3px 8px; font-size:0.72rem; background:#ecfdf5; color:#15803d; border-color:#86efac;" onclick="selectSeatForTerminal(this.dataset.sessionName)">
                <i class="fa-solid fa-eye"></i> Xem Live
              </button>
              <button class="btn btn-secondary" data-session-name="${escapeTmuxHtml(s.session_name)}" style="padding:3px 8px; font-size:0.72rem; color:#dc2626;" onclick="killSeatSessionUI(this.dataset.sessionName)">
                <i class="fa-solid fa-stop"></i> Dừng
              </button>
            `}
          </div>
        </div>
      `;
    }).join('');

    // If an active session is already selected, refresh its buffer
    if (_currentTmuxSession) {
      await refreshTerminalPaneUI();
    }
  } catch (err) {
    container.innerHTML = `<div style="color:#dc2626; padding:15px; font-size:0.8rem;">Lỗi nạp Tmux seats: ${escapeTmuxHtml(err.message)}</div>`;
  }
}

async function startSeatSessionUI(seatId, projId) {
  try {
    const res = await fetch('/api/tmux/seats/start', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ seat_id: seatId, project_id: projId })
    });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    await refreshTmuxSeatsUI();
    selectSeatForTerminal(data.session_name);
  } catch (err) {
    alert("Lỗi khởi động Seat: " + err.message);
  }
}

async function killSeatSessionUI(sessionName) {
  if (!confirm(`Bạn có chắc chắn muốn dừng session '${sessionName}'?`)) return;
  try {
    const res = await fetch(`/api/tmux/seats/${encodeURIComponent(sessionName)}`, { method: 'DELETE' });
    if (!res.ok) throw new Error(await res.text());
    if (_currentTmuxSession === sessionName) {
      _currentTmuxSession = '';
    }
    await refreshTmuxSeatsUI();
  } catch (err) {
    alert("Lỗi dừng session: " + err.message);
  }
}

function selectSeatForTerminal(sessionName) {
  _currentTmuxSession = sessionName;
  const badge = document.getElementById('terminalSessionBadge');
  const tip = document.getElementById('terminalAttachTip');
  if (badge) badge.innerText = sessionName;
  if (tip) tip.innerText = `Lệnh gắn trực tiếp: tmux attach -t ${sessionName}`;

  refreshTerminalPaneUI();

  // Auto-refresh every 2.5 seconds while open
  clearInterval(_tmuxPollInterval);
  _tmuxPollInterval = setInterval(refreshTerminalPaneUI, 2500);
}

async function refreshTerminalPaneUI() {
  if (!_currentTmuxSession) return;
  const buf = document.getElementById('tmuxTerminalBuffer');
  if (!buf) return;

  try {
    const res = await fetch(`/api/tmux/seats/${encodeURIComponent(_currentTmuxSession)}/output?lines=120`);
    if (!res.ok) return;
    const data = await res.json();
    buf.innerText = data.output || `[Session '${_currentTmuxSession}' đang chờ lệnh output...]`;
    buf.scrollTop = buf.scrollHeight;
  } catch (e) {
    console.error("Lỗi capture pane:", e);
  }
}

async function sendInputToSeatUI() {
  if (!_currentTmuxSession) {
    alert("Vui lòng chọn một Seat đang hoạt động trước khi gửi lệnh.");
    return;
  }
  const input = document.getElementById('tmuxCommandInput');
  if (!input || !input.value.trim()) return;
  const cmd = input.value.trim();
  input.value = '';

  try {
    const res = await fetch(`/api/tmux/seats/${encodeURIComponent(_currentTmuxSession)}/send`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ command: cmd })
    });
    if (!res.ok) throw new Error(await res.text());
    setTimeout(refreshTerminalPaneUI, 400);
  } catch (e) {
    alert("Lỗi gửi input: " + e.message);
  }
}

function copyAttachCommandUI() {
  if (!_currentTmuxSession) {
    alert("Chưa chọn session nào.");
    return;
  }
  const cmd = `tmux attach -t ${_currentTmuxSession}`;
  navigator.clipboard.writeText(cmd).then(() => {
    alert(`Đã sao chép lệnh vào clipboard:\n${cmd}\n\nBạn có thể dán vào bất kỳ Terminal nào để quan sát trực tiếp!`);
  }).catch(() => {
    prompt("Sao chép lệnh tmux attach:", cmd);
  });
}

async function exportOpenRigSpecUI() {
  const projId = (typeof currentProject !== 'undefined' && currentProject) ? currentProject.id : 'aisdo_enterprise';
  try {
    const res = await fetch(`/api/openrig/spec?project_id=${encodeURIComponent(projId)}`);
    if (!res.ok) throw new Error(await res.text());
    const yaml = await res.text();

    const blob = new Blob([yaml], { type: 'text/yaml' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `rig.yaml`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  } catch (e) {
    alert("Lỗi xuất rig.yaml: " + e.message);
  }
}

async function snapshotTmuxSeatsUI(btn) {
  try {
    const res = await fetch('/api/tmux/snapshot', { method: 'POST' });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    alert(`Đã lưu Snapshot thành công!\nID: ${data.snapshot_id}\nSố session được ghi nhận: ${data.total_active_seats}`);
  } catch (e) {
    alert("Lỗi lưu snapshot: " + e.message);
  }
}
