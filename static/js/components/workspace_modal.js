/**
 * static/js/components/workspace_modal.js
 * Isolated Git Workspace & Code Explorer Component (Full Production Edition)
 * Features:
 *  - Hierarchical Directory Tree with folder collapse/expand & Expand/Collapse All
 *  - Instant Search by filename & Category Filter (src/, tests/, docs/, config)
 *  - Full-text Grep Search in Files (find text across entire codebase with line jump)
 *  - File CRUD: Create new file (+ Tệp Mới), Edit with Git Commit, Delete with confirmation, Download, Copy
 *  - Smart Run Test: Execute targeted unit test for current test/source file with live output drawer
 *  - AST SAST & Secret Leak Scanner with interactive findings report
 *  - Interactive Git Log: Click any commit to view full syntax-highlighted git diff
 *  - Interactive Git Status: View uncommitted working tree diff, Discard Changes (per-file & global)
 *  - Code Editor Polish: Line numbers gutter, syntax highlighting, Tab indentation, Ctrl+S shortcut, Fullscreen toggle
 */

let wsState = {
  data: null,
  activeFilePath: null,
  activeFileContent: '',
  activeTab: 'explorer', // 'explorer' | 'search' | 'git' | 'status'
  isEditMode: false,
  isMaximized: false,
  searchQuery: '',
  categoryFilter: 'ALL', // 'ALL' | 'src' | 'tests' | 'docs' | 'config'
  collapsedFolders: {},
  drawerOpen: false,
  drawerTab: 'test', // 'test' | 'sast' | 'git'
  grepQuery: '',
  grepResults: [],
  grepLoading: false,
  grepTimer: null
};

function escapeWsHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

async function openWorkspaceModal() {
  if (!currentProject) {
    if (typeof showToast === 'function') {
      showToast('Cảnh báo', 'Vui lòng chọn hoặc nạp một dự án trước khi mở Workspace', 'warning');
    }
    return;
  }

  let modal = document.getElementById('workspaceModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'workspaceModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
      <div class="modal-card ws-modal-card" id="wsModalCard">
        
        <!-- Top Workspace Header Bar -->
        <div class="ws-modal-header" style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border-subtle); padding-bottom:10px; flex-shrink:0;">
          <div style="min-width:0; flex:1;">
            <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
              <h3 style="font-size:1.08rem; font-weight:700; color:var(--text-main); display:flex; align-items:center; gap:8px; margin:0;">
                <i class="fa-solid fa-folder-tree" style="color:var(--primary);"></i> Isolated Git Workspace & Code Explorer
              </h3>
              <span class="badge badge-primary" id="wsBranchBadge"><i class="fa-solid fa-code-branch"></i> main</span>
              <span class="badge badge-success" id="wsFilesBadge"><i class="fa-regular fa-file"></i> 0 files</span>
              <span class="badge" id="wsStatusBadge" style="background:#eef6ff; color:#0f6cbd;"><i class="fa-solid fa-shield-halved"></i> Isolated Worktree</span>
            </div>
            <div style="display:flex; align-items:center; gap:8px; margin-top:4px;">
              <span style="font-size:0.75rem; color:var(--text-tertiary);">Đường dẫn:</span>
              <code id="wsPathLabel" style="font-size:0.74rem; font-family:var(--font-mono); color:var(--text-secondary); background:#f4f5f7; padding:1px 6px; border-radius:4px; max-width:550px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;"></code>
              <button class="btn btn-secondary btn-icon-only" onclick="copyWorkspacePath()" title="Sao chép đường dẫn tuyệt đối" style="padding:2px 6px; font-size:0.7rem;">
                <i class="fa-regular fa-copy"></i>
              </button>
            </div>
          </div>

          <!-- Top Action Controls -->
          <div style="display:flex; align-items:center; gap:8px; flex-shrink:0;">
            <button class="btn btn-secondary" onclick="openNewFilePrompt()" title="Tạo tệp mới trong Workspace" style="padding:5px 11px; font-size:0.78rem; border-color:var(--primary); color:var(--primary); font-weight:600;">
              <i class="fa-solid fa-file-circle-plus"></i> + Tệp Mới
            </button>
            <button class="btn btn-secondary" onclick="runWorkspaceSastScan(this)" title="Quét an toàn bảo mật AST SAST & Secret Leak trên toàn bộ mã nguồn" style="padding:5px 11px; font-size:0.78rem; border-color:#d97706; color:#d97706;">
              <i class="fa-solid fa-shield-halved"></i> Quét SAST
            </button>
            <button class="btn btn-secondary" onclick="refreshWorkspaceData()" title="Làm mới trạng thái Workspace" style="padding:5px 11px; font-size:0.78rem;">
              <i class="fa-solid fa-rotate"></i> Làm mới
            </button>
            <button class="btn btn-secondary btn-icon-only" id="wsMaximizeBtn" onclick="toggleWorkspaceFullscreen()" title="Phóng to / Thu nhỏ Modal" style="padding:5px 9px;">
              <i class="fa-solid fa-expand" id="wsMaxIcon"></i>
            </button>
            <button class="btn btn-secondary btn-icon-only" onclick="closeWorkspaceModal()" title="Đóng modal (Esc)" style="padding:5px 9px;">
              <i class="fa-solid fa-xmark"></i>
            </button>
          </div>
        </div>

        <!-- 2-Pane Main Layout -->
        <div class="ws-explorer-grid" style="display:grid; grid-template-columns: 320px 1fr; gap:14px; flex:1; min-height:0; overflow:hidden;">
          
          <!-- Left Navigation Pane -->
          <div class="ws-sidebar" style="display:flex; flex-direction:column; gap:8px; border-right:1px solid var(--border-subtle); padding-right:12px; min-width:0; overflow:hidden;">
            
            <!-- Navigation Tabs (Explorer / Grep / Git Commits / Git Status) -->
            <div class="ws-tab-bar" style="display:flex; background:#f0f2f5; border-radius:var(--radius-md); padding:2px; gap:2px; flex-shrink:0;">
              <button class="ws-tab-btn active" id="wsTabBtnExplorer" onclick="switchWorkspaceTab('explorer')" style="flex:1; padding:5px 4px; font-size:0.72rem; font-weight:600; border:none; border-radius:var(--radius-sm); cursor:pointer; background:#ffffff; color:var(--primary); box-shadow:0 1px 2px rgba(0,0,0,0.05); transition:all 0.15s;">
                <i class="fa-regular fa-folder-open"></i> Tệp Tin
              </button>
              <button class="ws-tab-btn" id="wsTabBtnSearch" onclick="switchWorkspaceTab('search')" style="flex:1; padding:5px 4px; font-size:0.72rem; font-weight:600; border:none; border-radius:var(--radius-sm); cursor:pointer; background:transparent; color:var(--text-secondary); transition:all 0.15s;">
                <i class="fa-solid fa-magnifying-glass"></i> Tìm Kiếm
              </button>
              <button class="ws-tab-btn" id="wsTabBtnGit" onclick="switchWorkspaceTab('git')" style="flex:1; padding:5px 4px; font-size:0.72rem; font-weight:600; border:none; border-radius:var(--radius-sm); cursor:pointer; background:transparent; color:var(--text-secondary); transition:all 0.15s;">
                <i class="fa-solid fa-code-commit"></i> Git Log
              </button>
              <button class="ws-tab-btn" id="wsTabBtnStatus" onclick="switchWorkspaceTab('status')" style="flex:1; padding:5px 4px; font-size:0.72rem; font-weight:600; border:none; border-radius:var(--radius-sm); cursor:pointer; background:transparent; color:var(--text-secondary); transition:all 0.15s;">
                <i class="fa-solid fa-code-pull-request"></i> Trạng Thái
              </button>
            </div>

            <!-- TAB 1: File Explorer -->
            <div id="wsTabContentExplorer" style="display:flex; flex-direction:column; gap:8px; flex:1; min-height:0; overflow:hidden;">
              
              <!-- Quick Search Input & Expand/Collapse Toggle -->
              <div style="display:flex; gap:6px; align-items:center; flex-shrink:0;">
                <div style="position:relative; flex:1;">
                  <input type="text" id="wsSearchInput" class="form-control" placeholder="🔍 Lọc tên tệp..." oninput="filterWorkspaceFiles(this.value)" style="width:100%; padding:4px 8px 4px 26px; font-size:0.76rem; border-radius:var(--radius-sm);">
                  <i class="fa-solid fa-filter" style="position:absolute; left:8px; top:8px; font-size:0.72rem; color:var(--text-tertiary);"></i>
                </div>
                <button class="btn btn-secondary btn-icon-only" onclick="toggleAllFolders()" title="Mở/Thu gọn tất cả thư mục" style="padding:4px 7px; font-size:0.72rem;">
                  <i class="fa-solid fa-arrows-up-down"></i>
                </button>
              </div>

              <!-- Quick Category Pills -->
              <div class="ws-cat-pills" style="display:flex; gap:4px; flex-wrap:wrap; flex-shrink:0;">
                <button class="btn btn-primary ws-cat-pill active" onclick="setWorkspaceCategory('ALL', this)" style="padding:2px 6px; font-size:0.68rem;">Tất cả</button>
                <button class="btn btn-secondary ws-cat-pill" onclick="setWorkspaceCategory('src', this)" style="padding:2px 6px; font-size:0.68rem;">src/</button>
                <button class="btn btn-secondary ws-cat-pill" onclick="setWorkspaceCategory('tests', this)" style="padding:2px 6px; font-size:0.68rem;">tests/</button>
                <button class="btn btn-secondary ws-cat-pill" onclick="setWorkspaceCategory('docs', this)" style="padding:2px 6px; font-size:0.68rem;">docs/</button>
                <button class="btn btn-secondary ws-cat-pill" onclick="setWorkspaceCategory('config', this)" style="padding:2px 6px; font-size:0.68rem;">config</button>
              </div>

              <!-- Hierarchical Directory Tree Scrollable Area -->
              <div id="wsTreeContainer" style="flex:1; overflow-y:auto; overflow-x:hidden; display:flex; flex-direction:column; gap:2px; padding-right:4px;">
                <!-- Populated dynamically by renderFileTree() -->
              </div>
            </div>

            <!-- TAB 2: Full-text Grep Search in Files -->
            <div id="wsTabContentSearch" style="display:none; flex-direction:column; gap:8px; flex:1; min-height:0; overflow:hidden;">
              <div style="position:relative; flex-shrink:0;">
                <input type="text" id="wsGrepInput" class="form-control" placeholder="Nhập từ khóa tìm kiếm trong file (Ctrl+F)..." oninput="onGrepInputChanged(this.value)" style="width:100%; padding:5px 8px 5px 28px; font-size:0.76rem; border-radius:var(--radius-sm);">
                <i class="fa-solid fa-magnifying-glass" style="position:absolute; left:9px; top:8px; font-size:0.74rem; color:var(--text-tertiary);"></i>
              </div>
              <div id="wsGrepHeader" style="font-size:0.72rem; color:var(--text-tertiary); display:flex; justify-content:space-between; align-items:center;">
                <span>Nhập ít nhất 2 ký tự để tìm kiếm toàn văn.</span>
              </div>
              <div id="wsGrepResultsContainer" style="flex:1; overflow-y:auto; display:flex; flex-direction:column; gap:5px; padding-right:4px;">
                <!-- Populated by renderGrepResults() -->
              </div>
            </div>

            <!-- TAB 3: Git Commits -->
            <div id="wsTabContentGit" style="display:none; flex-direction:column; gap:8px; flex:1; min-height:0; overflow:hidden;">
              <div style="font-size:0.74rem; font-weight:700; color:var(--text-tertiary); text-transform:uppercase; letter-spacing:0.4px;">Bấm commit để xem chi tiết Diff:</div>
              <div id="wsGitLogContainer" style="flex:1; overflow-y:auto; display:flex; flex-direction:column; gap:6px; padding-right:4px;">
                <!-- Populated dynamically by renderGitTimeline() -->
              </div>
            </div>

            <!-- TAB 4: Git Status -->
            <div id="wsTabContentStatus" style="display:none; flex-direction:column; gap:10px; flex:1; min-height:0; overflow-y:auto;">
              <div style="font-size:0.74rem; font-weight:700; color:var(--text-tertiary); text-transform:uppercase; letter-spacing:0.4px;">Thông Tin Working Tree</div>
              <div id="wsStatusContainer" style="display:flex; flex-direction:column; gap:8px;">
                <!-- Populated dynamically by renderGitStatus() -->
              </div>
            </div>

          </div>

          <!-- Right Code Editor / Viewer Pane -->
          <div class="ws-editor-pane" style="display:flex; flex-direction:column; overflow:hidden; background:#1e1e1e; color:#d4d4d4; border-radius:var(--radius-md); border:1px solid #333333; min-width:0;">
            
            <!-- Editor Top Navigation & Action Toolbar -->
            <div style="display:flex; justify-content:space-between; align-items:center; background:#252526; border-bottom:1px solid #333333; padding:8px 14px; flex-shrink:0; flex-wrap:wrap; gap:8px;">
              <div style="display:flex; align-items:center; gap:8px; min-width:0; overflow:hidden;">
                <span id="wsActiveFileIcon" style="font-size:0.95rem; color:#3b82f6;"><i class="fa-regular fa-file-code"></i></span>
                <span id="wsActiveFileBreadcrumb" style="font-family:var(--font-mono); font-size:0.82rem; font-weight:600; color:#e0e0e0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">Chưa chọn tệp tin</span>
                <span id="wsActiveFileSizeBadge" class="badge" style="background:#333333; color:#aaaaaa; font-family:var(--font-mono); font-size:0.68rem;">-- bytes</span>
                <span id="wsActiveFileLineCount" class="badge" style="background:#333333; color:#aaaaaa; font-family:var(--font-mono); font-size:0.68rem;">-- dòng</span>
              </div>
              <div style="display:flex; align-items:center; gap:6px; flex-shrink:0;">
                <button class="btn btn-secondary" id="wsRunTestBtn" onclick="runActiveFileTestUI(this)" style="display:none; padding:4px 9px; font-size:0.74rem; background:#1e3a1e; color:#89d185; border-color:#2e5a2e;" title="Chạy Unit Test cho file này">
                  <i class="fa-solid fa-play"></i> <span>Chạy Test</span>
                </button>
                <button class="btn btn-secondary" id="wsToggleEditBtn" onclick="toggleWorkspaceEditMode()" style="padding:4px 9px; font-size:0.74rem; background:#333333; color:#ffffff; border-color:#444444;" title="Chuyển đổi giữa chế độ Xem và Chỉnh sửa trực tiếp (Ctrl+S để lưu)">
                  <i class="fa-solid fa-pen" id="wsEditIcon"></i> <span id="wsEditText">Chỉnh Sửa</span>
                </button>
                <button class="btn btn-secondary" onclick="copyWorkspaceFileContent()" style="padding:4px 9px; font-size:0.74rem; background:#333333; color:#ffffff; border-color:#444444;" title="Sao chép mã nguồn">
                  <i class="fa-regular fa-copy"></i> Sao chép
                </button>
                <button class="btn btn-secondary" onclick="downloadActiveWorkspaceFile()" style="padding:4px 9px; font-size:0.74rem; background:#333333; color:#ffffff; border-color:#444444;" title="Tải tệp tin này về máy">
                  <i class="fa-solid fa-download"></i> Tải Về
                </button>
                <button class="btn btn-secondary btn-icon-only" onclick="deleteActiveWorkspaceFileUI(this)" style="padding:4px 8px; font-size:0.74rem; background:#3a1e1e; color:#f48771; border-color:#5a2e2e;" title="Xóa tệp tin này khỏi Workspace">
                  <i class="fa-solid fa-trash-can"></i>
                </button>
              </div>
            </div>

            <!-- View Mode: Syntax Highlighted Code Viewer with Line Numbers -->
            <div id="wsViewerWrapper" style="flex:1; overflow:auto; position:relative; background:#1e1e1e; padding:12px 16px;">
              <div class="ws-code-container">
                <div class="ws-line-numbers" id="wsLineNumbers"></div>
                <pre class="ws-code-pre" style="margin:0; flex:1; overflow-x:auto; background:transparent !important; border:none !important; padding:0 !important; box-shadow:none !important;"><code id="wsCodeBlock" class="hljs" style="font-family:var(--font-mono); font-size:0.83rem; line-height:1.55; background:transparent !important; padding:0 !important;"></code></pre>
              </div>
            </div>

            <!-- Edit Mode: Monospace Textarea + Commit Bar -->
            <div id="wsEditorWrapper" style="display:none; flex-direction:column; flex:1; min-height:0; overflow:hidden;">
              <textarea id="wsEditTextarea" spellcheck="false" style="flex:1; width:100%; min-height:0; border:none; outline:none; background:#1e1e1e; color:#d4d4d4; font-family:var(--font-mono); font-size:0.83rem; line-height:1.55; padding:12px 16px; resize:none;"></textarea>
              <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; background:#252526; border-top:1px solid #333333; padding:8px 12px; flex-shrink:0;">
                <div style="display:flex; align-items:center; gap:8px; flex:1;">
                  <input type="text" id="wsCommitMsgInput" placeholder="Ghi chú Git Commit (VD: fix logic kiểm tra biên, cập nhật schema)..." style="flex:1; background:#1e1e1e; border:1px solid #444444; border-radius:var(--radius-sm); color:#ffffff; padding:5px 10px; font-size:0.78rem; outline:none;">
                  <span id="wsEditorPosLabel" style="font-size:0.7rem; font-family:var(--font-mono); color:#888; flex-shrink:0;">Dòng 1, Cột 1</span>
                </div>
                <div style="display:flex; gap:6px;">
                  <button class="btn btn-secondary" onclick="cancelWorkspaceEdit()" style="padding:4px 10px; font-size:0.75rem; background:#333333; color:#d4d4d4; border-color:#444444;">
                    Hủy
                  </button>
                  <button class="btn btn-success" id="wsSaveBtn" onclick="saveWorkspaceFileUI(this)" style="padding:4px 12px; font-size:0.75rem;">
                    <i class="fa-solid fa-floppy-disk"></i> Lưu & Commit Git (Ctrl+S)
                  </button>
                </div>
              </div>
            </div>

            <!-- Bottom Output Drawer (Test Results / SAST / Git Diff) -->
            <div class="ws-output-drawer" id="wsOutputDrawer" style="display:none;">
              <div style="display:flex; justify-content:space-between; align-items:center; background:#1f1f1f; border-bottom:1px solid #333333; padding:4px 12px; flex-shrink:0;">
                <div style="display:flex; gap:4px;">
                  <button class="ws-drawer-tab-btn active" id="wsDrawerTabTest" onclick="switchDrawerTab('test')">
                    <i class="fa-solid fa-flask"></i> Kết Quả Test
                  </button>
                  <button class="ws-drawer-tab-btn" id="wsDrawerTabSast" onclick="switchDrawerTab('sast')">
                    <i class="fa-solid fa-shield-halved"></i> Báo Cáo SAST
                  </button>
                  <button class="ws-drawer-tab-btn" id="wsDrawerTabGit" onclick="switchDrawerTab('git')">
                    <i class="fa-solid fa-code-compare"></i> Git Diff
                  </button>
                </div>
                <button class="btn btn-secondary btn-icon-only" onclick="closeOutputDrawer()" style="padding:2px 6px; font-size:0.7rem; background:transparent; border:none; color:#888;">
                  <i class="fa-solid fa-xmark"></i>
                </button>
              </div>
              <div id="wsDrawerOutput" style="flex:1; overflow:auto; padding:10px 14px; font-family:var(--font-mono); font-size:0.78rem; line-height:1.45; color:#cccccc;"></div>
            </div>

          </div>

        </div>

      </div>
    `;
    document.body.appendChild(modal);

    // Setup Keyboard Shortcuts (Ctrl+S, Tab indent, Cursor Pos)
    const textarea = document.getElementById('wsEditTextarea');
    if (textarea) {
      textarea.addEventListener('keydown', (e) => {
        // Tab key support
        if (e.key === 'Tab') {
          e.preventDefault();
          const start = textarea.selectionStart;
          const end = textarea.selectionEnd;
          textarea.value = textarea.value.substring(0, start) + '    ' + textarea.value.substring(end);
          textarea.selectionStart = textarea.selectionEnd = start + 4;
          updateEditorCursorPos();
        }
        // Ctrl+S / Cmd+S save
        if ((e.ctrlKey || e.metaKey) && e.key === 's') {
          e.preventDefault();
          saveWorkspaceFileUI(document.getElementById('wsSaveBtn'));
        }
        // Ctrl+Enter save
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
          e.preventDefault();
          saveWorkspaceFileUI(document.getElementById('wsSaveBtn'));
        }
      });

      textarea.addEventListener('keyup', updateEditorCursorPos);
      textarea.addEventListener('click', updateEditorCursorPos);
    }
  }

  modal.style.display = 'flex';
  await refreshWorkspaceData();
}

function updateEditorCursorPos() {
  const textarea = document.getElementById('wsEditTextarea');
  const label = document.getElementById('wsEditorPosLabel');
  if (!textarea || !label) return;
  const pos = textarea.selectionStart || 0;
  const val = textarea.value.substring(0, pos);
  const lines = val.split('\n');
  const lineNo = lines.length;
  const colNo = lines[lines.length - 1].length + 1;
  label.textContent = `Dòng ${lineNo}, Cột ${colNo}`;
}

function closeWorkspaceModal() {
  const modal = document.getElementById('workspaceModal');
  if (modal) modal.style.display = 'none';
}

function toggleWorkspaceFullscreen() {
  wsState.isMaximized = !wsState.isMaximized;
  const card = document.getElementById('wsModalCard');
  const icon = document.getElementById('wsMaxIcon');
  if (card && icon) {
    if (wsState.isMaximized) {
      card.classList.add('fullscreen');
      icon.className = 'fa-solid fa-compress';
    } else {
      card.classList.remove('fullscreen');
      icon.className = 'fa-solid fa-expand';
    }
  }
}

function copyWorkspacePath() {
  const p = wsState.data ? wsState.data.workspace_path : '';
  if (p) {
    navigator.clipboard.writeText(p).then(() => {
      showToast('Workspace', 'Đã sao chép đường dẫn Workspace vào Clipboard', 'success');
    });
  }
}

async function refreshWorkspaceData() {
  if (!currentProject) return;
  try {
    const res = await fetch(`/api/projects/${currentProject.id}/workspace`);
    if (!res.ok) throw new Error("Không thể nạp dữ liệu workspace");
    const data = await res.json();
    wsState.data = data;

    // Update Header Badges
    document.getElementById('wsPathLabel').textContent = data.workspace_path || '';
    document.getElementById('wsPathLabel').title = data.workspace_path || '';
    const branchBadge = document.getElementById('wsBranchBadge');
    const branchIcon = document.createElement('i');
    branchIcon.className = 'fa-solid fa-code-branch';
    branchBadge.replaceChildren(branchIcon, document.createTextNode(` ${data.git_branch || 'main'}`));
    const fileCount = (data.files || []).length;
    document.getElementById('wsFilesBadge').innerHTML = `<i class="fa-regular fa-file"></i> ${fileCount} files`;

    const gitStatus = data.git_status || [];
    const statusBadge = document.getElementById('wsStatusBadge');
    if (gitStatus.length === 0) {
      statusBadge.className = 'badge badge-success';
      statusBadge.innerHTML = `<i class="fa-solid fa-check"></i> Clean Tree`;
    } else {
      statusBadge.className = 'badge badge-warning';
      statusBadge.innerHTML = `<i class="fa-solid fa-triangle-exclamation"></i> ${gitStatus.length} modified`;
    }

    renderFileTree();
    renderGitTimeline();
    renderGitStatus();

    // Default select first file if none active
    if (!wsState.activeFilePath && data.files && data.files.length > 0) {
      const preferred = data.files.find(f => f.path.startsWith('src/') && f.path.endsWith('.py')) || data.files[0];
      loadWorkspaceFile(preferred.path);
    }
  } catch (err) {
    showToast('Lỗi Workspace', err.message, 'error');
  }
}

function switchWorkspaceTab(tab) {
  wsState.activeTab = tab;
  ['explorer', 'search', 'git', 'status'].forEach(t => {
    const btn = document.getElementById(`wsTabBtn${t.charAt(0).toUpperCase() + t.slice(1)}`);
    const content = document.getElementById(`wsTabContent${t.charAt(0).toUpperCase() + t.slice(1)}`);
    if (t === tab) {
      if (btn) {
        btn.classList.add('active');
        btn.style.background = '#ffffff';
        btn.style.color = 'var(--primary)';
        btn.style.boxShadow = '0 1px 2px rgba(0,0,0,0.05)';
      }
      if (content) content.style.display = 'flex';
    } else {
      if (btn) {
        btn.classList.remove('active');
        btn.style.background = 'transparent';
        btn.style.color = 'var(--text-secondary)';
        btn.style.boxShadow = 'none';
      }
      if (content) content.style.display = 'none';
    }
  });

  if (tab === 'search') {
    const input = document.getElementById('wsGrepInput');
    if (input) setTimeout(() => input.focus(), 100);
  }
}

function filterWorkspaceFiles(query) {
  wsState.searchQuery = (query || '').toLowerCase().trim();
  renderFileTree();
}

function setWorkspaceCategory(cat, btn) {
  wsState.categoryFilter = cat;
  const pills = document.querySelectorAll('.ws-cat-pill');
  pills.forEach(p => {
    p.className = 'btn btn-secondary ws-cat-pill';
  });
  if (btn) btn.className = 'btn btn-primary ws-cat-pill active';
  renderFileTree();
}

function toggleFolderCollapse(folderKey) {
  wsState.collapsedFolders[folderKey] = !wsState.collapsedFolders[folderKey];
  renderFileTree();
}

function toggleAllFolders() {
  const currentKeys = Object.keys(wsState.collapsedFolders);
  const anyCollapsed = currentKeys.some(k => wsState.collapsedFolders[k]);
  
  if (wsState.data && wsState.data.files) {
    wsState.data.files.forEach(f => {
      const parts = f.path.split('/');
      if (parts.length > 1) {
        wsState.collapsedFolders[parts[0] + '/'] = !anyCollapsed;
      }
    });
  }
  renderFileTree();
}

function getFileIconHtml(filename) {
  const lower = (filename || '').toLowerCase();
  if (lower.startsWith('test_') || lower.endsWith('_test.py') || lower.includes('.test.') || lower.includes('.spec.')) {
    return `<i class="fa-solid fa-flask" style="color:#107c41;"></i>`;
  }
  if (lower.endsWith('.py')) {
    return `<i class="fa-brands fa-python" style="color:#3b82f6;"></i>`;
  }
  if (lower.endsWith('.js') || lower.endsWith('.mjs')) {
    return `<i class="fa-brands fa-js" style="color:#f7df1e;"></i>`;
  }
  if (lower.endsWith('.ts') || lower.endsWith('.tsx')) {
    return `<i class="fa-solid fa-file-code" style="color:#3178c6;"></i>`;
  }
  if (lower.endsWith('.html') || lower.endsWith('.htm')) {
    return `<i class="fa-brands fa-html5" style="color:#e34f26;"></i>`;
  }
  if (lower.endsWith('.css') || lower.endsWith('.scss')) {
    return `<i class="fa-brands fa-css3-alt" style="color:#1572b6;"></i>`;
  }
  if (lower.endsWith('.md')) {
    return `<i class="fa-solid fa-file-lines" style="color:#0f6cbd;"></i>`;
  }
  if (lower.endsWith('.json') || lower.endsWith('.toml') || lower.endsWith('.yml') || lower.endsWith('.yaml')) {
    return `<i class="fa-solid fa-gear" style="color:#c15700;"></i>`;
  }
  if (lower.endsWith('.sh') || lower.endsWith('.bash')) {
    return `<i class="fa-solid fa-terminal" style="color:#107c41;"></i>`;
  }
  if (lower.endsWith('.sql')) {
    return `<i class="fa-solid fa-database" style="color:#d97706;"></i>`;
  }
  if (lower.endsWith('.dockerfile') || lower === 'dockerfile') {
    return `<i class="fa-brands fa-docker" style="color:#2496ed;"></i>`;
  }
  return `<i class="fa-regular fa-file-code" style="color:#8a8886;"></i>`;
}

function renderFileTree() {
  const container = document.getElementById('wsTreeContainer');
  if (!container || !wsState.data) return;

  const files = wsState.data.files || [];
  const q = wsState.searchQuery;
  const cat = wsState.categoryFilter;

  // Filter files
  const filtered = files.filter(f => {
    const matchQuery = !q || f.path.toLowerCase().includes(q);
    let matchCat = true;
    if (cat === 'src') matchCat = f.path.startsWith('src/');
    else if (cat === 'tests') matchCat = f.path.startsWith('tests/');
    else if (cat === 'docs') matchCat = f.path.startsWith('docs/');
    else if (cat === 'config') matchCat = !f.path.includes('/') || f.path.endsWith('.toml') || f.path.endsWith('.json') || f.path.endsWith('.yaml') || f.path.endsWith('.yml');
    return matchQuery && matchCat;
  });

  if (filtered.length === 0) {
    container.innerHTML = `
      <div style="text-align:center; color:var(--text-tertiary); font-size:0.78rem; padding:24px 8px;">
        <i class="fa-solid fa-filter-circle-xmark" style="font-size:1.4rem; margin-bottom:6px; display:block;"></i>
        Không tìm thấy tệp tin phù hợp
      </div>
    `;
    return;
  }

  // Group by directory
  const groups = {
    'src/': [],
    'tests/': [],
    'docs/': [],
    '(Root Files)': []
  };

  filtered.forEach(f => {
    if (f.path.startsWith('src/')) groups['src/'].push(f);
    else if (f.path.startsWith('tests/')) groups['tests/'].push(f);
    else if (f.path.startsWith('docs/')) groups['docs/'].push(f);
    else {
      const parts = f.path.split('/');
      if (parts.length > 1) {
        const dName = parts[0] + '/';
        if (!groups[dName]) groups[dName] = [];
        groups[dName].push(f);
      } else {
        groups['(Root Files)'].push(f);
      }
    }
  });

  container.replaceChildren();
  Object.keys(groups).forEach(dirKey => {
    const dirFiles = groups[dirKey];
    if (!dirFiles || dirFiles.length === 0) return;

    const isCollapsed = !!wsState.collapsedFolders[dirKey];
    const arrowIcon = isCollapsed ? 'fa-chevron-right' : 'fa-chevron-down';
    const folderIcon = isCollapsed ? 'fa-folder' : 'fa-folder-open';
    const folderColor = dirKey.startsWith('src') ? '#0f6cbd' : (dirKey.startsWith('tests') ? '#107c41' : (dirKey.startsWith('docs') ? '#5c2d91' : '#757575'));

    const group = document.createElement('div');
    group.className = 'ws-tree-group';
    group.style.marginBottom = '4px';

    const folder = document.createElement('div');
    folder.className = 'ws-tree-folder';
    folder.style.cssText = 'display:flex; align-items:center; justify-content:space-between; padding:4px 8px; border-radius:var(--radius-sm); cursor:pointer; user-select:none; font-size:0.78rem; font-weight:700; color:var(--text-main); background:rgba(0,0,0,0.02); transition:background 0.15s;';
    folder.addEventListener('click', () => toggleFolderCollapse(dirKey));
    const folderLabel = document.createElement('div');
    folderLabel.style.cssText = 'display:flex; align-items:center; gap:6px;';
    const arrow = document.createElement('i');
    arrow.className = `fa-solid ${arrowIcon}`;
    arrow.style.cssText = 'font-size:0.65rem; color:var(--text-tertiary); width:10px;';
    const folderGlyph = document.createElement('i');
    folderGlyph.className = `fa-solid ${folderIcon}`;
    folderGlyph.style.color = folderColor;
    const folderName = document.createElement('span');
    folderName.textContent = dirKey;
    folderLabel.append(arrow, folderGlyph, folderName);
    const count = document.createElement('span');
    count.style.cssText = 'font-size:0.68rem; color:var(--text-tertiary); background:#eef2f5; padding:1px 6px; border-radius:10px;';
    count.textContent = String(dirFiles.length);
    folder.append(folderLabel, count);
    group.appendChild(folder);

    if (!isCollapsed) {
      const children = document.createElement('div');
      children.className = 'ws-tree-children';
      children.style.cssText = 'display:flex; flex-direction:column; gap:1px; margin-left:14px; margin-top:2px;';
      dirFiles.forEach(f => {
        const isActive = wsState.activeFilePath === f.path;
        const activeStyle = isActive 
          ? 'background:var(--primary-light); color:var(--primary); font-weight:700; border-color:var(--border-accent);' 
          : 'background:transparent; color:var(--text-main); border-color:transparent;';
        
        let displayName = f.name;
        if (dirKey !== '(Root Files)' && f.path.startsWith(dirKey)) {
          displayName = f.path.slice(dirKey.length);
        }

        const sizeFormatted = f.size_bytes > 1024 ? `${(f.size_bytes / 1024).toFixed(1)}K` : `${f.size_bytes}B`;

        const fileButton = document.createElement('button');
        fileButton.className = 'ws-tree-file-btn';
        fileButton.style.cssText = `display:flex; align-items:center; justify-content:space-between; width:100%; padding:4px 8px; font-family:var(--font-mono); font-size:0.75rem; border:1px solid; border-radius:var(--radius-sm); text-align:left; cursor:pointer; transition:all 0.15s; ${activeStyle}`;
        fileButton.addEventListener('click', () => loadWorkspaceFile(f.path));
        const fileLabel = document.createElement('div');
        fileLabel.style.cssText = 'display:flex; align-items:center; gap:6px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; min-width:0;';
        fileLabel.innerHTML = getFileIconHtml(f.name);
        const name = document.createElement('span');
        name.style.cssText = 'overflow:hidden; text-overflow:ellipsis; white-space:nowrap;';
        name.textContent = displayName;
        fileLabel.appendChild(name);
        const size = document.createElement('span');
        size.style.cssText = 'font-size:0.65rem; color:var(--text-tertiary); margin-left:4px; flex-shrink:0;';
        size.textContent = sizeFormatted;
        fileButton.append(fileLabel, size);
        children.appendChild(fileButton);
      });
      group.appendChild(children);
    }

    container.appendChild(group);
  });
}

// ============================================================================
// Full-Text Grep Search
// ============================================================================

function onGrepInputChanged(val) {
  if (wsState.grepTimer) clearTimeout(wsState.grepTimer);
  const q = (val || '').trim();
  wsState.grepQuery = q;
  const header = document.getElementById('wsGrepHeader');
  
  if (q.length < 2) {
    if (header) header.textContent = 'Nhập ít nhất 2 ký tự để tìm kiếm toàn văn.';
    renderGrepResults([]);
    return;
  }

  if (header) header.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Đang quét mã nguồn với git grep...`;
  wsState.grepTimer = setTimeout(() => executeGrepSearch(q), 300);
}

async function executeGrepSearch(query) {
  if (!currentProject || !query) return;
  try {
    const res = await fetch(`/api/projects/${currentProject.id}/workspace/search?q=${encodeURIComponent(query)}`);
    if (!res.ok) throw new Error("Lỗi tìm kiếm");
    const data = await res.json();
    wsState.grepResults = data.matches || [];
    
    const header = document.getElementById('wsGrepHeader');
    if (header) {
      header.innerHTML = `<span>Tìm thấy <b>${data.total || 0}</b> kết quả cho <code>${escapeWsHtml(query)}</code>:</span>`;
    }
    renderGrepResults(wsState.grepResults);
  } catch (err) {
    const header = document.getElementById('wsGrepHeader');
    if (header) header.textContent = `Lỗi tìm kiếm: ${err.message}`;
  }
}

function renderGrepResults(matches) {
  const container = document.getElementById('wsGrepResultsContainer');
  if (!container) return;

  if (!matches || matches.length === 0) {
    if (wsState.grepQuery && wsState.grepQuery.length >= 2) {
      container.innerHTML = `
        <div style="text-align:center; color:var(--text-tertiary); font-size:0.75rem; padding:20px 8px;">
          <i class="fa-regular fa-face-frown" style="font-size:1.3rem; margin-bottom:4px; display:block;"></i>
          Không tìm thấy kết quả nào khớp với "${escapeWsHtml(wsState.grepQuery)}"
        </div>
      `;
    } else {
      container.innerHTML = '';
    }
    return;
  }

  container.replaceChildren();
  matches.forEach(m => {
    const card = document.createElement('div');
    card.className = 'ws-search-match-card';
    card.title = `Nhấp để mở ${m.file} tại dòng ${m.line}`;
    card.addEventListener('click', () => jumpToGrepResult(m.file, Number(m.line)));

    const heading = document.createElement('div');
    heading.style.cssText = 'display:flex; justify-content:space-between; align-items:center; margin-bottom:2px;';
    const fileLabel = document.createElement('span');
    fileLabel.style.cssText = 'font-family:var(--font-mono); font-size:0.74rem; font-weight:700; color:var(--primary); overflow:hidden; text-overflow:ellipsis; white-space:nowrap;';
    fileLabel.textContent = m.file;
    const lineLabel = document.createElement('span');
    lineLabel.className = 'badge';
    lineLabel.style.cssText = 'background:#eef2f5; color:var(--text-secondary); font-family:var(--font-mono); font-size:0.65rem;';
    lineLabel.textContent = `L${m.line}`;
    heading.append(fileLabel, lineLabel);

    const snippet = document.createElement('div');
    snippet.style.cssText = 'font-family:var(--font-mono); font-size:0.72rem; color:var(--text-main); background:#f8fafc; padding:2px 6px; border-radius:3px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; border-left:2px solid var(--primary);';
    snippet.textContent = m.text;
    card.append(heading, snippet);
    container.appendChild(card);
  });
}

async function jumpToGrepResult(filePath, lineNo) {
  await loadWorkspaceFile(filePath);
  // Auto scroll viewer to line if possible
  const viewer = document.getElementById('wsViewerWrapper');
  if (viewer) {
    const approxLineHeight = 22;
    viewer.scrollTop = Math.max(0, (lineNo - 4) * approxLineHeight);
  }
}

// ============================================================================
// File Loading & Code Viewer
// ============================================================================

async function loadWorkspaceFile(relPath) {
  if (!currentProject) return;
  wsState.activeFilePath = relPath;
  wsState.isEditMode = false;
  
  // Re-render tree to update active file highlight
  renderFileTree();

  try {
    const res = await fetch(`/api/projects/${currentProject.id}/workspace/file?path=${encodeURIComponent(relPath)}`);
    if (!res.ok) throw new Error("Không thể đọc tệp: " + (await res.text()));
    const data = await res.json();
    wsState.activeFileContent = data.content || '';

    // Update Header
    document.getElementById('wsActiveFileBreadcrumb').textContent = relPath;
    document.getElementById('wsActiveFileBreadcrumb').title = relPath;
    document.getElementById('wsActiveFileIcon').innerHTML = getFileIconHtml(relPath.split('/').pop());
    
    const sizeKB = (data.size_bytes / 1024).toFixed(1);
    document.getElementById('wsActiveFileSizeBadge').textContent = `${data.size_bytes} B (${sizeKB} KB)`;
    
    const lines = (data.content || '').split('\n');
    document.getElementById('wsActiveFileLineCount').textContent = `${lines.length} dòng`;

    // Render Line Numbers
    const lineNumbersEl = document.getElementById('wsLineNumbers');
    if (lineNumbersEl) {
      lineNumbersEl.innerHTML = lines.map((_, i) => `${i + 1}`).join('\n');
    }

    // Smart Run Test Button
    const runTestBtn = document.getElementById('wsRunTestBtn');
    if (relPath.startsWith('tests/') || relPath.startsWith('src/')) {
      runTestBtn.style.display = 'inline-flex';
      const targetTestName = relPath.startsWith('tests/') ? relPath.split('/').pop() : `test_${relPath.split('/').pop()}`;
      runTestBtn.title = `Chạy Unit Test cho ${targetTestName}`;
    } else {
      runTestBtn.style.display = 'none';
    }

    // View mode vs Edit mode elements
    document.getElementById('wsViewerWrapper').style.display = 'block';
    document.getElementById('wsEditorWrapper').style.display = 'none';
    document.getElementById('wsEditIcon').className = 'fa-solid fa-pen';
    document.getElementById('wsEditText').textContent = 'Chỉnh Sửa';

    // Highlight Code
    const codeEl = document.getElementById('wsCodeBlock');
    codeEl.textContent = data.content;
    
    // Detect highlight language
    codeEl.className = 'hljs';
    if (relPath.endsWith('.py')) codeEl.classList.add('language-python');
    else if (relPath.endsWith('.md')) codeEl.classList.add('language-markdown');
    else if (relPath.endsWith('.json')) codeEl.classList.add('language-json');
    else if (relPath.endsWith('.toml')) codeEl.classList.add('language-ini');
    else if (relPath.endsWith('.sh') || relPath.endsWith('.bash')) codeEl.classList.add('language-bash');
    else if (relPath.endsWith('.js') || relPath.endsWith('.mjs')) codeEl.classList.add('language-javascript');
    else if (relPath.endsWith('.ts') || relPath.endsWith('.tsx')) codeEl.classList.add('language-typescript');
    else if (relPath.endsWith('.html') || relPath.endsWith('.htm')) codeEl.classList.add('language-html');
    else if (relPath.endsWith('.css')) codeEl.classList.add('language-css');
    else if (relPath.endsWith('.sql')) codeEl.classList.add('language-sql');

    if (typeof hljs !== 'undefined') {
      hljs.highlightElement(codeEl);
    }
  } catch (err) {
    showToast('Lỗi đọc file', err.message, 'error');
  }
}

function toggleWorkspaceEditMode() {
  if (!wsState.activeFilePath) return;
  wsState.isEditMode = !wsState.isEditMode;

  const viewer = document.getElementById('wsViewerWrapper');
  const editor = document.getElementById('wsEditorWrapper');
  const textarea = document.getElementById('wsEditTextarea');
  const commitInput = document.getElementById('wsCommitMsgInput');
  const icon = document.getElementById('wsEditIcon');
  const text = document.getElementById('wsEditText');

  if (wsState.isEditMode) {
    viewer.style.display = 'none';
    editor.style.display = 'flex';
    textarea.value = wsState.activeFileContent;
    commitInput.value = `chore: Fox cập nhật ${wsState.activeFilePath}`;
    icon.className = 'fa-solid fa-eye';
    text.textContent = 'Xem Mã';
    textarea.focus();
    updateEditorCursorPos();
  } else {
    viewer.style.display = 'block';
    editor.style.display = 'none';
    icon.className = 'fa-solid fa-pen';
    text.textContent = 'Chỉnh Sửa';
  }
}

function cancelWorkspaceEdit() {
  toggleWorkspaceEditMode();
}

async function saveWorkspaceFileUI(btn) {
  if (!currentProject || !wsState.activeFilePath) return;
  const textarea = document.getElementById('wsEditTextarea');
  const commitInput = document.getElementById('wsCommitMsgInput');
  const newContent = textarea.value;
  const commitMsg = commitInput.value.trim() || `update ${wsState.activeFilePath}`;

  await withLoading(btn, "Đang Lưu & Commit Git...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/workspace/file`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        path: wsState.activeFilePath,
        content: newContent,
        commit_msg: commitMsg
      })
    });
    if (!res.ok) throw new Error("Lỗi lưu file: " + (await res.text()));
    const data = await res.json();
    showToast('Đã Lưu File', `Đã lưu ${data.path} ${data.git_commit ? `(Commit #${data.git_commit})` : ''}`, 'success');
    
    // Switch back to view mode and refresh
    await loadWorkspaceFile(wsState.activeFilePath);
    await refreshWorkspaceData();
  });
}

function copyWorkspaceFileContent() {
  if (!wsState.activeFileContent) return;
  navigator.clipboard.writeText(wsState.activeFileContent).then(() => {
    showToast('Sao chép', `Đã sao chép mã nguồn ${wsState.activeFilePath} vào Clipboard`, 'success');
  });
}

function downloadActiveWorkspaceFile() {
  if (!wsState.activeFilePath || !wsState.activeFileContent) return;
  const blob = new Blob([wsState.activeFileContent], { type: 'text/plain;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = wsState.activeFilePath.split('/').pop() || 'file.txt';
  a.click();
  showToast('Tải Tệp', `Đã tải về ${a.download}`, 'info');
}

async function deleteActiveWorkspaceFileUI(btn) {
  if (!currentProject || !wsState.activeFilePath) return;
  const p = wsState.activeFilePath;
  if (!confirm(`Bạn có chắc chắn muốn XÓA tệp "${p}" khỏi Workspace và tạo Git commit xóa?`)) return;

  await withLoading(btn, "Đang Xóa Tệp...", async () => {
    const res = await fetch(`/api/projects/${currentProject.id}/workspace/file?path=${encodeURIComponent(p)}&commit_msg=${encodeURIComponent(`chore: delete ${p}`)}`, {
      method: 'DELETE'
    });
    if (!res.ok) throw new Error("Lỗi xóa tệp: " + (await res.text()));
    showToast('Đã Xóa', `Đã xóa tệp ${p} thành công`, 'success');
    wsState.activeFilePath = null;
    await refreshWorkspaceData();
  });
}

async function openNewFilePrompt() {
  if (!currentProject) return;
  const filename = prompt("Nhập đường dẫn tệp mới cần tạo (VD: src/helpers.py hoặc tests/test_helpers.py):", "src/new_module.py");
  if (!filename || !filename.trim()) return;

  const cleanPath = filename.trim().replace(/^[\/\\]+/, '');
  let initialBoilerplate = `# ${cleanPath}\n`;
  if (cleanPath.endsWith('.py')) {
    if (cleanPath.includes('test_')) {
      initialBoilerplate = `import unittest\n\nclass TestModule(unittest.TestCase):\n    def test_example(self):\n        self.assertTrue(True)\n`;
    } else {
      initialBoilerplate = `"""Module: ${cleanPath}"""\n\nclass NewService:\n    def __init__(self):\n        pass\n`;
    }
  } else if (cleanPath.endsWith('.md')) {
    initialBoilerplate = `# ${cleanPath}\n\nNội dung tài liệu đặc tả...\n`;
  } else if (cleanPath.endsWith('.json')) {
    initialBoilerplate = `{\n  "name": "example"\n}\n`;
  }

  try {
    const res = await fetch(`/api/projects/${currentProject.id}/workspace/file`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        path: cleanPath,
        content: initialBoilerplate,
        commit_msg: `feat: tạo tệp mới ${cleanPath}`
      })
    });
    if (!res.ok) throw new Error("Không thể tạo tệp: " + (await res.text()));
    showToast('Tạo Tệp', `Đã tạo tệp ${cleanPath} thành công!`, 'success');
    await refreshWorkspaceData();
    await loadWorkspaceFile(cleanPath);
    toggleWorkspaceEditMode();
  } catch (err) {
    showToast('Lỗi Tạo Tệp', err.message, 'error');
  }
}

// ============================================================================
// Interactive Output Drawer (Run Test, SAST, Syntax-Colored Git Diff)
// ============================================================================

function openOutputDrawer(tab) {
  wsState.drawerOpen = true;
  document.getElementById('wsOutputDrawer').style.display = 'flex';
  switchDrawerTab(tab || wsState.drawerTab);
}

function closeOutputDrawer() {
  wsState.drawerOpen = false;
  document.getElementById('wsOutputDrawer').style.display = 'none';
}

function switchDrawerTab(tab) {
  wsState.drawerTab = tab;
  ['test', 'sast', 'git'].forEach(t => {
    const btn = document.getElementById(`wsDrawerTab${t.charAt(0).toUpperCase() + t.slice(1)}`);
    if (btn) {
      if (t === tab) btn.classList.add('active');
      else btn.classList.remove('active');
    }
  });
}

function formatGitDiffHtml(rawDiff) {
  if (!rawDiff || !rawDiff.trim()) {
    return `<div style="color:#888888; font-style:italic;">(Không có thay đổi hoặc commit không chứa nội dung diff)</div>`;
  }

  const lines = rawDiff.split('\n');
  return lines.map(line => {
    const esc = escapeWsHtml(line);
    if (line.startsWith('+++') || line.startsWith('---')) {
      return `<div class="ws-diff-line ws-diff-meta">${esc}</div>`;
    } else if (line.startsWith('+')) {
      return `<div class="ws-diff-line ws-diff-add">${esc}</div>`;
    } else if (line.startsWith('-')) {
      return `<div class="ws-diff-line ws-diff-del">${esc}</div>`;
    } else if (line.startsWith('@@')) {
      return `<div class="ws-diff-line ws-diff-hunk">${esc}</div>`;
    } else if (line.startsWith('commit ') || line.startsWith('Author:') || line.startsWith('Date:')) {
      return `<div class="ws-diff-line ws-diff-meta">${esc}</div>`;
    }
    return `<div class="ws-diff-line" style="color:#c0c0c0;">${esc}</div>`;
  }).join('');
}

async function runActiveFileTestUI(btn) {
  if (!currentProject || !wsState.activeFilePath) return;
  const p = wsState.activeFilePath;
  let testPath = p;
  if (!p.startsWith('tests/')) {
    const baseName = p.split('/').pop();
    testPath = `tests/test_${baseName}`;
  }

  openOutputDrawer('test');
  const outEl = document.getElementById('wsDrawerOutput');
  outEl.innerHTML = `<span style="color:#888888;">[AISDO Test Runner] Đang thực thi Unit Test cho: <b>${escapeWsHtml(testPath)}</b> ...</span>`;

  await withLoading(btn, "Đang Chạy Test...", async () => {
    try {
      const res = await fetch(`/api/projects/${currentProject.id}/workspace/run-test`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ test_path: testPath })
      });
      if (!res.ok) throw new Error("Lỗi chạy test: " + (await res.text()));
      const data = await res.json();
      
      const skipped = data.skipped || data.passed === null;
      const badgeStyle = skipped
        ? 'background:rgba(139,148,158,0.2); color:#c9d1d9; border:1px solid #8b949e;'
        : data.passed 
        ? 'background:rgba(46,160,67,0.2); color:#7ee787; border:1px solid #2ea043;' 
        : 'background:rgba(248,81,73,0.2); color:#ffa198; border:1px solid #f85149;';
      const statusText = skipped ? "⚠️ TEST KHÔNG CHẠY" : data.passed ? "✅ PASS" : "❌ TEST THẤT BẠI (FAIL)";

      outEl.innerHTML = `
        <div style="display:flex; align-items:center; gap:8px; margin-bottom:8px; padding:6px 10px; border-radius:4px; ${badgeStyle}">
          <b>${statusText}</b>
          <span style="font-size:0.72rem; opacity:0.85;">Runtime: ${escapeWsHtml(data.runtime || 'python')}</span>
          <span style="font-size:0.72rem; opacity:0.85;">Exit Code: ${data.exit_code}</span>
        </div>
        <pre style="margin:0; font-family:var(--font-mono); font-size:0.76rem; line-height:1.45; white-space:pre-wrap; color:#cccccc;">${escapeWsHtml(data.output_log || 'Không có log đầu ra.')}</pre>
      `;
      
      showToast(skipped ? 'Không Chạy Được Test' : 'Kiểm Thử Hoàn Tất', `Kết quả: ${statusText}`, skipped ? 'warning' : data.passed ? 'success' : 'error');
    } catch (err) {
      outEl.innerHTML = `<span style="color:#f48771;">Lỗi thực thi: ${escapeWsHtml(err.message)}</span>`;
    }
  });
}

async function runWorkspaceSastScan(btn) {
  if (!currentProject) return;
  openOutputDrawer('sast');
  const outEl = document.getElementById('wsDrawerOutput');
  outEl.innerHTML = `<span style="color:#888888;">[AST SAST Sentinel] Đang quét mã nguồn và kiểm tra rò rỉ secret trên toàn bộ Workspace...</span>`;

  await withLoading(btn, "Đang Quét SAST...", async () => {
    try {
      const res = await fetch(`/api/projects/${encodeURIComponent(currentProject.id)}/sast`, { method: 'POST' });
      if (!res.ok) throw new Error("Lỗi quét SAST: " + (await res.text()));
      const data = await res.json();
      
      const findings = data.findings || [];
      const filesScanned = data.files_scanned || 0;
      
      if (findings.length === 0) {
        outEl.innerHTML = `
          <div style="background:rgba(46,160,67,0.18); border:1px solid #2ea043; border-radius:4px; padding:10px 14px; color:#7ee787; margin-bottom:8px;">
            <b>✅ [100% AN TOÀN] Không phát hiện lỗ hổng OWASP, eval/exec injection hay Secret rò rỉ!</b>
            <div style="font-size:0.74rem; margin-top:4px; color:#c0c0c0;">
              - Tổng số tệp tin đã phân tích cú pháp AST: <b>${filesScanned}</b><br>
              - Trạng thái phòng vệ: Source Privacy Shield & Anti-Prompt Leakage Active.
            </div>
          </div>
        `;
        showToast('Quét SAST', `Đã quét ${filesScanned} tệp: 0 lỗ hổng bảo mật!`, 'success');
      } else {
        outEl.innerHTML = `
          <div style="background:rgba(248,81,73,0.18); border:1px solid #f85149; border-radius:4px; padding:8px 12px; color:#ffa198; margin-bottom:8px;">
            <b>⚠️ [CẢNH BÁO BẢO MẬT] Phát hiện ${findings.length} vi phạm an ninh mã nguồn:</b>
          </div>
          <div style="display:flex; flex-direction:column; gap:4px;">
            ${findings.map((f, idx) => `
              <div style="background:#252526; border-left:3px solid #f85149; padding:5px 8px; border-radius:3px; font-size:0.74rem;">
                <span style="color:#ffa198; font-weight:700;">[#${idx + 1}] [${escapeWsHtml(f.severity || 'HIGH')}]</span>
                <span style="color:#79c0ff; font-weight:600;"> ${escapeWsHtml(f.file)}:</span>
                <span style="color:#cccccc;"> ${escapeWsHtml(f.detail || f.type)}</span>
              </div>
            `).join('')}
          </div>
        `;
        showToast('Cảnh Báo SAST', `Phát hiện ${findings.length} vấn đề an ninh!`, 'warning');
      }
    } catch (err) {
      outEl.innerHTML = `<span style="color:#f48771;">Lỗi quét SAST: ${escapeWsHtml(err.message)}</span>`;
    }
  });
}

async function inspectGitCommitDiff(commitHash) {
  if (!currentProject || !commitHash) return;
  openOutputDrawer('git');
  const outEl = document.getElementById('wsDrawerOutput');
  outEl.innerHTML = `<span style="color:#888888;">[Git Show] Đang nạp thông tin commit #${escapeWsHtml(commitHash)} ...</span>`;

  try {
    const res = await fetch(`/api/projects/${currentProject.id}/workspace/git-details?commit=${encodeURIComponent(commitHash)}`);
    if (!res.ok) throw new Error("Không thể nạp git show diff");
    const data = await res.json();
    outEl.innerHTML = formatGitDiffHtml(data.diff);
  } catch (err) {
    outEl.innerHTML = `<span style="color:#f48771;">Lỗi: ${escapeWsHtml(err.message)}</span>`;
  }
}

async function inspectGitUncommittedDiff() {
  if (!currentProject) return;
  openOutputDrawer('git');
  const outEl = document.getElementById('wsDrawerOutput');
  outEl.innerHTML = `<span style="color:#888888;">[Git Diff] Đang kiểm tra thay đổi chưa commit trong working tree...</span>`;

  try {
    const res = await fetch(`/api/projects/${currentProject.id}/workspace/git-details`);
    if (!res.ok) throw new Error("Không thể nạp git diff");
    const data = await res.json();
    if (!data.diff || !data.diff.trim()) {
      outEl.innerHTML = `<div style="color:#7ee787; font-weight:600;"><i class="fa-solid fa-circle-check"></i> Working tree hoàn toàn sạch sẽ (Clean), không có thay đổi nào chưa commit.</div>`;
    } else {
      outEl.innerHTML = formatGitDiffHtml(data.diff);
    }
  } catch (err) {
    outEl.innerHTML = `<span style="color:#f48771;">Lỗi: ${escapeWsHtml(err.message)}</span>`;
  }
}

async function discardWorkspaceChangesUI(relPath) {
  if (!currentProject) return;
  const isAll = !relPath;
  const promptMsg = isAll 
    ? "Bạn có chắc chắn muốn HOÀN TÁC TOÀN BỘ thay đổi chưa commit (git reset --hard & git clean)? Hành động này không thể hoàn tác!" 
    : `Bạn có chắc chắn muốn HOÀN TÁC thay đổi của tệp "${relPath}" về trạng thái commit gần nhất?`;

  if (!confirm(promptMsg)) return;

  try {
    const res = await fetch(`/api/projects/${currentProject.id}/workspace/discard`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: relPath || '' })
    });
    if (!res.ok) throw new Error("Lỗi hoàn tác: " + (await res.text()));
    showToast('Hoàn Tác', isAll ? 'Đã hoàn tác toàn bộ thay đổi chưa commit!' : `Đã hoàn tác tệp ${relPath}`, 'success');
    await refreshWorkspaceData();
    if (wsState.activeFilePath && (isAll || wsState.activeFilePath === relPath)) {
      await loadWorkspaceFile(wsState.activeFilePath);
    }
  } catch (err) {
    showToast('Lỗi Hoàn Tác', err.message, 'error');
  }
}

function renderGitTimeline() {
  const container = document.getElementById('wsGitLogContainer');
  if (!container || !wsState.data) return;

  const commits = wsState.data.git_log || [];
  if (commits.length === 0) {
    container.innerHTML = `<div style="text-align:center; color:var(--text-tertiary); font-size:0.78rem; padding:18px 6px;">Chưa có lịch sử commit nào</div>`;
    return;
  }

  container.innerHTML = commits.map(c => `
    <div class="ws-commit-card" data-commit="${escapeWsHtml(c.hash)}" onclick="inspectGitCommitDiff(this.dataset.commit)" title="Bấm để xem chi tiết Git Diff commit #${escapeWsHtml(c.hash)}" style="padding:8px 10px; background:#ffffff; border-radius:var(--radius-sm); border:1px solid var(--border-subtle); display:flex; flex-direction:column; gap:3px; box-shadow:0 1px 2px rgba(0,0,0,0.03); cursor:pointer; transition:all 0.15s;">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <span style="font-family:var(--font-mono); font-weight:700; color:var(--primary); font-size:0.75rem;"><i class="fa-solid fa-code-commit"></i> #${escapeWsHtml(c.hash)}</span>
        <span style="font-size:0.7rem; color:var(--text-tertiary); font-family:var(--font-mono);">${escapeWsHtml(c.date)}</span>
      </div>
      <div style="font-size:0.76rem; color:var(--text-main); font-weight:500; line-height:1.35; margin-top:2px;">${escapeWsHtml(c.message)}</div>
      <div style="font-size:0.7rem; color:var(--text-secondary); margin-top:2px;">Tác giả: <span style="color:var(--text-main); font-weight:600;">${escapeWsHtml(c.author)}</span></div>
    </div>
  `).join('');
}

function renderGitStatus() {
  const container = document.getElementById('wsStatusContainer');
  if (!container || !wsState.data) return;

  const d = wsState.data;
  const statusLines = d.git_status || [];

  container.innerHTML = `
    <div style="background:#ffffff; border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:10px 12px; display:flex; flex-direction:column; gap:6px;">
      <div style="font-size:0.78rem; font-weight:700; color:var(--primary); display:flex; align-items:center; gap:6px;">
        <i class="fa-solid fa-code-branch"></i> Nhánh Hoạt Động: <code>${escapeWsHtml(d.git_branch || 'main')}</code>
      </div>
      <div style="font-size:0.75rem; color:var(--text-secondary);">
        Chế độ: <b>Isolated Git Workspace & Worktree</b>
      </div>
      <div style="font-size:0.75rem; color:var(--text-secondary);">
        Tổng dung lượng mã nguồn: <b>${((d.stats && d.stats.total_bytes ? d.stats.total_bytes : 0) / 1024).toFixed(1)} KB</b> (${d.stats ? d.stats.total_files : 0} files)
      </div>
    </div>

    <div style="background:#ffffff; border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:10px 12px; display:flex; flex-direction:column; gap:8px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:4px;">
        <span style="font-size:0.78rem; font-weight:700; color:var(--text-main); display:flex; align-items:center; gap:6px;">
          <i class="fa-solid fa-clock-rotate-left"></i> Thay Đổi Chưa Commit (${statusLines.length}):
        </span>
        <div style="display:flex; gap:4px;">
          <button class="btn btn-secondary" onclick="inspectGitUncommittedDiff()" style="padding:2px 7px; font-size:0.7rem; border-color:var(--primary); color:var(--primary);">
            Xem Diff
          </button>
          ${statusLines.length > 0 ? `
            <button class="btn btn-secondary" onclick="discardWorkspaceChangesUI('')" style="padding:2px 7px; font-size:0.7rem; border-color:#e81123; color:#e81123;" title="Hủy bỏ toàn bộ thay đổi chưa commit">
              Hoàn Tác Tất Cả
            </button>
          ` : ''}
        </div>
      </div>
      ${statusLines.length === 0 ? `
        <div style="font-size:0.75rem; color:var(--success); font-weight:600; padding:4px 0;">
          <i class="fa-solid fa-circle-check"></i> Cây thư mục sạch sẽ (Clean Working Tree)
        </div>
      ` : `
        <div style="display:flex; flex-direction:column; gap:4px;">
          ${statusLines.map(l => {
            const trimmed = l.trim();
            const filePath = trimmed.substring(2).trim();
            return `
              <div style="display:flex; justify-content:space-between; align-items:center; background:#fff4ce; padding:3px 8px; border-radius:4px; gap:6px;">
                <code style="font-size:0.72rem; font-family:var(--font-mono); color:#d83b01; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; flex:1;">${escapeWsHtml(l)}</code>
                <button class="btn btn-secondary btn-icon-only" data-path="${escapeWsHtml(filePath)}" onclick="discardWorkspaceChangesUI(this.dataset.path)" title="Hoàn tác tệp ${escapeWsHtml(filePath)}" style="padding:1px 5px; font-size:0.65rem; border:none; background:transparent; color:#a80000;">
                  <i class="fa-solid fa-rotate-left"></i>
                </button>
              </div>
            `;
          }).join('')}
        </div>
      `}
    </div>
  `;
}
