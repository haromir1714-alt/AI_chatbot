const form = document.querySelector('#chat-form');
const input = document.querySelector('#message');
const button = document.querySelector('#send');
const documentSelect = document.querySelector('#document');
const answer = document.querySelector('#answer');
const answerState = document.querySelector('#answer-state');
const responseTime = document.querySelector('#response-time');
const sources = document.querySelector('#sources');
const sourceSection = document.querySelector('#sources-section');
const status = document.querySelector('#status');
const original = document.querySelector('#original');
const originalText = document.querySelector('#original-text');
const originalStatus = document.querySelector('#original-status');
const originalMetadata = document.querySelector('#original-metadata');
const originalMetadataFields = document.querySelector('#original-metadata-fields');
const catalogSearch = document.querySelector('#catalog-search');
const catalogStatus = document.querySelector('#catalog-status');
const catalogList = document.querySelector('#catalog-list');
const catalogDomain = document.querySelector('#catalog-domain');
const selectedDocument = document.querySelector('#selected-document');
const domainURL = document.querySelector('#domain-url');
const domainButton = document.querySelector('#register-domain');
const domainStatus = document.querySelector('#domain-registration-status');
const domainPolicyStatus = document.querySelector('#domain-policy-status');
const reloadDomains = document.querySelector('#reload-domains');
const newDomain = document.querySelector('#new-domain');
const addDomainButton = document.querySelector('#add-domain');
const domainAddStatus = document.querySelector('#domain-add-status');
document.querySelector('#about-link')?.addEventListener('click', () => {
  document.querySelector('#about').open = true;
});

let busy = false;
let loadingDocuments = false;
let documents = [];
let catalogEntries = [];
let catalogLoaded = false;
let catalogOutdated = false;
let documentVersion = 0;
let evidenceVersion = 0;
let pendingEvidence = null;
let defaultEvidence = null;
let evidenceButtons = [];
let originalCache = null;
let originalLoading = null;
let allowedDomains = [];
let loadingDomains = false;
let canAddDomains = false;

function shortDocumentId(id) {
  let length = Math.min(8, id.length);
  while (length < id.length && documents.some(doc => doc.id !== id && doc.id.startsWith(id.slice(0, length)))) {
    length++;
  }
  return id.slice(0, length);
}

function documentIdentity(doc) {
  return `자료 ID ${shortDocumentId(doc.id)}`;
}

function sourceCopies(doc) {
  const count = documents.filter(item => item.source === doc.source).length;
  return count > 1 ? `같은 출처의 저장 자료 ${count}개` : '';
}

function syncControls() {
  const unavailable = busy || loadingDocuments;
  const hasDocument = Boolean(documentSelect.value);
  domainButton.disabled = unavailable || loadingDomains || !allowedDomains.length;
  domainURL.disabled = unavailable;
  addDomainButton.disabled = unavailable || loadingDomains || !canAddDomains;
  newDomain.disabled = unavailable || loadingDomains || !canAddDomains;
  reloadDomains.disabled = unavailable || loadingDomains;
  documentSelect.disabled = unavailable || !hasDocument;
  input.disabled = unavailable || !hasDocument;
  button.disabled = unavailable || !hasDocument;
  for (const evidenceButton of evidenceButtons) evidenceButton.disabled = unavailable;
  catalogSearch.disabled = unavailable || !catalogLoaded;
  catalogDomain.disabled = unavailable || !catalogLoaded;
  for (const entry of catalogEntries) {
    const selected = entry.document.id === documentSelect.value;
    entry.button.disabled = unavailable || selected;
    entry.button.textContent = selected ? '선택한 자료' : '이 자료 선택';
    entry.card.className = selected ? 'document-card is-selected' : 'document-card';
  }
  const selected = documents.find(doc => doc.id === documentSelect.value);
  selectedDocument.textContent = selected
    ? `현재 선택: ${selected.title} · 검색 구간 ${selected.chunk_count}개\n자료 ID: ${selected.id}\n출처: ${selected.source}${sourceCopies(selected) ? '\n' + sourceCopies(selected) : ''}`
    : '자료를 선택해 주세요.';
}

async function loadAllowedDomains() {
  if (busy || loadingDocuments || loadingDomains) return;
  loadingDomains = true;
  syncControls();
  try {
    const data = await requestJSON('/api/allowed-domains');
    if (!Array.isArray(data.domains) || data.mode !== 'single-page' || data.max_pages_per_request !== 1
      || data.domains.some(host => typeof host !== 'string' || !/^[a-z0-9.-]+$/.test(host))
      || new Set(data.domains).size !== data.domains.length) throw new Error('허용 목록 형식 오류');
    allowedDomains = data.domains;
    canAddDomains = data.can_add_domains === true;
    domainAddStatus.textContent = canAddDomains ? '' : '도메인 추가 기능을 사용하려면 웹 서버를 다시 실행해 주세요.';
    if (catalogLoaded) refreshDomainFilter();
    domainPolicyStatus.textContent = allowedDomains.length
      ? `허용 도메인: ${allowedDomains.join(', ')} · 정확히 일치하는 호스트의 페이지 한 개씩 등록합니다.`
      : '설정된 허용 도메인이 없습니다.';
    reloadDomains.hidden = true;
  } catch (error) {
    allowedDomains = [];
    canAddDomains = false;
    domainPolicyStatus.textContent = '허용 목록을 읽지 못했습니다. 새 Python 코드로 웹 서버를 재시작한 뒤 다시 불러와 주세요.';
    reloadDomains.hidden = false;
  } finally {
    loadingDomains = false;
    syncControls();
  }
}
reloadDomains.addEventListener('click', loadAllowedDomains);
addDomainButton.addEventListener('click', async () => {
  if (busy || loadingDocuments || loadingDomains || !canAddDomains) return;
  const entered = newDomain.value.trim();
  if (!entered) {
    domainAddStatus.textContent = '추가할 도메인 이름을 입력해 주세요.';
    return;
  }
  let domain = entered;
  let pageURL = '';
  if (entered.includes('://')) {
    try {
      const url = new URL(entered);
      const authority = entered.match(/^https:\/\/([^/?#]+)/i)?.[1] || '';
      if (url.protocol !== 'https:' || url.username || url.password || url.port
        || authority.includes(':') || url.search || url.hash || /[\\\s]/.test(entered)) throw new Error();
      domain = url.hostname;
      pageURL = url.href;
    } catch (error) {
      domainAddStatus.textContent = '도메인 이름 또는 포트·인증 정보·쿼리·#구간이 없는 HTTPS 주소를 입력해 주세요.';
      return;
    }
  }
  busy = true;
  syncControls();
  domainAddStatus.textContent = '도메인을 추가하는 중…';
  try {
    const data = await requestJSON('/api/allowed-domains', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ domain })
    });
    if (!Array.isArray(data.domains) || typeof data.domain !== 'string'
      || !data.domains.includes(data.domain) || new Set(data.domains).size !== data.domains.length
      || data.domains.some(host => typeof host !== 'string' || !/^[a-z0-9.-]+$/.test(host))
      || !['added', 'exists'].includes(data.status)) throw new Error('도메인 응답 형식을 확인하지 못했습니다.');
    allowedDomains = data.domains;
    domainPolicyStatus.textContent = `허용 도메인: ${allowedDomains.join(', ')} · 정확히 일치하는 호스트의 페이지 한 개씩 등록합니다.`;
    refreshDomainFilter();
    newDomain.value = '';
    domainURL.value = pageURL || `https://${data.domain}/`;
    domainAddStatus.textContent = data.status === 'exists'
      ? '이미 추가된 도메인입니다. 아래에 저장할 페이지 URL을 입력해 주세요.'
      : '도메인을 추가했습니다. 아래에 저장할 페이지 URL을 입력해 주세요.';
  } catch (error) {
    domainAddStatus.textContent = `도메인을 추가하지 못했습니다. ${error.message}`;
  } finally {
    busy = false;
    syncControls();
  }
});


function documentDomain(doc) {
  try {
    const url = new URL(doc.source);
    if (url.protocol === 'https:' || url.protocol === 'http:') return url.hostname.toLowerCase();
    if (url.protocol === 'sample:') return '__sample__';
  } catch (error) {}
  return '__other__';
}

function domainLabel(key) {
  return key === '__sample__' ? '샘플 자료' : key === '__other__' ? '기타 자료' : key;
}

function groupDocuments(items) {
  const groups = new Map();
  for (const doc of items) {
    const key = documentDomain(doc);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(doc);
  }
  return [...groups.entries()];
}

function refreshDomainFilter() {
  const previous = catalogDomain.value;
  catalogDomain.replaceChildren();
  const all = document.createElement('option');
  all.value = '';
  all.textContent = `모든 도메인 · 문서 ${documents.length}개`;
  catalogDomain.append(all);
  const groups = [...new Map([...allowedDomains.map(host => [host, []]), ...groupDocuments(documents)]).entries()];
  for (const [key, docs] of groups) {
    const option = document.createElement('option');
    option.value = key;
    option.textContent = `${domainLabel(key)} · ${docs.length}개`;
    catalogDomain.append(option);
  }
  catalogDomain.value = groups.some(([key]) => key === previous) ? previous : '';
}

function renderCatalog() {
  const terms = catalogSearch.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const filtered = documents.filter(doc => {
    const searchable = `${doc.title} ${doc.source} ${doc.id}`.toLowerCase();
    return (!catalogDomain.value || documentDomain(doc) === catalogDomain.value)
      && terms.every(term => searchable.includes(term));
  });
  catalogList.replaceChildren();
  catalogEntries = [];
  for (const [key, docs] of groupDocuments(filtered)) {
    const group = document.createElement('li');
    group.className = 'domain-group';
    const heading = document.createElement('h3');
    heading.textContent = `${domainLabel(key)} · ${docs.length}개`;
    const cards = document.createElement('ul');
    cards.className = 'domain-cards';
    cards.setAttribute('aria-label', `${domainLabel(key)} 자료`);
    for (const doc of docs) {
      const card = document.createElement('li');
      const title = document.createElement('strong');
      title.textContent = doc.title;
      const source = document.createElement('p');
      source.className = 'document-source';
      source.textContent = doc.source;
      const count = document.createElement('small');
      count.className = 'document-meta';
      count.textContent = `검색 구간 ${doc.chunk_count}개\n${documentIdentity(doc)}${sourceCopies(doc) ? '\n' + sourceCopies(doc) : ''}`;
      count.setAttribute('title', `자료 ID: ${doc.id}`);
      const choose = document.createElement('button');
      choose.type = 'button';
      choose.value = doc.id;
      choose.setAttribute('aria-label', `${doc.title} · ${documentIdentity(doc)} 선택`);
      choose.addEventListener('click', () => {
        if (busy || loadingDocuments || documentSelect.value === doc.id) return;
        documentSelect.value = doc.id;
        clearDocumentContext();
        syncControls();
        input.focus();
      });
      card.append(title, source, count, choose);
      cards.append(card);
      catalogEntries.push({ document: doc, card, button: choose });
    }
    group.append(heading, cards);
    catalogList.append(group);
  }
  catalogStatus.textContent = `검색 결과 ${filtered.length}개 / 전체 문서 ${documents.length}개`;
  if (!documents.length) catalogStatus.textContent += ' · 새 자료 추가에서 페이지를 등록해 주세요.';
  else if (!filtered.length) catalogStatus.textContent += ' · 도메인이나 검색어를 바꿔 보세요. 선택한 자료는 유지됩니다.';
  if (catalogOutdated) {
    catalogStatus.textContent = catalogLoaded
      ? `${catalogStatus.textContent} · 이전 목록입니다. 페이지를 새로고침해 주세요.`
      : '자료 목록을 불러오지 못했습니다. 페이지를 새로고침해 주세요.';
  }
  syncControls();
}

catalogSearch.addEventListener('input', () => {
  if (!busy && !loadingDocuments) renderCatalog();
});
catalogDomain.addEventListener('change', () => {
  if (!busy && !loadingDocuments) renderCatalog();
});

async function readJSON(response) {
  let data;
  try {
    data = await response.json();
  } catch (error) {
    throw new Error('서버 응답 형식을 확인하지 못했습니다. 페이지를 새로고침하고 웹 서버 CMD의 오류를 확인해 주세요.');
  }
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    throw new Error('서버 응답 형식을 확인하지 못했습니다. 페이지를 새로고침하고 웹 서버 CMD의 오류를 확인해 주세요.');
  }
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '요청을 처리하지 못했습니다.');
  return data;
}

async function requestJSON(url, options) {
  let response;
  try {
    response = await fetch(url, options);
  } catch (error) {
    throw new Error('웹 서버에 연결하지 못했습니다. 웹 서버 CMD에서 main.py 실행 상태를 확인한 뒤 다시 시도해 주세요.');
  }
  return readJSON(response);
}

function clearAnswer() {
  evidenceVersion++;
  pendingEvidence = null;
  defaultEvidence = null;
  evidenceButtons = [];
  answer.textContent = '질문을 보내면 근거 문장과 출처 번호가 표시됩니다.';
  answerState.textContent = '';
  responseTime.textContent = '';
  responseTime.hidden = true;
  sources.replaceChildren();
  sourceSection.hidden = true;
  if (original.open && originalCache?.id === documentSelect.value) renderOriginal();
}

function clearDocumentContext() {
  documentVersion++;
  originalCache = null;
  originalLoading = null;
  clearAnswer();
  original.open = false;
  originalText.textContent = '선택한 자료의 원문을 불러옵니다.';
  originalStatus.textContent = '';
  clearOriginalMetadata();
}

function clearOriginalMetadata() {
  originalMetadata.hidden = true;
  originalMetadataFields.replaceChildren();
}

function collectedTime(value) {
  if (value == null || (typeof value === 'string' && !value.trim())) return '기록 없음';
  if (typeof value !== 'string') return '기록을 확인할 수 없음';
  const match = value.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,6})?(?:Z|([+-])(\d{2}):(\d{2}))$/);
  if (!match) return '기록을 확인할 수 없음';
  const [year, month, day, hour, minute, second] = match.slice(1, 7).map(Number);
  const daysInMonth = new Date(Date.UTC(year, month, 0)).getUTCDate();
  if (year < 1000 || month < 1 || month > 12 || day < 1 || day > daysInMonth
    || hour > 23 || minute > 59 || second > 59 || Number(match[8] || 0) > 23
    || Number(match[9] || 0) > 59) return '기록을 확인할 수 없음';
  const timestamp = Date.parse(value);
  if (!Number.isFinite(timestamp)) return '기록을 확인할 수 없음';
  const parts = Object.fromEntries(new Intl.DateTimeFormat('ko-KR', {
    timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23'
  }).formatToParts(new Date(timestamp)).map(part => [part.type, part.value]));
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}:${parts.second} (한국 시간)`;
}

function extractionScope(metadata) {
  const scope = typeof metadata.extraction_scope === 'string' ? metadata.extraction_scope.trim() : '';
  if (scope === 'Static article/main/body text; navigation, scripts, code blocks and comments excluded') {
    return '허용 도메인의 본문 텍스트를 발췌했습니다. 탐색 메뉴·스크립트·코드 블록·댓글은 제외했습니다.';
  }
  if (scope === 'Eleven list method definitions only') return '리스트 메서드 11개 정의를 발췌했습니다.';
  const sections = { 'using-lists-as-stacks': '스택', 'using-lists-as-queues': '큐',
    'if-statements': 'if문', 'for-statements': 'for문', 'the-range-function': 'range()' };
  for (const [section, title] of Object.entries(sections)) {
    if (scope === `${section}: explanatory paragraphs only; code examples excluded`) {
      return `${title} 설명 문단을 발췌했습니다. 코드 예제는 제외했습니다.`;
    }
  }
  if (scope) return scope;
  return metadata.source.startsWith('sample://') ? '검색·답변 검증용 가상 자료입니다.' : '저장 범위 기록 없음';
}

function renderOriginalMetadata(metadata) {
  const normalization = typeof metadata.normalization === 'string' ? metadata.normalization.trim() : '';
  const basis = normalization === 'HTML whitespace normalized; offsets refer to extracted text'
    ? 'HTML 공백을 정리한 발췌 본문을 기준으로 위치를 표시합니다.'
    : normalization || '저장된 원문을 기준으로 위치를 표시합니다.';
  originalMetadataFields.replaceChildren();
  for (const [label, value] of [['수집 시각', collectedTime(metadata.fetched_at)],
    ['저장 범위', extractionScope(metadata)], ['원문 기준', basis]]) {
    const term = document.createElement('dt');
    const description = document.createElement('dd');
    term.textContent = label;
    description.textContent = value;
    originalMetadataFields.append(term, description);
  }
  originalMetadata.hidden = false;
}

function renderOriginal() {
  if (!originalCache || originalCache.id !== documentSelect.value || !original.open) return;
  renderOriginalMetadata(originalCache.metadata);
  const { text, source } = originalCache;
  const target = pendingEvidence || defaultEvidence;
  if (!target || target.documentId !== originalCache.id || target.version !== evidenceVersion) {
    originalText.textContent = text;
    originalStatus.textContent = '';
    return;
  }
  const citation = target.source;
  // Python에서 저장한 위치는 Unicode 코드 포인트 기준이다.
  const characters = Array.from(text);
  if (!Number.isInteger(citation.start) || !Number.isInteger(citation.end)
    || citation.start < 0 || citation.end <= citation.start || citation.end > characters.length
    || citation.source !== source || typeof citation.quote !== 'string'
    || characters.slice(citation.start, citation.end).join('') !== citation.quote) {
    originalText.textContent = text;
    originalStatus.textContent = '근거 문장과 원문 위치가 일치하지 않아 강조하지 않았습니다.';
    return;
  }
  const before = document.createElement('span');
  const highlight = document.createElement('mark');
  const after = document.createElement('span');
  before.textContent = characters.slice(0, citation.start).join('');
  highlight.textContent = citation.quote;
  highlight.className = 'evidence-highlight';
  highlight.setAttribute('tabindex', '-1');
  highlight.setAttribute('aria-label', `답변 근거 ${citation.number}`);
  after.textContent = characters.slice(citation.end).join('');
  originalText.replaceChildren(before, highlight, after);
  originalStatus.textContent = `답변 근거 [${citation.number}]를 노란 배경·굵은 글씨·밑줄로 표시했습니다.`;
  highlight.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  highlight.focus({ preventScroll: true });
}

async function loadOriginal() {
  const selectedId = documentSelect.value;
  if (!selectedId || !original.open) return;
  const version = documentVersion;
  if (originalCache?.id === selectedId) {
    renderOriginal();
    return;
  }
  if (originalLoading?.id === selectedId && originalLoading.version === version) {
    await originalLoading.promise;
    return;
  }
  const ticket = { id: selectedId, version, promise: null };
  originalLoading = ticket;
  originalText.textContent = '원문을 불러오는 중…';
  originalStatus.textContent = '';
  clearOriginalMetadata();
  ticket.promise = (async () => {
    try {
      const data = await requestJSON(`/api/documents/${encodeURIComponent(selectedId)}`);
      if (selectedId !== documentSelect.value || version !== documentVersion) return;
      if (data.id !== selectedId || typeof data.document?.text !== 'string' || typeof data.document.source !== 'string') {
        throw new Error('원문 정보를 확인할 수 없습니다.');
      }
      originalCache = { id: selectedId, text: data.document.text, source: data.document.source, metadata: data.document };
      renderOriginal();
    } catch (error) {
      if (selectedId === documentSelect.value && version === documentVersion) {
        originalText.textContent = error.message;
        originalStatus.textContent = '원문을 불러오지 못했습니다. 잠시 후 다시 확인해 주세요.';
      }
    } finally {
      if (originalLoading === ticket) originalLoading = null;
    }
  })();
  await ticket.promise;
}

async function showEvidence(source, documentId, version) {
  if (busy || loadingDocuments || documentSelect.value !== documentId || evidenceVersion !== version) return;
  pendingEvidence = { source, documentId, version };
  original.open = true;
  await loadOriginal();
}

async function loadDocuments(preferredId = documentSelect.value) {
  loadingDocuments = true;
  syncControls();
  try {
    const data = await requestJSON('/api/documents');
    documents = data.documents;
    catalogLoaded = true;
    catalogOutdated = false;
    refreshDomainFilter();
    documentSelect.replaceChildren();
    for (const doc of data.documents) {
      const option = document.createElement('option');
      option.value = doc.id;
      option.textContent = `${domainLabel(documentDomain(doc))} · ${doc.title} · ${documentIdentity(doc)} · 검색 구간 ${doc.chunk_count}개`;
      documentSelect.append(option);
    }
    if (!data.documents.length) {
      const option = document.createElement('option');
      option.value = '';
      option.textContent = '저장된 자료가 없습니다.';
      documentSelect.append(option);
      status.textContent = '저장된 자료가 없습니다. 새 자료 추가에서 페이지 URL을 등록해 주세요.';
      renderCatalog();
      return true;
    }
    if (data.documents.some(doc => doc.id === preferredId)) documentSelect.value = preferredId;
    status.textContent = `저장 문서 ${data.documents.length}개 · 선택한 문서 안의 검색 구간에서만 근거를 찾습니다.`;
    renderCatalog();
    return true;
  } catch (error) {
    status.textContent = error.message;
    catalogOutdated = true;
    renderCatalog();
    return false;
  } finally {
    loadingDocuments = false;
    syncControls();
  }
}

documentSelect.addEventListener('change', () => {
  clearDocumentContext();
  syncControls();
});

async function registerDocument(url, endpoint, actionButton, actionStatus) {
  if (busy || loadingDocuments) return;
  if (!url) {
    actionStatus.textContent = '등록할 페이지 URL을 입력해 주세요.';
    return;
  }
  busy = true;
  const label = actionButton.textContent;
  actionButton.textContent = '등록하는 중…';
  actionStatus.textContent = '페이지를 확인하고 저장하고 있습니다. 처음 실행하면 시간이 걸릴 수 있습니다.';
  clearDocumentContext();
  syncControls();
  try {
    const data = await requestJSON(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url })
    });
    const refreshed = await loadDocuments(data.document.id);
    clearDocumentContext();
    if (!refreshed || documentSelect.value !== data.document.id) {
      actionStatus.textContent = '등록은 완료했지만 자료 목록을 갱신하지 못했습니다. 페이지를 새로고침해 주세요.';
    } else {
      catalogSearch.value = '';
      catalogDomain.value = '';
      renderCatalog();
      actionStatus.textContent = data.status === 'reused'
        ? '이미 등록된 자료입니다. 기존 자료를 선택했습니다.'
        : '자료를 등록하고 선택했습니다. 이제 질문할 수 있습니다.';
    }
  } catch (error) {
    actionStatus.textContent = `등록하지 못했습니다. ${error.message || '연결 상태를 확인해 주세요.'}`;
  } finally {
    busy = false;
    actionButton.textContent = label;
    syncControls();
  }
}
domainButton.addEventListener('click', () => {
  if (loadingDomains || !allowedDomains.length) return;
  return registerDocument(domainURL.value.trim(), '/api/documents/import-domain-url', domainButton, domainStatus);
});

original.addEventListener('toggle', loadOriginal);

form.addEventListener('submit', async event => {
  event.preventDefault();
  const message = input.value.trim();
  const documentId = documentSelect.value;
  if (!message || !documentId || busy || loadingDocuments) return;
  busy = true;
  syncControls();
  button.textContent = '근거를 확인하는 중…';
  clearAnswer();
  const replyVersion = evidenceVersion;
  answer.textContent = '관련 자료를 찾고 답변의 근거를 확인하고 있습니다.';
  answerState.textContent = '답변을 기다리는 중입니다.';
  answer.setAttribute('aria-busy', 'true');
  const startedAt = performance.now();
  try {
    const data = await requestJSON('/api/rag', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, document_id: documentId })
    });
    const elapsedSeconds = Math.max(0, (performance.now() - startedAt) / 1000);
    answer.textContent = data.answer;
    const labels = { grounded: '자료의 근거 문장을 확인했습니다.', insufficient: '자료에서 답변 근거를 찾지 못했습니다.', blocked: '근거 형식을 확인하지 못해 답변을 제한했습니다.' };
    answerState.textContent = labels[data.status] || '';
    defaultEvidence = data.sources?.length
      ? { source: data.sources[0], documentId, version: replyVersion } : null;
    for (const source of data.sources || []) {
      const item = document.createElement('li');
      const title = document.createElement('strong');
      title.textContent = `[${source.number}] ${source.title} · 자료 ID ${shortDocumentId(documentId)} · 구간 ${source.chunk_id}`;
      const quote = document.createElement('p');
      quote.textContent = source.quote;
      const origin = document.createElement('small');
      origin.textContent = source.source;
      const locate = document.createElement('button');
      locate.type = 'button';
      locate.className = 'secondary';
      locate.textContent = '원문에서 확인';
      locate.setAttribute('aria-label', `근거 ${source.number} 원문에서 확인`);
      locate.addEventListener('click', () => showEvidence(source, documentId, replyVersion));
      evidenceButtons.push(locate);
      item.append(title, quote, origin, locate);
      sources.append(item);
    }
    sourceSection.hidden = !data.sources?.length;
    if (original.open && originalCache?.id === documentId) renderOriginal();
    responseTime.textContent = `응답 대기 ${elapsedSeconds.toFixed(2)}초 · 요청 전송부터 응답 수신까지`;
    responseTime.hidden = false;
  } catch (error) {
    answerState.textContent = '실행 상태를 확인해 주세요.';
    answer.textContent = error.message || '연결 중 오류가 발생했습니다.';
  } finally {
    answer.setAttribute('aria-busy', 'false');
    busy = false;
    button.textContent = '자료에 질문하기';
    syncControls();
  }
});

Promise.all([loadAllowedDomains(), loadDocuments()]);
