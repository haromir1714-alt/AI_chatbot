const assert = require('node:assert/strict');
const test = require('node:test');
const { boot, reply, deferred, first, official } = require('./web_ui_harness.cjs');

const result = status => ({ status, answer: '검사 답변', sources: [] });

test('waiting state clears the previous time and announces work until the response arrives', async () => {
  const gate = deferred();
  let now = 1000;
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [first] }) : gate.promise, undefined, () => now);
  ui['response-time'].textContent = '이전 시간';
  ui['response-time'].hidden = false;
  ui.message.value = '질문';
  const pending = ui['chat-form'].emit('submit');
  assert.equal(ui['response-time'].hidden, true);
  assert.equal(ui['response-time'].textContent, '');
  assert.match(ui['answer-state'].textContent, /기다리는 중/);
  assert.equal(ui.answer.attributes['aria-busy'], 'true');
  now = 5710;
  gate.resolve(reply(result('grounded')));
  await pending;
  assert.equal(ui.answer.attributes['aria-busy'], 'false');
  assert.equal(ui['response-time'].hidden, false);
  assert.match(ui['response-time'].textContent, /4\.71초.*요청 전송부터 응답 수신까지/);
});

test('insufficient and blocked responses show elapsed time without claiming grounded success', async () => {
  for (const status of ['insufficient', 'blocked']) {
    let now = 0;
    const ui = await boot(async url => {
      if (url === '/api/documents') return reply({ documents: [first] });
      now = 320;
      return reply(result(status));
    }, undefined, () => now);
    ui.message.value = '질문';
    await ui['chat-form'].emit('submit');
    assert.match(ui['response-time'].textContent, /0\.32초/);
    assert.equal(ui['sources-section'].hidden, true);
    assert.doesNotMatch(ui['answer-state'].textContent, /근거 문장을 확인했습니다/);
  }
});

test('transport and server errors hide time, recover controls and clear the busy announcement', async () => {
  for (const mode of ['transport', 'server', 'json']) {
    const ui = await boot(async url => {
      if (url === '/api/documents') return reply({ documents: [first] });
      if (mode === 'transport') throw new Error('offline');
      if (mode === 'json') return { ok: true, json: async () => { throw new Error('invalid'); } };
      return reply({ detail: '모델 연결 확인' }, false);
    });
    ui.message.value = '질문';
    await ui['chat-form'].emit('submit');
    assert.equal(ui['response-time'].hidden, true);
    assert.equal(ui['response-time'].textContent, '');
    assert.equal(ui.answer.attributes['aria-busy'], 'false');
    assert.equal(ui.send.disabled, false);
  }
});

test('changing documents or starting registration clears a completed response time', async () => {
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first, official] });
    if (url === '/api/rag') return reply(result('insufficient'));
    return reply({ detail: '등록 실패' }, false);
  });
  ui.message.value = '질문';
  await ui['chat-form'].emit('submit');
  assert.equal(ui['response-time'].hidden, false);
  ui.document.value = official.id;
  await ui.document.emit('change');
  assert.equal(ui['response-time'].hidden, true);
  await ui['chat-form'].emit('submit');
  assert.equal(ui['response-time'].hidden, false);
  await ui['register-domain'].emit('click');
  assert.equal(ui['response-time'].hidden, true);
});

test('searching with no results keeps the selected answer and its response time', async () => {
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [first] }) : reply(result('grounded')));
  ui.message.value = '질문';
  await ui['chat-form'].emit('submit');
  const previous = ui['response-time'].textContent;
  ui['catalog-search'].value = 'zzzz';
  await ui['catalog-search'].emit('input');
  assert.equal(ui['response-time'].hidden, false);
  assert.equal(ui['response-time'].textContent, previous);
});

test('empty input preserves the current time and retry replaces a failed request with a fresh duration', async () => {
  let fail = true;
  let now = 100;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    if (fail) throw new Error('offline');
    now += 270;
    return reply(result('grounded'));
  }, undefined, () => now);
  ui.message.value = '질문';
  await ui['chat-form'].emit('submit');
  fail = false;
  now = 5000;
  await ui['chat-form'].emit('submit');
  assert.match(ui['response-time'].textContent, /0\.27초/);
  const previous = ui['response-time'].textContent;
  ui.message.value = '  ';
  await ui['chat-form'].emit('submit');
  assert.equal(ui['response-time'].textContent, previous);
  assert.equal(ui['response-time'].hidden, false);
});
