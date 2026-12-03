const assert = require('node:assert/strict');
const { test } = require('node:test');
const { boot, reply, deferred, first, official } = require('./web_ui_harness.cjs');

function citation(text, quote, number = 1, position = text.indexOf(quote)) {
  const start = Array.from(text.slice(0, position)).length;
  return { number, title: first.title, source: first.source, chunk_id: number,
    start, end: start + Array.from(quote).length, quote };
}

async function evidenceUI(text, citations, getOriginal = async () => reply({
  id: first.id, document: { text, source: first.source }
}), getAnswer = async () => reply({ status: 'grounded', answer: 'Evidence answer', sources: citations })) {
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: [first, official] });
    if (url === '/api/rag') return getAnswer(options);
    return getOriginal(url);
  });
  ui.message.value = 'Question';
  await ui['chat-form'].emit('submit');
  return ui;
}

test('evidence opens the original and safely highlights Unicode code point positions', async () => {
  const quote = '한글 📚 근거 문장입니다.';
  const text = '😀 앞부분 <script>alert(1)</script>\n' + quote + '\n뒷부분';
  const ui = await evidenceUI(text, [citation(text, quote)]);
  await ui.sources.children[0].children[3].emit('click');
  assert.equal(ui.original.open, true);
  assert.equal(ui['original-text'].textContent, text);
  const highlight = ui['original-text'].children[1];
  assert.equal(highlight.tagName, 'mark');
  assert.equal(highlight.textContent, quote);
  assert.equal(highlight.scrolled, true);
  assert.equal(highlight.focused, true);
  assert.match(ui['original-status'].textContent, /근거 \[1\]/);
  assert.equal(ui['original-text'].children.length, 3);
});

test('duplicate quotation highlights the supplied occurrence instead of the first text match', async () => {
  const quote = '반복된 근거 문장.';
  const text = quote + '\n다른 설명\n' + quote + '\n끝';
  const position = text.lastIndexOf(quote);
  const ui = await evidenceUI(text, [citation(text, quote, 1, position)]);
  await ui.sources.children[0].children[3].emit('click');
  assert.equal(ui['original-text'].children[0].textContent, text.slice(0, position));
  assert.equal(ui['original-text'].textContent, text);
});

test('incorrect positions, quotes and source identities display plain text without a highlight', async () => {
  const text = '검사할 원문 근거 문장입니다.';
  const valid = citation(text, '원문 근거 문장');
  for (const change of [{ start: true }, { start: -1 }, { end: 1000 },
    { quote: '다른 문장' }, { source: 'sample://another' }]) {
    const ui = await evidenceUI(text, [{ ...valid, ...change }]);
    await ui.sources.children[0].children[3].emit('click');
    assert.equal(ui['original-text'].children.length, 0);
    assert.equal(ui['original-text'].textContent, text);
    assert.match(ui['original-status'].textContent, /강조하지 않았습니다/);
  }
});

test('late original response cannot restore evidence after a document switch', async () => {
  const text = '이전 자료의 근거입니다.';
  const gate = deferred();
  const ui = await evidenceUI(text, [citation(text, text)], () => gate.promise);
  const pending = ui.sources.children[0].children[3].emit('click');
  ui.document.value = official.id;
  await ui.document.emit('change');
  gate.resolve(reply({ id: first.id, document: { text, source: first.source } }));
  await pending;
  assert.equal(ui.original.open, false);
  assert.equal(ui['original-text'].children.length, 0);
  assert.notEqual(ui['original-text'].textContent, text);
  assert.equal(ui['original-status'].textContent, '');
});

test('switching away and back rejects an earlier request for the same document ID', async () => {
  const text = '이전 조회의 내용입니다.';
  const gate = deferred();
  let requests = 0;
  const ui = await evidenceUI(text, [citation(text, text)], () => ++requests === 1
    ? gate.promise : reply({ id: first.id, document: { text: '새 원문 조회', source: first.source } }));
  const pending = ui.sources.children[0].children[3].emit('click');
  ui.document.value = official.id;
  await ui.document.emit('change');
  ui.document.value = first.id;
  await ui.document.emit('change');
  ui.original.open = true;
  await ui.original.emit('toggle');
  gate.resolve(reply({ id: first.id, document: { text, source: first.source } }));
  await pending;
  assert.equal(ui['original-text'].textContent, '새 원문 조회');
});

test('new question prevents a late highlight from the previous answer', async () => {
  const text = '이전 답변에 사용한 문장.';
  const gate = deferred();
  let answers = 0;
  const ui = await evidenceUI(text, [citation(text, text)], () => gate.promise, async () => ++answers === 1
    ? reply({ status: 'grounded', answer: 'Previous answer', sources: [citation(text, text)] })
    : reply({ status: 'insufficient', answer: 'No evidence', sources: [] }));
  const oldButton = ui.sources.children[0].children[3];
  const pending = oldButton.emit('click');
  await ui['chat-form'].emit('submit');
  gate.resolve(reply({ id: first.id, document: { text, source: first.source } }));
  await pending;
  await oldButton.emit('click');
  assert.equal(ui['original-text'].children.length, 0);
  assert.equal(ui['original-text'].textContent, text);
  assert.equal(ui['original-status'].textContent, '');
  assert.equal(ui.answer.textContent, 'No evidence');
});

test('rapid citation switches and details toggle share a fetch and show the latest citation', async () => {
  const text = '첫 번째 근거입니다.\n두 번째 근거입니다.';
  const gate = deferred();
  let requests = 0;
  const ui = await evidenceUI(text, [citation(text, '첫 번째 근거입니다.', 1), citation(text, '두 번째 근거입니다.', 2)],
    () => { requests++; return gate.promise; });
  const firstPending = ui.sources.children[0].children[3].emit('click');
  const secondPending = ui.sources.children[1].children[3].emit('click');
  const togglePending = ui.original.emit('toggle');
  gate.resolve(reply({ id: first.id, document: { text, source: first.source } }));
  await Promise.all([firstPending, secondPending, togglePending]);
  assert.equal(requests, 1);
  assert.equal(ui['original-text'].children[1].textContent, '두 번째 근거입니다.');
  assert.match(ui['original-status'].textContent, /\[2\]/);
});

test('original fetch failure keeps the answer and a second evidence click recovers', async () => {
  const text = '다시 확인할 근거 문장입니다.';
  let requests = 0;
  const ui = await evidenceUI(text, [citation(text, text)], async () => ++requests === 1
    ? reply({ detail: 'Temporary failure' }, false)
    : reply({ id: first.id, document: { text, source: first.source } }));
  const button = ui.sources.children[0].children[3];
  await button.emit('click');
  assert.match(ui['original-status'].textContent, /불러오지 못/);
  assert.equal(ui.answer.textContent, 'Evidence answer');
  await button.emit('click');
  assert.equal(ui['original-text'].children[1].textContent, text);
  assert.equal(requests, 2);
});

test('new insufficient answer removes an existing highlight while keeping the original', async () => {
  const text = '이전 근거 문장입니다.';
  let answers = 0;
  const ui = await evidenceUI(text, [citation(text, text)], undefined, async () => ++answers === 1
    ? reply({ status: 'grounded', answer: 'Previous answer', sources: [citation(text, text)] })
    : reply({ status: 'insufficient', answer: 'No evidence', sources: [] }));
  await ui.sources.children[0].children[3].emit('click');
  await ui['chat-form'].emit('submit');
  assert.equal(ui['original-text'].children.length, 0);
  assert.equal(ui['original-text'].textContent, text);
  assert.equal(ui.sources.children.length, 0);
  assert.equal(ui['sources-section'].hidden, true);
});

test('closing an original during a fetch stays closed and reopening uses cached text', async () => {
  const text = '일반 원문 보기입니다.';
  const gate = deferred();
  let requests = 0;
  const ui = await evidenceUI(text, [], () => { requests++; return gate.promise; });
  ui.original.open = true;
  const pending = ui.original.emit('toggle');
  ui.original.open = false;
  gate.resolve(reply({ id: first.id, document: { text, source: first.source } }));
  await pending;
  assert.equal(ui.original.open, false);
  ui.original.open = true;
  await ui.original.emit('toggle');
  assert.equal(requests, 1);
  assert.equal(ui['original-text'].textContent, text);
  assert.equal(ui['original-text'].children.length, 0);
});

test('opening the original directly highlights the first current citation', async () => {
  const quote = '원문 보기만 열어도 찾을 수 있는 근거입니다.';
  const text = '😀 앞부분\n' + quote + '\n뒷부분';
  const ui = await evidenceUI(text, [citation(text, quote)]);
  ui.original.open = true;
  await ui.original.emit('toggle');
  assert.equal(ui['original-text'].textContent, text);
  assert.equal(ui['original-text'].children[1].tagName, 'mark');
  assert.equal(ui['original-text'].children[1].textContent, quote);
  assert.equal(ui['original-text'].children[1].focused, true);
  assert.match(ui['original-status'].textContent, /노란 배경.*굵은 글씨.*밑줄/);
});

test('an already open original highlights a new answer and respects an explicit second citation', async () => {
  const text = '첫 번째 설명입니다.\n두 번째 설명입니다.';
  const citations = [citation(text, '첫 번째 설명입니다.', 1), citation(text, '두 번째 설명입니다.', 2)];
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    if (url === '/api/rag') return reply({ status: 'grounded', answer: '답변', sources: citations });
    return reply({ id: first.id, document: { text, source: first.source } });
  });
  ui.original.open = true;
  await ui.original.emit('toggle');
  assert.equal(ui['original-text'].children.length, 0);
  ui.message.value = '질문';
  await ui['chat-form'].emit('submit');
  assert.equal(ui['original-text'].children[1].textContent, citations[0].quote);
  await ui.sources.children[1].children[3].emit('click');
  assert.equal(ui['original-text'].children[1].textContent, citations[1].quote);
  ui.original.open = false;
  await ui.original.emit('toggle');
  ui.original.open = true;
  await ui.original.emit('toggle');
  assert.equal(ui['original-text'].children[1].textContent, citations[1].quote);
});

test('switching documents clears the default citation before opening another original', async () => {
  const oldText = '이전 문서에서 고른 근거입니다.';
  const newText = '다른 문서의 일반 원문입니다.';
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first, official] });
    if (url === '/api/rag') return reply({ status: 'grounded', answer: oldText, sources: [citation(oldText, oldText)] });
    const id = url.split('/').at(-1);
    return reply({ id, document: { text: id === first.id ? oldText : newText, source: id === first.id ? first.source : official.source } });
  });
  ui.message.value = '질문';
  await ui['chat-form'].emit('submit');
  ui.document.value = official.id;
  await ui.document.emit('change');
  ui.original.open = true;
  await ui.original.emit('toggle');
  assert.equal(ui['original-text'].textContent, newText);
  assert.equal(ui['original-text'].children.length, 0);
  assert.equal(ui['original-status'].textContent, '');
});
