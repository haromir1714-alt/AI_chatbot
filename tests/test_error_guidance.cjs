const assert = require('node:assert/strict');
const test = require('node:test');
const { boot, reply, first } = require('./web_ui_harness.cjs');

test('document list transport failure shows a web server action without exposing native errors', async () => {
  const ui = await boot(async () => { throw new TypeError('Failed to fetch: private transport detail'); });
  assert.match(ui.status.textContent, /웹 서버에 연결하지 못/);
  assert.match(ui.status.textContent, /main.py/);
  assert.doesNotMatch(ui.status.textContent, /Failed to fetch|private/);
  assert.equal(ui['register-domain'].disabled, false);
});

test('question transport failure keeps the selected ID and recovers controls with Korean guidance', async () => {
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    throw new TypeError('NetworkError: private transport detail');
  });
  ui.message.value = 'Question';
  await ui['chat-form'].emit('submit');
  assert.match(ui.answer.textContent, /웹 서버.*main.py/);
  assert.doesNotMatch(ui.answer.textContent, /NetworkError|private/);
  assert.equal(ui.document.value, first.id);
  assert.equal(ui.send.disabled, false);
  assert.equal(ui['sources-section'].hidden, true);
});

test('registration transport failure restores the registration button and keeps the document', async () => {
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    throw new Error('private request failure');
  });
  await ui['register-domain'].emit('click');
  assert.match(ui['domain-registration-status'].textContent, /웹 서버.*main.py/);
  assert.doesNotMatch(ui['domain-registration-status'].textContent, /private/);
  assert.equal(ui.document.value, first.id);
  assert.equal(ui['register-domain'].disabled, false);
});

test('HTTP model errors keep their server guidance distinct from web transport failures', async () => {
  const detail = 'Ollama 연결·모델 실행 상태를 확인해 주세요.';
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [first] }) : reply({ detail }, false));
  ui.message.value = 'Question';
  await ui['chat-form'].emit('submit');
  assert.equal(ui.answer.textContent, detail);
  assert.doesNotMatch(ui.answer.textContent, /웹 서버에 연결하지 못/);
});

test('malformed JSON and non-object replies receive safe format guidance and recover controls', async () => {
  const broken = { ok: true, json: async () => { throw new SyntaxError('private HTML response'); } };
  for (const response of [broken, reply(null), reply([]), reply('unexpected')]) {
    const ui = await boot(async url => url === '/api/documents'
      ? reply({ documents: [first] }) : response);
    ui.message.value = 'Question';
    await ui['chat-form'].emit('submit');
    assert.match(ui.answer.textContent, /서버 응답 형식/);
    assert.doesNotMatch(ui.answer.textContent, /private|SyntaxError|unexpected/);
    assert.equal(ui.send.disabled, false);
  }
});

test('failed original retrieval keeps the answer and retry restores original and metadata', async () => {
  let attempts = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    if (++attempts === 1) throw new TypeError('private original failure');
    return reply({ id: first.id, document: { source: first.source, text: '정상 원문' } });
  });
  ui.answer.textContent = '기존 답변';
  ui.original.open = true;
  await ui.original.emit('toggle');
  assert.match(ui['original-text'].textContent, /main.py/);
  assert.equal(ui['original-metadata'].hidden, true);
  assert.equal(ui.answer.textContent, '기존 답변');
  await ui.original.emit('toggle');
  assert.equal(ui['original-text'].textContent, '정상 원문');
  assert.equal(ui['original-metadata'].hidden, false);
});
