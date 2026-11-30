// 실제 목록·원문 응답을 화면 코드에 재생한다. 브라우저 자동화·실제 모델 호출은 아니다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { boot, reply } = require('../tests/web_ui_harness.cjs');

async function main() {
  const record = JSON.parse(fs.readFileSync(path.resolve(process.argv[2]), 'utf8'));
  const documents = record.documents;
  const originals = new Map(record.originals.map(item => [item.id, item.result]));
  const requests = [];
  const ui = await boot(async (url, options) => {
    requests.push({ url, method: options?.method || 'GET' });
    if (url === '/api/documents') return reply({ documents });
    const original = originals.get(url.split('/').at(-1));
    assert.ok(original, 'Unexpected request during the read-only replay: ' + url);
    return reply(original);
  });
  const options = ui.document.children.map(item => item.textContent);
  assert.equal(new Set(options).size, documents.length);
  for (const doc of documents) {
    ui['catalog-search'].value = doc.id;
    await ui['catalog-search'].emit('input');
    assert.equal(ui['catalog-list'].children.length, 1);
    const card = ui['catalog-list'].children[0];
    assert.match(card.children[2].textContent, new RegExp('자료 ID ' + doc.id.slice(0, 8)));
    assert.equal(card.children[3].value, doc.id);
    await card.children[3].emit('click');
    assert.equal(ui.document.value, doc.id);
    assert.ok(ui['selected-document'].textContent.includes(doc.id));
    ui.original.open = true;
    await ui.original.emit('toggle');
    assert.equal(ui['original-text'].textContent, originals.get(doc.id).document.text);
  }
  const selected = ui.document.value;
  const originalText = ui['original-text'].textContent;
  ui['catalog-search'].value = 'zzzz-no-matching-document';
  await ui['catalog-search'].emit('input');
  assert.equal(ui['catalog-list'].children.length, 0);
  assert.equal(ui.document.value, selected);
  assert.equal(ui['original-text'].textContent, originalText);
  assert.ok(requests.every(item => item.method === 'GET'));
  console.log(`RECORDED_IDENTITY_DOM_OK documents=${documents.length} originals=${originals.size} mutations=0`);
}

main().catch(error => { console.error(error); process.exitCode = 1; });
