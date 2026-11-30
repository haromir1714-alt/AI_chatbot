const assert = require('node:assert/strict');
const test = require('node:test');
const { boot, reply, deferred, first, official } = require('./web_ui_harness.cjs');

const stored = {
  text: 'This is the saved range explanation.', source: official.source,
  fetched_at: '2026-11-29T12:27:36.830139+00:00',
  extraction_scope: 'the-range-function: explanatory paragraphs only; code examples excluded',
  normalization: 'HTML whitespace normalized; offsets refer to extracted text'
};

function fields(ui) {
  const children = ui['original-metadata-fields'].children;
  return Object.fromEntries(children.filter((_, i) => i % 2 === 0)
    .map((term, i) => [term.textContent, children[i * 2 + 1].textContent]));
}

async function openMetadata(metadata = stored) {
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [official] }) : reply({ id: official.id, document: metadata }));
  ui.original.open = true;
  await ui.original.emit('toggle');
  return ui;
}

test('stored UTC time and extraction metadata are shown in Korean without changing the original', async () => {
  const ui = await openMetadata();
  assert.equal(ui['original-metadata'].hidden, false);
  assert.equal(fields(ui)['수집 시각'], '2026-11-29 21:27:36 (한국 시간)');
  assert.match(fields(ui)['저장 범위'], /range\(\).*코드 예제는 제외/);
  assert.match(fields(ui)['원문 기준'], /HTML 공백을 정리한 발췌 본문/);
  assert.equal(ui['original-text'].textContent, stored.text);
});

test('explicit time offsets and leap dates are converted to Korea time across day boundaries', async () => {
  for (const [value, expected] of [
    ['2026-11-29T00:00:00Z', '2026-11-29 09:00:00'],
    ['2026-11-29T21:27:36+09:00', '2026-11-29 21:27:36'],
    ['2026-11-29T23:30:00-05:00', '2026-11-30 13:30:00'],
    ['2024-02-29T15:00:00Z', '2024-03-01 00:00:00']
  ]) {
    const ui = await openMetadata({ ...stored, fetched_at: value });
    assert.equal(fields(ui)['수집 시각'], expected + ' (한국 시간)');
  }
});

test('invalid dates and missing timezone information are not silently interpreted', async () => {
  for (const value of [true, 123, {}, [], 'yesterday', '2026-02-29T12:00:00Z',
    '2026-11-31T12:00:00Z', '2026-13-01T12:00:00Z', '2026-11-29T24:00:00Z',
    '2026-11-29T12:60:00Z', '2026-11-29T12:00:61Z', '2026-11-29T12:00:00',
    '2026-11-29T12:00:00+24:00', '2026-11-29T12:00:00+09:60']) {
    const ui = await openMetadata({ ...stored, fetched_at: value });
    assert.equal(fields(ui)['수집 시각'], '기록을 확인할 수 없음');
    assert.equal(ui['original-text'].textContent, stored.text);
  }
});

test('missing metadata uses explicit defaults for fictional and other stored documents', async () => {
  for (const missing of [undefined, null, '', '  ']) {
    const ui = await openMetadata({ text: '시험 원문', source: first.source, fetched_at: missing });
    assert.equal(fields(ui)['수집 시각'], '기록 없음');
    assert.match(fields(ui)['저장 범위'], /가상 자료/);
    assert.equal(fields(ui)['원문 기준'], '저장된 원문을 기준으로 위치를 표시합니다.');
  }
  const other = await openMetadata({ text: stored.text, source: stored.source });
  assert.equal(fields(other)['저장 범위'], '저장 범위 기록 없음');
});

test('list definitions get a friendly scope and unknown metadata remains literal text', async () => {
  const list = await openMetadata({ ...stored, extraction_scope: 'Eleven list method definitions only' });
  assert.match(fields(list)['저장 범위'], /리스트 메서드 11개 정의/);
  const raw = '<script>doNotRun()</script> & custom scope';
  const ui = await openMetadata({ ...stored, extraction_scope: raw, normalization: raw });
  assert.equal(fields(ui)['저장 범위'], raw);
  assert.equal(fields(ui)['원문 기준'], raw);
  assert.ok(ui['original-metadata-fields'].children.every(child => child.children.length === 0));
});

test('switching documents clears old metadata and shows the newly selected document information', async () => {
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [official, first] });
    const id = url.split('/').at(-1);
    return reply({ id, document: id === official.id ? stored : { text: '가상 원문', source: first.source } });
  });
  ui.original.open = true;
  await ui.original.emit('toggle');
  ui.document.value = first.id;
  await ui.document.emit('change');
  assert.equal(ui['original-metadata'].hidden, true);
  assert.equal(ui['original-metadata-fields'].children.length, 0);
  ui.original.open = true;
  await ui.original.emit('toggle');
  assert.equal(fields(ui)['수집 시각'], '기록 없음');
  assert.match(fields(ui)['저장 범위'], /가상 자료/);
});

test('a late original response cannot restore metadata after switching away and back', async () => {
  const gate = deferred();
  let requests = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [official, first] });
    return ++requests === 1 ? gate.promise : reply({ id: official.id,
      document: { ...stored, fetched_at: '2026-11-30T00:00:00Z' } });
  });
  ui.original.open = true;
  const pending = ui.original.emit('toggle');
  ui.document.value = first.id;
  await ui.document.emit('change');
  ui.document.value = official.id;
  await ui.document.emit('change');
  ui.original.open = true;
  await ui.original.emit('toggle');
  gate.resolve(reply({ id: official.id, document: stored }));
  await pending;
  assert.equal(fields(ui)['수집 시각'], '2026-11-30 09:00:00 (한국 시간)');
});

test('closing a pending original stays closed and cached metadata appears only on reopening', async () => {
  const gate = deferred();
  let requests = 0;
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [official] }) : (++requests, gate.promise));
  ui.original.open = true;
  const pending = ui.original.emit('toggle');
  ui.original.open = false;
  gate.resolve(reply({ id: official.id, document: stored }));
  await pending;
  assert.equal(ui.original.open, false);
  assert.equal(ui['original-metadata'].hidden, true);
  ui.original.open = true;
  await ui.original.emit('toggle');
  assert.equal(requests, 1);
  assert.equal(fields(ui)['수집 시각'], '2026-11-29 21:27:36 (한국 시간)');
});

test('metadata coexists with exact evidence highlighting and remains for a new insufficient answer', async () => {
  let answers = 0;
  const quote = stored.text;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [official] });
    if (url === '/api/rag') return reply(++answers === 1
      ? { status: 'grounded', answer: quote, sources: [{ number: 1, title: official.title,
        source: official.source, chunk_id: 1, start: 0, end: quote.length, quote }] }
      : { status: 'insufficient', answer: 'No evidence', sources: [] });
    return reply({ id: official.id, document: stored });
  });
  ui.message.value = 'Question';
  await ui['chat-form'].emit('submit');
  await ui.sources.children[0].children.at(-1).emit('click');
  assert.equal(ui['original-text'].children[1].textContent, quote);
  assert.equal(fields(ui)['수집 시각'], '2026-11-29 21:27:36 (한국 시간)');
  await ui['chat-form'].emit('submit');
  assert.equal(ui['original-text'].children.length, 0);
  assert.equal(ui['original-text'].textContent, quote);
  assert.equal(ui['original-metadata'].hidden, false);
});

test('original failure hides metadata and retry restores it without changing the answer', async () => {
  let requests = 0;
  const ui = await boot(async url => url === '/api/documents' ? reply({ documents: [official] })
    : ++requests === 1 ? reply({ detail: 'Temporary failure' }, false)
    : reply({ id: official.id, document: stored }));
  ui.answer.textContent = 'Existing answer';
  ui.original.open = true;
  await ui.original.emit('toggle');
  assert.equal(ui['original-metadata'].hidden, true);
  await ui.original.emit('toggle');
  assert.equal(ui['original-metadata'].hidden, false);
  assert.equal(ui.answer.textContent, 'Existing answer');
});
