// AISDO Active RL Trainer Component (Microsoft Agent Lightning & verl compatible)
let rlTrainerPollTimer = null;

function escapeRlTrainerHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

function rlTrainerNumber(value, fallback = 0) {
  const n = Number(value);
  return Number.isFinite(n) ? n : fallback;
}

async function openAgenticRlModal() {
  if (!currentProject) return;
  if (rlTrainerPollTimer) {
    clearInterval(rlTrainerPollTimer);
    rlTrainerPollTimer = null;
  }
  let modal = document.getElementById('agenticRlModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'agenticRlModal';
    modal.className = 'modal-overlay';
    document.body.appendChild(modal);
  }

  modal.innerHTML = `
    <div class="modal-card" style="width: 1080px; max-width: 96vw; max-height: 92vh; display: flex; flex-direction: column; gap: 12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:8px;">
        <div style="font-size:1.08rem; font-weight:700; color:#d97706; display:flex; align-items:center; gap:8px;">
          <i class="fa-solid fa-brain"></i> Học Tăng Cường & Tự Cải Tiến AI (Agentic RL & Continuous Improvement)
        </div>
        <button class="btn btn-secondary" onclick="closeAgenticRlModal()">Đóng</button>
      </div>
      <div id="rlLoading" style="text-align:center; padding:24px; color:var(--text-secondary);">
        <i class="fa-solid fa-spinner fa-spin"></i> Đang tải dữ liệu đánh giá & trạng thái Trainer DPO...
      </div>
      <div id="rlContent" style="display:none; flex:1; overflow-y:auto; display:flex; flex-direction:column; gap:12px;"></div>
    </div>
  `;
  modal.style.display = 'flex';

  try {
    const [evalRes, trainerRes] = await Promise.all([
      fetch('/api/projects/' + currentProject.id + '/rl/evaluate', { method: 'POST' }),
      fetch('/api/projects/' + currentProject.id + '/rl-trainer/status').catch(() => null)
    ]);

    if (!evalRes.ok) throw new Error(await evalRes.text());
    const data = await evalRes.json();

    let trainerData = null;
    if (trainerRes && trainerRes.ok) {
      try {
        const tJson = await trainerRes.json();
        trainerData = tJson.trainer_status || null;
      } catch (e) {
        console.warn('RL trainer json parse err', e);
      }
    }

    const contentDiv = document.getElementById('rlContent');
    const loadingDiv = document.getElementById('rlLoading');
    loadingDiv.style.display = 'none';
    contentDiv.style.display = 'flex';

    const scoreColor = data.average_reward >= 0.8 ? '#107c41' : (data.average_reward >= 0.5 ? '#d97706' : '#d13438');
    const verdictBadge = data.verdict === 'OPTIMAL' ? 'badge-success' : (data.verdict === 'ACCEPTABLE' ? 'badge-warning' : 'badge-danger');

    const evaluations = Array.isArray(data.evaluations) ? data.evaluations : [];

    const activeAdapter = trainerData ? trainerData.active_adapter : null;
    const activeAdapterHtml = activeAdapter
      ? `<span class="badge badge-success" style="font-size:0.75rem; word-break:break-all;"><i class="fa-solid fa-check"></i> ${escapeRlTrainerHtml(activeAdapter.adapter_id)}</span>`
      : `<span class="badge" style="background:#64748b; color:white; font-size:0.72rem;"><i class="fa-solid fa-microchip"></i> Base Foundation (Zero-Shot)</span>`;

    const checkpoints = (trainerData && trainerData.checkpoints) ? trainerData.checkpoints : [];
    const checkpointsRows = checkpoints.map(ck => {
      const isCurrentActive = activeAdapter && activeAdapter.adapter_id === ck.checkpoint_id;
      return `
        <tr style="border-bottom:1px solid var(--border-subtle);">
          <td style="padding:6px 10px; font-family:monospace; font-weight:700; font-size:0.76rem; color:var(--primary);">${escapeRlTrainerHtml(ck.checkpoint_id)}</td>
          <td style="padding:6px 10px; text-align:center;">${escapeRlTrainerHtml(ck.epoch || 3)}</td>
          <td style="padding:6px 10px; text-align:center; color:#107c41; font-weight:600;">${escapeRlTrainerHtml(ck.dpo_pairs_count || '--')} pairs</td>
          <td style="padding:6px 10px; text-align:center; font-family:monospace;">${rlTrainerNumber(ck.loss).toFixed(4)}</td>
          <td style="padding:6px 10px; text-align:center; color:#0078d4; font-weight:700;">+${rlTrainerNumber(ck.reward_margin).toFixed(3)}</td>
          <td style="padding:6px 10px; font-size:0.72rem; color:var(--text-secondary);">${escapeRlTrainerHtml(ck.created_at ? String(ck.created_at).replace('T', ' ').slice(0, 19) : '--')}</td>
          <td style="padding:6px 10px; text-align:center;">
            ${isCurrentActive 
              ? `<span class="badge badge-success"><i class="fa-solid fa-circle-check"></i> Đang Kích Hoạt</span>`
              : `<button class="btn btn-secondary" data-adapter-id="${escapeRlTrainerHtml(ck.checkpoint_id)}" style="padding:2px 8px; font-size:0.72rem;" onclick="activateRlAdapterUI(this.dataset.adapterId, this)"><i class="fa-solid fa-bolt"></i> Kích Hoạt</button>`
            }
          </td>
        </tr>
      `;
    }).join('') || '<tr><td colspan="7" style="text-align:center; padding:10px; color:var(--text-secondary); font-size:0.75rem;">Chưa có checkpoint LoRA nào được huấn luyện. Bấm "Kích Hoạt Huấn Luyện DPO" để bắt đầu chu trình tự tiến hóa.</td></tr>';

    const buffer = trainerData ? trainerData.buffer : { total_trajectories: data.trajectories_count || 0, optimal_samples: 0, suboptimal_samples: 0, threshold: 5, ready_to_train: false };
    const job = (trainerData && trainerData.job) ? trainerData.job : { status: 'IDLE', progress_percent: 0, current_epoch: 0, total_epochs: 3, current_step: 0, total_steps: 0, loss: 0.0, reward_margin: 0.0 };

    contentDiv.innerHTML = `
      <div style="font-size:0.8rem; color:var(--text-secondary);">
        Khung đánh giá học tăng cường (Harnessed Agentic RL) tương thích chuẩn <b>Microsoft Agent Lightning & verl</b>. Tự động chấm điểm Agent trên 5 tiêu chí thực tế để làm tín hiệu thưởng (Reward Signal) cho chu trình tự học khép kín của mô hình.
      </div>

      <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap:10px;">
        <div style="background:#fffbeb; border:1px solid #fef3c7; border-radius:8px; padding:12px 14px;">
          <div style="font-size:0.72rem; color:#92400e; text-transform:uppercase; font-weight:700;">Điểm Thưởng Trung Bình (R_avg)</div>
          <div style="font-size:1.6rem; font-weight:700; color:${scoreColor}; margin-top:2px;">
            ${rlTrainerNumber(data.average_reward).toFixed(3)} &nbsp;<span class="badge ${verdictBadge}" style="font-size:0.72rem; vertical-align:middle;">${escapeRlTrainerHtml(data.verdict)}</span>
          </div>
        </div>
        <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:12px 14px;">
          <div style="font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;">Rollout Trajectories</div>
          <div style="font-size:1.6rem; font-weight:700; color:#0078d4; margin-top:2px;">${escapeRlTrainerHtml(buffer.total_trajectories || data.trajectories_count || 0)} Mẫu</div>
        </div>
        <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:12px 14px;">
          <div style="font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;">Model Checkpoint Active</div>
          <div style="margin-top:6px;">${activeAdapterHtml}</div>
        </div>
        <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:12px 14px;">
          <div style="font-size:0.72rem; color:var(--text-secondary); text-transform:uppercase; font-weight:700;">Agent Lightning / verl Engine</div>
          <div style="font-size:1.1rem; font-weight:700; color:#107c41; margin-top:6px;">
            <i class="fa-solid fa-circle-check"></i> ACTIVE_RL_READY
          </div>
        </div>
      </div>

      <!-- Active RL Trainer Panel -->
      <div style="background:#ffffff; border:1px solid #bae6fd; border-radius:8px; padding:12px; box-shadow:0 1px 3px rgba(0,0,0,0.04);">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
          <div>
            <div style="font-weight:700; font-size:0.88rem; color:#0369a1; display:flex; align-items:center; gap:6px;">
              <i class="fa-solid fa-arrows-rotate fa-spin" style="--fa-animation-duration: 8s;"></i> Chu Trình Tự Tiến Hóa (Active RL Closed-Loop Trainer)
            </div>
            <div style="font-size:0.74rem; color:var(--text-secondary); margin-top:2px;">
              Định dạng DPO Preference Alignment (Chosen vs Rejected) • Cập nhật trọng số LoRA Adapter • Tương thích verl & Agent Lightning
            </div>
          </div>
          <div style="display:flex; gap:8px;">
            <button class="btn btn-primary" id="btnTriggerTrainer" style="padding:5px 12px; font-size:0.76rem;" onclick="triggerRlTrainerUI(this)" ${job.status === 'TRAINING' ? 'disabled' : ''}>
              <i class="fa-solid fa-rocket"></i> ${job.status === 'TRAINING' ? 'Đang Huấn Luyện DPO...' : 'Kích Hoạt Huấn Luyện DPO'}
            </button>
          </div>
        </div>

        <div id="rlTrainerStatusCard" style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:6px; padding:10px; font-size:0.76rem;">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
            <div>
              Bộ Đệm Trajectory: 
              <span class="badge" style="background:#e0f2fe; color:#0369a1; font-weight:700;">${escapeRlTrainerHtml(buffer.total_trajectories || 0)} Tổng</span>
              <span class="badge badge-success" style="margin-left:4px;">${escapeRlTrainerHtml(buffer.optimal_samples || 0)} Optimal (Chosen)</span>
              <span class="badge badge-warning" style="margin-left:4px;">${escapeRlTrainerHtml(buffer.suboptimal_samples || 0)} Suboptimal (Rejected)</span>
              <span style="color:var(--text-secondary); margin-left:6px;">(Ngưỡng tự học: ${escapeRlTrainerHtml(buffer.threshold || 0)} mẫu tối ưu)</span>
            </div>
            <div id="rlTrainerJobBadge">
              ${job.status === 'TRAINING' 
                ? `<span class="badge badge-info"><i class="fa-solid fa-spinner fa-spin"></i> TRAINING (${rlTrainerNumber(job.progress_percent)}%)</span>`
                : (job.status === 'COMPLETED' 
                  ? `<span class="badge badge-success"><i class="fa-solid fa-check"></i> HOÀN TẤT GẦN NHẤT</span>`
                  : `<span class="badge" style="background:#e2e8f0; color:#475569;">IDLE</span>`)
              }
            </div>
          </div>

          <div id="rlTrainerLiveProgress" style="${job.status === 'TRAINING' ? 'display:block;' : 'display:none;'} margin-top:8px;">
            <div style="background:#e2e8f0; border-radius:999px; height:8px; overflow:hidden; margin:4px 0;">
              <div id="rlTrainerProgressBar" style="background:#0078d4; width:${Math.max(0, Math.min(100, rlTrainerNumber(job.progress_percent)))}%; height:100%; transition:width 0.3s;"></div>
            </div>
            <div style="display:flex; justify-content:space-between; font-size:0.72rem; color:var(--text-secondary); margin-top:2px;">
              <span id="rlTrainerStepText">Epoch ${escapeRlTrainerHtml(job.current_epoch)}/${escapeRlTrainerHtml(job.total_epochs)} (Bước ${escapeRlTrainerHtml(job.current_step)}/${escapeRlTrainerHtml(job.total_steps)})</span>
              <span id="rlTrainerMetricText">Loss DPO: <b>${rlTrainerNumber(job.loss).toFixed(4)}</b> | Margin ΔR: <b>+${rlTrainerNumber(job.reward_margin).toFixed(3)}</b></span>
            </div>
          </div>

          ${job.status === 'COMPLETED' && job.checkpoint_id ? `
            <div id="rlTrainerCompletedBanner" style="margin-top:6px; color:#107c41; font-weight:600;">
              <i class="fa-solid fa-circle-check"></i> Checkpoint ${escapeRlTrainerHtml(job.checkpoint_id)} đã sẵn sàng với DPO Loss = ${rlTrainerNumber(job.loss).toFixed(4)}, Margin Gain = +${rlTrainerNumber(job.reward_margin).toFixed(3)}!
            </div>
          ` : ''}
        </div>

        <!-- Checkpoints Table -->
        <div style="margin-top:8px;">
          <div style="font-weight:600; font-size:0.78rem; color:var(--text-secondary); margin-bottom:4px;">
            <i class="fa-solid fa-layer-group"></i> Checkpoints LoRA Adapter Đã Huấn Luyện:
          </div>
          <table style="width:100%; border-collapse:collapse; font-size:0.75rem; background:#ffffff; border:1px solid var(--border-subtle); border-radius:6px; overflow:hidden;">
            <thead>
              <tr style="background:#f8f9fa; text-align:left; border-bottom:1px solid var(--border-subtle);">
                <th style="padding:6px 10px;">Mã Checkpoint</th>
                <th style="padding:6px 10px; text-align:center;">Epochs</th>
                <th style="padding:6px 10px; text-align:center;">Cặp DPO</th>
                <th style="padding:6px 10px; text-align:center;">Loss DPO</th>
                <th style="padding:6px 10px; text-align:center;">Reward Margin</th>
                <th style="padding:6px 10px;">Thời Gian Tạo</th>
                <th style="padding:6px 10px; text-align:center;">Hành Động</th>
              </tr>
            </thead>
            <tbody id="rlCheckpointsBody">
              ${checkpointsRows}
            </tbody>
          </table>
        </div>
      </div>

      <div style="background:#f8fafd; border:1px solid var(--border-subtle); border-radius:8px; padding:12px;">
        <div style="font-weight:700; font-size:0.85rem; color:#d97706; margin-bottom:8px;"><i class="fa-solid fa-sliders"></i> Trọng Số Hàm Thưởng Đa Chiều (Multi-Dimensional Reward Weights):</div>
        <div style="display:flex; gap:12px; flex-wrap:wrap; font-size:0.78rem;">
          <div style="background:#ffffff; border:1px solid var(--border-subtle); padding:6px 10px; border-radius:6px;">
            <b>Unit Tests:</b> <span style="color:#0078d4; font-weight:700;">35%</span> (Pass rate 100%)
          </div>
          <div style="background:#ffffff; border:1px solid var(--border-subtle); padding:6px 10px; border-radius:6px;">
            <b>SAST Security:</b> <span style="color:#107c41; font-weight:700;">25%</span> (0-CWE, không rò rỉ secret)
          </div>
          <div style="background:#ffffff; border:1px solid var(--border-subtle); padding:6px 10px; border-radius:6px;">
            <b>Bounded Contexts:</b> <span style="color:#8e24aa; font-weight:700;">15%</span> (Không coupling trực tiếp)
          </div>
          <div style="background:#ffffff; border:1px solid var(--border-subtle); padding:6px 10px; border-radius:6px;">
            <b>Contract Guard:</b> <span style="color:#5c2d91; font-weight:700;">15%</span> (Tuân thủ OpenAPI/Events)
          </div>
          <div style="background:#ffffff; border:1px solid var(--border-subtle); padding:6px 10px; border-radius:6px;">
            <b>Token Efficiency:</b> <span style="color:#005a9e; font-weight:700;">10%</span> (Dưới ngân sách)
          </div>
        </div>
      </div>

      <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
        <div style="font-weight:700; font-size:0.88rem; color:var(--primary);"><i class="fa-solid fa-list-check"></i> Bảng Đánh Giá Điểm Thưởng Từng Task:</div>
        <div style="display:flex; gap:8px;">
          <button class="btn btn-secondary" style="padding:5px 12px; font-size:0.76rem;" onclick="openAgenticRlModal()"><i class="fa-solid fa-rotate"></i> Chấm Lại Điểm Thưởng</button>
          <button class="btn btn-success" style="padding:5px 14px; font-size:0.76rem;" onclick="exportRlTrainingDatasetUI(this)"><i class="fa-solid fa-file-export"></i> Xuất Dataset Huấn Luyện JSONL</button>
        </div>
      </div>

      <div id="rlExportNotification" style="display:none; background:#ecfdf5; border:1px solid #a7f3d0; border-radius:6px; padding:10px; font-size:0.78rem; color:#065f46;"></div>

      <table style="width:100%; border-collapse:collapse; font-size:0.8rem; background:#ffffff; border:1px solid var(--border-subtle); border-radius:6px; overflow:hidden;">
        <thead>
          <tr style="background:#f3f4f6; text-align:left; border-bottom:1px solid var(--border-subtle);">
            <th style="padding:8px 10px;">Task</th>
            <th style="padding:8px 10px;">Module</th>
            <th style="padding:8px 10px;">Đánh Giá</th>
            <th style="padding:8px 10px;">Reward Score</th>
            <th style="padding:8px 10px;">Chi Tiết 5 Thành Phần</th>
          </tr>
        </thead>
        <tbody id="rlEvaluationRows">
          <tr id="rlEvaluationEmpty" style="display:none;"><td colspan="5" style="text-align:center; padding:12px;">Chưa có task nào được đánh giá.</td></tr>
        </tbody>
      </table>
    `;

    const evaluationRows = contentDiv.querySelector('#rlEvaluationRows');
    if (!evaluations.length) {
      evaluationRows.querySelector('#rlEvaluationEmpty').style.display = '';
    } else {
      const appendCell = (row, value, cssText = '') => {
        const cell = document.createElement('td');
        if (cssText) cell.style.cssText = cssText;
        cell.textContent = value == null ? '--' : String(value);
        row.appendChild(cell);
        return cell;
      };
      const renderComponentScore = (components, key) => {
        const component = components && components[key];
        return component && component.score != null ? component.score : '--';
      };

      evaluations.forEach(te => {
        const row = document.createElement('tr');
        appendCell(row, te.task_id, 'font-weight:700; white-space:nowrap; padding:8px 10px;');
        appendCell(row, te.module_name || '--', 'font-family:monospace; font-size:0.76rem; color:var(--primary); padding:8px 10px;');

        const verdictCell = document.createElement('td');
        verdictCell.style.padding = '8px 10px';
        const verdictBadge = document.createElement('span');
        verdictBadge.className = `badge ${te.verdict === 'OPTIMAL' ? 'badge-success' : (te.verdict === 'ACCEPTABLE' ? 'badge-warning' : 'badge-danger')}`;
        verdictBadge.textContent = te.verdict == null ? '--' : String(te.verdict);
        verdictCell.appendChild(verdictBadge);
        row.appendChild(verdictCell);

        const reward = Number(te.total_reward);
        const safeReward = Number.isFinite(reward) ? reward : 0;
        appendCell(row, Number.isFinite(reward) ? String(reward) : '--', `font-weight:700; color:${safeReward >= 0.8 ? '#107c41' : (safeReward >= 0.5 ? '#d97706' : '#d13438')}; padding:8px 10px;`);

        const detailsCell = document.createElement('td');
        detailsCell.style.cssText = 'font-size:0.75rem; padding:8px 10px;';
        const components = te.components || {};
        detailsCell.append(
          document.createTextNode('Unit: '),
          Object.assign(document.createElement('b'), { textContent: String(renderComponentScore(components, 'unit_test')) }),
          document.createTextNode(' | SAST: '),
          Object.assign(document.createElement('b'), { textContent: String(renderComponentScore(components, 'sast_security')) }),
          document.createTextNode(' | Iso: '),
          Object.assign(document.createElement('b'), { textContent: String(renderComponentScore(components, 'subsystem_isolation')) }),
          document.createTextNode(' | Contract: '),
          Object.assign(document.createElement('b'), { textContent: String(renderComponentScore(components, 'contract_conformance')) })
        );
        if (Array.isArray(te.penalties) && te.penalties.length) {
          const penalty = document.createElement('div');
          penalty.style.cssText = 'color:#d13438; font-size:0.72rem; margin-top:2px;';
          const icon = document.createElement('i');
          icon.className = 'fa-solid fa-triangle-exclamation';
          penalty.append(icon, document.createTextNode(` ${te.penalties.map(String).join('; ')}`));
          detailsCell.appendChild(penalty);
        }
        row.appendChild(detailsCell);
        evaluationRows.insertBefore(row, evaluationRows.querySelector('#rlEvaluationEmpty'));
      });
    }

    if (job.status === 'TRAINING') {
      startRlTrainerPolling(currentProject.id);
    }
  } catch (err) {
    const loading = document.getElementById('rlLoading');
    const error = document.createElement('span');
    error.style.color = 'var(--danger)';
    const icon = document.createElement('i');
    icon.className = 'fa-solid fa-circle-exclamation';
    error.append(icon, document.createTextNode(` Lỗi: ${err.message}`));
    loading.replaceChildren(error);
  }
}

function closeAgenticRlModal() {
  if (rlTrainerPollTimer) {
    clearInterval(rlTrainerPollTimer);
    rlTrainerPollTimer = null;
  }
  const m = document.getElementById('agenticRlModal');
  if (m) m.style.display = 'none';
}

function startRlTrainerPolling(projectId) {
  if (rlTrainerPollTimer) clearInterval(rlTrainerPollTimer);
  rlTrainerPollTimer = setInterval(async () => {
    try {
      const res = await fetch('/api/projects/' + projectId + '/rl-trainer/status');
      if (!res.ok) return;
      const json = await res.json();
      const tStatus = json.trainer_status;
      if (!tStatus) return;

      const job = tStatus.job || {};
      const liveProg = document.getElementById('rlTrainerLiveProgress');
      const pBar = document.getElementById('rlTrainerProgressBar');
      const stepTxt = document.getElementById('rlTrainerStepText');
      const metricTxt = document.getElementById('rlTrainerMetricText');
      const badge = document.getElementById('rlTrainerJobBadge');
      const triggerBtn = document.getElementById('btnTriggerTrainer');

      if (job.status === 'TRAINING') {
        if (liveProg) liveProg.style.display = 'block';
        if (pBar) pBar.style.width = Math.max(0, Math.min(100, rlTrainerNumber(job.progress_percent))) + '%';
        if (stepTxt) stepTxt.innerText = `Epoch ${job.current_epoch}/${job.total_epochs} (Bước ${job.current_step}/${job.total_steps})`;
        if (metricTxt) metricTxt.innerHTML = `Loss DPO: <b>${rlTrainerNumber(job.loss).toFixed(4)}</b> | Margin ΔR: <b>+${rlTrainerNumber(job.reward_margin).toFixed(3)}</b>`;
        if (badge) badge.innerHTML = `<span class="badge badge-info"><i class="fa-solid fa-spinner fa-spin"></i> TRAINING (${rlTrainerNumber(job.progress_percent)}%)</span>`;
        if (triggerBtn) {
          triggerBtn.disabled = true;
          triggerBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Đang Huấn Luyện DPO...`;
        }
      } else {
        clearInterval(rlTrainerPollTimer);
        rlTrainerPollTimer = null;
        if (triggerBtn) {
          triggerBtn.disabled = false;
          triggerBtn.innerHTML = `<i class="fa-solid fa-rocket"></i> Kích Hoạt Huấn Luyện DPO`;
        }
        if (job.status === 'COMPLETED') {
          showToast('Agentic RL Trainer', 'Huấn luyện DPO hoàn tất thành công! Checkpoint: ' + (job.checkpoint_id || ''), 'success');
          openAgenticRlModal();
        } else if (job.status === 'FAILED') {
          showToast('Agentic RL Trainer', 'Huấn luyện thất bại: ' + (job.message || 'Lỗi không xác định'), 'error');
          openAgenticRlModal();
        }
      }
    } catch (e) {
      console.error('Polling error', e);
    }
  }, 1200);
}

async function triggerRlTrainerUI(btn) {
  if (!currentProject) return;
  await withLoading(btn, "Đang khởi tạo DPO Trainer...", async () => {
    const res = await fetch('/api/projects/' + currentProject.id + '/rl-trainer/trigger', { method: 'POST' });
    if (!res.ok) {
      const errText = await res.text();
      throw new Error(errText);
    }
    const data = await res.json();
    showToast('RL Trainer', data.message || 'Đã khởi tạo chu trình huấn luyện DPO thành công!', 'info');
    startRlTrainerPolling(currentProject.id);
  });
}

async function activateRlAdapterUI(adapterId, btn) {
  if (!currentProject) return;
  await withLoading(btn, "Đang kích hoạt...", async () => {
    const res = await fetch('/api/projects/' + currentProject.id + '/rl-trainer/activate-adapter', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ adapter_id: adapterId })
    });
    if (!res.ok) {
      const errText = await res.text();
      throw new Error(errText);
    }
    const data = await res.json();
    showToast('Model Adapter', `Đã kích hoạt adapter ${adapterId} cho dự án!`, 'success');
    openAgenticRlModal();
  });
}

async function exportRlTrainingDatasetUI(btn) {
  if (!currentProject) return;
  await withLoading(btn, "Đang xuất dataset...", async () => {
    const res = await fetch('/api/projects/' + currentProject.id + '/rl/export', { method: 'POST' });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    const noti = document.getElementById('rlExportNotification');
    if (noti) {
      noti.style.display = 'block';
      noti.innerHTML = `
        <div style="font-weight:700;"><i class="fa-solid fa-circle-check"></i> Đã xuất ${escapeRlTrainerHtml(data.total_samples)} rollout trajectories chuẩn Agent Lightning / verl!</div>
        <div style="font-family:monospace; margin-top:4px;">File: ${escapeRlTrainerHtml(data.export_file)}</div>
        <div style="margin-top:2px;">Điểm thưởng trung bình: <b>${escapeRlTrainerHtml(data.average_reward)}</b> (${escapeRlTrainerHtml(data.optimal_samples)} mẫu tối ưu)</div>
      `;
    }
    showToast('Agentic RL', 'Đã xuất ' + data.total_samples + ' mẫu huấn luyện JSONL', 'success');
  });
}
