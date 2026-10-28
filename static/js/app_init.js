/**
 * static/js/app_init.js
 * Application Bootstrap & Event Handlers
 */

// Initialize Mermaid
if (typeof mermaid !== 'undefined') {
  mermaid.initialize({
    startOnLoad: false,
    theme: 'dark',
    securityLevel: 'loose',
    fontFamily: 'Inter, system-ui, sans-serif'
  });
}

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
});
