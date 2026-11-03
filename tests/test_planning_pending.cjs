const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const elements = {};
const document = {getElementById(id) { return elements[id] ||= {style: {}, innerHTML: 'old'}; }};
let rendered, emptyReview;
const context = vm.createContext({
  document, selectedPhase: 4, selectedVersion: null, selectedSectionKey: null,
  currentProject: {stages: {'4': {name: '04 Planning', agent: 'Mike', status: 'READY', needs_execution: true, content: 'mock plan'}}},
  STAGES: [{}, {}, {}, {name: '04 Planning'}],
  renderMarkdownWithMermaid(value) { rendered = value; },
  renderEmptyReview() { emptyReview = true; },
});
vm.runInContext(fs.readFileSync('static/js/components/main_views.js', 'utf8'), context);
context.renderEmptyReview = () => { emptyReview = true; };
for (const status of ['READY', 'NEEDS_RERUN', 'FAILED']) {
  context.currentProject.stages['4'].status = status;
  context.currentProject.stages['4'].last_error = status === 'FAILED' ? {code: 'AI_EMPTY_RESPONSE', message: 'AI trả về nội dung rỗng', action: 'Thử lại'} : null;
  rendered = ''; emptyReview = false;
  context.renderArtifactAndReview();
  assert.match(rendered, /Chưa có kế hoạch hiện hành/);
  assert(!rendered.includes('mock plan'));
  assert(emptyReview);
  assert.equal(elements.taskManagerPanel.style.display, 'none');
  assert.equal(elements.versionPills.innerHTML, '');
  assert.equal(elements.stageErrorBanner.style.display, status === 'FAILED' ? 'block' : 'none');
}
console.log('Pending planning display regressions passed.');
