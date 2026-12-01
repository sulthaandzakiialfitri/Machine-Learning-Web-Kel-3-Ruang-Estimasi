const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

class Element {
  constructor() {
    this.value = '';
    this.hidden = false;
    this.disabled = false;
    this.textContent = '';
    this.children = [];
    this.listeners = {};
  }

  addEventListener(type, listener) { this.listeners[type] = listener; }
  setAttribute() {}
  removeAttribute() {}
  focus() {}
  scrollIntoView() {}
  replaceChildren() { this.children = []; }
  append(child) { this.children.push(child); }
}

test('respons lama tidak muncul setelah input berubah saat permintaan berjalan', async () => {
  const ids = new Map();
  const get = (id) => {
    if (!ids.has(id)) ids.set(id, new Element());
    return ids.get(id);
  };
  const form = get('prediction-form');
  form.elements = {
    luas_bangunan: new Element(),
    luas_tanah: new Element(),
    kamar_tidur: new Element(),
    kamar_mandi: new Element(),
    kecamatan: new Element(),
  };
  Object.assign(form.elements.luas_bangunan, { value: '100' });
  Object.assign(form.elements.luas_tanah, { value: '120' });
  Object.assign(form.elements.kamar_tidur, { value: '3' });
  Object.assign(form.elements.kamar_mandi, { value: '2' });
  Object.assign(form.elements.kecamatan, { value: 'Kuranji' });

  let resolveFetch;
  let requestOptions;
  const fetch = (_url, options) => new Promise((resolve) => { resolveFetch = resolve; requestOptions = options; });
  const context = {
    document: { getElementById: get, createElement: () => new Element() },
    window: { matchMedia: () => ({ matches: false }) },
    fetch,
    Intl,
    Number,
    Set,
    console,
  };
  const source = fs.readFileSync(path.join(__dirname, '..', 'static', 'app.js'), 'utf8');
  vm.runInNewContext(source, context);

  const submitting = form.listeners.submit({ preventDefault() {} });
  assert.deepEqual(Object.keys(JSON.parse(requestOptions.body)).sort(), [
    'kamar_mandi', 'kamar_tidur', 'kecamatan', 'luas_bangunan', 'luas_tanah',
  ]);
  form.elements.luas_bangunan.value = '150';
  form.elements.luas_bangunan.listeners.input();
  resolveFetch({ ok: true, status: 200, json: async () => ({
    prediksi_rupiah: 400000000,
    peringatan: [],
    keterangan: 'Estimasi harga penawaran',
  }) });
  await submitting;

  assert.equal(get('result-panel').hidden, true);
  assert.equal(get('result-price').textContent, '');
});

test('atur ulang membatalkan hasil request yang masih berjalan', async () => {
  const ids = new Map();
  const get = id => { if (!ids.has(id)) ids.set(id, new Element()); return ids.get(id); };
  const form = get('prediction-form');
  form.elements = {
    luas_bangunan: Object.assign(new Element(), { value: '100' }),
    luas_tanah: Object.assign(new Element(), { value: '120' }),
    kamar_tidur: Object.assign(new Element(), { value: '3' }),
    kamar_mandi: Object.assign(new Element(), { value: '2' }),
    kecamatan: Object.assign(new Element(), { value: 'Kuranji' }),
  };
  let resolveFetch;
  const context = {
    document: { getElementById: get, createElement: () => new Element() },
    window: { matchMedia: () => ({ matches: false }) },
    fetch: () => new Promise(resolve => { resolveFetch = resolve; }),
    Intl, Number, Set, console,
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '..', 'static', 'app.js'), 'utf8'), context);
  const submitting = form.listeners.submit({ preventDefault() {} });
  form.listeners.reset();
  resolveFetch({ ok: true, status: 200, json: async () => ({ prediksi_rupiah: 400000000, peringatan: [] }) });
  await submitting;
  assert.equal(get('result-panel').hidden, true);
  assert.equal(get('result-price').textContent, '');
});
