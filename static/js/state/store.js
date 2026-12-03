// AISDO Reactive Store & Core Utilities
let currentProject = null;
let selectedPhase = 1;
let selectedVersion = null;
let selectedSectionKey = null;

const STAGES = [
  { id: 1, code: 'INTAKE', name: '01 Intake', icon: 'fa-inbox', desc: 'Tiếp nhận' },
  { id: 2, code: 'DISCOVERY_PRD', name: '02 PRD', icon: 'fa-file-lines', gate: 'gate_1', desc: 'Gate 1: PRD' },
  { id: 3, code: 'ARCHITECTURE', name: '03 Arch', icon: 'fa-cubes', gate: 'gate_2', desc: 'Gate 2: Kiến trúc' },
  { id: 4, code: 'PLANNING', name: '04 Planning', icon: 'fa-list-check', desc: 'WBS Sprint' },
  { id: 5, code: 'DEVELOPMENT', name: '05 Dev', icon: 'fa-code', desc: 'Mã nguồn' },
  { id: 6, code: 'QA_SECURITY', name: '06 QA & Sec', icon: 'fa-shield-halved', desc: 'Kiểm thử' },
  { id: 7, code: 'RELEASE_APPROVAL', name: '07 Release', icon: 'fa-stamp', gate: 'gate_3', desc: 'Gate 3: Release' },
  { id: 8, code: 'DEPLOY_OPERATE', name: '08 Deploy', icon: 'fa-rocket', desc: 'Vận hành' },
  { id: 9, code: 'CLOSE_LEARN', name: '09 Close', icon: 'fa-box-archive', desc: 'Nghiệm thu' }
];

async function fetchProjects() {
  try {
    const res = await fetch('/api/projects');
    const list = await res.json();
    if (!Array.isArray(list)) {
      console.warn("fetchProjects received non-array response:", list);
      return;
    }
    const sel = document.getElementById('projectSelector');
    if (!sel) return;
    sel.innerHTML = '';
    list.forEach(p => {
      const opt = document.createElement('option');
      opt.value = p.id;
      const scenarioMark = p.delivery_scenario ? ` / ${p.delivery_scenario}` : '';
      opt.textContent = `${p.name} (${p.project_type}${scenarioMark})`;
      sel.appendChild(opt);
    });
    if (list.length > 0) {
      if (!currentProject || !list.find(x => x.id === currentProject.id)) {
        loadProject(list[0].id);
      } else {
        loadProject(currentProject.id);
      }
    }
  } catch (err) {
    console.error("fetchProjects error:", err);
  }
}

async function loadProject(id) {
  try {
    const res = await fetch(`/api/projects/${id}`);
    if (!res.ok) {
      console.warn(`Failed to load project ${id}: HTTP ${res.status}`);
      return;
    }
    const data = await res.json();
    if (!data || data.detail) {
      console.warn(`Invalid project data for ${id}:`, data);
      return;
    }
    currentProject = data;
    const sel = document.getElementById('projectSelector');
    if (sel) sel.value = id;
    selectedPhase = (currentProject.workflow && currentProject.workflow.current_stage) || 1;
    if (window.aisdoStream) {
      window.aisdoStream.connect(id, (act) => {
        updateActivityHud(act);
      });
    }
    renderProject();
  } catch (err) {
    console.error("loadProject error:", err);
  }
}

function switchProject(id) {
  loadProject(id);
}

function selectPhase(num) {
  selectedPhase = num;
  selectedVersion = null;
  selectedSectionKey = null;
  renderProject();
}

function copyMermaidCode(btn, code) {
  navigator.clipboard.writeText(code).then(() => {
    showToast('Mermaid', 'Đã sao chép mã Mermaid vào clipboard', 'success');
  });
}

function escapeStoreHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

function insertSanitizedMermaidSvg(container, svg) {
  if (!container || typeof svg !== 'string') return false;
  // Normalize HTML void tags inside foreignObject so XML parser does not reject <br>
  const xmlSafeSvg = svg
    .replace(/<br\s*>/gi, '<br/>')
    .replace(/<hr\s*>/gi, '<hr/>');
  const parsed = new DOMParser().parseFromString(xmlSafeSvg, 'image/svg+xml');
  const root = parsed.documentElement;
  if (root.localName !== 'svg' || root.namespaceURI !== 'http://www.w3.org/2000/svg' ||
      parsed.querySelector('parsererror')) return false;

  const forbiddenElements = new Set([
    'script', 'iframe', 'object', 'embed', 'audio', 'video', 'img', 'form',
    'input', 'button', 'textarea', 'select', 'link', 'meta', 'base', 'a',
    'animate', 'animateTransform', 'animateMotion', 'set'
  ]);
  const elements = [root, ...root.querySelectorAll('*')];
  for (const element of elements) {
    if (forbiddenElements.has(element.localName.toLowerCase())) {
      element.remove();
      continue;
    }
    for (const attr of Array.from(element.attributes)) {
      const name = attr.name.toLowerCase();
      const value = attr.value.trim();
      if (name.startsWith('on') || name === 'src' ||
          ((name === 'href' || name.endsWith(':href')) && value && !value.startsWith('#')) ||
          (/url\s*\(/i.test(value) && /url\s*\(\s*["']?(?!#)/i.test(value)) ||
          /(?:javascript|vbscript)\s*:/i.test(value) || /expression\s*\(/i.test(value)) {
        element.removeAttribute(attr.name);
      }
    }
    if (element.localName === 'style') {
      const css = element.textContent || '';
      if (/@import|url\s*\(\s*["']?(?!#)|expression\s*\(|javascript\s*:/i.test(css)) element.remove();
    }
  }

  // Keep Mermaid's generated stylesheet inside an SVG-only wrapper. Some
  // Mermaid versions scope CSS with selectors that can escape to SVG siblings
  // when callers insert the SVG directly into a mixed-content container.
  const isolatedSvg = document.createElement('div');
  isolatedSvg.className = 'mermaid-svg-isolation';
  isolatedSvg.style.display = 'contents';
  isolatedSvg.appendChild(document.importNode(root, true));
  container.replaceChildren(isolatedSvg);
  return true;
}

function sanitizeMermaid(raw) {
  if (!raw) return "";
  let text = raw.trim();
  text = text.replace(/^```(?:mermaid)?\s*/i, '').replace(/\s*```$/i, '').trim();

  // 1. Quadrant Chart cleanup
  if (/^quadrantChart/i.test(text)) {
    let lines = text.split('\n');
    let clean = [];
    for (let line of lines) {
      let l = line.trim();
      if (!l) continue;
      l = l.replace(/["'()]/g, '');
      clean.push(l);
    }
    return clean.join('\n');
  }

  // 2. Flowchart cleanup (graph TD / flowchart TD)
  if (/^(?:graph|flowchart)\s+/i.test(text)) {
    text = text.replace(/-->\|([^"\|\n]*[+&/<>,][^"\|\n]*)\|/g, '-->|"$1"|');
    text = text.replace(/---\|([^"\|\n]*[+&/<>,][^"\|\n]*)\|/g, '---|"$1"|');
    text = text.replace(/([a-zA-Z0-9_-]+)\[\(([^"\]\n]*[+&/<>,][^"\]\n]*)\)\]/g, '$1[("$2")]');
    text = text.replace(/([a-zA-Z0-9_-]+)\[([^"\]\n]*[+&/<>,][^"\]\n]*)\]/g, '$1["$2"]');
  }

  // 3. State diagram cleanup (stateDiagram / stateDiagram-v2)
  if (/^stateDiagram/i.test(text)) {
    text = text.replace(/<->/g, 'qua lại');
    text = text.replace(/\b([A-Z0-9]+)-([A-Z0-9]+)\b/g, '$1_$2');
  }

  return text;
}

function cleanMarkdownTags(mdText) {
  if (!mdText) return '';
  let t = String(mdText);
  t = t.replace(/<\/?final_answer>/gi, '');
  t = t.replace(/<think>[\s\S]*?<\/think>/gi, '');
  return t.trim();
}

function sanitizeRenderedMarkdown(markdownHtml) {
  const allowedTags = new Set([
    'A', 'BLOCKQUOTE', 'BR', 'CODE', 'DEL', 'EM', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6',
    'HR', 'IMG', 'LI', 'OL', 'P', 'PRE', 'STRONG', 'TABLE', 'TBODY', 'TD', 'TH',
    'THEAD', 'TR', 'UL'
  ]);
  const template = document.createElement('template');
  template.innerHTML = markdownHtml;

  const cleanChildren = (parent) => {
    Array.from(parent.childNodes).forEach(node => {
      if (node.nodeType !== Node.ELEMENT_NODE) return;
      const tag = node.tagName;
      if (!allowedTags.has(tag)) {
        if (['SCRIPT', 'STYLE', 'IFRAME', 'OBJECT', 'EMBED', 'SVG', 'MATH', 'FORM'].includes(tag)) {
          node.remove();
        } else {
          cleanChildren(node);
          node.replaceWith(...Array.from(node.childNodes));
        }
        return;
      }

      Array.from(node.attributes).forEach(attr => {
        const name = attr.name.toLowerCase();
        const permitted = (tag === 'A' && ['href', 'title'].includes(name)) ||
          (tag === 'IMG' && ['src', 'alt', 'title'].includes(name)) ||
          (['CODE', 'PRE'].includes(tag) && name === 'class');
        if (!permitted) {
          node.removeAttribute(attr.name);
          return;
        }
        if (name === 'class' && !/^[a-zA-Z0-9 _-]*$/.test(attr.value)) {
          node.removeAttribute(attr.name);
        }
        if (name === 'href' || name === 'src') {
          try {
            const url = new URL(attr.value, window.location.href);
            const safeProtocol = ['http:', 'https:'].includes(url.protocol) ||
              (name === 'href' && url.protocol === 'mailto:');
            const safeImageSource = name !== 'src' ||
              (url.origin === window.location.origin && url.pathname.startsWith('/static/'));
            if (!safeProtocol || !safeImageSource) node.removeAttribute(attr.name);
          } catch (_) {
            node.removeAttribute(attr.name);
          }
        }
      });
      cleanChildren(node);
    });
  };

  cleanChildren(template.content);
  return template.content;
}

async function renderMarkdownWithMermaid(mdText) {
  const container = document.getElementById('markdownContent');
  if (!container) return;
  const cleanMd = cleanMarkdownTags(mdText);
  const safeContent = sanitizeRenderedMarkdown(marked.parse(cleanMd || ''));
  container.replaceChildren(safeContent);

  if (typeof mermaid === 'undefined') return;

  const blocks = container.querySelectorAll('pre code.language-mermaid');
  if (!blocks || blocks.length === 0) return;

  for (let i = 0; i < blocks.length; i++) {
    const block = blocks[i];
    const raw = block.textContent.trim();
    const pre = block.parentElement;
    const cleanCode = sanitizeMermaid(raw);
    const chartId = 'mm_' + Math.random().toString(36).substring(2, 9);
    const wrap = document.createElement('div');
    wrap.className = 'mermaid-container';
    pre.replaceWith(wrap);

    try {
      const { svg } = await mermaid.render(chartId, cleanCode);
      insertSanitizedMermaidSvg(wrap, svg);
    } catch (err) {
      console.warn('Mermaid render error:', err);
      let fallbackSuccess = false;
      if (/^graph\s+/i.test(cleanCode)) {
        try {
          const simpler = cleanCode.replace(/\[\("?(.*?)"?\)\]/g, '["$1"]').replace(/\|"?(.*?)"?\|/g, '');
          const fId = 'fb_' + Math.random().toString(36).substring(2, 9);
          const { svg: fbSvg } = await mermaid.render(fId, simpler);
          insertSanitizedMermaidSvg(wrap, fbSvg);
          fallbackSuccess = true;
        } catch (e2) {}
      }
      if (!fallbackSuccess) {
        wrap.innerHTML = `
          <div class="mermaid-fallback-box">
            <div style="font-size:0.8rem; font-weight:600; color:var(--primary); margin-bottom:6px;">
              <i class="fa-solid fa-diagram-project"></i> Sơ đồ luồng (Mermaid Code):
            </div>
            <pre style="background:#f9f9f9; padding:12px; border-radius:6px; font-size:0.78rem; text-align:left; overflow-x:auto; border:1px solid var(--border-subtle);"><code>${escapeStoreHtml(cleanCode)}</code></pre>
          </div>
        `;
      }
    }
  }

  highlightCodeBlocks();
}

function highlightCodeBlocks() {
  if (typeof hljs === 'undefined') return;
  const container = document.getElementById('markdownContent');
  if (!container) return;
  const blocks = container.querySelectorAll('pre code');

  blocks.forEach(block => {
    if (block.classList.contains('language-mermaid')) return;

    hljs.highlightElement(block);

    const pre = block.parentElement;
    if (pre && !pre.querySelector('.code-header-bar')) {
      let lang = 'CODE';
      block.classList.forEach(cls => {
        if (cls.startsWith('language-')) {
          lang = cls.replace('language-', '').toUpperCase();
        }
      });

      const headerBar = document.createElement('div');
      headerBar.className = 'code-header-bar';
      const languageLabel = document.createElement('span');
      const languageIcon = document.createElement('i');
      languageIcon.className = 'fa-solid fa-code';
      languageLabel.append(languageIcon, document.createTextNode(` ${lang}`));

      const copyButton = document.createElement('button');
      copyButton.className = 'code-copy-btn';
      copyButton.type = 'button';
      copyButton.addEventListener('click', () => copyCode(copyButton));
      const copyIcon = document.createElement('i');
      copyIcon.className = 'fa-regular fa-copy';
      copyButton.append(copyIcon, document.createTextNode(' Sao chép'));

      headerBar.append(languageLabel, copyButton);
      pre.insertBefore(headerBar, pre.firstChild);
    }
  });
}

function copyCode(btn) {
  const pre = btn.closest('pre');
  const code = pre ? pre.querySelector('code') : null;
  if (code) {
    navigator.clipboard.writeText(code.innerText).then(() => {
      const orig = btn.innerHTML;
      btn.innerHTML = `<i class="fa-solid fa-check"></i> Đã chép!`;
      btn.style.color = 'var(--success)';
      setTimeout(() => {
        btn.innerHTML = orig;
        btn.style.color = '';
      }, 2000);
    });
  }
}

function showToast(title, message, type = 'info', duration = 4500) {
  const container = document.getElementById('toastContainer');
  if (!container) return;
  const toast = document.createElement('div');
  toast.className = `toast-card toast-${type}`;
  
  const iconMap = {
    info: 'fa-circle-info',
    success: 'fa-circle-check',
    warning: 'fa-triangle-exclamation',
    error: 'fa-circle-xmark'
  };
  
  const iconWrap = document.createElement('div');
  iconWrap.className = 'toast-icon';
  const icon = document.createElement('i');
  icon.className = `fa-solid ${iconMap[type] || 'fa-info'}`;
  iconWrap.appendChild(icon);
  const content = document.createElement('div');
  content.className = 'toast-content';
  const titleEl = document.createElement('div');
  titleEl.className = 'toast-title';
  titleEl.textContent = String(title ?? '');
  const messageEl = document.createElement('div');
  messageEl.className = 'toast-msg';
  messageEl.textContent = String(message ?? '');
  content.append(titleEl, messageEl);
  toast.replaceChildren(iconWrap, content);
  container.appendChild(toast);

  setTimeout(() => {
    toast.classList.add('fade-out');
    setTimeout(() => toast.remove(), 350);
  }, duration);

  if (window.Notification && Notification.permission === 'granted') {
    try { new Notification(title, { body: message }); } catch (e) {}
  }
}

let activityInterval = null;

function updateActivityHud(act) {
  if (!act) return;
  const hud = document.getElementById('activityHud');
  if (!hud) return;
  if (act.active) {
    hud.style.display = 'flex';
    document.getElementById('hudTaskName').textContent = act.task_name || 'Đang thực thi...';
    document.getElementById('hudPercent').textContent = `${act.percent || 0}%`;
    document.getElementById('hudAgent').textContent = `${act.agent || 'AI'}:`;
    document.getElementById('hudStepTitle').textContent = act.step_title || 'Đang xử lý...';
    document.getElementById('hudProgressFill').style.width = `${act.percent || 0}%`;
  } else if (act.status === 'FAILED') {
    hud.style.display = 'flex';
    document.getElementById('hudPercent').textContent = 'Thất bại';
    document.getElementById('hudStepTitle').textContent = act.step_title || 'Tác vụ thất bại.';
    document.getElementById('hudProgressFill').style.width = '0%';
  } else {
    if (hud.style.display === 'flex') {
      document.getElementById('hudPercent').textContent = '100%';
      document.getElementById('hudStepTitle').textContent = act.step_title || 'Hoàn tất!';
      document.getElementById('hudProgressFill').style.width = '100%';
      setTimeout(() => {
        hud.style.display = 'none';
      }, 3000);
    }
  }
}

function pollActivity() {
  if (!currentProject || !currentProject.id) return;
  fetch(`/api/projects/${currentProject.id}/activity`)
    .then(r => r.json())
    .then(act => {
      updateActivityHud(act);
    })
    .catch(() => {});
}

function startActivityPolling() {
  if (activityInterval) clearInterval(activityInterval);
  pollActivity();
  activityInterval = setInterval(pollActivity, 1200);
}

function stopActivityPolling() {
  if (activityInterval) {
    clearInterval(activityInterval);
    activityInterval = null;
  }
  pollActivity();
}

function assertStageCompleted(project, stageId) {
  const stage = project && project.stages && project.stages[String(stageId)];
  if (!stage || stage.status !== 'COMPLETED' || stage.needs_execution || stage.last_error) {
    const failure = stage && stage.last_error;
    const reason = failure ? `${failure.message}\n${failure.action}` :
      'Giai đoạn chưa đạt thẩm định hoặc chưa hoàn tất thực thi. Xem kết quả đánh giá và thực thi lại.';
    throw new Error(`Bước ${stageId} chưa thành công. ${reason}`);
  }
}

async function throwStageResponseError(response) {
  const payload = await response.json().catch(() => ({}));
  const detail = payload.detail;
  const failure = detail && typeof detail === 'object' ? detail : {
    code: 'REQUEST_FAILED', message: typeof detail === 'string' ? detail : 'Không thể hoàn thành tác vụ.',
    action: response.status === 409 ? 'Kiểm tra điều kiện được nêu ở trên rồi thử lại.' : 'Kiểm tra kết nối và thử lại.'
  };
  if (currentProject) {
    const fresh = await fetch(`/api/projects/${currentProject.id}`).catch(() => null);
    if (fresh && fresh.ok) {
      currentProject = await fresh.json();
      if (Number.isInteger(failure.stage_id)) selectedPhase = failure.stage_id;
      renderProject();
    }
    updateActivityHud({active: false, status: 'FAILED', step_title: failure.message});
  }
  throw new Error(`[${failure.code}] ${failure.message}\n${failure.action}`);
}

async function withLoading(btn, loadingText, asyncFn) {
  if (!btn) return asyncFn();
  const originalChildren = Array.from(btn.childNodes, node => node.cloneNode(true));
  btn.disabled = true;
  btn.classList.add('is-loading');
  const loadingIcon = document.createElement('i');
  loadingIcon.className = 'fa-solid fa-spinner fa-spin';
  btn.replaceChildren(loadingIcon, document.createTextNode(` ${String(loadingText ?? '')}`));

  showToast("Tác Vụ Bắt Đầu", loadingText, "info", 3000);
  startActivityPolling();

  try {
    const result = await asyncFn();
    showToast("Hoàn Tất Thành Công", "Dữ liệu và trạng thái đã được đồng bộ chuẩn mực!", "success", 4000);
    return result;
  } catch (err) {
    console.error(err);
    showToast("Có Lỗi Xảy Ra", err.message || "Tác vụ gặp sự cố, vui lòng thử lại.", "error", 5000);
    throw err;
  } finally {
    btn.disabled = false;
    btn.classList.remove('is-loading');
    btn.replaceChildren(...originalChildren);
    stopActivityPolling();
  }
}

function getActiveActorInfo() {
  const sel = document.getElementById('activeRoleSelector');
  const raw = (sel && sel.value) ? sel.value : 'Fox|CTO';
  const [actor_name, actor_role] = raw.split('|');
  return { actor_name: actor_name || 'Fox', actor_role: actor_role || 'CTO' };
}
