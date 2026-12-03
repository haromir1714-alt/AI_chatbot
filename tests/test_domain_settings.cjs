const assert = require('node:assert/strict');
const test = require('node:test');
const { boot, reply, deferred, first } = require('./web_ui_harness.cjs');

test('adding a domain keeps the current answer and exposes the new page URL', async () => {
  let sent;
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: [first] });
    assert.equal(url, '/api/allowed-domains');
    sent = JSON.parse(options.body);
    return reply({ status: 'added', domain: 'example.org', domains: ['ko.javascript.info', 'example.org'] });
  });
  ui.answer.textContent = '유지할 답변';
  ui['new-domain'].value = ' example.org ';
  await ui['add-domain'].emit('click');
  assert.equal(sent.domain, 'example.org');
  assert.equal(ui.answer.textContent, '유지할 답변');
  assert.equal(ui['domain-url'].value, 'https://example.org/');
  assert.match(ui['domain-policy-status'].textContent, /example.org/);
  assert.ok(ui['catalog-domain'].children.some(option => option.value === 'example.org'));
  assert.match(ui['domain-add-status'].textContent, /추가했습니다/);
});

test('pending domain addition locks actions and failure preserves the previous policy', async () => {
  const gate = deferred();
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [first] }) : gate.promise);
  ui['new-domain'].value = 'example.org';
  const pending = ui['add-domain'].emit('click');
  assert.equal(ui.send.disabled, true);
  assert.equal(ui['register-domain'].disabled, true);
  assert.equal(ui['add-domain'].disabled, true);
  gate.resolve(reply({ detail: '저장 실패' }, false));
  await pending;
  assert.equal(ui.send.disabled, false);
  assert.equal(ui['add-domain'].disabled, false);
  assert.doesNotMatch(ui['domain-policy-status'].textContent, /example.org/);
  assert.match(ui['domain-add-status'].textContent, /저장 실패/);
});

test('empty domain does not send a request and unsupported servers request a restart', async () => {
  let posts = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    posts++;
    return reply({});
  });
  ui['new-domain'].value = ' ';
  await ui['add-domain'].emit('click');
  assert.equal(posts, 0);
  assert.match(ui['domain-add-status'].textContent, /이름을 입력/);
  const old = await boot(async () => reply({ documents: [first] }),
    async () => reply({ domains: ['ko.javascript.info'], mode: 'single-page', max_pages_per_request: 1 }));
  assert.equal(old['add-domain'].disabled, true);
  assert.equal(old['register-domain'].disabled, false);
  assert.match(old['domain-add-status'].textContent, /다시 실행/);
});

test('pasting an HTTPS site URL extracts its host and preserves its page path', async () => {
  let sent;
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: [first] });
    sent = JSON.parse(options.body);
    return reply({ status: 'added', domain: 'developer.mozilla.org', domains: ['developer.mozilla.org'] });
  });
  ui['new-domain'].value = ' https://developer.mozilla.org/ko/ ';
  await ui['add-domain'].emit('click');
  assert.equal(sent.domain, 'developer.mozilla.org');
  assert.equal(ui['domain-url'].value, 'https://developer.mozilla.org/ko/');
  assert.match(ui['domain-policy-status'].textContent, /developer.mozilla.org/);
});

test('URL conversion does not accept credentials, ports, queries or non-HTTPS schemes', async () => {
  let writes = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    writes++;
    return reply({});
  });
  for (const input of ['http://example.org/', 'https://user@example.org/', 'https://example.org:443/',
    'https://example.org:8000/', 'https://example.org/?token=x', 'https://example.org/#x',
    'https://example.org/with space', 'https://example.org\\path']) {
    ui['new-domain'].value = input;
    await ui['add-domain'].emit('click');
    assert.match(ui['domain-add-status'].textContent, /HTTPS 주소/);
  }
  assert.equal(writes, 0);
});
