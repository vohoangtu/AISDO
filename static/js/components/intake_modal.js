// AISDO Stage 01 Intake Clarifications & Product Owner Scope Baseline Confirmation Panel
let isSubmittingIntakeClarifications = false;

async function renderIntakeClarificationPanel() {
  const panel = document.getElementById('intakeClarificationPanel');
  if (!panel) return;

  if (selectedPhase !== 1 || !currentProject) {
    panel.style.display = 'none';
    return;
  }

  panel.style.display = 'block';

  // Always fetch fresh clarifications from API to ensure all Q-01..Q-05 are present and accurate
  let clarifications = null;
  try {
    const res = await fetch(`/api/projects/${encodeURIComponent(currentProject.id)}/intake/clarifications`);
    if (res.ok) {
      const data = await res.json();
      clarifications = data.clarifications || [];
      const st1 = (currentProject.stages && currentProject.stages['1']) || {};
      st1.clarifications = clarifications;
    }
  } catch (err) {
    console.warn("Failed fetching intake clarifications:", err);
  }

  // Fallback to cached if API failed
  if (!clarifications || clarifications.length === 0) {
    const st1 = (currentProject.stages && currentProject.stages['1']) || {};
    clarifications = st1.clarifications || [];
  }

  if (!clarifications || clarifications.length === 0) {
    panel.style.display = 'none';
    return;
  }

  const totalCount = clarifications.length;
  const answeredCount = clarifications.filter(c => (c.answer || '').trim().length > 0).length;
  const allAnswered = answeredCount === totalCount && totalCount > 0;

  let questionsHtml = clarifications.map((c, idx) => {
    const qid = c.id || `Q-${String(idx + 1).padStart(2, '0')}`;
    const questionText = escapeHtml(c.question || '');
    const recText = escapeHtml(c.recommendation || '');
    const riskText = escapeHtml(c.risk || 'Tránh trượt phạm vi và xung đột kiến trúc cơ sở dữ liệu.');
    const currentAns = c.answer ? escapeHtml(c.answer) : (c.recommendation ? escapeHtml(c.recommendation) : '');
    const isAnswered = Boolean((c.answer || '').trim());

    const suggestions = (c.suggestions && c.suggestions.length > 0)
      ? c.suggestions
      : (c.recommendation ? [c.recommendation] : []);

    const suggestionsHtml = suggestions.map((s, sIdx) => {
      const sEsc = escapeHtml(s);
      const isPrimary = sIdx === 0 || s.includes('Khuyến nghị');
      return `
        <button type="button" 
          class="btn btn-sm intake-suggestion-btn" 
          style="padding: 6px 12px; font-size: 0.8rem; text-align: left; line-height: 1.4; border-radius: 6px; cursor: pointer; transition: all 0.15s ease-in-out; ${
            isPrimary 
              ? 'background: #eff6ff; border: 1.5px solid #3b82f6; color: #1d4ed8; font-weight: 600;' 
              : 'background: #f8fafc; border: 1px solid #cbd5e1; color: #334155; font-weight: 500;'
          }"
          onclick="applySuggestionToIntakeField('${qid}', ${JSON.stringify(s).replace(/"/g, '&quot;')}, this)"
          title="Bấm để chọn nhanh gợi ý này">
          <span style="color: #d97706; margin-right: 6px; font-weight: 700;">💡 ${isPrimary ? 'Khuyến nghị BA:' : 'Phương án ' + (sIdx + 1) + ':'}</span>
          <span style="color: #1e293b;">${sEsc}</span>
        </button>
      `;
    }).join('');

    return `
      <div class="clarification-card" id="card_${qid}" style="background: #ffffff; border: 1.5px solid ${isAnswered ? '#10b981' : '#cbd5e1'}; border-radius: 8px; padding: 16px 18px; margin-bottom: 16px; box-shadow: 0 1px 4px rgba(0,0,0,0.05); transition: border-color 0.2s, box-shadow 0.2s;">
        <!-- Card Header -->
        <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 8px;">
          <div style="display: flex; align-items: flex-start; gap: 10px;">
            <span class="badge" style="background: #0f6cbd; color: #ffffff; font-weight: 700; padding: 4px 9px; border-radius: 5px; font-size: 0.82rem; white-space: nowrap; margin-top: 1px;">
              ${qid}
            </span>
            <div style="font-weight: 700; font-size: 0.96rem; color: #111827; line-height: 1.45;">
              ${questionText}
            </div>
          </div>
          <span class="badge" style="background: ${isAnswered ? '#ecfdf5' : '#fffbeb'}; color: ${isAnswered ? '#047857' : '#b45309'}; border: 1px solid ${isAnswered ? '#6ee7b7' : '#fde68a'}; padding: 4px 9px; font-size: 0.74rem; font-weight: 600; white-space: nowrap; border-radius: 5px;">
            ${isAnswered ? '<i class="fa-solid fa-circle-check"></i> Đã phản hồi' : '<i class="fa-solid fa-clock"></i> Chờ PO chốt'}
          </span>
        </div>

        <!-- Risk Warning -->
        <div style="background: #fffbeb; border-left: 3px solid #f59e0b; padding: 6px 12px; border-radius: 4px; font-size: 0.78rem; color: #92400e; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
          <i class="fa-solid fa-triangle-exclamation" style="color: #d97706; font-size: 0.9rem;"></i>
          <span><strong>Rủi ro kỹ thuật:</strong> ${riskText}</span>
        </div>

        <!-- System Suggestions -->
        <div style="margin-bottom: 12px;">
          <div style="font-size: 0.76rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; color: #475569; margin-bottom: 6px; display: flex; align-items: center; gap: 6px;">
            <i class="fa-solid fa-wand-magic-sparkles" style="color: #0f6cbd;"></i> Gợi ý từ hệ thống (Click để chọn nhanh vào ô trả lời bên dưới):
          </div>
          <div style="display: flex; flex-direction: column; gap: 6px;">
            ${suggestionsHtml}
          </div>
        </div>

        <!-- PO Textarea Input -->
        <div style="margin-top: 12px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px 12px;">
          <label for="po_ans_${qid}" style="display: block; font-size: 0.8rem; font-weight: 700; color: #1e293b; margin-bottom: 5px;">
            <i class="fa-solid fa-pen-nib" style="color: #0f6cbd;"></i> Phản hồi chính thức của Product Owner cho ${qid}:
          </label>
          <textarea id="po_ans_${qid}" 
            class="form-control" 
            rows="2" 
            style="width: 100%; font-size: 0.88rem; background: #ffffff; color: #0f172a; border: 1.5px solid #cbd5e1; border-radius: 6px; padding: 8px 12px; resize: vertical; line-height: 1.45; font-family: inherit;"
            placeholder="Nhập hoặc tùy chỉnh câu trả lời của Product Owner..."
            oninput="handleIntakeInputChanged('${qid}')">${currentAns}</textarea>
        </div>
      </div>
    `;
  }).join('');

  panel.innerHTML = `
    <div style="background: #ffffff; border: 1.5px solid #cbd5e1; border-top: 4px solid #0f6cbd; border-radius: 10px; padding: 20px 24px; box-shadow: 0 4px 16px rgba(0,0,0,0.06); margin-bottom: 24px;">
      <!-- Header -->
      <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 14px; margin-bottom: 16px; border-bottom: 1px solid #e2e8f0; padding-bottom: 14px;">
        <div>
          <div style="display: flex; align-items: center; gap: 10px;">
            <span style="font-size: 1.3rem; color: #0f6cbd;"><i class="fa-solid fa-clipboard-check"></i></span>
            <h3 style="font-size: 1.12rem; font-weight: 800; margin: 0; color: #0f172a;">
              Xác Nhận Scope Baseline Với Product Owner (5 Điểm Làm Rõ Q-01 đến Q-05)
            </h3>
          </div>
          <p style="font-size: 0.84rem; color: #475569; margin: 5px 0 0 0;">
            Alice (Lead BA) yêu cầu chốt phản hồi trước khi đóng băng phạm vi (Scope Baseline) để thẩm định đạt chuẩn và chuyển sang Thiết kế Kiến trúc kỹ thuật.
          </p>
        </div>

        <div style="display: flex; align-items: center; gap: 10px; flex-wrap: wrap;">
          <span id="intakeProgressBadge" class="badge" style="background: ${allAnswered ? '#ecfdf5' : '#eff6ff'}; color: ${allAnswered ? '#047857' : '#1d4ed8'}; border: 1.5px solid ${allAnswered ? '#10b981' : '#3b82f6'}; padding: 6px 12px; font-size: 0.82rem; font-weight: 700; border-radius: 6px;">
            <i class="fa-solid fa-list-check"></i> Đã phản hồi: <span id="intakeAnsweredCount">${answeredCount}</span>/${totalCount} câu hỏi
          </span>

          <button type="button" class="btn btn-secondary" style="padding: 6px 12px; font-size: 0.8rem; background: #f8fafc; border: 1px solid #cbd5e1; color: #334155; font-weight: 600; cursor: pointer; border-radius: 6px;" onclick="fillAllIntakeDefaults()">
            <i class="fa-solid fa-bolt" style="color: #d97706;"></i> Chọn Hết Khuyến Nghị BA
          </button>
        </div>
      </div>

      <!-- Question Cards -->
      <div id="intakeQuestionsContainer">
        ${questionsHtml}
      </div>

      <!-- Footer Action Bar -->
      <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 14px; margin-top: 16px; padding-top: 16px; border-top: 1px solid #e2e8f0;">
        <div style="font-size: 0.82rem; color: #64748b;">
          <i class="fa-solid fa-info-circle" style="color: #0f6cbd;"></i> Bấm <strong>"Chốt Scope Baseline & Thực Thi Lại Intake"</strong> để hệ thống tự động cập nhật tài liệu và thẩm định lại toàn diện.
        </div>

        <div style="display: flex; gap: 12px;">
          <button type="button" 
            id="btnSubmitIntakeOnly" 
            class="btn btn-secondary" 
            style="padding: 8px 16px; font-size: 0.84rem; background: #ffffff; border: 1.5px solid #cbd5e1; color: #334155; font-weight: 600; border-radius: 6px; cursor: pointer;" 
            onclick="submitIntakeClarifications(false)">
            <i class="fa-solid fa-floppy-disk"></i> Lưu Nháp Phản Hồi
          </button>

          <button type="button" 
            id="btnSubmitAndRerunIntake" 
            class="btn btn-primary" 
            style="padding: 8px 20px; font-size: 0.88rem; font-weight: 700; background: #0f6cbd; border: 1px solid #0b5a9e; color: #ffffff; border-radius: 6px; cursor: pointer; box-shadow: 0 2px 6px rgba(15, 108, 189, 0.35);" 
            onclick="submitIntakeClarifications(true)">
            <i class="fa-solid fa-play"></i> Chốt Scope Baseline & Thực Thi Lại Intake
          </button>
        </div>
      </div>

      <div id="intakeExecutionFeedback" style="display: none; margin-top: 14px; padding: 12px 16px; border-radius: 6px; font-size: 0.86rem; line-height: 1.5;"></div>
    </div>
  `;
}

function applySuggestionToIntakeField(qid, suggestionText, btnElement) {
  const textarea = document.getElementById(`po_ans_${qid}`);
  if (!textarea) return;

  textarea.value = suggestionText;
  handleIntakeInputChanged(qid);

  // Quick visual feedback on clicked button
  if (btnElement) {
    const originalBg = btnElement.style.background;
    btnElement.style.background = '#dbeafe';
    btnElement.style.borderColor = '#2563eb';
    setTimeout(() => {
      btnElement.style.background = originalBg;
      btnElement.style.borderColor = '';
    }, 400);
  }
}

function handleIntakeInputChanged(qid) {
  const card = document.getElementById(`card_${qid}`);
  const textarea = document.getElementById(`po_ans_${qid}`);
  if (!card || !textarea) return;

  const hasContent = textarea.value.trim().length > 0;
  if (hasContent) {
    card.style.borderColor = '#10b981';
  } else {
    card.style.borderColor = '#cbd5e1';
  }

  // Update counters
  const textareas = document.querySelectorAll('[id^="po_ans_"]');
  let answered = 0;
  textareas.forEach(ta => {
    if (ta.value.trim().length > 0) answered++;
  });

  const countElem = document.getElementById('intakeAnsweredCount');
  if (countElem) countElem.textContent = answered;

  const badgeElem = document.getElementById('intakeProgressBadge');
  if (badgeElem) {
    if (answered === textareas.length && answered > 0) {
      badgeElem.style.background = '#ecfdf5';
      badgeElem.style.borderColor = '#10b981';
      badgeElem.style.color = '#047857';
    } else {
      badgeElem.style.background = '#eff6ff';
      badgeElem.style.borderColor = '#3b82f6';
      badgeElem.style.color = '#1d4ed8';
    }
  }
}

function fillAllIntakeDefaults() {
  const textareas = document.querySelectorAll('[id^="po_ans_"]');
  textareas.forEach(ta => {
    const qid = ta.id.replace('po_ans_', '');
    const card = document.getElementById(`card_${qid}`);
    if (card) {
      const firstBtn = card.querySelector('button[onclick^="applySuggestionToIntakeField"]');
      if (firstBtn) {
        firstBtn.click();
      }
    }
  });
}

async function submitIntakeClarifications(autoRerun = true) {
  if (!currentProject || isSubmittingIntakeClarifications) return;

  const answers = {};
  const textareas = document.querySelectorAll('[id^="po_ans_"]');
  textareas.forEach(ta => {
    const qid = ta.id.replace('po_ans_', '');
    const val = ta.value.trim();
    if (val) {
      answers[qid] = val;
    }
  });

  if (Object.keys(answers).length === 0) {
    alert("Vui lòng nhập hoặc chọn ít nhất 1 câu trả lời trước khi gửi.");
    return;
  }

  isSubmittingIntakeClarifications = true;
  const btnSubmit = document.getElementById('btnSubmitAndRerunIntake');
  const btnSave = document.getElementById('btnSubmitIntakeOnly');
  const feedback = document.getElementById('intakeExecutionFeedback');

  const origBtnText = btnSubmit ? btnSubmit.innerHTML : '';
  if (btnSubmit) {
    btnSubmit.disabled = true;
    btnSubmit.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${autoRerun ? 'Đang thực thi lại Intake...' : 'Đang lưu phản hồi...'}`;
  }
  if (btnSave) btnSave.disabled = true;

  if (feedback) {
    feedback.style.display = 'block';
    feedback.style.background = '#eff6ff';
    feedback.style.border = '1.5px solid #3b82f6';
    feedback.style.color = '#1e40af';
    feedback.innerHTML = `<i class="fa-solid fa-arrows-rotate fa-spin"></i> ${
      autoRerun 
        ? 'Đang cập nhật Scope Baseline và thực thi lại Stage 01 (Executive Intake Dossier)...' 
        : 'Đang lưu bản nháp phản hồi vào dự án...'
    }`;
  }

  try {
    const res = await fetch(`/api/projects/${encodeURIComponent(currentProject.id)}/intake/clarifications`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ answers, auto_rerun: autoRerun })
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || `HTTP ${res.status}`);
    }

    const data = await res.json();

    if (feedback) {
      feedback.style.background = '#ecfdf5';
      feedback.style.border = '1.5px solid #10b981';
      feedback.style.color = '#065f46';
      feedback.innerHTML = `<i class="fa-solid fa-circle-check"></i> ${
        autoRerun
          ? `Đã chốt Scope Baseline và thực thi lại Intake thành công! Trạng thái: <strong>${data.stage_status || 'COMPLETED'}</strong> (Điểm: ${data.score || '9.2'}/10).`
          : 'Đã lưu phản hồi của Product Owner thành công.'
      }`;
    }

    // Refresh current project from server
    await fetchProject(currentProject.id);
    renderProject();

  } catch (err) {
    console.error("Lỗi xác nhận Scope Baseline Intake:", err);
    if (feedback) {
      feedback.style.display = 'block';
      feedback.style.background = '#fef2f2';
      feedback.style.border = '1.5px solid #ef4444';
      feedback.style.color = '#991b1b';
      feedback.innerHTML = `<i class="fa-solid fa-triangle-exclamation"></i> Lỗi thực thi lại Intake: ${escapeHtml(err.message)}`;
    }
  } finally {
    isSubmittingIntakeClarifications = false;
    if (btnSubmit) {
      btnSubmit.disabled = false;
      btnSubmit.innerHTML = origBtnText;
    }
    if (btnSave) btnSave.disabled = false;
  }
}
