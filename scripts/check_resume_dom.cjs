// 실제 응답을 하나의 모의 화면에 차례로 재생하여 자료 전환·근거·메타데이터를 검사한다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { boot, reply } = require('../tests/web_ui_harness.cjs');

async function main() {
  const record = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  let active, highlights = 0, insufficient = 0;
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: record.documents });
    if (url === '/api/rag') {
      assert.equal(JSON.parse(options.body).document_id, active.document_id);
      return reply(active.result);
    }
    assert.equal(url, '/api/documents/' + active.document_id);
    return reply(active.original);
  });
  for (const item of record.cases) {
    active = item;
    assert.equal(item.passed, true);
    ui.document.value = item.document_id;
    await ui.document.emit('change');
    assert.equal(ui.sources.children.length, 0);
    assert.equal(ui.original.open, false);
    assert.equal(ui['original-metadata'].hidden, true);
    assert.equal(ui['response-time'].hidden, true);
    ui.message.value = item.question;
    await ui['chat-form'].emit('submit');
    assert.equal(ui.answer.textContent, item.result.answer);
    assert.equal(ui['response-time'].hidden, false);
    assert.match(ui['response-time'].textContent, /응답 대기 \d+\.\d{2}초/);
    assert.equal(ui.answer.attributes['aria-busy'], 'false');
    assert.ok(ui['selected-document'].textContent.includes(item.document_id));
    if (item.result.status === 'insufficient') {
      assert.equal(ui.sources.children.length, 0);
      assert.equal(ui['sources-section'].hidden, true);
      insufficient++;
      continue;
    }
    for (let i = 0; i < item.result.sources.length; i++) {
      await ui.sources.children[i].children.at(-1).emit('click');
      assert.equal(ui['original-text'].textContent, item.original.document.text);
      assert.equal(ui['original-text'].children[1].textContent, item.result.sources[i].quote);
      assert.equal(ui['original-metadata'].hidden, false);
      highlights++;
    }
  }
  assert.equal(record.cases.length, 5);
  assert.ok(highlights >= 4);
  assert.equal(insufficient, 1);
  console.log(`RESUME_RECORDED_UI_OK cases=5 highlights=${highlights} insufficient=${insufficient}`);
  console.log('RESPONSE_TIME_REPLAY_OK cases=5');
}

main().catch(error => { console.error(error); process.exitCode = 1; });
