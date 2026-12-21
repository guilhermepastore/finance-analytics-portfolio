// Shared helpers for the portfolio dashboards (Chart.js 4)
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const fmtM = v => {
  const a = Math.abs(v), s = v < 0 ? "-" : "";
  if (a >= 1e9) return s + "$" + (a / 1e9).toFixed(2) + "B";
  if (a >= 1e6) return s + "$" + (a / 1e6).toFixed(1) + "M";
  if (a >= 1e3) return s + "$" + (a / 1e3).toFixed(0) + "K";
  return s + "$" + a.toFixed(0);
};
const fmtSignedM = v => (v > 0 ? "+" : "") + fmtM(v);
const fmtPct = (v, d = 1) => (v * 100).toFixed(d) + "%";
const fmtDays = v => (v == null || !isFinite(v)) ? "–" : Math.round(v) + " d";
const daysIn = m => { const [y, mo] = m.split("-").map(Number); return new Date(y, mo, 0).getDate(); };
const monthLabel = m => { const [y, mo] = m.split("-").map(Number);
  return ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][mo - 1] + " " + String(y).slice(2); };

function fillSelect(el, opts, allLabel, def) {
  el.innerHTML = (allLabel ? `<option value="__all">${allLabel}</option>` : "") +
    opts.map(o => `<option value="${o.value ?? o}">${o.label ?? o}</option>`).join("");
  if (def !== undefined) el.value = def;
}

// delta helper: returns html; goodWhen = "up" | "down"
function delta(cur, prev, goodWhen, kind, label) {
  if (prev == null || !isFinite(prev) || cur == null) return `<span>no comparison</span>`;
  const d = cur - prev;
  let txt;
  if (kind === "days") txt = (d > 0 ? "+" : "") + Math.round(d) + " d";
  else if (kind === "pp") txt = (d > 0 ? "+" : "") + (d * 100).toFixed(1) + " pp";
  else txt = (d > 0 ? "+" : "") + (prev ? (d / Math.abs(prev) * 100).toFixed(1) : "0") + "%";
  const up = d > 0, good = (goodWhen === "up") === up;
  const arrow = Math.abs(d) < 1e-9 ? "■" : (up ? "▲" : "▼");
  const cls = Math.abs(d) < 1e-9 ? "" : (good ? (up ? "up-good" : "down-good") : (up ? "up-bad" : "down-bad"));
  return `<span class="${cls}">${arrow} ${txt}</span> ${label}`;
}

function baseOptions(extra = {}) {
  const grid = css("--grid"), tx = css("--text-secondary");
  Chart.defaults.font.family = 'system-ui,-apple-system,"Segoe UI",Roboto,sans-serif';
  Chart.defaults.font.size = 12;
  Chart.defaults.color = tx;
  return Object.assign({
    responsive: true, maintainAspectRatio: false, animation: { duration: 250 },
    interaction: { mode: "index", intersect: false },
    plugins: {
      legend: { position: "top", align: "start", labels: { boxWidth: 10, boxHeight: 10, useBorderRadius: true, borderRadius: 2 } },
      tooltip: { padding: 10, boxPadding: 4 }
    },
    scales: {
      x: { grid: { display: false }, border: { color: css("--axis") } },
      y: { grid: { color: grid }, border: { display: false } }
    }
  }, extra);
}

const charts = {};
function draw(id, cfg) {
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart(document.getElementById(id), cfg);
  return charts[id];
}

// Table view toggle for a chart card. rowsFn returns {head:[], rows:[[]]}
function tableToggle(cardId, rowsFn) {
  const card = document.getElementById(cardId);
  const btn = card.querySelector(".tbtn"), box = card.querySelector(".tview");
  const render = () => {
    const { head, rows } = rowsFn();
    box.innerHTML = `<table class="dt"><thead><tr>${head.map(h => `<th>${h}</th>`).join("")}</tr></thead><tbody>` +
      rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join("")}</tr>`).join("") + "</tbody></table>";
  };
  btn.onclick = () => { card.classList.toggle("show-table"); btn.textContent = card.classList.contains("show-table") ? "Show chart" : "Show table"; render(); };
  card._renderTable = () => { if (card.classList.contains("show-table")) render(); };
}

function onSchemeChange(fn) {
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", fn);
}
