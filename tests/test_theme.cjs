const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'static', 'theme.js'), 'utf8');

function runTheme(systemDark, saved = null) {
  const storage = new Map(saved ? [['ruang-estimasi-theme', saved]] : []);
  const button = { attributes: {}, listeners: {}, setAttribute(name, value) { this.attributes[name] = value; }, addEventListener(name, listener) { this.listeners[name] = listener; } };
  const label = { textContent: '' };
  const meta = { attributes: {}, setAttribute(name, value) { this.attributes[name] = value; } };
  const root = { dataset: {} };
  const media = { matches: systemDark, listeners: {}, addEventListener(name, listener) { this.listeners[name] = listener; } };
  const events = [];
  vm.runInNewContext(source, {
    document: { documentElement: root, getElementById: id => id === 'theme-toggle-label' ? label : button, querySelector: () => meta },
    window: { matchMedia: () => media, dispatchEvent: event => events.push(event) },
    localStorage: { getItem: key => storage.get(key) || null, setItem: (key, value) => storage.set(key, value) },
    CustomEvent: class { constructor(type, options) { this.type = type; this.detail = options.detail; } },
  });
  return { root, button, label, meta, media, storage, events };
}

test('mode mengikuti sistem, tombol menyimpan pilihan, dan memperbarui status', () => {
  const h = runTheme(true);
  assert.equal(h.root.dataset.theme, 'dark');
  assert.equal(h.button.attributes['aria-label'], 'Aktifkan mode terang');
  assert.equal(h.label.textContent, 'Mode terang');
  assert.equal(h.meta.attributes.content, '#101d25');
  h.button.listeners.click();
  assert.equal(h.root.dataset.theme, 'light');
  assert.equal(h.storage.get('ruang-estimasi-theme'), 'light');
  assert.equal(h.button.attributes['aria-label'], 'Aktifkan mode gelap');
  assert.equal(h.label.textContent, 'Mode gelap');
  assert.equal(h.events.at(-1).detail.theme, 'light');
  h.media.listeners.change({ matches: true });
  assert.equal(h.root.dataset.theme, 'light');
});

test('perubahan tema sistem diikuti jika belum ada pilihan tersimpan', () => {
  const h = runTheme(false);
  h.media.listeners.change({ matches: true });
  assert.equal(h.root.dataset.theme, 'dark');
});
