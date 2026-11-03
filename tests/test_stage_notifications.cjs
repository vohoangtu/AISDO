const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const store = fs.readFileSync('static/js/state/store.js', 'utf8');
const views = fs.readFileSync('static/js/components/main_views.js', 'utf8');
const notifications = [];
const context = vm.createContext({
  console: {error() {}},
  document: {createElement: () => ({}), createTextNode: text => ({text})},
  showToast: (title, message, type) => notifications.push(type),
  startActivityPolling() {}, stopActivityPolling() {}, renderProject() {},
  currentProject: {id: 'tuzy'}, selectedPhase: 1,
});
vm.runInContext(store.slice(store.indexOf('function assertStageCompleted'), store.indexOf('async function throwStageResponseError')), context);
vm.runInContext(store.slice(store.indexOf('async function withLoading'), store.indexOf('function getActiveActorInfo')), context);
vm.runInContext(views.slice(views.indexOf('async function triggerRunStage'), views.indexOf('async function triggerAdvanceStage')), context);
const btn = {childNodes: [], classList: {add() {}, remove() {}}, replaceChildren() {}};
(async () => {
  for (const stage of [
    {status: 'FAILED', needs_execution: true, last_error: {message: 'AI lỗi', action: 'Thử lại'}},
    {status: 'REVISED', needs_execution: true},
    {status: 'READY', needs_execution: true},
    {status: 'COMPLETED', needs_execution: true},
    {status: 'COMPLETED', needs_execution: false, last_error: {message: 'Lỗi cũ', action: 'Kiểm tra'}},
  ]) {
    notifications.length = 0;
    context.fetch = async () => ({ok: true, json: async () => ({id: 'tuzy', stages: {'1': stage}})});
    await assert.rejects(context.triggerRunStage(btn), /chưa thành công/);
    assert(!notifications.includes('success'), 'Must not toast success for unsuccessful stage');
    assert(notifications.includes('error'));
    assert.equal(btn.disabled, false);
  }
  notifications.length = 0;
  context.fetch = async () => ({ok: true, json: async () => ({id: 'tuzy', stages: {'1': {status: 'COMPLETED', needs_execution: false}}})});
  await context.triggerRunStage(btn);
  assert.equal(notifications.filter(type => type === 'success').length, 1);
  console.log('Stage notification regressions passed (6 scenarios).');
})().catch(error => {console.error(error); process.exitCode = 1;});
