const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'static', 'motion.js'), 'utf8');

test('preferensi gerak rendah tidak menyembunyikan konten', () => {
  let ready = false;
  vm.runInNewContext(source, {
    document: { documentElement: { classList: { add() { ready = true; } } } },
    window: { matchMedia: () => ({ matches: true }), IntersectionObserver: class {} },
  });
  assert.equal(ready, false);
});

test('elemen terlihat saat masuk viewport', () => {
  const target = { visible: false, classList: { add(name) { if (name === 'is-visible') target.visible = true; } } };
  let callback;
  let observed = false;
  let ready = false;
  class Observer {
    constructor(fn) { callback = fn; }
    observe() { observed = true; }
    unobserve() {}
  }
  vm.runInNewContext(source, {
    document: { querySelectorAll: () => [target], documentElement: { classList: { add() { ready = true; } } } },
    window: { matchMedia: () => ({ matches: false }), IntersectionObserver: Observer },
    IntersectionObserver: Observer,
  });
  assert.equal(observed, true);
  assert.equal(ready, true);
  callback([{ target, isIntersecting: true }]);
  assert.equal(target.visible, true);
});
