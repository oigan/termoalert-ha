/*! TermoAlert map card for Home Assistant — https://github.com/oigan/termoalert-ha
 *  Leaflet map of CMTEB heating points, coloured by outage state.
 *  Needs the TermoAlert integration (serves /api/termoalert/points).
 *  Config: { title?, height?, default_view?: 'issues'|'all', zoom?, center?:[lat,lng] }
 */
const MAP_VERSION = "0.4.0";
const LEAFLET_JS = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
const LEAFLET_CSS = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
const COLORS = { ok: "#27c08a", deficit: "#f5a623", stopped: "#e23b3b" };

function loadLeaflet() {
  if (window.L) return Promise.resolve(window.L);
  if (window.__taLeaflet) return window.__taLeaflet;
  window.__taLeaflet = new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = LEAFLET_JS;
    s.onload = () => resolve(window.L);
    s.onerror = () => reject(new Error("Leaflet failed to load"));
    document.head.appendChild(s);
  });
  return window.__taLeaflet;
}

class TermoAlertMapCard extends HTMLElement {
  constructor() {
    super();
    this._root = this.attachShadow({ mode: "open" });
  }

  setConfig(config) { this._config = config || {}; }
  getCardSize() { return 8; }
  static getStubConfig() { return { default_view: "issues" }; }

  set hass(hass) {
    this._hass = hass;
    if (!this._booted) { this._booted = true; this._boot(); }
  }

  async _boot() {
    const c = this._config || {};
    const height = c.height || 420;
    this._root.innerHTML = `
      <link rel="stylesheet" href="${LEAFLET_CSS}">
      <style>
        :host{ display:block; min-width:0; }
        .ta-map-card{ border-radius:20px; overflow:hidden;
          background:var(--card-background-color,#fff);
          border:1px solid var(--divider-color,rgba(0,0,0,.08)); }
        .ta-map-bar{ display:flex; flex-direction:column; align-items:stretch;
          gap:10px; padding:12px 14px; font-weight:800; font-size:16px;
          color:var(--primary-text-color); }
        .ta-map-title{ line-height:1.35; overflow-wrap:anywhere; }
        .ta-map-actions{ display:flex; align-items:center; justify-content:space-between;
          flex-wrap:wrap; gap:8px; min-width:0; }
        .ta-seg{ display:inline-flex; background:var(--secondary-background-color,#f1f1f3);
          border-radius:999px; padding:3px; flex:0 0 auto; }
        .ta-seg button{ all:unset; cursor:pointer; padding:6px 10px; border-radius:999px;
          display:inline-flex; align-items:center; justify-content:center;
          white-space:nowrap; line-height:20px;
          font-size:12.5px; font-weight:700; color:var(--secondary-text-color); }
        .ta-seg button.on{ background:var(--ta-red,#e23b3b); color:#fff; }
        .ta-mine{ all:unset; cursor:pointer; padding:6px 11px; border-radius:999px;
          display:inline-flex; align-items:center; flex:0 0 auto;
          white-space:nowrap; line-height:20px;
          font-size:12.5px; font-weight:700; color:var(--primary-text-color);
          background:var(--secondary-background-color,#f1f1f3);
          border:1px solid var(--divider-color,rgba(0,0,0,.1)); }
        .ta-mine:hover{ filter:brightness(.97); }
        .ta-map{ height:${height}px; width:100%; background:#e9e9ea; }
        .ta-legend{ display:flex; gap:14px; padding:10px 14px; font-size:12px;
          color:var(--secondary-text-color); flex-wrap:wrap; }
        .ta-legend i{ display:inline-block; width:10px; height:10px; border-radius:50%;
          margin-right:5px; vertical-align:middle; }
        .leaflet-popup-content{ font:13px/1.4 system-ui; }
      </style>
      <div class="ta-map-card">
        <div class="ta-map-bar">
          <span class="ta-map-title">${c.title || "Harta puncte termice"}</span>
          <span class="ta-map-actions">
            <button id="ta-mine" class="ta-mine" title="Centrează pe locațiile mele">📍 La mine</button>
            <span class="ta-seg">
              <button data-v="issues">Doar cu avarii</button>
              <button data-v="all">Toate</button>
            </span>
          </span>
        </div>
        <div class="ta-map" id="ta-map"></div>
        <div class="ta-legend">
          <span><i style="background:${COLORS.ok}"></i>funcțional</span>
          <span><i style="background:${COLORS.deficit}"></i>deficitar</span>
          <span><i style="background:${COLORS.stopped}"></i>oprit</span>
          <span id="ta-count" style="margin-left:auto"></span>
        </div>
      </div>`;

    this._view = c.default_view === "all" ? "all" : "issues";
    this._root.querySelectorAll(".ta-seg button").forEach((b) => {
      b.onclick = () => { this._view = b.dataset.v; this._syncSeg(); this._draw(); };
    });
    this._syncSeg();
    const mineBtn = this._root.querySelector("#ta-mine");
    if (mineBtn) mineBtn.onclick = () => this._fitMine(true);

    try {
      // Styles in document.head cannot cross Lovelace's shadow boundaries.
      const stylesheet = this._root.querySelector('link[rel="stylesheet"]');
      const cssLoaded = new Promise((resolve, reject) => {
        stylesheet.addEventListener("load", resolve, { once: true });
        stylesheet.addEventListener("error", () => reject(new Error("Leaflet CSS failed to load")), { once: true });
        if (stylesheet.sheet) resolve();
      });
      [this._L] = await Promise.all([loadLeaflet(), cssLoaded]);
    } catch (e) {
      this._root.querySelector("#ta-map").innerHTML =
        `<div style="padding:24px;text-align:center;color:#999">Nu s-a putut încărca harta (Leaflet).</div>`;
      return;
    }
    const L = this._L;
    const center = c.center || [44.433, 26.10];
    this._map = L.map(this._root.querySelector("#ta-map"), {
      zoomControl: true, attributionControl: true,
    }).setView(center, c.zoom || 11);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      // HA's same-origin page policy hides cross-origin Referer by default.
      // Identify the actual HA origin without exposing dashboard paths.
      referrerPolicy: "origin",
      attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(this._map);
    this._layer = L.layerGroup().addTo(this._map);

    await this._fetch();
    this._draw();
    this._fitMine(false);
  }

  _fitMine(force) {
    const L = this._L;
    const mine = (this._points || []).filter((p) => p.mine && p.lat != null && p.lng != null);
    const btn = this._root.querySelector("#ta-mine");
    if (btn) btn.style.display = mine.length ? "" : "none";
    if (!mine.length || !this._map) return;
    if (!force && this._fittedOnce) return;
    this._fittedOnce = true;
    const b = L.latLngBounds(mine.map((p) => [p.lat, p.lng]));
    if (mine.length === 1) this._map.setView([mine[0].lat, mine[0].lng], 15);
    else this._map.fitBounds(b.pad(0.4), { maxZoom: 15 });
  }

  _syncSeg() {
    this._root.querySelectorAll(".ta-seg button").forEach((b) =>
      b.classList.toggle("on", b.dataset.v === this._view));
  }

  async _fetch() {
    try {
      const res = await this._hass.callApi("GET", "termoalert/points");
      this._points = Array.isArray(res.points) ? res.points : [];
    } catch (e) {
      this._points = [];
    }
  }

  _draw() {
    if (!this._map || !this._layer) return;
    const L = this._L;
    this._layer.clearLayers();
    const pts = (this._points || []).filter((p) =>
      this._view === "all" ? true : (p.state !== "ok" || p.mine));
    let shown = 0;
    for (const p of pts) {
      if (p.lat == null || p.lng == null) continue;
      shown++;
      const color = COLORS[p.state] || COLORS.ok;
      const m = L.circleMarker([p.lat, p.lng], p.mine
        ? { radius: 10, color: "#1c1c1e", weight: 3, fillColor: color, fillOpacity: 1 }
        : { radius: p.state === "ok" ? 5 : 7, color: "#fff", weight: 1.5, fillColor: color, fillOpacity: 0.95 });
      const lines = [`<b>${p.mine ? "📍 " : ""}${esc(p.name || "Punct termic")}</b>`];
      if (p.sector) lines.push(`Sector ${p.sector}`);
      if (p.state === "ok") lines.push(p.mine ? "Funcționează normal" : "");
      if (p.state !== "ok" && p.tip) lines.push(esc(p.tip));
      if (p.status) lines.push(esc(p.status.trim()));
      if (p.eta) lines.push(`Estimat: ${esc(p.eta)}`);
      m.bindPopup(lines.filter(Boolean).join("<br>"));
      if (p.mine) m.bringToFront();
      this._layer.addLayer(m);
    }
    const cnt = this._root.querySelector("#ta-count");
    if (cnt) cnt.textContent = `${shown} puncte`;
    setTimeout(() => this._map && this._map.invalidateSize(), 50);
  }
}

function esc(s){ return String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])); }

customElements.define("termoalert-map-card", TermoAlertMapCard);
window.customCards = window.customCards || [];
window.customCards.push({
  type: "termoalert-map-card", name: "TermoAlert Map",
  description: "Harta punctelor termice CMTEB, colorate pe status.", preview: false,
});
console.info(`%c TERMOALERT-MAP %c ${MAP_VERSION} `,"background:#e23b3b;color:#fff;border-radius:4px 0 0 4px","background:#333;color:#fff;border-radius:0 4px 4px 0");
