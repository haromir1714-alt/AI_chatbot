const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../static/app.js'), 'utf8');

class Element {
  constructor(id = '') {
    this.id = id;
    this.value = '';
    this.textContent = '';
    this.disabled = false;
    this.hidden = true;
    this.open = false;
    this.children = [];
    this.listeners = {};
  }
  set textContent(value) { this._text = String(value); this.children = []; }
  get textContent() { return this._text + this.children.map(child => child.textContent).join(''); }
  replaceChildren(...children) {
    this._text = '';
    this.children = [];
    if (this.id === 'document') this.value = '';
    this.append(...children);
  }
  append(...children) {
    for (const child of children) {
      this.children.push(child);
      if (this.id === 'document' && this.children.length === 1) this.value = child.value;
    }
  }
  addEventListener(name, listener) { this.listeners[name] = listener; }
  setAttribute(name, value) { (this.attributes ||= {})[name] = value; }
  focus() { this.focused = true; }
  scrollIntoView() { this.scrolled = true; }
  emit(name) { return this.listeners[name]?.({ preventDefault() {} }); }
}

function reply(data, ok = true) { return { ok, json: async () => data }; }
function deferred() { let resolve; const promise = new Promise(r => { resolve = r; }); return { promise, resolve }; }
const first = { id: 'a'.repeat(32), title: 'Existing sample', source: 'sample://test', chunk_count: 1 };
const official = { id: 'b'.repeat(32), title: 'Python official', source: 'https://docs.python.org', chunk_count: 11 };

const supported = [
  { title: 'Python list methods', url: 'https://docs.python.org/3.12/tutorial/datastructures.html#more-on-lists' },
  { title: 'Python range function', url: 'https://docs.python.org/3.12/tutorial/controlflow.html#the-range-function' }
];

async function boot(fetch, fetchSources = async () => reply({ sources: supported }),
  fetchDomains = async () => reply({ domains: ['ko.javascript.info'], mode: 'single-page', max_pages_per_request: 1 })) {
  const ids = ['chat-form', 'message', 'send', 'document', 'answer', 'answer-state', 'sources',
    'sources-section', 'status', 'original', 'original-text', 'register-python', 'registration-status', 'source-url',
    'catalog-search', 'catalog-status', 'catalog-list', 'selected-document',
    'source-choice', 'source-choice-status', 'supported-urls', 'reload-sources', 'original-status',
    'original-metadata', 'original-metadata-fields', 'domain-url', 'register-domain',
    'domain-registration-status', 'domain-policy-status', 'reload-domains'];
  const elements = Object.fromEntries(ids.map(id => [id, new Element(id)]));
  elements['source-url'].value = 'https://docs.python.org/3.12/tutorial/datastructures.html#more-on-lists';
  elements['domain-url'].value = 'https://ko.javascript.info/intro';
  elements['register-domain'].textContent = '이 페이지를 자료로 등록';
  const document = { querySelector: id => elements[id.slice(1)], createElement: tag => Object.assign(new Element(), { tagName: tag }) };
  const routedFetch = (url, options) => url === '/api/supported-sources' ? fetchSources(url, options)
    : url === '/api/allowed-domains' ? fetchDomains(url, options) : fetch(url, options);
  await vm.runInNewContext(source, { document, fetch: routedFetch });
  return elements;
}

module.exports = { Element, reply, deferred, first, official, supported, boot };
