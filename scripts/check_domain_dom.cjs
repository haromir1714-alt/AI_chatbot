// 실제 등록·질문 응답을 화면 코드에 재생한다. 브라우저 자동화가 아니다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { boot, reply } = require('../tests/web_ui_harness.cjs');

async function main() {
  const record = JSON.parse(fs.readFileSync(path.resolve(process.argv[2]), 'utf8'));
  let imported = false, registrations = 0, questions = 0;
  const page = record.registrations[0].result.document;
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: imported ? record.documents_after : record.documents_before });
    if (url === '/api/documents/import-domain-url') {
      imported = true;
      return reply(record.registrations[Math.min(registrations++, 1)].result);
    }
    if (url === '/api/rag') {
      assert.equal(JSON.parse(options.body).document_id, page.id);
      return reply(record.questions[questions++].result);
    }
    assert.equal(url, '/api/documents/' + page.id);
    return reply(record.original);
  }, undefined, async () => reply(record.policy));
  await ui['register-domain'].emit('click');
  assert.equal(ui.document.value, page.id);
  assert.equal(ui.document.children.length, record.documents_after.length);
  ui.message.value = record.questions[0].question;
  await ui['chat-form'].emit('submit');
  assert.ok(ui.answer.textContent.includes('생동감'));
  await ui.sources.children[0].children.at(-1).emit('click');
  assert.equal(ui['original-text'].textContent, record.original.document.text);
  assert.equal(ui['original-text'].children[1].textContent, record.questions[0].result.sources[0].quote);
  assert.ok(ui['original-metadata-fields'].textContent.includes('허용 도메인의 본문 텍스트'));
  ui.message.value = record.questions[1].question;
  await ui['chat-form'].emit('submit');
  assert.equal(ui['sources-section'].hidden, true);
  assert.equal(ui['original-text'].children.length, 0);
  await ui['register-domain'].emit('click');
  assert.ok(ui['domain-registration-status'].textContent.includes('이미 등록된 자료'));
  assert.equal(ui.document.value, page.id);
  assert.equal(ui.document.children.length, record.documents_after.length);
  console.log('DOMAIN_RECORDED_UI_OK registration=2 questions=2 evidence=1');
}

main().catch(error => { console.error(error); process.exitCode = 1; });
