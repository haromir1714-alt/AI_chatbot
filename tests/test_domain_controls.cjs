const assert = require('node:assert/strict');
const test = require('node:test');
const { boot, reply, deferred, first } = require('./web_ui_harness.cjs');
const page = { id: 'c'.repeat(32), title: '시험용 강의 본문', source: 'https://ko.javascript.info/intro', chunk_count: 4 };

test('allowed page registration uses its own endpoint and selects the new document', async () => {
  let added = false, submitted;
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: added ? [first, page] : [first] });
    assert.equal(url, '/api/documents/import-domain-url');
    submitted = JSON.parse(options.body);
    added = true;
    return reply({ status: 'registered', document: page });
  });
  assert.match(ui['domain-policy-status'].textContent, /ko.javascript.info/);
  assert.equal(ui['register-domain'].disabled, false);
  await ui['register-domain'].emit('click');
  assert.equal(submitted.url, page.source);
  assert.equal(ui.document.value, page.id);
  assert.match(ui['domain-registration-status'].textContent, /등록하고 선택/);
  assert.equal(ui['catalog-list'].children.length, 2);
});

test('pending domain registration locks both registration paths and recovers after failure', async () => {
  const gate = deferred();
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [first] }) : gate.promise);
  ui['catalog-search'].value = 'Existing';
  await ui['catalog-search'].emit('input');
  const pending = ui['register-domain'].emit('click');
  for (const id of ['register-domain', 'register-python', 'domain-url', 'source-url', 'send', 'document', 'catalog-search']) {
    assert.equal(ui[id].disabled, true, id);
  }
  gate.resolve(reply({ detail: 'Blocked URL' }, false));
  await pending;
  assert.equal(ui.document.value, first.id);
  assert.equal(ui['catalog-search'].value, 'Existing');
  assert.match(ui['domain-registration-status'].textContent, /Blocked URL/);
  assert.equal(ui['register-domain'].disabled, false);
  assert.equal(ui['register-python'].disabled, false);
  assert.equal(ui['register-domain'].textContent, '이 페이지를 자료로 등록');
});

test('a pending question blocks domain registration and policy reload', async () => {
  const gate = deferred();
  let mutations = 0, policies = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    mutations++;
    return gate.promise;
  }, undefined, async () => { policies++; return reply({ domains: ['ko.javascript.info'], mode: 'single-page', max_pages_per_request: 1 }); });
  ui.message.value = 'Question';
  const pending = ui['chat-form'].emit('submit');
  await ui['register-domain'].emit('click');
  await ui['reload-domains'].emit('click');
  assert.equal(mutations, 1);
  assert.equal(policies, 1);
  gate.resolve(reply({ status: 'insufficient', answer: 'No evidence', sources: [] }));
  await pending;
  assert.equal(ui['register-domain'].disabled, false);
});

test('missing policy disables only domain registration and retry restores it', async () => {
  let fail = true;
  const ui = await boot(async () => reply({ documents: [first] }), undefined, async () => fail
    ? reply({ detail: 'Server unavailable' }, false)
    : reply({ domains: ['ko.javascript.info'], mode: 'single-page', max_pages_per_request: 1 }));
  assert.equal(ui['register-domain'].disabled, true);
  assert.equal(ui['register-python'].disabled, false);
  assert.equal(ui.send.disabled, false);
  assert.equal(ui['reload-domains'].hidden, false);
  fail = false;
  await ui['reload-domains'].emit('click');
  assert.equal(ui['register-domain'].disabled, false);
  assert.equal(ui['reload-domains'].hidden, true);
});

test('empty domain URL does not send a request or clear an answer', async () => {
  let calls = 0;
  const ui = await boot(async () => { calls++; return reply({ documents: [first] }); });
  ui['domain-url'].value = ' ';
  ui.answer.textContent = 'Keep answer';
  await ui['register-domain'].emit('click');
  assert.equal(calls, 1);
  assert.equal(ui.answer.textContent, 'Keep answer');
  assert.match(ui['domain-registration-status'].textContent, /URL/);
});

test('invalid or unsupported policy mode never enables the domain importer', async () => {
  for (const value of [{}, { domains: ['ko.javascript.info'], mode: 'crawl', max_pages_per_request: 5 },
    { domains: ['ko.javascript.info', 'ko.javascript.info'], mode: 'single-page', max_pages_per_request: 1 }]) {
    const ui = await boot(async () => reply({ documents: [first] }), undefined, async () => reply(value));
    assert.equal(ui['register-domain'].disabled, true);
    assert.equal(ui['reload-domains'].hidden, false);
  }
});
