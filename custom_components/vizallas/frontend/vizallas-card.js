/* Vízállás – Lovelace card. Bundled with the integration, no resource setup needed. */
const PLATFORM = "vizallas";
const GRADE = ["#2fa4e7", "#f2b01e", "#f07c1f", "#d92b2b"];
const ARROW = { arad: "mdi:arrow-top-right", apad: "mdi:arrow-bottom-right", stagnal: "mdi:arrow-right" };
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const num = (v, d = 0) => Number(v).toLocaleString("hu-HU", { maximumFractionDigits: d });
const signed = (v) => (v > 0 ? "+" : v < 0 ? "−" : "±") + num(Math.abs(v), 1);
const RATINGS = ["nagyon_alacsony", "alacsony", "atlagos", "magas", "nagyon_magas"];
const TEMP_COLORS = ["#3b6fd4", "#2fa4e7", "#2f9e62", "#e08a00", "#d9482b"];
const LEVEL_COLORS = ["#a8551c", "#d08a1d", "#2f9e62", "#2f7fd6", "#5b45c4"];
const deg = (v) => Number(v).toLocaleString("hu-HU", { minimumFractionDigits: 1, maximumFractionDigits: 1 }).replace("-", "−");
const cm = (v) => (v == null ? "" : `${num(v)} cm`);
const W = 440, H = 190;

class VizallasCard extends HTMLElement {
  static getStubConfig() { return {}; }

  static getConfigForm() {
    const labels = { title: "Cím", entities: "Vízmércék (üresen: mind)", staff: "Vízmérce a kép szélén", list: "Lista a többi mércéről", animate: "Mozgó hullámok", rating: "Alacsony vagy magas-e a víz", temperature: "Vízhőfok (Balaton)" };
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "entities", selector: { entity: { multiple: true, filter: { integration: PLATFORM, domain: "sensor" } } } },
        { type: "grid", name: "", schema: ["staff", "list", "animate", "rating", "temperature"].map((name) => ({ name, default: true, selector: { boolean: {} } })) },
      ],
      computeLabel: (s) => labels[s.name],
    };
  }

  setConfig(config) { this._config = { staff: true, list: true, animate: true, rating: true, temperature: true, ...config }; this._key = ""; if (this._hass) this.hass = this._hass; }
  getCardSize() { return 5; }

  set hass(hass) {
    this._hass = hass;
    const reg = hass.entities || {};
    let ids = this._config.entities?.length ? this._config.entities
      : Object.values(reg).filter((e) => e.platform === PLATFORM && e.translation_key === "level" && !e.hidden).map((e) => e.entity_id);
    ids = ids.filter((id) => hass.states[id]?.attributes.elozmeny);
    // the temperature is another sensor of the same device
    const temps = Object.values(reg).filter((e) => e.platform === PLATFORM && e.translation_key === "temperature" && !e.hidden);
    const temp = Object.fromEntries(ids.map((id) => [id, this._config.temperature && reg[id]?.device_id && temps.find((e) => e.device_id === reg[id].device_id)?.entity_id]));
    const key = JSON.stringify([ids.map((id) => [id, hass.states[id].last_updated, hass.states[temp[id]]?.last_updated]), this._sel, this._config]);
    if (key === this._key) return;
    this._key = key;
    const order = ["duna", "tisza", "balaton"]; const rank = (a) => (order.indexOf((a.viz || "").toLowerCase()) + 9) % 9;
    const items = ids.map((id) => ({ id, v: Number(hass.states[id].state), ...hass.states[id].attributes, temp: temp[id] && hass.states[temp[id]]?.attributes.ertekeles ? { id: temp[id], v: Number(hass.states[temp[id]].state), unit: hass.states[temp[id]].attributes.unit_of_measurement, ...hass.states[temp[id]].attributes } : null }));
    if (!this._config.entities?.length) items.sort((a, b) => b.fokozat - a.fokozat || rank(a) - rank(b));
    this._render(items);
  }

  _render(items) {
    const root = this.shadowRoot || this.attachShadow({ mode: "open" });
    const main = items.find((i) => i.id === this._sel) || items[0];
    if (!main) { root.innerHTML = `<style>${CSS}</style><ha-card><div class="none">Nincs vízmérce beállítva, vagy még nem jött adat.</div></ha-card>`; return; }
    const rest = this._config.list ? items.filter((i) => items.length > 1) : [];
    root.innerHTML = `<style>${CSS}</style><ha-card>${this._hero(main)}${this._config.rating && main.ertekeles ? this._levelStrip(main) : ""}${main.temp ? this._temp(main.temp) : ""}
      ${rest.length ? `<div class="list">${rest.map((i) => this._row(i, i === main)).join("")}</div>` : ""}
      <div class="src">Forrás: <a href="https://www.vizugy.hu" target="_blank" rel="noreferrer">www.vizugy.hu</a> (OVF)${main.temp ? `, vízhőfok: <a href="https://odp.met.hu" target="_blank" rel="noreferrer">HungaroMet</a>` : ""} · tájékoztató adat</div></ha-card>`;
    root.querySelectorAll("[data-id]").forEach((r) => r.addEventListener("click", () => { this._sel = r.dataset.id; this.hass = this._hass; }));
    const more = (entityId) => { const e = new Event("hass-more-info", { bubbles: true, composed: true }); e.detail = { entityId }; this.dispatchEvent(e); };
    root.querySelectorAll(".level,.lv").forEach((e) => e.addEventListener("click", () => more(main.id)));
    root.querySelector(".temp")?.addEventListener("click", () => more(main.temp.id));
  }

  _scale(i, h, top, bottom) {
    const vals = i.elozmeny.map((p) => p[1]); const lo = Math.min(...vals), hi = Math.max(...vals);
    // a quiet lake should look quiet: at least 60 cm of range
    const span = Math.max(60, hi - lo) * 1.05, mid = (lo + hi) / 2;
    const t1 = i.elozmeny.at(-1)[0], t0 = Math.min(i.elozmeny[0][0], t1 - 86400);
    return { x: (t, w) => (t - t0) / (t1 - t0) * w, y: (v) => top + (mid + span / 2 - v) / span * (h - top - bottom), t0, t1 };
  }

  /* the first days: the history is still being collected, continue the first level to the left */
  _points(i, t0) { const e = i.elozmeny; return e[0][0] > t0 ? [[t0, e[0][1]], ...e] : e; }

  _hero(i) {
    const s = this._scale(i, H, 88, 34); const pts = this._points(i, s.t0).map((p) => `${s.x(p[0], W).toFixed(1)} ${s.y(p[1]).toFixed(1)}`);
    const line = `M${pts.join("L")}`; const area = `${line}L${W} ${H}L0 ${H}Z`;
    const c = GRADE[i.fokozat]; const days = [];
    const d = new Date(s.t0 * 1000); d.setHours(24, 0, 0, 0);
    for (; d / 1000 < s.t1; d.setDate(d.getDate() + 1)) {
      const x = s.x(d / 1000, W); const mid = x + s.x(s.t0 + 43200, W);
      days.push(`<line x1="${x}" x2="${x}" y1="${H - 24}" y2="${H}" class="day"/>${mid < W - 12 ? `<text x="${mid}" y="${H - 9}">${["V", "H", "K", "Sze", "Cs", "P", "Szo"][d.getDay()]}</text>` : ""}`);
    }
    const limits = i.fokok.map((k, n) => (k != null && s.y(k) > 78 && s.y(k) < H - 26 ? `<line x1="0" x2="${W}" y1="${s.y(k)}" y2="${s.y(k)}" stroke="${GRADE[n + 1]}" class="lim"/><text x="${W - 44}" y="${s.y(k) - 4}" class="lt">${"I".repeat(n + 1)}. fok ${k}</text>` : "")).join("");
    const wave = (k, o) => `<path class="wave w${k}" d="M-80 0${"q20 -9 40 0t40 0".repeat(8)}V200H-80Z" fill="#fff" opacity="${o}"/>`;
    const y = s.y(i.v), uid = `v${Math.random().toString(36).slice(2, 7)}`;
    const note = i.fokozat ? `<span class="badge">${["I", "II", "III"][i.fokozat - 1]}. fokú szint felett</span>`
      : i.kovetkezo_fok != null ? `${num(i.kovetkezo_fok - i.v)} cm-re az I. foktól` : "";
    return `<div class="hero g${i.fokozat} ${this._config.animate ? "" : "still"}">
      <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><defs><clipPath id="${uid}"><path d="${area}"/></clipPath>
        <linearGradient id="${uid}g" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="${c}"/><stop offset="1" stop-color="#0b3c6b"/></linearGradient></defs>
        <path d="${area}" fill="url(#${uid}g)"/><g clip-path="url(#${uid})"><g transform="translate(0 ${y + 14})">${wave(1, 0.1)}</g><g transform="translate(0 ${y + 32})">${wave(2, 0.09)}</g></g>
        <path d="${line}" fill="none" stroke="#fff" stroke-width="2.5" stroke-linejoin="round" opacity=".9"/>${days.join("")}${limits}</svg>
      <div class="top"><div><div class="w">${esc(this._config.title || i.viz)}</div><div class="n">${esc(i.allomas)}</div></div>
        <button class="level"><b>${num(i.v)}</b> cm<div class="ch"><ha-icon icon="${ARROW[i.irany] || "mdi:minus"}"></ha-icon>${i.valtozas_24h == null ? "" : `${signed(i.valtozas_24h)} cm / nap`}</div></button></div>
      <div class="note">${note}</div>${this._config.staff ? this._staff(i) : ""}</div>
      <div class="facts">${[[this._time(i.mert), "mérés ideje"], [cm(i.fokok[0]), "I. fok"], [cm(i.lnv), "rekord magas"], [cm(i.lkv), "rekord alacsony"]]
        .filter((f) => f[0]).map((f) => `<div><b>${f[0]}</b><span>${f[1]}</span></div>`).join("")}</div>`;
  }

  /* Low or high for the time of the year? The green band is the usual range (the middle half of the years) */
  _strip(cls, r, at, icon, name, colors, unit, fmt, words, end) {
    const c = colors[RATINGS.indexOf(r.ertekeles)], pad = (r.ritka_felett - r.ritka_alatt) * 0.2 || 1;
    const lo = Math.min(r.ritka_alatt, at) - pad, hi = Math.max(r.ritka_felett, at) + pad, p = (v) => ((v - lo) / (hi - lo) * 100).toFixed(1);
    const diff = Math.abs(r.elteres) < (unit === "°C" ? 0.3 : 2) ? "a szokásos körül" : `${fmt(Math.abs(r.elteres))} ${unit === "cm" ? "cm-rel" : "°C-kal"} ${words[r.elteres > 0 ? 1 : 0]} a szokásosnál`;
    return `<button class="strip ${cls}"><div class="tt"><ha-icon icon="${icon}" style="color:${c}"></ha-icon><b>${name}</b>
        <span class="chip" style="background:${c}">${esc(r.ertekeles_szoveg)}</span><span class="td">${r.valtozas_24h == null ? "" : `${signed(r.valtozas_24h)} ${unit} / nap`}</span></div>
      <div class="bar" style="background:linear-gradient(90deg,${colors[0]},${colors[1]} ${p(r.szokasos_tol)}%,${colors[3]} ${p(r.szokasos_ig)}%,${colors[4]})"><i style="left:${p(r.szokasos_tol)}%;width:${(p(r.szokasos_ig) - p(r.szokasos_tol)).toFixed(1)}%"></i><em style="left:${p(at)}%;background:${c}"></em></div>
      <div class="ts">${diff} · ilyenkor ${fmt(r.szokasos_tol)}–${fmt(r.szokasos_ig)} ${unit}${end}</div></button>`;
  }

  _levelStrip(i) { return this._strip("lv", i, i.szokasos + i.elteres, "mdi:waves-arrow-up", "Vízállás", LEVEL_COLORS, "cm", num, ["alacsonyabb", "magasabb"], ""); }

  _temp(t) {
    const f = t.unit === "°F";  // the attributes are always in °C, the state may have been switched to °F
    return this._strip("temp", t, t.szokasos + t.elteres, "mdi:thermometer-water", `${deg(t.v)} ${f ? "°F" : "°C"}`, TEMP_COLORS, "°C", deg, ["hidegebb", "melegebb"], ` · mérés: ${esc(t.meroallomas)}, ${this._time(t.mert)}`);
  }

  _time(iso) { const d = new Date(iso), n = new Date(); const t = d.toLocaleTimeString("hu-HU", { hour: "2-digit", minute: "2-digit" }); return d.toDateString() === n.toDateString() ? t : `${d.getMonth() + 1}.${d.getDate()}. ${t}`; }

  /* The whole range of the gauge, from the record low to the record high */
  _staff(i) {
    const top = Math.max(i.lnv ?? i.v, ...i.fokok.filter((k) => k != null), i.v), low = Math.min(i.lkv ?? i.v, i.v);
    if (top <= low) return "";
    const p = (v) => (v - low) / (top - low) * 100;
    return `<div class="staff" title="${num(low)} – ${num(top)} cm"><div class="ticks"></div><div class="fill" style="height:${p(i.v)}%;background:${GRADE[i.fokozat]}"></div>
      ${i.fokok.map((k, n) => (k == null ? "" : `<i style="bottom:${p(k)}%;background:${GRADE[n + 1]}"></i>`)).join("")}<em style="bottom:${p(i.v)}%"></em></div>`;
  }

  _row(i, on) {
    const s = this._scale(i, 30, 3, 3); const line = this._points(i, s.t0).map((p) => `${s.x(p[0], 90).toFixed(1)} ${s.y(p[1]).toFixed(1)}`).join("L");
    return `<div class="row ${on ? "on" : ""}" data-id="${i.id}"><span class="dot" style="background:${GRADE[i.fokozat]}"></span>
      <div class="rn"><b>${esc(i.allomas)}</b>${(!i.viz || i.allomas.toLowerCase().split(/[\s,]+/).includes(i.viz.toLowerCase())) ? "" : `<span>${esc(i.viz)}</span>`}</div>
      <svg viewBox="0 0 90 30" class="sp"><path d="M${line}" fill="none" stroke="${GRADE[i.fokozat]}" stroke-width="2" stroke-linejoin="round"/></svg>
      <div class="rv"><b>${num(i.v)} cm</b><span>${i.valtozas_24h == null ? "" : `${signed(i.valtozas_24h)} cm`}</span></div>
      <ha-icon icon="${ARROW[i.irany] || "mdi:minus"}"></ha-icon></div>`;
  }
}

const CSS = `
ha-card{overflow:hidden}
.none{padding:20px;color:var(--secondary-text-color)}
.hero{position:relative;height:230px;color:#fff;background:linear-gradient(#0e2747,#2c6da3 75%)}
.g1{background:linear-gradient(#3b2b12,#a5741c 75%)}.g2{background:linear-gradient(#3d1d0c,#b0561a 75%)}.g3{background:linear-gradient(#3a0b10,#a5242a 75%)}
.hero>svg{position:absolute;inset:0;width:100%;height:100%}
.hero text{fill:#fff;font-size:10.5px;text-anchor:middle;opacity:.75}.hero .lt{text-anchor:end;font-weight:700;opacity:1}
.day{stroke:#fff;opacity:.18}.lim{stroke-width:2;stroke-dasharray:7 5}
.wave{animation:w 7s linear infinite}.w2{animation-duration:11s;animation-direction:reverse}.still .wave{animation:none}
@keyframes w{to{transform:translateX(80px)}}
@media (prefers-reduced-motion:reduce){.wave{animation:none}}
.top{position:relative;display:flex;justify-content:space-between;padding:16px 42px 0 18px;gap:10px}
.w{font-size:14px;opacity:.85}.n{font-size:23px;font-weight:700;line-height:1.15}
.level{all:unset;cursor:pointer;text-align:right;white-space:nowrap;font-size:16px}.level b{font-size:38px;line-height:1;font-weight:700}
.ch{display:flex;justify-content:flex-end;align-items:center;gap:3px;font-size:13.5px;margin-top:2px;--mdc-icon-size:17px}
.note{position:absolute;left:18px;top:64px;font-size:13px;opacity:.95}
.badge{background:#fff;color:#a31515;font-weight:700;border-radius:20px;padding:3px 10px}
.staff{position:absolute;right:14px;top:16px;bottom:34px;width:14px;border-radius:4px;background:rgba(255,255,255,.92);box-shadow:0 1px 5px rgba(0,0,0,.35)}
.ticks{position:absolute;inset:3px 0 3px 0;background:repeating-linear-gradient(#1c2733 0 1.5px,transparent 1.5px 9px);width:6px;opacity:.75;z-index:1}
.fill{position:absolute;left:0;right:0;bottom:0;border-radius:0 0 4px 4px;opacity:.85}
.staff i{position:absolute;left:-4px;right:-4px;height:3px;border-radius:2px;z-index:2}
.staff em{position:absolute;right:15px;margin-bottom:-5px;border:5px solid transparent;border-left-color:#fff;z-index:2}
.facts{display:flex;justify-content:space-around;gap:8px;padding:12px 14px;text-align:center}
.facts b{display:block;font-size:15px;color:var(--primary-text-color)}.facts span{font-size:11.5px;color:var(--secondary-text-color)}
.strip{all:unset;box-sizing:border-box;display:block;width:100%;cursor:pointer;padding:10px 16px 12px;border-top:1px solid var(--divider-color);color:var(--primary-text-color)}
.strip:focus-visible{outline:2px solid var(--primary-color);outline-offset:-2px}
.tt{display:flex;align-items:center;gap:8px;--mdc-icon-size:22px}.tt b{font-size:20px}
.chip{color:#fff;font-size:12.5px;font-weight:700;border-radius:20px;padding:2px 10px;text-shadow:0 0 2px rgba(0,0,0,.35)}
.td{margin-left:auto;font-size:12.5px;color:var(--secondary-text-color);white-space:nowrap}
.bar{position:relative;height:8px;border-radius:5px;margin:10px 0 7px}
.bar i{position:absolute;top:0;bottom:0;background:#2f9e62}.bar em{position:absolute;top:-4px;width:12px;height:12px;margin-left:-8px;border-radius:50%;border:2px solid var(--card-background-color,#fff);box-shadow:0 1px 3px rgba(0,0,0,.4)}
.ts{font-size:12px;color:var(--secondary-text-color)}
.list{border-top:1px solid var(--divider-color);padding:4px 0}
.row{display:flex;align-items:center;gap:10px;padding:8px 16px;cursor:pointer;--mdc-icon-size:18px;color:var(--secondary-text-color)}
.row.on{background:var(--secondary-background-color)}
.dot{width:9px;height:9px;border-radius:50%;flex:none}
.rn{flex:1;min-width:0}.rn b{display:block;color:var(--primary-text-color);font-size:14.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.rn span,.rv span{font-size:12px}
.sp{width:84px;height:28px;flex:none}.rv{text-align:right;min-width:62px}.rv b{display:block;color:var(--primary-text-color);font-size:14.5px}
.src a{color:inherit}.src{padding:4px 16px 10px;font-size:10.5px;color:var(--secondary-text-color);opacity:.8}
`;

// Home Assistant swaps the element registry while it starts, so register once more afterwards.
const register = () => { if (!customElements.get("vizallas-card")) customElements.define("vizallas-card", class extends VizallasCard {}); };
register();
customElements.whenDefined("home-assistant").then(register);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "vizallas-card")) {
  window.customCards.push({ type: "vizallas-card", name: "Vízállás", description: "Folyók és tavak vízállása, árvízi készültségi szintekkel.", preview: true });
}
