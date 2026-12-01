const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

class Element {
  constructor() {
    this.value = '';
    this.files = [];
    this.disabled = false;
    this.textContent = '';
    this.listeners = {};
    this.attributes = {};
  }

  addEventListener(type, listener) { this.listeners[type] = listener; }
  setAttribute(name, value) { this.attributes[name] = value; }
  focus() { this.focused = true; }
}

function setup() {
  const elements = new Map();
  const get = (id) => {
    if (!elements.has(id)) elements.set(id, new Element());
    return elements.get(id);
  };
  const form = get('dataset-form');
  const file = get('dataset');
  const label = get('file-name');
  const inspect = get('upload-button');
  const retrain = get('retrain-button');
  const status = get('upload-status');
  const source = fs.readFileSync(path.join(__dirname, '..', 'static', 'upload.js'), 'utf8');
  vm.runInNewContext(source, { document: { getElementById: get } });
  return { form, file, label, inspect, retrain, status };
}

test('nama file terpilih diumumkan secara aksesibel', () => {
  const h = setup();
  h.file.files = [{ name: 'data-padang.xlsx' }];
  h.file.listeners.change();
  assert.equal(h.label.textContent, 'data-padang.xlsx');
});

test('submit pelatihan menonaktifkan kedua aksi dan mengumumkan status proses', () => {
  const h = setup();
  h.file.files = [{ name: 'data-padang.xlsx' }];
  h.form.listeners.submit({ submitter: h.retrain });

  assert.equal(h.inspect.disabled, true);
  assert.equal(h.retrain.disabled, true);
  assert.equal(h.retrain.textContent, 'Melatih model…');
  assert.equal(h.form.attributes['aria-busy'], 'true');
  assert.equal(h.status.textContent, 'Sedang melatih model dari dataset yang dipilih.');
  assert.equal(h.status.focused, true);
});

test('submit pemeriksaan menggunakan label proses yang benar', () => {
  const h = setup();
  h.file.files = [{ name: 'data-padang.xlsx' }];
  h.form.listeners.submit({ submitter: h.inspect });

  assert.equal(h.inspect.textContent, 'Memeriksa…');
  assert.equal(h.retrain.disabled, true);
  assert.equal(h.status.textContent, 'Sedang memeriksa dataset yang dipilih.');
});
