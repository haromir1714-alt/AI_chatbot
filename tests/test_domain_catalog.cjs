const assert = require('node:assert/strict');
const test = require('node:test');
const { boot, reply, deferred, catalogCards } = require('./web_ui_harness.cjs');
const python = { id: 'a'.repeat(32), title: 'Python list', source: 'https://docs.python.org/3.12/tutorial/datastructures.html#more-on-lists', chunk_count: 11 };
const js = { id: 'b'.repeat(32), title: '자바스크립트란?', source: 'https://ko.javascript.info/intro', chunk_count: 25 };
const otherPython = { ...python, id: 'c'.repeat(32), title: 'Python range' };

test('documents from the same hostname form one group even when interleaved', async () => {
  const ui = await boot(async () => reply({ documents: [python, js, otherPython] }));
  const groups = ui['catalog-list'].children;
  assert.equal(groups.length, 2);
  assert.equal(groups[0].children[0].textContent, 'docs.python.org · 2개');
  assert.equal(groups[1].children[0].textContent, 'ko.javascript.info · 1개');
  assert.equal(groups[0].children[1].children.length, 2);
  assert.equal(catalogCards(ui).length, 3);
  assert.equal(ui['catalog-domain'].children.length, 3);
});

test('domain filtering and search intersect without changing the active document or answer', async () => {
  const ui = await boot(async () => reply({ documents: [python, js, otherPython] }));
  ui.answer.textContent = '유지할 답변';
  ui['catalog-domain'].value = 'ko.javascript.info';
  await ui['catalog-domain'].emit('change');
  assert.equal(catalogCards(ui).length, 1);
  assert.equal(catalogCards(ui)[0].children[3].value, js.id);
  assert.equal(ui.document.value, python.id);
  assert.equal(ui.answer.textContent, '유지할 답변');
  ui['catalog-search'].value = 'Python';
  await ui['catalog-search'].emit('input');
  assert.equal(catalogCards(ui).length, 0);
  assert.equal(ui.document.value, python.id);
  assert.match(ui['catalog-status'].textContent, /검색 결과 0개/);
  assert.equal(ui['catalog-domain'].children.length, 3);
});

test('group selection submits the exact selected document and clears old context', async () => {
  let submitted;
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: [python, js] });
    submitted = JSON.parse(options.body);
    return reply({ status: 'insufficient', answer: '근거 없음', sources: [] });
  });
  ui['catalog-domain'].value = 'ko.javascript.info';
  await ui['catalog-domain'].emit('change');
  ui.answer.textContent = '이전 답변';
  await catalogCards(ui)[0].children[3].emit('click');
  assert.notEqual(ui.answer.textContent, '이전 답변');
  ui.message.value = '질문';
  await ui['chat-form'].emit('submit');
  assert.equal(submitted.document_id, js.id);
});

test('sample and malformed sources have separate groups and remain literal text', async () => {
  const local = { ...python, id: 'd'.repeat(32), source: 'sample://library_guide' };
  const invalid = { ...python, id: 'e'.repeat(32), source: '<img src=x onerror=bad>' };
  const ui = await boot(async () => reply({ documents: [local, invalid] }));
  assert.equal(ui['catalog-list'].children[0].children[0].textContent, '샘플 자료 · 1개');
  assert.equal(ui['catalog-list'].children[1].children[0].textContent, '기타 자료 · 1개');
  assert.equal(catalogCards(ui)[1].children[1].textContent, invalid.source);
});

test('hostname grouping keeps subdomains and lookalike hosts separate', async () => {
  const fake = { ...otherPython, source: 'https://docs.python.org.evil.example/page' };
  const ui = await boot(async () => reply({ documents: [python, fake] }));
  assert.equal(ui['catalog-list'].children.length, 2);
  ui['catalog-domain'].value = 'docs.python.org';
  await ui['catalog-domain'].emit('change');
  assert.equal(catalogCards(ui).length, 1);
  assert.equal(catalogCards(ui)[0].children[3].value, python.id);
});

test('pending questions lock the domain filter and preserve its scope', async () => {
  const gate = deferred();
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [python, js] }) : gate.promise);
  ui.message.value = '질문';
  const pending = ui['chat-form'].emit('submit');
  assert.equal(ui['catalog-domain'].disabled, true);
  gate.resolve(reply({ status: 'insufficient', answer: '근거 없음', sources: [] }));
  await pending;
  assert.equal(ui['catalog-domain'].disabled, false);
});

test('registering a new domain document refreshes groups and reveals its selection', async () => {
  let registered = false;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: registered ? [python, js] : [python] });
    assert.equal(url, '/api/documents/import-domain-url');
    registered = true;
    return reply({ status: 'registered', document: js });
  });
  ui['catalog-domain'].value = 'docs.python.org';
  await ui['catalog-domain'].emit('change');
  await ui['register-domain'].emit('click');
  assert.equal(ui.document.value, js.id);
  assert.equal(ui['catalog-domain'].value, '');
  assert.equal(ui['catalog-list'].children.length, 2);
  assert.equal(ui['catalog-domain'].children.length, 3);
});

test('failed refresh preserves domain filter and previous groups', async () => {
  let count = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return ++count === 1
      ? reply({ documents: [python, js] }) : reply({ detail: '목록 오류' }, false);
    return reply({ status: 'reused', document: js });
  });
  ui['catalog-domain'].value = 'docs.python.org';
  await ui['catalog-domain'].emit('change');
  await ui['register-domain'].emit('click');
  assert.equal(ui['catalog-domain'].value, 'docs.python.org');
  assert.equal(catalogCards(ui).length, 1);
  assert.match(ui['catalog-status'].textContent, /이전 목록/);
});
