const form = document.querySelector('#chat-form');
const input = document.querySelector('#message');
const button = document.querySelector('#send');
const documentSelect = document.querySelector('#document');
const answer = document.querySelector('#answer');
const answerState = document.querySelector('#answer-state');
const sources = document.querySelector('#sources');
const sourceSection = document.querySelector('#sources-section');
const status = document.querySelector('#status');
const original = document.querySelector('#original');
const originalText = document.querySelector('#original-text');
let busy = false;

async function readJSON(response) {
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '요청을 처리하지 못했습니다.');
  return data;
}

function clearAnswer() {
  answer.textContent = '질문을 보내면 근거 문장과 출처 번호가 표시됩니다.';
  answerState.textContent = '';
  sources.replaceChildren();
  sourceSection.hidden = true;
}

async function loadDocuments() {
  try {
    const data = await readJSON(await fetch('/api/documents'));
    documentSelect.replaceChildren();
    for (const doc of data.documents) {
      const option = document.createElement('option');
      option.value = doc.id;
      option.textContent = `${doc.title} · ${doc.chunk_count}개 구간`;
      documentSelect.append(option);
    }
    if (!data.documents.length) {
      const option = document.createElement('option');
      option.value = '';
      option.textContent = '저장된 자료가 없습니다.';
      documentSelect.append(option);
      status.textContent = '시험 문서 저장 검사를 먼저 실행한 뒤 새로고침해 주세요.';
      return;
    }
    status.textContent = `저장 자료 ${data.documents.length}개 · 선택한 자료에서만 근거를 찾습니다.`;
    documentSelect.disabled = false;
    button.disabled = false;
  } catch (error) {
    status.textContent = error.message;
  }
}

documentSelect.addEventListener('change', () => {
  clearAnswer();
  original.open = false;
  originalText.textContent = '선택한 자료의 원문을 불러옵니다.';
});

original.addEventListener('toggle', async () => {
  if (!original.open || !documentSelect.value) return;
  const selectedId = documentSelect.value;
  originalText.textContent = '원문을 불러오는 중…';
  try {
    const data = await readJSON(await fetch(`/api/documents/${encodeURIComponent(selectedId)}`));
    if (selectedId === documentSelect.value) originalText.textContent = data.document.text;
  } catch (error) {
    if (selectedId === documentSelect.value) originalText.textContent = error.message;
  }
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  const message = input.value.trim();
  const documentId = documentSelect.value;
  if (!message || !documentId || busy) return;
  busy = true;
  button.disabled = true;
  documentSelect.disabled = true;
  input.disabled = true;
  button.textContent = '근거를 확인하는 중…';
  clearAnswer();
  answer.textContent = '관련 자료를 찾고 답변의 근거를 확인하고 있습니다.';
  try {
    const data = await readJSON(await fetch('/api/rag', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, document_id: documentId })
    }));
    answer.textContent = data.answer;
    const labels = { grounded: '자료의 근거 문장을 확인했습니다.', insufficient: '자료에서 답변 근거를 찾지 못했습니다.', blocked: '근거 형식을 확인하지 못해 답변을 제한했습니다.' };
    answerState.textContent = labels[data.status] || '';
    for (const source of data.sources || []) {
      const item = document.createElement('li');
      const title = document.createElement('strong');
      title.textContent = `[${source.number}] ${source.title} · 구간 ${source.chunk_id}`;
      const quote = document.createElement('p');
      quote.textContent = source.quote;
      const origin = document.createElement('small');
      origin.textContent = source.source;
      item.append(title, quote, origin);
      sources.append(item);
    }
    sourceSection.hidden = !data.sources?.length;
  } catch (error) {
    answerState.textContent = '실행 상태를 확인해 주세요.';
    answer.textContent = error.message || '연결 중 오류가 발생했습니다.';
  } finally {
    busy = false;
    documentSelect.disabled = false;
    input.disabled = false;
    button.disabled = !documentSelect.value;
    button.textContent = '자료에 질문하기';
  }
});

loadDocuments();
