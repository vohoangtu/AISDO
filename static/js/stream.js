/**
 * AISDO Enterprise Live Event Stream Manager (SSE)
 * Handles real-time Server-Sent Events from /api/projects/:id/stream
 */

class AISDOStreamManager {
  constructor() {
    this.eventSource = null;
    this.currentProjectId = null;
    this.reconnectTimer = null;
    this.listeners = new Set();
    this.activityCallback = null;

    if (typeof window !== 'undefined') {
      window.addEventListener('beforeunload', () => this.disconnect());
    }
  }

  connect(projectId, onActivityCallback) {
    if (!projectId) return;

    if (this.currentProjectId === projectId && this.eventSource) {
      if (this.eventSource.readyState === EventSource.OPEN || this.eventSource.readyState === EventSource.CONNECTING) {
        if (onActivityCallback) this.activityCallback = onActivityCallback;
        return;
      }
    }

    this.disconnect();
    this.currentProjectId = projectId;
    if (onActivityCallback) this.activityCallback = onActivityCallback;

    try {
      this.eventSource = new EventSource(`/api/projects/${projectId}/stream`);

      this.eventSource.addEventListener('connected', (e) => {
        console.log('[SSE] Stream connected for project:', projectId);
      });

      this.eventSource.addEventListener('activity', (e) => {
        try {
          const payload = JSON.parse(e.data);
          const act = payload.data || payload;
          if (this.activityCallback) {
            this.activityCallback(act);
          }
          this.notifyListeners('activity', act);
        } catch (err) {
          console.error('[SSE] Failed to parse activity event:', err);
        }
      });

      this.eventSource.addEventListener('log', (e) => {
        try {
          const payload = JSON.parse(e.data);
          this.notifyListeners('log', payload.data || payload);
        } catch (err) {}
      });

      this.eventSource.onerror = (err) => {
        // If the browser closed the connection or server reloaded
        if (this.eventSource && this.eventSource.readyState === EventSource.CLOSED) {
          console.warn('[SSE] Stream closed by server, reconnecting in 3s...');
          this.eventSource = null;
          if (!this.reconnectTimer && this.currentProjectId) {
            this.reconnectTimer = setTimeout(() => {
              this.reconnectTimer = null;
              if (this.currentProjectId) {
                this.connect(this.currentProjectId, this.activityCallback);
              }
            }, 3000);
          }
        }
      };
    } catch (e) {
      console.error('[SSE] Failed to create EventSource:', e);
    }
  }

  disconnect() {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.eventSource) {
      try {
        this.eventSource.close();
      } catch (e) {}
      this.eventSource = null;
    }
    this.currentProjectId = null;
  }

  addListener(fn) {
    this.listeners.add(fn);
  }

  removeListener(fn) {
    this.listeners.delete(fn);
  }

  notifyListeners(type, data) {
    for (const fn of this.listeners) {
      try {
        fn(type, data);
      } catch (e) {}
    }
  }
}

window.aisdoStream = new AISDOStreamManager();
