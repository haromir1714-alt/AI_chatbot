const assert = require('node:assert/strict');
const test = require('node:test');
const { boot, reply } = require('./web_ui_harness.cjs');

const oldCopy = { id: '12345678a' + '0'.repeat(23), title: '같은 제목의 Python 자료',
  source: 'https://docs.python.org/3.12/tutorial/controlflow.html#the-range-function', chunk_count: 2 };
const newCopy = { ...oldCopy, id: '12345678b' + '0'.repeat(23), chunk_count: 3 };
const meta = card => card.children[2].textContent;
const choose = card => card.children[3];

test('same title and source copies have distinct collision-free IDs in cards and choices', async () => {
  const ui = await boot(async () => reply({ documents: [oldCopy, newCopy] }));
  const cards = ui['catalog-list'].children;
  assert.match(meta(cards[0]), /자료 ID 12345678a/);
  assert.match(meta(cards[1]), /자료 ID 12345678b/);
  assert.match(meta(cards[0]), /같은 출처의 저장 자료 2개/);
  assert.match(meta(cards[1]), /같은 출처의 저장 자료 2개/);
  assert.notEqual(ui.document.children[0].textContent, ui.document.children[1].textContent);
  assert.notEqual(choose(cards[0]).attributes['aria-label'], choose(cards[1]).attributes['aria-label']);
  assert.match(ui['selected-document'].textContent, new RegExp(oldCopy.id));
  assert.doesNotMatch(meta(cards[0]) + meta(cards[1]), /최신|버전 1|버전 2/);
});

test('same title from different sources is not described as copies from one source', async () => {
  const other = { ...newCopy, source: 'sample://separate-source' };
  const ui = await boot(async () => reply({ documents: [oldCopy, other] }));
  for (const card of ui['catalog-list'].children) {
    assert.doesNotMatch(meta(card), /같은 출처/);
    assert.match(meta(card), /자료 ID/);
  }
});

test('ID search retains collision-free labels and copy counts from the complete catalog', async () => {
  let calls = 0;
  const ui = await boot(async () => { calls++; return reply({ documents: [oldCopy, newCopy] }); });
  ui['catalog-search'].value = newCopy.id.toUpperCase();
  await ui['catalog-search'].emit('input');
  assert.equal(ui['catalog-list'].children.length, 1);
  assert.match(meta(ui['catalog-list'].children[0]), /자료 ID 12345678b/);
  assert.match(meta(ui['catalog-list'].children[0]), /같은 출처의 저장 자료 2개/);
  assert.match(ui['catalog-status'].textContent, /검색 결과 1개 \/ 전체 문서 2개/);
  assert.equal(ui.document.value, oldCopy.id);
  ui['catalog-search'].value = '12345678';
  await ui['catalog-search'].emit('input');
  assert.equal(ui['catalog-list'].children.length, 2);
  assert.equal(calls, 1);
});

test('switching copies sends the chosen ID and updates answer identity and original together', async () => {
  const submitted = [];
  const texts = { [oldCopy.id]: '첫 저장본의 설명입니다.', [newCopy.id]: '다른 저장본의 설명입니다.' };
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: [oldCopy, newCopy] });
    if (url === '/api/rag') {
      const payload = JSON.parse(options.body);
      submitted.push(payload.document_id);
      const quote = texts[payload.document_id];
      return reply({ status: 'grounded', document_id: payload.document_id, answer: quote + ' [1]',
        sources: [{ number: 1, title: oldCopy.title, source: oldCopy.source,
          chunk_id: 1, start: 0, end: Array.from(quote).length, quote }] });
    }
    const id = url.split('/').at(-1);
    return reply({ id, document: { text: texts[id], source: oldCopy.source } });
  });
  for (const doc of [oldCopy, newCopy]) {
    const card = ui['catalog-list'].children.find(card => choose(card).value === doc.id);
    await choose(card).emit('click');
    ui.message.value = '설명은 무엇인가요?';
    await ui['chat-form'].emit('submit');
    assert.match(ui.sources.textContent, new RegExp('자료 ID ' + doc.id.slice(0, 9)));
    await ui.sources.children[0].children.at(-1).emit('click');
    assert.equal(ui['original-text'].textContent, texts[doc.id]);
    assert.equal(ui['original-text'].children[1].textContent, texts[doc.id]);
    assert.match(ui['selected-document'].textContent, new RegExp(doc.id));
  }
  assert.deepEqual(submitted, [oldCopy.id, newCopy.id]);
});

test('IDs differing only at the last character are displayed in full to stay distinct', async () => {
  const left = { ...oldCopy, id: 'f'.repeat(31) + 'a' };
  const right = { ...newCopy, id: 'f'.repeat(31) + 'b' };
  const ui = await boot(async () => reply({ documents: [left, right] }));
  assert.match(meta(ui['catalog-list'].children[0]), new RegExp(left.id));
  assert.match(meta(ui['catalog-list'].children[1]), new RegExp(right.id));
  ui.document.value = right.id;
  await ui.document.emit('change');
  assert.match(ui['selected-document'].textContent, new RegExp(right.id));
  assert.equal(ui['catalog-list'].children[1].children[2].attributes.title, '자료 ID: ' + right.id);
});

test('registering another copy selects its exact ID while retaining the earlier copy', async () => {
  let added = false;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: added ? [oldCopy, newCopy] : [oldCopy] });
    added = true;
    return reply({ status: 'registered', document: newCopy });
  });
  await ui['register-python'].emit('click');
  assert.equal(ui.document.value, newCopy.id);
  assert.equal(ui['catalog-list'].children.length, 2);
  assert.match(ui['selected-document'].textContent, new RegExp(newCopy.id));
  assert.match(meta(ui['catalog-list'].children[0]), /자료 ID 12345678a/);
  assert.match(meta(ui['catalog-list'].children[1]), /같은 출처의 저장 자료 2개/);
});

test('source copy count also covers a changed title without hiding either stored document', async () => {
  const renamed = { ...newCopy, title: '설명 제목이 변경된 자료' };
  const ui = await boot(async () => reply({ documents: [oldCopy, renamed] }));
  ui['catalog-search'].value = '변경된';
  await ui['catalog-search'].emit('input');
  assert.equal(ui['catalog-list'].children.length, 1);
  assert.match(meta(ui['catalog-list'].children[0]), /같은 출처의 저장 자료 2개/);
});

test('identity labels depend on stored IDs rather than input order', async () => {
  const labels = [];
  for (const documents of [[oldCopy, newCopy], [newCopy, oldCopy]]) {
    const ui = await boot(async () => reply({ documents }));
    labels.push(new Map(ui['catalog-list'].children.map(card => [choose(card).value, meta(card)])));
  }
  assert.equal(labels[0].get(oldCopy.id), labels[1].get(oldCopy.id));
  assert.equal(labels[0].get(newCopy.id), labels[1].get(newCopy.id));
});
