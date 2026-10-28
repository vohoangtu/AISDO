// AISDO Multi-Subsystem Interactive Topology Modal

async function openTopologyModal() {
  if (!currentProject) return;
  let modal = document.getElementById('topologyGraphModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'topologyGraphModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }

  modal.innerHTML = `
    <div class="modal-card" style="width: 1040px; max-width: 96vw; max-height: 90vh; display: flex; flex-direction: column; gap: 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:8px;">
        <div style="font-size:1.08rem; font-weight:700; color:#8e24aa; display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-network-wired"></i> Sơ Đồ Topology Tương Tác Liên Phân Hệ (Interactive Topology Graph)
        </div>
        <button class="btn btn-secondary" onclick="document.getElementById('topologyGraphModal').style.display='none'">Đóng</button>
      </div>
      <div id="topoLoading" style="text-align:center; padding:24px; color:var(--text-secondary);">
        <i class="fa-solid fa-spinner fa-spin"></i> Đang tải cấu trúc topology phân hệ...
      </div>
      <div id="topoContent" style="display:none; flex:1; overflow-y:auto; display:flex; flex-direction:column; gap:12px;"></div>
    </div>
  `;
  modal.style.display = 'flex';

  try {
    const res = await fetch('/api/projects/' + currentProject.id + '/topology');
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    const contentDiv = document.getElementById('topoContent');
    const loadingDiv = document.getElementById('topoLoading');
    loadingDiv.style.display = 'none';
    contentDiv.style.display = 'flex';

    const nodesHtml = (data.nodes || []).map(n => `
      <div style="flex:1; min-width:240px; background:#faf5ff; border:1px solid #e9d5ff; border-radius:8px; padding:12px; cursor:pointer; transition:transform 0.15s, box-shadow 0.15s;" 
           onmouseover="this.style.boxShadow='0 4px 12px rgba(142,36,170,0.15)'; this.style.transform='translateY(-2px)';" 
           onmouseout="this.style.boxShadow='none'; this.style.transform='none';"
           onclick="selectedSubsystemFilter='${n.id}'; document.getElementById('topologyGraphModal').style.display='none'; renderTaskManagerPanel(); showToast('Bộ Lọc Phân Hệ', 'Đã chuyển góc nhìn sang phân hệ ' + '${n.prefix}', 'info');">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
          <span class="badge" style="background:#8e24aa; color:white; font-weight:700;">${n.prefix}</span>
          <span class="badge badge-success">${n.verified_count}/${n.task_count} Tasks</span>
        </div>
        <div style="font-weight:700; color:#581c87; font-size:0.88rem; margin-bottom:4px;">${n.name}</div>
        <div style="font-size:0.75rem; color:#7e22ce; margin-bottom:6px;"><i class="fa-solid fa-user-astronaut"></i> ${n.lead_agent}</div>
        <div style="font-size:0.72rem; color:var(--text-secondary); line-height:1.3; margin-bottom:8px;">${n.description || 'Quản lý nghiệp vụ domain chuyên biệt'}</div>
        <div style="display:flex; justify-content:space-between; align-items:center; font-size:0.72rem; color:var(--text-tertiary); border-top:1px solid #f3e8ff; padding-top:6px;">
          <span>${n.loc} LOC</span>
          <span style="color:#8e24aa; font-weight:600;"><i class="fa-solid fa-filter"></i> Lọc Tasks</span>
        </div>
      </div>
    `).join('') || '<div style="color:var(--text-secondary);">Chưa có Bounded Context nào.</div>';

    const edgesHtml = (data.edges || []).map(e => `
      <div style="display:flex; justify-content:space-between; align-items:center; background:#f8fafd; border:1px solid var(--border-subtle); border-radius:6px; padding:8px 12px; margin-bottom:6px; font-size:0.78rem;">
        <div>
          <span class="badge" style="background:#eef2ff; color:#3730a3; margin-right:6px; font-weight:700;">${e.id}</span>
          <b>${e.provider}</b> &nbsp;
          <i class="fa-solid fa-arrow-right-long" style="color:${(e.contract_type || '').includes('REST') ? '#0078d4' : '#107c41'};"></i> &nbsp;
          <b>${e.consumer}</b>
          <span style="color:var(--text-secondary); margin-left:8px;">(${e.title})</span>
        </div>
        <span class="badge" style="background:${(e.contract_type || '').includes('REST') ? '#e5f1fb' : '#e6f4ea'}; color:${(e.contract_type || '').includes('REST') ? '#0078d4' : '#107c41'};">
          ${e.contract_type}
        </span>
      </div>
    `).join('') || '<div style="font-size:0.78rem; color:var(--text-secondary);">Không có luồng giao tiếp liên phân hệ nào.</div>';

    contentDiv.innerHTML = `
      <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap:10px;">
        <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:10px 14px;">
          <div style="font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;">Bounded Contexts</div>
          <div style="font-size:1.3rem; font-weight:700; color:#8e24aa; margin-top:2px;">${data.metrics.total_subsystems} Phân Hệ</div>
        </div>
        <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:10px 14px;">
          <div style="font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;">Interface Contracts</div>
          <div style="font-size:1.3rem; font-weight:700; color:#0078d4; margin-top:2px;">${data.metrics.total_contracts} Hợp Đồng</div>
        </div>
        <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:10px 14px;">
          <div style="font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;">Tổng Tasks & Quy Mô</div>
          <div style="font-size:1.3rem; font-weight:700; color:#107c41; margin-top:2px;">${data.metrics.total_tasks} Tasks</div>
        </div>
        <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:10px 14px;">
          <div style="font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;">Cách Ly Kiến Trúc</div>
          <div style="font-size:1.1rem; font-weight:700; color:${data.metrics.isolation_status === 'PASSED' ? '#107c41' : '#d13438'}; margin-top:4px;">
            <i class="fa-solid fa-shield-halved"></i> ${data.metrics.isolation_status}
          </div>
        </div>
      </div>

      <div style="background:#ffffff; border:1px solid var(--border-subtle); border-radius:8px; padding:12px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
          <div style="font-weight:700; font-size:0.88rem; color:#8e24aa;"><i class="fa-solid fa-project-diagram"></i> Biểu Đồ Quan Hệ Bounded Contexts & Hợp Đồng Giao Tiếp:</div>
          <div style="display:flex; gap:6px;">
            <button class="btn btn-secondary" style="padding:3px 9px; font-size:0.72rem;" onclick="copyMermaidCode(this, \`${(data.mermaid_code || '').replace(/`/g, '\\`')}\`)"><i class="fa-solid fa-copy"></i> Copy Mermaid</button>
          </div>
        </div>
        <div id="topologyMermaidContainer" style="min-height:180px; display:flex; justify-content:center; align-items:center; background:#fafafa; border-radius:6px; padding:16px;">
          <pre class="mermaid" style="margin:0; background:transparent;">${data.mermaid_code}</pre>
        </div>
      </div>

      <div>
        <div style="font-weight:700; font-size:0.85rem; color:var(--primary); margin-bottom:6px;"><i class="fa-solid fa-cubes"></i> Danh Mục Phân Hệ Nghiệp Vụ (Nhấp thẻ để lọc Backlog):</div>
        <div style="display:flex; gap:10px; flex-wrap:wrap;">
          ${nodesHtml}
        </div>
      </div>

      <div>
        <div style="font-weight:700; font-size:0.85rem; color:var(--primary); margin-bottom:6px;"><i class="fa-solid fa-file-contract"></i> Luồng Dữ Liệu & Hợp Đồng Giao Tiếp:</div>
        ${edgesHtml}
      </div>
    `;

    if (typeof mermaid !== 'undefined') {
      const mEl = document.getElementById('topologyMermaidContainer');
      if (mEl) {
        const chartId = 'topo_chart_' + Date.now();
        mermaid.render(chartId, data.mermaid_code).then(({svg}) => {
          mEl.innerHTML = svg;
        }).catch(e => {
          console.warn("Mermaid topo render err:", e);
        });
      }
    }
  } catch (err) {
    document.getElementById('topoLoading').innerHTML = `<span style="color:var(--danger);"><i class="fa-solid fa-circle-exclamation"></i> Lỗi tải sơ đồ: ${err.message}</span>`;
  }
}
