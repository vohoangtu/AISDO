// AISDO Multi-Subsystem Interactive Topology Modal

async function openTopologyModal() {
  if (!currentProject) return;
  const projectId = currentProject.id;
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
        <button class="btn btn-secondary" id="topologyCloseButton">Đóng</button>
      </div>
      <div id="topoLoading" style="text-align:center; padding:24px; color:var(--text-secondary);">
        <i class="fa-solid fa-spinner fa-spin"></i> Đang tải cấu trúc topology phân hệ...
      </div>
      <div id="topoContent" style="display:none; flex:1; overflow-y:auto; flex-direction:column; gap:12px;"></div>
    </div>
  `;
  modal.style.display = 'flex';
  document.getElementById('topologyCloseButton').addEventListener('click', () => {
    modal.style.display = 'none';
  });

  const createElement = (tag, style = '', text = null) => {
    const element = document.createElement(tag);
    if (style) element.style.cssText = style;
    if (text !== null) element.textContent = String(text);
    return element;
  };
  const createIcon = className => {
    const icon = document.createElement('i');
    icon.className = className;
    return icon;
  };

  try {
    const res = await fetch(`/api/projects/${encodeURIComponent(projectId)}/topology`);
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    const contentDiv = document.getElementById('topoContent');
    const loadingDiv = document.getElementById('topoLoading');
    if (!contentDiv || !loadingDiv) return;
    loadingDiv.style.display = 'none';
    contentDiv.style.display = 'flex';

    const metrics = data.metrics || {};
    const metricGrid = createElement('div', 'display:grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap:10px;');
    [
      ['Bounded Contexts', `${metrics.total_subsystems ?? 0} Phân Hệ`, '#8e24aa'],
      ['Interface Contracts', `${metrics.total_contracts ?? 0} Hợp Đồng`, '#0078d4'],
      ['Tổng Tasks & Quy Mô', `${metrics.total_tasks ?? 0} Tasks`, '#107c41'],
    ].forEach(([label, value, color]) => {
      const card = createElement('div', 'background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:10px 14px;');
      card.append(
        createElement('div', 'font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;', label),
        createElement('div', `font-size:1.3rem; font-weight:700; color:${color}; margin-top:2px;`, value),
      );
      metricGrid.append(card);
    });
    const isolationCard = createElement('div', 'background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:10px 14px;');
    isolationCard.append(createElement('div', 'font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;', 'Cách Ly Kiến Trúc'));
    const isolationStatus = String(metrics.isolation_status || 'UNKNOWN');
    const isolationValue = createElement('div', `font-size:1.1rem; font-weight:700; color:${isolationStatus === 'PASSED' ? '#107c41' : '#d13438'}; margin-top:4px;`);
    isolationValue.append(createIcon('fa-solid fa-shield-halved'), document.createTextNode(` ${isolationStatus}`));
    isolationCard.append(isolationValue);
    metricGrid.append(isolationCard);

    const graphCard = createElement('section', 'background:#ffffff; border:1px solid var(--border-subtle); border-radius:8px; padding:12px;');
    const graphHeader = createElement('div', 'display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;');
    const graphTitle = createElement('div', 'font-weight:700; font-size:0.88rem; color:#8e24aa;');
    graphTitle.append(createIcon('fa-solid fa-project-diagram'), document.createTextNode(' Biểu Đồ Quan Hệ Bounded Contexts & Hợp Đồng Giao Tiếp:'));
    const copyButton = createElement('button', 'padding:3px 9px; font-size:0.72rem;');
    copyButton.className = 'btn btn-secondary';
    copyButton.append(createIcon('fa-solid fa-copy'), document.createTextNode(' Copy Mermaid'));
    const mermaidSource = String(data.mermaid_code || 'graph LR');
    copyButton.addEventListener('click', () => copyMermaidCode(copyButton, mermaidSource));
    graphHeader.append(graphTitle, copyButton);
    const mermaidContainer = createElement('div', 'min-height:180px; display:flex; justify-content:center; align-items:center; background:#fafafa; border-radius:6px; padding:16px;');
    mermaidContainer.id = 'topologyMermaidContainer';
    const mermaidSourceElement = createElement('pre', 'margin:0; background:transparent;');
    mermaidSourceElement.className = 'mermaid';
    mermaidSourceElement.textContent = mermaidSource;
    mermaidContainer.append(mermaidSourceElement);
    graphCard.append(graphHeader, mermaidContainer);

    const nodeSection = createElement('section');
    const nodeHeading = createElement('div', 'font-weight:700; font-size:0.85rem; color:var(--primary); margin-bottom:6px;');
    nodeHeading.append(createIcon('fa-solid fa-cubes'), document.createTextNode(' Danh Mục Phân Hệ Nghiệp Vụ (Nhấp thẻ để lọc Backlog):'));
    const nodeCards = createElement('div', 'display:flex; gap:10px; flex-wrap:wrap;');
    const nodes = data.nodes || [];
    if (!nodes.length) {
      nodeCards.append(createElement('div', 'color:var(--text-secondary);', 'Chưa có Bounded Context nào.'));
    }
    nodes.forEach(node => {
      const card = createElement('div', 'flex:1; min-width:240px; background:#faf5ff; border:1px solid #e9d5ff; border-radius:8px; padding:12px; cursor:pointer; transition:transform 0.15s, box-shadow 0.15s;');
      card.tabIndex = 0;
      card.setAttribute('role', 'button');
      card.addEventListener('mouseenter', () => {
        card.style.boxShadow = '0 4px 12px rgba(142,36,170,0.15)';
        card.style.transform = 'translateY(-2px)';
      });
      card.addEventListener('mouseleave', () => {
        card.style.boxShadow = 'none';
        card.style.transform = 'none';
      });
      const selectSubsystem = () => {
        selectedSubsystemFilter = node.id;
        modal.style.display = 'none';
        renderTaskManagerPanel();
        showToast('Bộ Lọc Phân Hệ', 'Đã chuyển góc nhìn sang phân hệ được chọn.', 'info');
      };
      card.addEventListener('click', selectSubsystem);
      card.addEventListener('keydown', event => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          selectSubsystem();
        }
      });

      const topLine = createElement('div', 'display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;');
      const prefix = createElement('span', 'background:#8e24aa; color:white; font-weight:700;');
      prefix.className = 'badge';
      prefix.textContent = node.prefix || '';
      const count = createElement('span');
      count.className = 'badge badge-success';
      count.textContent = `${node.verified_count ?? 0}/${node.task_count ?? 0} Tasks`;
      topLine.append(prefix, count);
      const name = createElement('div', 'font-weight:700; color:#581c87; font-size:0.88rem; margin-bottom:4px;', node.name || '');
      const lead = createElement('div', 'font-size:0.75rem; color:#7e22ce; margin-bottom:6px;');
      lead.append(createIcon('fa-solid fa-user-astronaut'), document.createTextNode(` ${node.lead_agent || ''}`));
      const description = createElement('div', 'font-size:0.72rem; color:var(--text-secondary); line-height:1.3; margin-bottom:8px;', node.description || 'Quản lý nghiệp vụ domain chuyên biệt');
      const footer = createElement('div', 'display:flex; justify-content:space-between; align-items:center; font-size:0.72rem; color:var(--text-tertiary); border-top:1px solid #f3e8ff; padding-top:6px;');
      footer.append(createElement('span', '', `${node.loc ?? 0} LOC`));
      const filterLabel = createElement('span', 'color:#8e24aa; font-weight:600;');
      filterLabel.append(createIcon('fa-solid fa-filter'), document.createTextNode(' Lọc Tasks'));
      footer.append(filterLabel);
      card.append(topLine, name, lead, description, footer);
      nodeCards.append(card);
    });
    nodeSection.append(nodeHeading, nodeCards);

    const edgeSection = createElement('section');
    const edgeHeading = createElement('div', 'font-weight:700; font-size:0.85rem; color:var(--primary); margin-bottom:6px;');
    edgeHeading.append(createIcon('fa-solid fa-file-contract'), document.createTextNode(' Luồng Dữ Liệu & Hợp Đồng Giao Tiếp:'));
    const edgeList = createElement('div');
    const edges = data.edges || [];
    if (!edges.length) {
      edgeList.append(createElement('div', 'font-size:0.78rem; color:var(--text-secondary);', 'Không có luồng giao tiếp liên phân hệ nào.'));
    }
    edges.forEach(edge => {
      const row = createElement('div', 'display:flex; justify-content:space-between; align-items:center; background:#f8fafd; border:1px solid var(--border-subtle); border-radius:6px; padding:8px 12px; margin-bottom:6px; font-size:0.78rem;');
      const left = createElement('div');
      const id = createElement('span', 'background:#eef2ff; color:#3730a3; margin-right:6px; font-weight:700;', edge.id || '');
      id.className = 'badge';
      const provider = createElement('b', '', edge.provider || '');
      const type = String(edge.contract_type || '');
      const arrow = createIcon('fa-solid fa-arrow-right-long');
      arrow.style.color = type.includes('REST') ? '#0078d4' : '#107c41';
      const consumer = createElement('b', '', edge.consumer || '');
      const title = createElement('span', 'color:var(--text-secondary); margin-left:8px;', `(${edge.title || ''})`);
      left.append(id, provider, document.createTextNode(' → '), consumer, title);
      const typeBadge = createElement('span', `background:${type.includes('REST') ? '#e5f1fb' : '#e6f4ea'}; color:${type.includes('REST') ? '#0078d4' : '#107c41'};`, type);
      typeBadge.className = 'badge';
      row.append(left, arrow, typeBadge);
      edgeList.append(row);
    });
    edgeSection.append(edgeHeading, edgeList);
    contentDiv.replaceChildren(metricGrid, graphCard, nodeSection, edgeSection);

    if (typeof mermaid !== 'undefined') {
      const chartId = `topo_chart_${Date.now()}`;
      mermaid.render(chartId, mermaidSource).then(({ svg }) => {
        if (document.getElementById('topologyGraphModal') === modal && modal.style.display !== 'none') {
          insertSanitizedMermaidSvg(mermaidContainer, svg);
        }
      }).catch(error => {
        console.warn('Mermaid topology render error:', error);
      });
    }
  } catch (err) {
    const loadingDiv = document.getElementById('topoLoading');
    if (loadingDiv) {
      loadingDiv.replaceChildren(createElement('span', 'color:var(--danger);', `Lỗi tải sơ đồ: ${err.message}`));
      loadingDiv.style.display = 'block';
    }
  }
}
