/**
 * static/js/app_init.js
 * Application Bootstrap & Event Handlers
 */

// Initialize Mermaid
if (typeof mermaid !== 'undefined') {
  mermaid.initialize({
    startOnLoad: false,
    theme: 'neutral',
    securityLevel: 'strict',
    htmlLabels: false,
    flowchart: { htmlLabels: false, useMaxWidth: true },
    state: { htmlLabels: false },
    class: { htmlLabels: false },
    sequence: { useMaxWidth: true },
    secure: [
      'themeCSS', 'themeVariables', 'fontFamily', 'altFontFamily', 'dompurifyConfig'
    ],
    fontFamily: 'Segoe UI, system-ui, sans-serif'
  });
}

// Authenticate API calls with a short-lived HttpOnly session cookie.
const aisdoNativeFetch = window.fetch.bind(window);
let aisdoLoginPromise = null;
let aisdoLoginCooldownUntil = 0;

async function ensureAisdoLogin() {
  if (aisdoLoginPromise) return aisdoLoginPromise;
  if (Date.now() < aisdoLoginCooldownUntil) return false;

  aisdoLoginPromise = (async () => {
    const token = window.prompt('Nhập AISDO admin token (mặc định: fox@123):', 'fox@123');
    if (!token) return false;
    const response = await aisdoNativeFetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token })
    });
    if (!response.ok) {
      window.alert(response.status === 429
        ? 'Đăng nhập tạm khóa do nhập sai nhiều lần.'
        : 'Admin token không hợp lệ.');
      return false;
    }
    return true;
  })().catch(() => false).finally(() => {
    aisdoLoginPromise = null;
    aisdoLoginCooldownUntil = Date.now() + 5000;
  });
  return aisdoLoginPromise;
}

window.fetch = async (input, init) => {
  const requestUrl = typeof input === 'string' ? input : input.url;
  const firstResponse = await aisdoNativeFetch(input, init);
  if (!requestUrl.includes('/api/') || firstResponse.status !== 401 ||
      firstResponse.headers.get('X-AISDO-Auth') !== 'required') {
    return firstResponse;
  }
  if (!await ensureAisdoLogin()) return firstResponse;
  return aisdoNativeFetch(input, init);
};

// Global Key Listeners & Shortcuts
window.addEventListener('keydown', (e) => {
  // ESC closes any visible modal overlay
  if (e.key === 'Escape') {
    const overlays = document.querySelectorAll('.modal-overlay');
    overlays.forEach(modal => {
      if (modal.style.display === 'flex' || modal.style.display === 'block') {
        modal.style.display = 'none';
      }
      if (!modal.classList.contains('hidden') && modal.classList.contains('show')) {
        modal.classList.remove('show');
        modal.classList.add('hidden');
      }
    });
  }
});

// App Startup
document.addEventListener('DOMContentLoaded', () => {
  console.log('[AISDO] Initializing modular UI architecture...');

  // Setup Activity polling every 3 seconds
  setInterval(pollActivity, 3000);

  // Request browser notification permissions if supported
  if ('Notification' in window && Notification.permission === 'default') {
    Notification.requestPermission();
  }

  // Load initial projects list
  fetchProjects();
  refreshEngineStatus();
});

async function refreshEngineStatus() {
  const line = document.getElementById('engineStatusLine');
  if (!line) return;
  try {
    const res = await fetch('/api/settings/engine');
    if (!res.ok) return;
    const data = await res.json();
    line.textContent = data.message || '';
  } catch (err) {
    line.textContent = '';
  }
}
