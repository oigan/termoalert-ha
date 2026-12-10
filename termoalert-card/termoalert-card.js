/*! TermoAlert card for Home Assistant — https://github.com/oigan/termoalert-ha
 *  Dependency-free custom card, modern 2026 look.
 *  Order: YOUR locations first, city-wide status compact below.
 *  Auto-detects TermoAlert entities; no config required.
 *  Options: { system_position: 'bottom'|'top'|'hidden', system, locations }
 */
const VERSION = "0.4.2";

const CSS = `
:host{ --ta-red:#e23b3b; --ta-amber:#f5a623; --ta-green:#27c08a;
  --ta-r:20px; --ta-gap:12px;
  font-family: var(--paper-font-body1_-_font-family, inherit);
  color: var(--primary-text-color); display:block; }
*{ box-sizing:border-box; }
.wrap{ display:flex; flex-direction:column; gap:var(--ta-gap); }

/* top alert when one of MY locations is affected */
.alert{ display:flex; align-items:center; gap:12px; padding:13px 16px;
  border-radius:16px; color:#fff; font-weight:700; font-size:14.5px;
  background:linear-gradient(135deg,#ef5350,#c62828);
  box-shadow:0 8px 22px -12px rgba(198,40,40,.6); }
.alert.amber{ background:linear-gradient(135deg,#ffb74d,#f57c00);
  box-shadow:0 8px 22px -12px rgba(245,124,0,.55); }
.alert .ico{ width:26px;height:26px;flex:0 0 26px;display:grid;place-items:center;}
.alert .ico svg{width:24px;height:24px;}
.alert small{ display:block; font-weight:600; opacity:.9; font-size:12px; }

.section-label{ font-size:12px; font-weight:700; letter-spacing:.08em;
  text-transform:uppercase; color:var(--secondary-text-color);
  margin:2px 2px -2px; }

/* location card */
.loc{ position:relative; overflow:hidden; border-radius:var(--ta-r);
  background:var(--card-background-color,#fff);
  border:1px solid var(--divider-color,rgba(0,0,0,.07));
  box-shadow:0 6px 20px -16px rgba(0,0,0,.55);
  padding:15px 16px 15px 19px; }
.loc::before{ content:""; position:absolute; left:0; top:0; bottom:0; width:5px;
  background:var(--ta-green); }
.loc.amber::before{ background:var(--ta-amber); }
.loc.red::before{ background:var(--ta-red); }
.loc-h{ display:flex; align-items:flex-start; justify-content:space-between; gap:10px; }
.loc-h .nm{ font-size:18px; font-weight:800; letter-spacing:.01em; }
.loc-h .pt{ font-size:12px; color:var(--secondary-text-color); margin-top:2px; }
.statechip{ display:inline-flex; align-items:center; gap:6px; font-size:12.5px;
  font-weight:800; padding:6px 12px; border-radius:999px; white-space:nowrap; }
.statechip.ok{ background:rgba(39,192,138,.15); color:#17996b; }
.statechip.amber{ background:rgba(245,166,35,.16); color:#b9770a; }
.statechip.red{ background:var(--ta-red); color:#fff; }
.statechip svg{ width:15px;height:15px; }

.pills{ display:flex; gap:8px; margin:13px 0 2px; flex-wrap:wrap; }
.pill{ display:inline-flex; align-items:center; gap:7px; padding:7px 12px;
  border-radius:12px; font-size:13px; font-weight:700;
  background:var(--secondary-background-color,#f4f4f6); }
.pill.ok{ color:#17996b; } .pill.bad{ color:var(--ta-red); }
.pill .dot{ width:8px;height:8px;border-radius:50%;background:currentColor; }
.pill svg{ width:16px;height:16px;opacity:.9; }

.okmsg{ display:flex; align-items:center; gap:9px; margin-top:12px;
  color:#17996b; font-weight:600; font-size:13.5px; }
.okmsg svg{ width:20px;height:20px; }

.avarii{ margin-top:12px; display:flex; flex-direction:column; gap:9px; }
.av{ border-radius:13px; padding:11px 12px;
  background:var(--secondary-background-color,#f6f6f7);
  border-left:3px solid var(--ta-amber); }
.av.red{ border-left-color:var(--ta-red); }
.av .t{ font-weight:700; font-size:13.5px; line-height:1.3; }
.av .chips{ display:flex; flex-wrap:wrap; gap:6px; margin-top:8px; }
.chip{ font-size:11px; font-weight:600; padding:3px 9px; border-radius:8px;
  background:var(--card-background-color,#fff);
  border:1px solid var(--divider-color,rgba(0,0,0,.1)); }
.chip.hot{ color:var(--ta-amber); } .chip.stop{ color:var(--ta-red); }
.av-h{ display:flex; align-items:flex-start; justify-content:space-between; gap:8px; }
.bell{ all:unset; cursor:pointer; flex:0 0 auto; width:30px;height:30px; border-radius:9px;
  display:grid; place-items:center; color:var(--secondary-text-color);
  background:var(--card-background-color,#fff); border:1px solid var(--divider-color,rgba(0,0,0,.1)); }
.bell:hover{ filter:brightness(.97); }
.bell.on{ color:var(--ta-red); border-color:var(--ta-red); background:rgba(226,59,59,.1); }
.bell svg{ width:17px;height:17px; }
.streets{ margin-top:8px; }
.streets summary{ cursor:pointer; font-size:12.5px; font-weight:700; color:var(--ta-red); }
.streets .s{ font-size:12px; color:var(--secondary-text-color); padding:3px 0; }

/* compact city-wide strip */
.sys{ border-radius:var(--ta-r); padding:14px 16px; color:#fff;
  background:linear-gradient(135deg,#8e2b32,#b61f29); }
.sys.calm{ background:
    linear-gradient(135deg, color-mix(in srgb, var(--ta-red) 82%, #000), var(--ta-red)); }
.sys-h{ display:flex; align-items:center; justify-content:space-between;
  font-size:12px; font-weight:700; letter-spacing:.08em; text-transform:uppercase;
  opacity:.9; margin-bottom:12px; }
.sys-row{ display:flex; align-items:center; gap:16px; }
.ring{ --p:0; width:74px;height:74px;flex:0 0 74px; border-radius:50%; position:relative;
  background:conic-gradient(#fff calc(var(--p)*1%), rgba(255,255,255,.22) 0);
  -webkit-mask:radial-gradient(farthest-side,transparent 78%,#000 79%);
          mask:radial-gradient(farthest-side,transparent 78%,#000 79%); }
.ringwrap{ position:relative; width:74px;height:74px;flex:0 0 74px; }
.ringc{ position:absolute; inset:0; display:grid; place-items:center; text-align:center; }
.ringc > div{ display:flex; flex-direction:column; align-items:center;
  justify-content:center; gap:2px; line-height:1; }
.ringc b{ display:block; font-size:16px; font-weight:800; line-height:1;
  font-variant-numeric:tabular-nums; white-space:nowrap; }
.ringc small{ display:block; font-size:8.5px; line-height:1; white-space:nowrap;
  opacity:.85; letter-spacing:.02em; }
.sstats{ display:flex; gap:10px; flex:1; }
.sstat{ flex:1; background:rgba(255,255,255,.14); border-radius:12px; padding:9px 11px; }
.sstat .k{ font-size:11px; opacity:.85; }
.sstat .v{ font-size:18px; font-weight:800; }
.sstat .sub{ font-size:10.5px; opacity:.82; margin-top:1px; }

.foot{ display:flex; align-items:center; justify-content:space-between;
  font-size:11.5px; color:var(--secondary-text-color); padding:0 2px; }
.foot button{ all:unset; cursor:pointer; display:inline-flex; align-items:center; gap:6px;
  padding:7px 13px; border-radius:999px; font-weight:700; font-size:12px;
  background:var(--secondary-background-color,#eee); color:var(--primary-text-color); }
.foot button:hover{ filter:brightness(.96); }
.foot button svg{ width:15px;height:15px; }
`;

const I = {
  radiator: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M7 2a1 1 0 0 1 1 1v2h2V3a1 1 0 1 1 2 0v2h2V3a1 1 0 1 1 2 0v2a3 3 0 0 1 3 3v9a2 2 0 0 1-2 2v1a1 1 0 1 1-2 0v-1H7v1a1 1 0 1 1-2 0v-1a2 2 0 0 1-2-2V8a3 3 0 0 1 3-3V3a1 1 0 0 1 1-1Z"/></svg>',
  faucet: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 3a1 1 0 0 1 1 1v3h4a3 3 0 0 1 3 3 1 1 0 1 1-2 0 1 1 0 0 0-1-1h-4v2.1a4 4 0 0 1 3 3.9v3a3 3 0 0 1-6 0v-3a4 4 0 0 1 3-3.9V9H5a1 1 0 1 1 0-2h6V4a1 1 0 0 1 1-1Z"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M9 16.2 4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4z"/></svg>',
  warn: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2 1 21h22L12 2zm0 6 7 12H5l7-12zm-1 4v3h2v-3h-2zm0 4v2h2v-2h-2z"/></svg>',
  refresh: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M17.65 6.35A8 8 0 1 0 19.73 14h-2.08A6 6 0 1 1 12 6a5.9 5.9 0 0 1 4.22 1.78L13 11h7V4z"/></svg>',
  bell: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>',
  bellOn: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a6 6 0 0 0-6 6c0 5-2.5 7-2.5 7h17S18 13 18 8a6 6 0 0 0-6-6Zm1.7 19a2 2 0 0 1-3.4 0h3.4Z"/></svg>',
};

function num(v){ const f=parseFloat(String(v).replace(",",".")); return isNaN(f)?null:f; }
function esc(s){ return String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])); }
function fmtDate(s){ if(!s) return ""; const m=/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(String(s));
  return m?`${m[3]}.${m[2]} ${m[4]}:${m[5]}`:String(s); }
function ptLabel(p){ if(p==null) return ""; if(typeof p==="string") return p;
  const name=(p.denumire||p.numePT||p.nume||"PT").trim();
  const st=Array.isArray(p.straziAfectate)
    ? p.straziAfectate.map(s=>`${s.numeStrada||""} ${s.descriere||""}`.trim()).join("; ")
    : (p.numeCuStrada||p.descriere||"");
  return st?`${name}: ${st}`:name; }

class TermoAlertCard extends HTMLElement {
  setConfig(config){ this._config = config || {}; }
  getCardSize(){ return 6; }
  static getStubConfig(){ return {}; }
  set hass(hass){ this._hass = hass; this._render(); }

  _detect(){
    const st=this._hass.states, cfg=this._config||{}, sys=cfg.system||{};
    const find=(want,re)=>{ if(want) return want; for(const id in st) if(re.test(id)) return id; return null; };
    const normal=find(sys.normal,/functionare_normala|normal/i);
    const deficit=find(sys.deficitare,/imobile_deficitare|deficitar/i);
    const oprite=find(sys.oprite,/imobile_oprite|oprit/i);
    let locs=cfg.locations;
    if(!locs){ locs=[]; for(const id in st){ const a=st[id].attributes||{};
      if(Array.isArray(a.avarii) && ("pt_name" in a)) locs.push(id); } }
    let followed=null;
    for(const id in st){ const a=st[id].attributes||{};
      if(Array.isArray(a.followed_ids)){ followed=id; break; } }
    return {normal,deficit,oprite,locs,followed};
  }

  _locState(active){
    if(!active.length) return "ok";
    return active.some(x=>x.stopped) ? "red" : "amber";
  }

  _render(){
    if(!this._hass) return;
    if(!this._root) this._root=this.attachShadow({mode:"open"});
    const {normal,deficit,oprite,locs,followed}=this._detect();
    const g=id=>(id&&this._hass.states[id])?this._hass.states[id]:null;
    const fs=g(followed);
    this._followedIds=new Set(fs&&Array.isArray(fs.attributes.followed_ids)?fs.attributes.followed_ids:[]);

    // locations
    const locData=locs.map(id=>{ const s=g(id); const a=s?s.attributes:{};
      const active=(Array.isArray(a.avarii)?a.avarii:[]).filter(x=>!x.resolved);
      return {id,s,a,active,state:this._locState(active)}; }).filter(x=>x.s);

    const worst=locData.reduce((w,l)=> l.state==="red"?"red":(w==="red"?"red":l.state==="amber"?"amber":w),"ok");
    const affected=locData.filter(l=>l.active.length);

    let alert="";
    if(affected.length){
      const names=affected.map(l=>this._locName(l.a)).join(", ");
      const n=affected.reduce((s,l)=>s+l.active.length,0);
      alert=`<div class="alert ${worst==="amber"?"amber":""}">
        <span class="ico">${I.warn}</span>
        <span>${n} ${n===1?"avarie":"avarii"} în zona ta
          <small>${esc(names)}</small></span></div>`;
    }

    const locHtml = locData.length
      ? `<div class="section-label">Locațiile mele</div>` + locData.map(l=>this._loc(l)).join("")
      : `<div class="loc"><div class="okmsg">${I.warn} Nu ai locații. Adaugă o adresă din setările integrării.</div></div>`;

    const pos=((this._config||{}).system_position)||"bottom";
    const sys = pos==="hidden" ? "" : this._system(g(normal),g(deficit),g(oprite));

    const ids=[normal,deficit,oprite,...locs].filter(Boolean);
    const foot=`<div class="foot"><span>Actualizat: ${this._lastUpdated(ids)}</span>
      <button id="refresh">${I.refresh} Reîmprospătează</button></div>`;

    const order = pos==="top" ? sys+locHtml : locHtml+sys;
    this._root.innerHTML=`<style>${CSS}</style><div class="wrap">${alert}${order}${foot}</div>`;
    const btn=this._root.getElementById("refresh");
    if(btn) btn.onclick=()=>this._refresh(ids);
    this._root.querySelectorAll(".bell").forEach(b=>{
      b.onclick=()=>{
        const on=b.dataset.following==="1";
        this._hass.callService("termoalert", on?"unfollow_avarie":"follow_avarie",
          on?{avarie_id:b.dataset.id}
             :{avarie_id:b.dataset.id,title:b.dataset.title,location:b.dataset.loc});
        b.dataset.following=on?"0":"1"; b.classList.toggle("on",!on);
        b.innerHTML=on?I.bell:I.bellOn;
      };
    });
  }

  _locName(a){ return (a.friendly_name||"Locație").replace(/\s*(Număr avarii|Outage count)$/i,""); }

  _loc(l){
    const a=l.a, active=l.active, state=l.state;
    const heat=active.some(x=>x.affects_heating);
    const water=active.some(x=>x.affects_hotwater);
    const chip = state==="ok"
      ? `<span class="statechip ok">${I.check} OK</span>`
      : `<span class="statechip ${state}">${I.warn} ${active.length} ${active.length===1?"avarie":"avarii"}</span>`;

    const pill=(on,icon,label)=>`<span class="pill ${on?"bad":"ok"}">
      <span class="dot"></span>${icon} ${label}</span>`;

    const locName=this._locName(a);
    const body = active.length
      ? `<div class="avarii">${active.map(av=>this._av(av,locName)).join("")}</div>`
      : `<div class="okmsg">${I.check} Totul funcționează normal</div>`;

    return `<div class="loc ${state}">
      <div class="loc-h">
        <div><div class="nm">${esc(this._locName(a))}</div>
          ${a.pt_name?`<div class="pt">PT: ${esc(a.pt_name)}${a.street?" · "+esc(a.street):""}</div>`:""}</div>
        ${chip}
      </div>
      <div class="pills">
        ${pill(heat,I.radiator,heat?"Încălzire: avarie":"Încălzire OK")}
        ${pill(water,I.faucet,water?"Apă caldă: avarie":"Apă caldă OK")}
      </div>
      ${body}
    </div>`;
  }

  _av(av,locName){
    const stop=av.stopped;
    const chips=[];
    if(av.tip) chips.push(`<span class="chip ${stop?"stop":"hot"}">${esc(av.tip)}</span>`);
    if(av.blocks_affected!=null) chips.push(`<span class="chip">${av.blocks_affected} blocuri</span>`);
    if(av.date_start) chips.push(`<span class="chip">⏱ ${esc(fmtDate(av.date_start))}</span>`);
    if(av.eta && !/n\/a/i.test(av.eta)) chips.push(`<span class="chip">↺ est. ${esc(fmtDate(av.eta))}</span>`);
    const pts=Array.isArray(av.affected_points)?av.affected_points:[];
    const streets=pts.length?`<details class="streets"><summary>Străzi afectate (${pts.length})</summary>
      ${pts.map(p=>`<div class="s">${esc(ptLabel(p))}</div>`).join("")}</details>`:"";
    const following=av.id && this._followedIds && this._followedIds.has(av.id);
    const bell = av.id ? `<button class="bell ${following?"on":""}" title="${following?"Nu mai urmări":"Urmărește avaria"}"
      data-id="${esc(av.id)}" data-following="${following?"1":"0"}"
      data-title="${esc(av.title||av.tip||"Avarie")}" data-loc="${esc(locName||"")}">
      ${following?I.bellOn:I.bell}</button>` : "";
    return `<div class="av ${stop?"red":""}">
      <div class="av-h"><div class="t">${esc(av.title||av.tip||"Avarie")}</div>${bell}</div>
      <div class="chips">${chips.join("")}</div>${streets}</div>`;
  }

  _system(sN,sD,sO){
    const nP=sN?num(sN.state):null, dP=sD?num(sD.state):null, oP=sO?num(sO.state):null;
    const dA=sD?sD.attributes:{}, oA=sO?sO.attributes:{};
    const bd=a=>{ const p=[]; if(a.breakdown_apa_calda!=null)p.push(`AC ${a.breakdown_apa_calda}%`);
      if(a.breakdown_caldura!=null)p.push(`înc ${a.breakdown_caldura}%`);
      if(a.breakdown_ambele!=null)p.push(`amb ${a.breakdown_ambele}%`); return p.join(" · "); };
    return `<div class="sys calm">
      <div class="sys-h"><span>Situația generală · București</span></div>
      <div class="sys-row">
        <div class="ringwrap"><div class="ring" style="--p:${nP??0}"></div>
          <div class="ringc"><div><b>${nP!=null?Math.round(nP):"–"}%</b><small>normal</small></div></div></div>
        <div class="sstats">
          <div class="sstat"><div class="k">Deficitare</div><div class="v">${dP!=null?dP+"%":"–"}</div>
            ${dA.count!=null?`<div class="sub">${dA.count}${dA.total?"/"+dA.total:""}${bd(dA)?" · "+bd(dA):""}</div>`:""}</div>
          <div class="sstat"><div class="k">Oprite</div><div class="v">${oP!=null?oP+"%":"–"}</div>
            ${oA.count!=null?`<div class="sub">${oA.count}${oA.total?"/"+oA.total:""}</div>`:""}</div>
        </div>
      </div></div>`;
  }

  _lastUpdated(ids){ let t=null; for(const id of ids){ const s=this._hass.states[id];
    if(s&&s.last_updated){ const d=new Date(s.last_updated); if(!t||d>t)t=d; } }
    return t?t.toLocaleString("ro-RO",{hour:"2-digit",minute:"2-digit",day:"2-digit",month:"2-digit"}):"–"; }
  _refresh(ids){ if(ids.length) this._hass.callService("homeassistant","update_entity",{entity_id:ids}); }
}

customElements.define("termoalert-card", TermoAlertCard);
window.customCards=window.customCards||[];
window.customCards.push({ type:"termoalert-card", name:"TermoAlert Card",
  description:"Avariile tale de termoficare + situația CMTEB.", preview:true });
console.info(`%c TERMOALERT-CARD %c ${VERSION} `,"background:#e23b3b;color:#fff;border-radius:4px 0 0 4px","background:#333;color:#fff;border-radius:0 4px 4px 0");
