const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

// Exercise the real card boot path; only Leaflet and DOM boundaries are isolated.
async function bootBasemap() {
  let Card;
  let captured;
  const map = { setView() { return this; } };
  const element = { style: {}, sheet: {}, addEventListener() {} };
  const context = {
    HTMLElement: class {
      attachShadow() {
        this.shadowRoot = {
          innerHTML: '',
          querySelector() { return element; },
          querySelectorAll() { return []; },
        };
        return this.shadowRoot;
      }
      querySelector() { return element; }
      querySelectorAll() { return []; }
    },
    console,
    customElements: { define(_name, value) { Card = value; } },
    window: { L: {
      map() { return map; },
      tileLayer(url, options) {
        captured = { url, options };
        return { addTo() {} };
      },
      layerGroup() { return { addTo() {} }; },
    } },
  };
  vm.runInNewContext(
    fs.readFileSync(path.join(__dirname, '../termoalert-card/termoalert-map-card.js'), 'utf8'),
    context,
  );
  const card = new Card();
  card._fetch = async () => {};
  card._draw = () => {};
  card._fitMine = () => {};
  await card._boot();
  return { ...captured, shadowRoot: card.shadowRoot, hostHtml: card.innerHTML || '' };
}

test('OSM tiles identify the actual HA origin despite its same-origin page policy', async () => {
  const { url, options } = await bootBasemap();
  assert.equal(url, 'https://tile.openstreetmap.org/{z}/{x}/{y}.png');
  assert.equal(options.referrerPolicy, 'origin');
  assert.equal(options.maxZoom, 19);
});

test('basemap retains visible linked OpenStreetMap copyright attribution', async () => {
  const { options } = await bootBasemap();
  assert.match(options.attribution, /https:\/\/www\.openstreetmap\.org\/copyright/);
  assert.match(options.attribution, /OpenStreetMap/);
  assert.match(options.attribution, /contributors/);
});

test('Leaflet stylesheet and map markup share the card shadow root inside HA', async () => {
  const { shadowRoot, hostHtml } = await bootBasemap();
  assert.ok(shadowRoot, 'HA cards need locally scoped Leaflet styles');
  assert.match(shadowRoot.innerHTML, /<link[^>]+leaflet@1\.9\.4\/dist\/leaflet\.css/);
  assert.match(shadowRoot.innerHTML, /id="ta-map"/);
  assert.equal(hostHtml, '', 'do not leave the map outside its stylesheet scope');
});
