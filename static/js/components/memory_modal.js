// AISDO Cognitive Memory Modal (Hindsight-inspired 4-tier Knowledge Bank)

let _memoryCurrentBank = '';
let _memoryCurrentType = '';
let _memorySearchQuery = '';

async function openCognitiveMemoryModal() {
  let modal = document.getElementById('cognitiveMemoryModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'cognitiveMemoryModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }

  modal.innerHTML = `
    <div class="modal-card" style="width: 1020px; max-width: 95vw; max-height: 88vh; display: flex; flex-direction: column; gap: 12px;">
      <!-- Header -->
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:10px;">
        <div style="font-size:1.15rem; font-weight:700; color:var(--primary); display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-brain" style="color:#d83b01;"></i>
          <span>Ngân Hàng Ký Ức Nhận Thức (Cognitive Memory & Active Learning)</span>
        </div>
        <div style="display:flex; gap:8px;">
          <button class="btn btn-primary" style="padding:5px 12px; font-size:0.8rem;" onclick="openNewMemoryFormUI()">
            <i class="fa-solid fa-plus"></i> Nạp Tri Thức Mới
          </button>
          <button class="btn btn-secondary" onclick="document.getElementById('cognitiveMemoryModal').style.display='none'">Đóng</button>
        </div>
      </div>

      <!-- Description Banner -->
      <div style="background:#f0f9ff; border:1px solid #bae6fd; border-radius:8px; padding:8px 12px; font-size:0.82rem; color:#0369a1; display:flex; justify-content:space-between; align-items:center;">
        <div>
          <i class="fa-solid fa-circle-info" style="margin-right:6px;"></i>
          <b>Kiến trúc Phỏng Sinh Học (Hindsight-inspired):</b> Hệ thống tự động đúc kết kinh nghiệm qua 4 tầng nhận thức (World Facts, Experiences, Observations, Mental Models) giúp các AI Agent không bao giờ lặp lại lỗi cũ trên các dự án tương lai.
        </div>
        <button class="btn btn-secondary" style="background:#fff; font-size:0.75rem; padding:3px 10px;" onclick="renderMemoryBanksUI()">
          <i class="fa-solid fa-rotate"></i> Làm mới
        </button>
      </div>

      <!-- Bank Stat Pills -->
      <div id="memoryBanksList" style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:4px;">
        <div style="font-size:0.8rem; color:var(--text-secondary); padding:4px 0;">Đang tải danh sách ngân hàng...</div>
      </div>

      <!-- Filter Controls & Search -->
      <div style="display:flex; gap:10px; align-items:center; flex-wrap:wrap; background:#f8fafc; padding:8px 12px; border-radius:8px; border:1px solid var(--border-subtle);">
        <div style="display:flex; gap:6px; align-items:center;">
          <span style="font-size:0.78rem; font-weight:600; color:var(--text-secondary);">Phân loại:</span>
          <button class="btn btn-secondary mem-type-btn" style="padding:3px 8px; font-size:0.75rem; font-weight:700;" onclick="filterMemoryByType('')">Tất cả</button>
          <button class="btn btn-secondary mem-type-btn" style="padding:3px 8px; font-size:0.75rem; color:#0284c7;" onclick="filterMemoryByType('WORLD_FACT')">World Facts</button>
          <button class="btn btn-secondary mem-type-btn" style="padding:3px 8px; font-size:0.75rem; color:#7c3aed;" onclick="filterMemoryByType('EXPERIENCE')">Experiences</button>
          <button class="btn btn-secondary mem-type-btn" style="padding:3px 8px; font-size:0.75rem; color:#d97706;" onclick="filterMemoryByType('OBSERVATION')">Observations</button>
          <button class="btn btn-secondary mem-type-btn" style="padding:3px 8px; font-size:0.75rem; color:#059669;" onclick="filterMemoryByType('MENTAL_MODEL')">Mental Models</button>
        </div>
        <div style="flex:1; min-width:220px; position:relative;">
          <input type="text" id="memorySearchInput" class="form-control" placeholder="🔍 Tìm kiếm FTS5 (từ khóa, mã lỗi, tên module, công nghệ)..."
            style="font-size:0.8rem; padding:5px 10px;" oninput="debounceMemorySearch(this.value)">
        </div>
        <button class="btn btn-secondary" style="font-size:0.76rem; padding:4px 10px;" onclick="openReflectTesterModal()">
          <i class="fa-solid fa-wand-magic-sparkles" style="color:#7c3aed;"></i> Thử Phản Tư (Reflect)
        </button>
      </div>

      <!-- Memory Items Container -->
      <div id="memoryItemsContainer" style="flex:1; overflow-y:auto; padding-right:4px; display:flex; flex-direction:column; gap:10px;">
        <div style="text-align:center; padding:30px; color:var(--text-secondary);">Đang nạp dữ liệu ký ức...</div>
      </div>
    </div>
  `;
  modal.style.display = 'flex';
  await renderMemoryBanksUI();
  await refreshMemoryListUI();
}

async function renderMemoryBanksUI() {
  const container = document.getElementById('memoryBanksList');
  if (!container) return;
  try {
    const res = await fetch('/api/memory/banks');
    if (!res.ok) return;
    const banks = await res.json();
    if (!banks.length) {
      container.innerHTML = `<span style="font-size:0.8rem; color:var(--text-secondary);">Chưa có ngân hàng nào.</span>`;
      return;
    }
    container.innerHTML = `
      <div class="badge ${!_memoryCurrentBank ? 'badge-primary' : ''}"
        style="cursor:pointer; padding:6px 12px; font-size:0.78rem; font-weight:700;"
        onclick="switchMemoryBank('')">
        Toàn Bộ Ngân Hàng
      </div>
      ` + banks.map(b => `
        <div class="badge ${_memoryCurrentBank === b.bank_id ? 'badge-primary' : ''}"
          style="cursor:pointer; padding:6px 12px; font-size:0.78rem; font-weight:600; display:flex; align-items:center; gap:6px; background:${_memoryCurrentBank === b.bank_id ? 'var(--primary)' : '#f1f5f9'}; color:${_memoryCurrentBank === b.bank_id ? '#fff' : '#334155'};"
          onclick="switchMemoryBank('${b.bank_id}')">
          <i class="fa-solid fa-database" style="font-size:0.72rem;"></i>
          <b>${b.bank_id}</b>
          <span style="background:rgba(0,0,0,0.12); border-radius:10px; padding:1px 6px; font-size:0.72rem;">${b.active_count}</span>
        </div>
      `).join('');
  } catch (err) {
    console.error("Lỗi nạp banks:", err);
  }
}

function switchMemoryBank(bankId) {
  _memoryCurrentBank = bankId;
  renderMemoryBanksUI();
  refreshMemoryListUI();
}

function filterMemoryByType(memType) {
  _memoryCurrentType = memType;
  refreshMemoryListUI();
}

let _debounceTimer = null;
function debounceMemorySearch(val) {
  clearTimeout(_debounceTimer);
  _debounceTimer = setTimeout(() => {
    _memorySearchQuery = val;
    refreshMemoryListUI();
  }, 250);
}

async function refreshMemoryListUI() {
  const container = document.getElementById('memoryItemsContainer');
  if (!container) return;

  let url = `/api/memory/search?bank_id=${encodeURIComponent(_memoryCurrentBank || '')}&query=${encodeURIComponent(_memorySearchQuery || '')}&limit=40`;
  if (_memoryCurrentType) {
    url += `&memory_type=${encodeURIComponent(_memoryCurrentType)}`;
  }

  try {
    const res = await fetch(url);
    if (!res.ok) throw new Error(await res.text());
    const items = await res.json();

    if (!items.length) {
      container.innerHTML = `
        <div style="text-align:center; padding:40px; color:var(--text-secondary); background:#fff; border-radius:8px; border:1px dashed var(--border-subtle);">
          <i class="fa-solid fa-box-open" style="font-size:2rem; margin-bottom:8px; opacity:0.6;"></i>
          <div>Không tìm thấy ký ức nào phù hợp với bộ lọc hiện tại.</div>
        </div>
      `;
      return;
    }

    const typeColors = {
      "WORLD_FACT": { bg: "#e0f2fe", text: "#0369a1", label: "World Fact" },
      "EXPERIENCE": { bg: "#f3e8ff", text: "#7e22ce", label: "Experience" },
      "OBSERVATION": { bg: "#fef3c7", text: "#b45309", label: "Observation" },
      "MENTAL_MODEL": { bg: "#d1fae5", text: "#065f46", label: "Mental Model" }
    };

    container.innerHTML = items.map(m => {
      const style = typeColors[m.memory_type] || { bg: "#f1f5f9", text: "#475569", label: m.memory_type };
      const tagsHtml = (m.tags || []).map(t => `
        <span style="background:#f1f5f9; color:#475569; padding:2px 6px; border-radius:4px; font-size:0.7rem; font-family:'JetBrains Mono', monospace;">#${t}</span>
      `).join('');

      return `
        <div style="background:#fff; border:1px solid var(--border-subtle); border-radius:8px; padding:12px; box-shadow:0 1px 3px rgba(0,0,0,0.03);">
          <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:6px;">
            <div style="display:flex; align-items:center; gap:8px;">
              <span style="background:${style.bg}; color:${style.text}; font-weight:700; font-size:0.72rem; padding:3px 8px; border-radius:4px; text-transform:uppercase;">
                ${style.label}
              </span>
              <span style="font-weight:700; font-size:0.92rem; color:var(--primary);">${m.title}</span>
            </div>
            <div style="display:flex; align-items:center; gap:8px;">
              <span style="font-size:0.72rem; color:var(--text-secondary); background:#f8fafc; padding:2px 6px; border-radius:4px;">
                <i class="fa-solid fa-user-tie" style="font-size:0.68rem;"></i> ${m.agent_role || 'Agent'}
              </span>
              <span style="font-size:0.72rem; font-weight:600; color:#059669; background:#ecfdf5; padding:2px 6px; border-radius:4px;">
                ${Math.round((m.confidence || 1.0) * 100)}% tin cậy
              </span>
              <button class="btn btn-secondary" style="padding:2px 6px; font-size:0.7rem; color:#dc2626;" title="Vô hiệu hóa hoặc Xóa" onclick="deleteMemoryUI('${m.id}')">
                <i class="fa-solid fa-trash-can"></i>
              </button>
            </div>
          </div>

          <div style="font-size:0.83rem; color:var(--text-primary); line-height:1.45; white-space:pre-wrap; margin-bottom:8px; background:#fafafa; padding:8px 10px; border-radius:6px; border-left:3px solid ${style.text}; font-family:'JetBrains Mono', monospace, sans-serif;">${m.content}</div>

          <div style="display:flex; justify-content:space-between; align-items:center; font-size:0.74rem; color:var(--text-secondary);">
            <div style="display:flex; gap:4px; flex-wrap:wrap; align-items:center;">
              <span style="font-weight:600;">Bank:</span> <b style="color:var(--primary);">${m.bank_id}</b>
              <span style="margin:0 4px;">•</span>
              ${tagsHtml}
            </div>
            <div>
              Cập nhật: ${new Date(m.updated_at).toLocaleString('vi-VN')}
            </div>
          </div>
        </div>
      `;
    }).join('');
  } catch (err) {
    container.innerHTML = `<div style="color:#dc2626; padding:20px; text-align:center;">Lỗi nạp ký ức: ${err.message}</div>`;
  }
}

async function deleteMemoryUI(memId) {
  if (!confirm("Bạn có chắc chắn muốn xóa bản ghi ký ức này khỏi bộ nhớ dài hạn?")) return;
  try {
    const res = await fetch(`/api/memory/${memId}`, { method: 'DELETE' });
    if (!res.ok) throw new Error(await res.text());
    await renderMemoryBanksUI();
    await refreshMemoryListUI();
  } catch (err) {
    alert("Lỗi xóa ký ức: " + err.message);
  }
}

function openNewMemoryFormUI() {
  const title = prompt("Tiêu đề tri thức / bài học:");
  if (!title) return;
  const content = prompt("Nội dung chi tiết (quy tắc, bài học kinh nghiệm, giải pháp):");
  if (!content) return;
  const bank = prompt("Ngân hàng lưu trữ (mặc định: 'global', hoặc 'dev_patterns', 'architecture', 'qa_guidelines'):", _memoryCurrentBank || "global") || "global";
  const mType = prompt("Phân loại (WORLD_FACT, EXPERIENCE, OBSERVATION, MENTAL_MODEL):", "MENTAL_MODEL") || "MENTAL_MODEL";

  fetch('/api/memory/retain', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      bank_id: bank,
      memory_type: mType.toUpperCase(),
      agent_role: "Fox (CTO)",
      title: title,
      content: content,
      tags: ["manual_input", "cto_guideline"],
      confidence: 1.0
    })
  }).then(async r => {
    if (!r.ok) throw new Error(await r.text());
    alert("Đã nạp tri thức thành công vào Ngân hàng Ký ức!");
    await renderMemoryBanksUI();
    await refreshMemoryListUI();
  }).catch(e => alert("Lỗi nạp tri thức: " + e.message));
}

function openReflectTesterModal() {
  const query = prompt("Nhập chủ đề cần AI Agent phản tư (Ví dụ: 'bảo mật API', 'self healing race condition', 'kiến trúc database'):", "bảo mật và xác thực");
  if (!query) return;

  fetch('/api/memory/reflect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      bank_id: _memoryCurrentBank || "global",
      query: query,
      limit: 3
    })
  }).then(async r => {
    if (!r.ok) throw new Error(await r.text());
    const data = await r.json();
    alert(`[KẾT QUẢ PHẢN TƯ CHO: "${query}"]\nTìm thấy: ${data.count} bài học liên quan.\n\n${data.text || 'Chưa có bài học phù hợp cho chủ đề này.'}`);
  }).catch(e => alert("Lỗi phản tư: " + e.message));
}
