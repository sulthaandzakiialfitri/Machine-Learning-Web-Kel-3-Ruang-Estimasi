const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'static', 'map.js'), 'utf8');

function makeLegendButton(name) {
  return {
    name,
    dataset: { mapDistrict: name },
    attributes: {},
    listeners: {},
    addEventListener(type, listener) { this.listeners[type] = listener; },
    setAttribute(attribute, value) { this.attributes[attribute] = value; },
    getAttribute(attribute) { return attribute === 'data-map-district' ? name : null; },
  };
}

function harness(data, fetchFails = false, leafletMissing = false, districts = ['Kuranji', 'Padang Timur']) {
  const events = {};
  const layers = {};
  const markers = [];
  const fits = [];
  const tileHandlers = {};
  const select = {
    value: '', disabled: false,
    options: [{ value: '' }, ...districts.map(value => ({ value }))],
    addEventListener(type, listener) { events[`select:${type}`] = listener; },
    dispatchEvent(event) { events[`select:${event.type}`]?.(event); },
  };
  const form = { addEventListener(type, listener) { events[`form:${type}`] = listener; } };
  const mapNode = { dataset: { geojsonUrl: '/static/data/padang_kecamatan.geojson', tilesUrl: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png' } };
  const legendButtons = districts.map(makeLegendButton);
  const legend = { querySelectorAll() { return legendButtons; } };
  const status = { textContent: '' };
  const selected = { textContent: '' };
  const nodes = { 'district-map': mapNode, 'district-map-legend': legend, kecamatan: select, 'prediction-form': form, 'map-status': status, 'selected-district': selected };
  const map = { fitBounds(bounds) { fits.push(bounds); }, setView() { return this; } };
  const L = leafletMissing ? undefined : {
    map: () => map,
    tileLayer: () => ({ addTo() { return this; }, on(name, listener) { tileHandlers[name] = listener; return this; } }),
    divIcon: options => options,
    marker(point, options) {
      const classes = new Set();
      const attributes = {};
      const marker = {
        point,
        options,
        events: {},
        tooltip: '',
        classes,
        attributes,
        addTo() { this.events.add?.(); return this; },
        bindTooltip(label) { this.tooltip = label; return this; },
        on(handlers) { Object.assign(this.events, handlers); return this; },
        getElement() {
          return {
            setAttribute(name, value) { attributes[name] = value; },
            classList: { toggle(name, enabled) { enabled ? classes.add(name) : classes.delete(name); } },
          };
        },
      };
      markers.push(marker);
      return marker;
    },
    geoJSON(collection, options) {
      for (const feature of collection.features) {
        const layer = { events: {}, setStyle() {}, bringToFront() {}, getBounds() { return feature.properties.name; }, on(x) { Object.assign(this.events, x); } };
        layers[feature.properties.name] = layer;
        options.onEachFeature(feature, layer);
      }
      return { addTo() { return this; }, getBounds() { return 'all'; } };
    },
  };
  const context = {
    document: { getElementById: id => nodes[id] },
    window: { L },
    fetch: async () => { if (fetchFails) throw new Error('offline'); return { ok: true, json: async () => data }; },
    Event: class { constructor(type) { this.type = type; } },
    setTimeout: fn => fn(),
    Map,
    console,
  };
  vm.runInNewContext(source, context);
  return { select, form, status, selected, layers, markers, legendButtons, fits, events, tileHandlers };
}

const geojson = { features: [
  { properties: { name: 'Kuranji', marker: [100.4, -0.9] } },
  { properties: { name: 'Padang Timur', marker: [100.38, -0.94] } },
  { properties: { name: 'Wilayah asing', marker: [100.5, -0.8] } },
] };

test('klik peta dan perubahan dropdown tetap sinkron', async () => {
  const h = harness(geojson);
  await new Promise(setImmediate);
  h.layers.Kuranji.events.click();
  assert.equal(h.select.value, 'Kuranji');
  assert.match(h.selected.textContent, /Kuranji/);
  h.select.value = 'Padang Timur';
  h.select.dispatchEvent({ type: 'change' });
  assert.equal(h.fits.at(-1), 'Padang Timur');
  assert.match(h.selected.textContent, /Padang Timur/);
  assert.equal(h.layers['Wilayah asing'].events.click, undefined);
  assert.equal(h.select.value, 'Padang Timur');
  h.select.value = '';
  h.events['form:reset']();
  assert.equal(h.selected.textContent, 'Belum dipilih');
  assert.equal(h.legendButtons[1].attributes['aria-pressed'], 'false');
});

test('setiap kecamatan punya marker bernomor yang tersinkron dengan daftar', async () => {
  const h = harness(geojson);
  await new Promise(setImmediate);

  assert.equal(h.markers.length, 2);
  assert.deepEqual(h.markers.map(marker => marker.options.title), [
    'Pilih kecamatan Kuranji', 'Pilih kecamatan Padang Timur',
  ]);
  assert.match(h.markers[0].options.icon.html, />01</);
  assert.match(h.markers[1].options.icon.html, />02</);
  assert.deepEqual(Array.from(h.markers[0].point), [-0.9, 100.4]);
  assert.equal(h.markers[0].options.keyboard, true);
  assert.equal(h.markers[0].tooltip, 'Kuranji');

  h.markers[0].events.click();
  assert.equal(h.select.value, 'Kuranji');
  assert.equal(h.legendButtons[0].attributes['aria-pressed'], 'true');
  assert.equal(h.markers[0].classes.has('is-selected'), true);

  h.legendButtons[1].listeners.click();
  assert.equal(h.select.value, 'Padang Timur');
  assert.equal(h.legendButtons[0].attributes['aria-pressed'], 'false');
  assert.equal(h.legendButtons[1].attributes['aria-pressed'], 'true');
  assert.equal(h.markers[1].classes.has('is-selected'), true);
});

test('GeoJSON lokal menampilkan satu marker untuk masing-masing 11 kecamatan model', async () => {
  const localGeojson = JSON.parse(fs.readFileSync(
    path.join(__dirname, '..', 'static', 'data', 'padang_kecamatan.geojson'), 'utf8',
  ));
  const districts = localGeojson.features.map(feature => feature.properties.name).sort();
  const h = harness(localGeojson, false, false, districts);
  await new Promise(setImmediate);

  assert.equal(districts.length, 11);
  assert.equal(h.markers.length, districts.length);
  for (const marker of h.markers) {
    const name = marker.options.title.replace('Pilih kecamatan ', '');
    const expectedNumber = String(districts.indexOf(name) + 1).padStart(2, '0');
    assert.match(marker.options.icon.html, new RegExp(`>${expectedNumber}</`));
  }
});

test('gagal memuat peta tidak menonaktifkan dropdown', async () => {
  const h = harness(geojson, true);
  await new Promise(setImmediate);
  assert.equal(h.select.disabled, false);
  assert.match(h.status.textContent, /tidak tersedia/i);
  h.legendButtons[0].listeners.click();
  assert.equal(h.select.value, 'Kuranji');
});

test('kegagalan tile tetap terlihat setelah GeoJSON selesai dimuat', async () => {
  const h = harness(geojson);
  h.tileHandlers.tileerror();
  await new Promise(setImmediate);
  assert.match(h.status.textContent, /Peta dasar tidak tersedia/);
  assert.equal(h.select.disabled, false);
});
