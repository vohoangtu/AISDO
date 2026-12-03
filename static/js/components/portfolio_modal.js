// Company-wide view of hotfixes, overdue risks, and quarterly freeze dates.

function escapePortfolioHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

function openPortfolioModal() {
  let modal = document.getElementById('portfolioModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'portfolioModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }
  modal.innerHTML = `
    <div class="modal-card" style="width: 860px; max-width: 96vw; max-height: 90vh; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <h3 style="margin:0;">Toàn công ty</h3>
        <button class="btn btn-secondary" onclick="document.getElementById('portfolioModal').style.display='none'">Đóng</button>
      </div>
      <div id="portfolioBody">Đang tải...</div>
    </div>`;
  modal.style.display = 'flex';
  loadPortfolio();
}

async function loadPortfolio() {
  const body = document.getElementById('portfolioBody');
  if (!body) return;
  const res = await fetch('/api/portfolio');
  if (!res.ok) {
    body.textContent = 'Chưa xem được trang toàn công ty.';
    return;
  }
  const data = await res.json();
  const rows = (data.projects || []).map(row => {
    const train = row.next_train || {};
    const miles = (train.milestone_ids || []).join(', ');
    return `<tr>
      <td>${escapePortfolioHtml(row.name)}</td>
      <td>${escapePortfolioHtml(row.scenario)}</td>
      <td>${escapePortfolioHtml(row.headline)}</td>
      <td>${escapePortfolioHtml(row.open_hotfix_id || '—')}</td>
      <td>${escapePortfolioHtml((row.overdue_risks || []).join(', ') || '—')}</td>
      <td>${escapePortfolioHtml(train.id || '—')} ${escapePortfolioHtml(train.status || '')} ${escapePortfolioHtml(miles)}</td>
      <td>${escapePortfolioHtml((row.analysis_blockers || []).join(', ') || '—')}</td>
    </tr>`;
  }).join('');
  body.innerHTML = `
    <p><strong>Cần chú ý: ${escapePortfolioHtml(data.needs_attention)}/${(data.projects || []).length}</strong></p>
    <table style="width:100%; border-collapse:collapse;">
      <thead><tr><th>Dự án</th><th>Kịch bản</th><th>Tóm tắt</th><th>Vá nóng</th><th>Rủi ro quá hạn</th><th>Lịch quý</th><th>Chặn trước code</th></tr></thead>
      <tbody>${rows || '<tr><td colspan="7">Chưa có dự án.</td></tr>'}</tbody>
    </table>
  `;
}
