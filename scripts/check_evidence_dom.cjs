// 실제 API 기록을 DOM 모의 환경에서 재생한다. 실제 브라우저 검사는 별도다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { boot, reply } = require('../tests/web_ui_harness.cjs');

async function main() {
  const record = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  let highlights = 0;
  let insufficient = 0;
  for (const item of record.cases) {
    assert.equal(item.passed, true);
    const ui = await boot(async url => {
      if (url === '/api/documents') return reply({ documents: record.documents });
      if (url === '/api/rag') return reply(item.result);
      assert.equal(url, '/api/documents/' + item.document_id);
      return reply(item.original);
    }, async () => reply(record.supported_sources));
    ui.document.value = item.document_id;
    await ui.document.emit('change');
    ui.message.value = item.question;
    await ui['chat-form'].emit('submit');
    if (item.result.status === 'insufficient') {
      assert.equal(ui.sources.children.length, 0);
      assert.equal(ui['sources-section'].hidden, true);
      insufficient++;
      continue;
    }
    for (let index = 0; index < item.result.sources.length; index++) {
      const source = item.result.sources[index];
      await ui.sources.children[index].children[3].emit('click');
      assert.equal(ui['original-text'].textContent, item.original.document.text);
      assert.equal(ui['original-text'].children[1].tagName, 'mark');
      assert.equal(ui['original-text'].children[1].textContent, source.quote);
      assert.equal(ui.original.open, true);
      highlights++;
    }
  }
  assert.ok(highlights >= 2);
  assert.equal(insufficient, 1);
  process.stdout.write(`RECORDED_EVIDENCE_DOM_OK highlights=${highlights} insufficient=${insufficient}\n`);
}
main().catch(error => { process.stderr.write(error.stack + '\n'); process.exitCode = 1; });
