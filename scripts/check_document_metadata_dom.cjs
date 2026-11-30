// 실제 원문 API 응답을 새 메타데이터 화면 코드에 재생한다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { boot, reply } = require('../tests/web_ui_harness.cjs');

function fields(ui) {
  const elements = ui['original-metadata-fields'].children;
  return Object.fromEntries(elements.filter((_, i) => i % 2 === 0)
    .map((term, i) => [term.textContent, elements[i * 2 + 1].textContent]));
}

async function main() {
  const record = JSON.parse(fs.readFileSync(path.resolve(process.argv[2]), 'utf8'));
  const originals = new Map(record.originals.map(item => [item.id, item.result]));
  const requests = [];
  const ui = await boot(async (url, options) => {
    assert.ok(!options?.method || options.method === 'GET');
    requests.push(url);
    if (url === '/api/documents') return reply({ documents: record.documents });
    const result = originals.get(url.split('/').at(-1));
    assert.ok(result, 'Unexpected request during the metadata replay');
    return reply(result);
  });
  let dated = 0, undated = 0;
  for (const item of record.documents) {
    ui.document.value = item.id;
    await ui.document.emit('change');
    assert.equal(ui['original-metadata'].hidden, true);
    assert.equal(ui['original-metadata-fields'].children.length, 0);
    ui.original.open = true;
    await ui.original.emit('toggle');
    const metadata = originals.get(item.id).document;
    const displayed = fields(ui);
    assert.equal(ui['original-text'].textContent, metadata.text);
    assert.equal(ui['original-metadata'].hidden, false);
    if (metadata.fetched_at) {
      const expected = new Date(Date.parse(metadata.fetched_at) + 9 * 3600 * 1000)
        .toISOString().slice(0, 19).replace('T', ' ');
      assert.equal(displayed['수집 시각'], expected + ' (한국 시간)');
      assert.match(displayed['원문 기준'], /HTML 공백을 정리한 발췌 본문/);
      if (metadata.extraction_scope === 'Eleven list method definitions only') {
        assert.match(displayed['저장 범위'], /리스트 메서드 11개 정의/);
      } else if (metadata.ingestion_kind === 'allowed-domain-page-v1') {
        assert.match(displayed['저장 범위'], /허용 도메인의 본문.*코드 블록/);
      } else {
        assert.match(displayed['저장 범위'], /설명 문단.*코드 예제는 제외/);
      }
      dated++;
    } else {
      assert.equal(displayed['수집 시각'], '기록 없음');
      assert.match(displayed['저장 범위'], /가상 자료/);
      undated++;
    }
  }
  assert.equal(dated + undated, record.documents.length);
  assert.equal(requests.length, 1 + record.documents.length);
  console.log(`RECORDED_METADATA_DOM_OK dated=${dated} undated=${undated} documents=${record.documents.length}`);
}

main().catch(error => { console.error(error); process.exitCode = 1; });
