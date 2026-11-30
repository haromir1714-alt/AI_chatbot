// 브라우저를 모의해 등록·질문의 잠금과 목록 갱신·실패 복구를 검사한다.
const assert = require('node:assert/strict');
const { test } = require('node:test');
const { Element, reply, deferred, first, official, supported, boot } = require('./web_ui_harness.cjs');

test('empty library can register its first document and immediately ask questions', async () => {
  let registered = false;
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: registered ? [official] : [] });
    assert.equal(url, '/api/documents/import-url');
    assert.equal(JSON.parse(options.body).url, 'https://docs.python.org/3.12/tutorial/datastructures.html#more-on-lists');
    registered = true;
    return reply({ status: 'registered', document: official });
  });
  assert.equal(ui['register-python'].disabled, false);
  assert.equal(ui.send.disabled, true);
  await ui['register-python'].emit('click');
  assert.equal(ui.document.value, official.id);
  assert.equal(ui.send.disabled, false);
  assert.equal(ui.message.disabled, false);
  assert.match(ui['registration-status'].textContent, /등록하고 선택/);
});

test('registration locks both operations and clears old answer, sources and original', async () => {
  const gate = deferred();
  let posts = 0;
  let lists = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: ++lists === 1 ? [first] : [first, official] });
    assert.equal(url, '/api/documents/import-url');
    posts++;
    return gate.promise;
  });
  ui.answer.textContent = 'Old answer';
  ui.sources.append(new Element());
  ui.message.value = 'question';
  const pending = ui['register-python'].emit('click');
  assert.equal(ui['register-python'].disabled, true);
  assert.equal(ui.send.disabled, true);
  assert.equal(ui.document.disabled, true);
  assert.equal(ui.message.disabled, true);
  assert.equal(ui['source-url'].disabled, true);
  await ui['register-python'].emit('click');
  await ui['chat-form'].emit('submit');
  assert.equal(posts, 1);
  // 등록 처리 중 원문을 다시 열더라도 최종 자료 전환 시 초기화한다.
  ui.original.open = true;
  ui['original-text'].textContent = 'Old original';
  gate.resolve(reply({ status: 'reused', document: official }));
  await pending;
  assert.equal(ui.document.value, official.id);
  assert.equal(ui.sources.children.length, 0);
  assert.equal(ui['sources-section'].hidden, true);
  assert.equal(ui.original.open, false);
  assert.notEqual(ui['original-text'].textContent, 'Old original');
  assert.notEqual(ui.answer.textContent, 'Old answer');
  assert.equal(ui['register-python'].disabled, false);
  assert.equal(ui['source-url'].disabled, false);
  assert.match(ui['registration-status'].textContent, /기존 자료/);
});

test('failed registration preserves selection and restores usable controls', async () => {
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [first] }) : reply({ detail: '일시적인 등록 실패' }, false));
  await ui['register-python'].emit('click');
  assert.equal(ui.document.value, first.id);
  assert.equal(ui.send.disabled, false);
  assert.equal(ui['register-python'].disabled, false);
  assert.match(ui['registration-status'].textContent, /일시적인 등록 실패/);
});

test('successful registration with failed list refresh does not claim the new selection', async () => {
  let lists = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return ++lists === 1
      ? reply({ documents: [first] }) : reply({ detail: '목록 실패' }, false);
    return reply({ status: 'registered', document: official });
  });
  await ui['register-python'].emit('click');
  assert.equal(ui.document.value, first.id);
  assert.match(ui['registration-status'].textContent, /목록을 갱신하지 못/);
  assert.equal(ui['register-python'].disabled, false);
});

test('pending RAG blocks registration and restores controls on completion', async () => {
  const gate = deferred();
  let imports = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    if (url === '/api/rag') return gate.promise;
    imports++;
    return reply({ status: 'reused', document: official });
  });
  ui.message.value = 'question';
  const pending = ui['chat-form'].emit('submit');
  assert.equal(ui['register-python'].disabled, true);
  await ui['register-python'].emit('click');
  assert.equal(imports, 0);
  gate.resolve(reply({ status: 'insufficient', answer: 'No evidence', sources: [] }));
  await pending;
  assert.equal(ui['register-python'].disabled, false);
  assert.equal(ui.send.disabled, false);
});

test('failed initial document list still allows registration recovery', async () => {
  const ui = await boot(async () => reply({ detail: '목록 연결 실패' }, false));
  assert.equal(ui['register-python'].disabled, false);
  assert.equal(ui.send.disabled, true);
  assert.equal(ui.status.textContent, '목록 연결 실패');
});

test('empty URL never sends a request or clears the current answer', async () => {
  let posts = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    posts++;
    return reply({});
  });
  ui['source-url'].value = '  ';
  ui.answer.textContent = 'Previous answer';
  await ui['register-python'].emit('click');
  assert.equal(posts, 0);
  assert.equal(ui.answer.textContent, 'Previous answer');
  assert.match(ui['registration-status'].textContent, /URL을 입력/);
});

test('typed stack URL is submitted and server rejection restores the controls', async () => {
  const stackURL = 'https://docs.python.org/3.12/tutorial/datastructures.html#using-lists-as-stacks';
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: [first] });
    assert.deepEqual(JSON.parse(options.body), { url: stackURL });
    return reply({ detail: '지원 목록의 공식 문서 주소를 확인해 주세요.' }, false);
  });
  ui['source-url'].value = ' ' + stackURL + ' ';
  await ui['register-python'].emit('click');
  assert.equal(ui['source-url'].disabled, false);
  assert.equal(ui.send.disabled, false);
  assert.match(ui['registration-status'].textContent, /지원 목록/);
});

test('document total remains distinct from a document with nine search chunks', async () => {
  const range = { ...official, title: 'Python range', chunk_count: 9 };
  const ui = await boot(async () => reply({ documents: [first, range] }));
  assert.match(ui.status.textContent, /저장 문서 2개/);
  assert.equal(ui.document.children.length, 2);
  assert.match(ui.document.children[1].textContent, /검색 구간 9개/);
  assert.doesNotMatch(ui.status.textContent, /저장 문서 9개/);
});

test('catalog searches title and source with multiple case-insensitive terms without new requests', async () => {
  const docs = [first, { ...official, title: 'Python range function', source: 'https://docs.python.org/3.12/tutorial/controlflow.html#the-range-function', chunk_count: 9 }];
  let requests = 0;
  const ui = await boot(async () => { requests++; return reply({ documents: docs }); });
  ui['catalog-search'].value = 'PYTHON  controlflow.html';
  await ui['catalog-search'].emit('input');
  assert.equal(ui['catalog-list'].children.length, 1);
  assert.equal(ui['catalog-list'].children[0].children[0].textContent, 'Python range function');
  assert.match(ui['catalog-status'].textContent, /검색 결과 1개 \/ 전체 문서 2개/);
  assert.equal(ui.document.children.length, 2);
  assert.equal(requests, 1);
});

test('no catalog matches keeps the selected document, answer and source scope', async () => {
  const ui = await boot(async () => reply({ documents: [first, official] }));
  ui.answer.textContent = 'Existing answer';
  ui.sources.append(new Element());
  ui['catalog-search'].value = 'no-match';
  await ui['catalog-search'].emit('input');
  assert.equal(ui['catalog-list'].children.length, 0);
  assert.equal(ui.document.value, first.id);
  assert.equal(ui.answer.textContent, 'Existing answer');
  assert.equal(ui.sources.children.length, 1);
  assert.match(ui['selected-document'].textContent, /Existing sample/);
  assert.match(ui['catalog-status'].textContent, /검색 결과 0개.*전체 문서 2개/);
  assert.equal(ui.send.disabled, false);
});

test('choosing a search result clears previous context and submits the new document ID', async () => {
  let submitted;
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: [first, official] });
    assert.equal(url, '/api/rag');
    submitted = JSON.parse(options.body);
    return reply({ status: 'insufficient', answer: 'No evidence', sources: [] });
  });
  ui.answer.textContent = 'Old answer';
  ui.sources.append(new Element());
  ui.original.open = true;
  ui['original-text'].textContent = 'Old original';
  ui['catalog-search'].value = 'official';
  await ui['catalog-search'].emit('input');
  await ui['catalog-list'].children[0].children[3].emit('click');
  assert.equal(ui.document.value, official.id);
  assert.equal(ui.sources.children.length, 0);
  assert.equal(ui.original.open, false);
  assert.notEqual(ui.answer.textContent, 'Old answer');
  assert.notEqual(ui['original-text'].textContent, 'Old original');
  assert.match(ui['selected-document'].textContent, /Python official/);
  assert.equal(ui.message.focused, true);
  ui.message.value = 'A question';
  await ui['chat-form'].emit('submit');
  assert.equal(submitted.document_id, official.id);
});

test('dropdown changes synchronize catalog selection and choosing the current document is harmless', async () => {
  const ui = await boot(async () => reply({ documents: [first, official] }));
  ui.document.value = official.id;
  await ui.document.emit('change');
  assert.equal(ui['catalog-list'].children[1].children[3].disabled, true);
  assert.equal(ui['catalog-list'].children[0].children[3].disabled, false);
  ui.answer.textContent = 'Keep answer';
  await ui['catalog-list'].children[1].children[3].emit('click');
  assert.equal(ui.answer.textContent, 'Keep answer');
  assert.match(ui['selected-document'].textContent, /검색 구간 11개/);
});

test('pending model request blocks catalog selection and filtering then recovers', async () => {
  const gate = deferred();
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [first, official] }) : gate.promise);
  ui.message.value = 'Question';
  const pending = ui['chat-form'].emit('submit');
  assert.equal(ui['catalog-search'].disabled, true);
  assert.equal(ui['catalog-list'].children[1].children[3].disabled, true);
  await ui['catalog-list'].children[1].children[3].emit('click');
  assert.equal(ui.document.value, first.id);
  gate.resolve(reply({ status: 'insufficient', answer: 'No evidence', sources: [] }));
  await pending;
  assert.equal(ui['catalog-search'].disabled, false);
  assert.equal(ui['catalog-list'].children[1].children[3].disabled, false);
});

test('registration reveals the selected document even when the previous search excluded it', async () => {
  let registered = false;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: registered ? [first, official] : [first] });
    registered = true;
    return reply({ status: 'registered', document: official });
  });
  ui['catalog-search'].value = 'Existing';
  await ui['catalog-search'].emit('input');
  await ui['register-python'].emit('click');
  assert.equal(ui['catalog-search'].value, '');
  assert.equal(ui['catalog-list'].children.length, 2);
  assert.equal(ui.document.value, official.id);
  assert.equal(ui['catalog-list'].children[1].children[3].disabled, true);
});

test('registration failure preserves the current catalog search and selection', async () => {
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [first, official] }) : reply({ detail: 'Temporary failure' }, false));
  ui['catalog-search'].value = 'sample';
  await ui['catalog-search'].emit('input');
  await ui['register-python'].emit('click');
  assert.equal(ui['catalog-search'].value, 'sample');
  assert.equal(ui['catalog-list'].children.length, 1);
  assert.equal(ui.document.value, first.id);
  assert.equal(ui['catalog-search'].disabled, false);
});

test('failed catalog refresh preserves the last loaded documents and reports stale results', async () => {
  let lists = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return ++lists === 1
      ? reply({ documents: [first, official] }) : reply({ detail: 'List unavailable' }, false);
    return reply({ status: 'reused', document: official });
  });
  await ui['register-python'].emit('click');
  assert.equal(ui['catalog-list'].children.length, 2);
  assert.match(ui['catalog-status'].textContent, /이전 목록/);
  assert.equal(ui.document.value, first.id);
  assert.equal(ui['catalog-list'].children[1].children[3].disabled, false);
  ui['catalog-search'].value = 'official';
  await ui['catalog-search'].emit('input');
  assert.equal(ui['catalog-list'].children.length, 1);
  assert.match(ui['catalog-status'].textContent, /이전 목록/);
});

test('source picker and suggestions show server choices and selecting only prepares a URL', async () => {
  let mutations = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    mutations++;
    return reply({});
  });
  assert.equal(ui['source-choice'].children.length, supported.length + 1);
  assert.equal(ui['supported-urls'].children.length, supported.length);
  assert.equal(ui['source-choice'].disabled, false);
  assert.match(ui['source-choice-status'].textContent, /지원 자료 2개/);
  ui['source-choice'].value = supported[1].url;
  await ui['source-choice'].emit('change');
  assert.equal(ui['source-url'].value, supported[1].url);
  assert.equal(ui.document.value, first.id);
  assert.equal(mutations, 0);
});

test('manual URL edits synchronize the picker without changing the active answer document', async () => {
  const ui = await boot(async () => reply({ documents: [first] }));
  ui['source-url'].value = supported[1].url;
  ui['registration-status'].textContent = 'Previous registration';
  await ui['source-url'].emit('input');
  assert.equal(ui['source-choice'].value, supported[1].url);
  assert.equal(ui['registration-status'].textContent, '');
  ui['source-url'].value = 'https://example.com';
  await ui['source-url'].emit('input');
  assert.equal(ui['source-choice'].value, '');
  assert.equal(ui['source-url'].value, 'https://example.com');
  assert.equal(ui.document.value, first.id);
});

test('chosen source is submitted only on registration and resulting document is selected', async () => {
  let registered = false;
  let sent;
  const ui = await boot(async (url, options) => {
    if (url === '/api/documents') return reply({ documents: registered ? [first, official] : [first] });
    assert.equal(url, '/api/documents/import-url');
    sent = JSON.parse(options.body);
    registered = true;
    return reply({ status: 'reused', document: official });
  });
  ui['source-choice'].value = supported[1].url;
  await ui['source-choice'].emit('change');
  assert.equal(sent, undefined);
  await ui['register-python'].emit('click');
  assert.equal(sent.url, supported[1].url);
  assert.equal(ui.document.value, official.id);
});

test('source catalog failure keeps manual registration working and retry recovers choices', async () => {
  let fail = true;
  let imports = 0;
  const ui = await boot(async url => {
    if (url === '/api/documents') return reply({ documents: [first] });
    imports++;
    return reply({ status: 'reused', document: first });
  }, async () => fail ? reply({ detail: 'Unavailable' }, false) : reply({ sources: supported }));
  assert.equal(ui['source-choice'].disabled, true);
  assert.equal(ui['reload-sources'].hidden, false);
  assert.equal(ui['source-url'].disabled, false);
  assert.equal(ui['register-python'].disabled, false);
  await ui['register-python'].emit('click');
  assert.equal(imports, 1);
  fail = false;
  await ui['reload-sources'].emit('click');
  assert.equal(ui['source-choice'].disabled, false);
  assert.equal(ui['reload-sources'].hidden, true);
  assert.equal(ui['supported-urls'].children.length, supported.length);
});

test('malformed or duplicate source catalog shows recovery rather than corrupting controls', async () => {
  for (const data of [{}, { sources: [] }, { sources: [null] },
    { sources: [{ title: 'Missing URL' }] }, { sources: [supported[0], supported[0]] }]) {
    const ui = await boot(async () => reply({ documents: [first] }), async () => reply(data));
    assert.equal(ui['source-choice'].disabled, true);
    assert.equal(ui['reload-sources'].hidden, false);
    assert.equal(ui['register-python'].disabled, false);
    assert.equal(ui.send.disabled, false);
  }
});

test('pending question disables source choice and prevents a catalog retry or URL overwrite', async () => {
  const gate = deferred();
  let sourceRequests = 0;
  const ui = await boot(async url => url === '/api/documents'
    ? reply({ documents: [first] }) : gate.promise, async () => {
    sourceRequests++;
    return reply({ sources: supported });
  });
  ui.message.value = 'Question';
  const pending = ui['chat-form'].emit('submit');
  assert.equal(ui['source-choice'].disabled, true);
  ui['source-choice'].value = supported[1].url;
  await ui['source-choice'].emit('change');
  await ui['reload-sources'].emit('click');
  assert.equal(ui['source-url'].value, supported[0].url);
  assert.equal(sourceRequests, 1);
  gate.resolve(reply({ status: 'insufficient', answer: 'No evidence', sources: [] }));
  await pending;
  assert.equal(ui['source-choice'].disabled, false);
});
