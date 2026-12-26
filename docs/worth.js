// The savings part of my dashboard (qwen4-local-setup/dashboard), with the same prices and formulas, running on this page.
// Tokens are my real totals from December 10 to 26, 2026. Prices: US$ per million tokens (input, cache read, output), December 2026.
const MINE = { read: 207812620, reused: 1280478479, written: 15622149, kwh: 19.7167, days: 17 }, INCLUDED = 5;
const PRICES = [["Anthropic", "Claude Fable 5.2", 8, .2, 40], ["Anthropic", "Claude Opus 5.6", 4, .2, 20], ["Anthropic", "Claude Sonnet 5.6", 2, .1, 10], ["Anthropic", "Claude Haiku 5.5", .1, .01, .5],
  ["OpenAI", "GPT-6.3 Astra", 8, .4, 40], ["OpenAI", "GPT-6.2 Sol", 2, .1, 10], ["OpenAI", "GPT-6.1 Terra", 1, .05, 5], ["OpenAI", "GPT-6 Luna", .1, .01, .5],
  ["DeepSeek", "DeepSeek V4 Pro", .66, .022, 1.98], ["DeepSeek", "DeepSeek Flash", .15, .003, .6]];
const PLANS = { Anthropic: [["Claude Max", 100], ["Claude Ultra", 200]], OpenAI: [["ChatGPT Pro $100", 100], ["ChatGPT Pro $200", 200], ["ChatGPT Pro $500", 500]] };
const $ = id => document.getElementById(id), money = v => "$" + v.toLocaleString("en-US", v >= 100 ? { maximumFractionDigits: 0 } : { minimumFractionDigits: 2, maximumFractionDigits: 2 });

const model = $("w-model"), use = $("w-use"), card = $("w-card"), kwh = $("w-kwh");
for (const maker of ["Anthropic", "OpenAI", "DeepSeek"]) {
  const g = document.createElement("optgroup"); g.label = maker;
  for (const p of PRICES.filter(p => p[0] === maker)) g.append(new Option(p[1], p[1], p[1] === "Claude Opus 5.6", p[1] === "Claude Opus 5.6"));
  model.append(g);
}
const time = t => t == null ? "Never" : t < 2 ? (d => d + (d > 1 ? " days" : " day"))(Math.max(1, Math.ceil(t * 30))) : t < 24 ? t.toFixed(1) + " months" : (t / 12).toFixed(1) + " years";
const num = (el, fallback) => { const v = parseFloat(el.value.replace(",", ".")); return v >= 0 ? v : fallback; };
let lines = [], price = 485, el = 7, span = 6;

function draw() {
  const P = PRICES.find(p => p[1] === model.value), k = use.value / 100, own = PLANS[P[0]], plans = own || PLANS.Anthropic; price = num(card, 485);
  const api = (MINE.read * P[2] + MINE.reused * P[3] + MINE.written * P[4]) / 1e6 * k, power = MINE.kwh * num(kwh, .2084) * k;
  $("w-say").textContent = use.value === "100" ? "as much as me" : use.value + "% of what I use";
  // A plan includes about five times its price in use. After that, you pay API prices.
  const best = plans.map(([name, fee]) => ({ name, fee, top: Math.max(0, api - fee * INCLUDED) })).reduce((a, b) => b.fee + b.top < a.fee + a.top ? b : a), flat = best.fee + best.top;
  const top = Math.max(api, flat, power);
  for (const [id, name, v, note] of [["api", P[1] + " API", api, "pay for every token"], ["plan", best.name, flat, best.top > .5 ? `${money(best.fee)} plan + ${money(best.top)} after it runs out` : "one month, enough for this"], ["pc", "This PC", power, "electricity, estimated"]]) {
    const row = $("w-" + id); row.querySelector("b").textContent = name; row.querySelector("strong").textContent = (id === "pc" ? "≈ " : "") + money(v); row.querySelector("small").textContent = note; row.querySelector("i").style.transform = `scaleX(${Math.max(.004, v / top)})`;
  }
  $("w-verdict").textContent = (own ? "" : P[0] + " has no flat plan here, so this one is Claude's. ") + (Math.min(api, flat) > power ? `The cheaper of the two costs ${money(Math.min(api, flat) - power)} more than my electricity.` : "Here the cloud costs less than the electricity.");

  // The same pace over a whole month
  const f = 30 / MINE.days, month = api * f; el = power * f;
  lines = [["$100 plan", 100, "#6aabf1"], ["$200 plan", 200, "#3f8fe8"], ["API", month, "#ffb545"]].map(([name, cost, colour]) => ({ name, cost, colour, t: cost > el ? price / (cost - el) : null }));
  lines.forEach((l, i) => {
    const box = $("w-pay").children[i], year = (l.cost - el) * 12 - price; box.querySelector("span").textContent = "Instead of " + (i < 2 ? "a " + l.name : "the " + P[1] + " API"); box.querySelector("strong").textContent = time(l.t);
    box.querySelector("small").textContent = l.t == null ? "It costs less than your electricity" : `${money(l.cost)} a month. After a year, you're ${money(Math.abs(year))} ${year < 0 ? "short" : "ahead"}`;
  });
  chart();
}

// What each choice has cost so far, month by month. The dot is where the card has paid for itself.
function chart() {
  const svg = $("w-chart"), w = svg.clientWidth, h = svg.clientHeight; if (!w) return;
  const known = lines.map(l => l.t).filter(t => t != null), L = 58, R = 84, T = 14, B = 34; span = Math.min(60, Math.max(3, Math.ceil(Math.max(0, ...known) * 1.35)));
  const max = Math.max(price + el * span, price * 1.1, 10) * 1.45, x = t => L + t / span * (w - L - R), y = v => h - B - v / max * (h - T - B), step = span <= 6 ? 1 : span <= 14 ? 2 : span <= 30 ? 6 : 12;
  let g = `<line x1="${L}" x2="${w - R}" y1="${y(0)}" y2="${y(0)}" stroke="#3a3a42"/><text x="${L - 8}" y="${y(0) + 5}" text-anchor="end">$0</text>` + (price > max * .06 ? `<line x1="${L}" x2="${w - R}" y1="${y(price)}" y2="${y(price)}" stroke="#2a2a31"/><text x="${L - 8}" y="${y(price) + 5}" text-anchor="end">$${Math.round(price)}</text>` : "");
  for (let t = 0; t <= span; t += w < 500 && span / step > 5 ? step * 2 : step) g += `<text x="${x(t)}" y="${h - 8}" text-anchor="middle">${t ? t + " mo" : "start"}</text>`;
  const ends = [];
  for (const l of [{ name: "This PC", from: price, cost: el, colour: "#fff" }, ...lines]) {
    const a = l.from || 0, t = l.cost > 0 ? Math.min(span, (max - a) / l.cost) : span;
    g += `<line x1="${x(0)}" y1="${y(a)}" x2="${x(t)}" y2="${y(a + l.cost * t)}" stroke="${l.colour}" stroke-width="3" stroke-linecap="round"/>`; ends.push({ name: l.name, x: x(t) + 9, y: y(a + l.cost * t) + 5 });
  }
  ends.sort((a, b) => a.y - b.y); ends.forEach((e, i) => { for (const o of ends.slice(0, i)) if (Math.abs(e.x - o.x) < 80 && e.y - o.y < 17) e.y = o.y + 17; g += `<text class="name" x="${e.x}" y="${e.y}">${w < 500 ? e.name.replace(" plan", "") : e.name}</text>`; });
  for (const l of lines) if (l.t != null && l.t <= span) g += `<circle cx="${x(l.t)}" cy="${y(l.cost * l.t)}" r="7" fill="${l.colour}" stroke="#141417" stroke-width="3"/>`;
  svg.innerHTML = g + `<line id="w-line" y1="${T}" y2="${h - B}" stroke="#ffffff66" visibility="hidden"/>`;
  svg.onpointermove = e => {
    const t = Math.min(span, Math.max(0, (e.offsetX - L) / (w - L - R) * span)), line = $("w-line"); line.setAttribute("visibility", "visible"); line.setAttribute("x1", x(t)); line.setAttribute("x2", x(t));
    $("w-tip").textContent = `After ${t.toFixed(1)} months: this PC ${money(price + el * t)}, ${lines.map(l => `${l.name} ${money(l.cost * t)}`).join(", ")}.`;
  };
  svg.onpointerleave = () => { $("w-line").setAttribute("visibility", "hidden"); $("w-tip").textContent = TIP; };
}
const TIP = "Move over the chart to compare any month."; $("w-tip").textContent = TIP;
for (const c of [model, use, card, kwh]) c.addEventListener("input", draw);
new ResizeObserver(chart).observe($("w-chart")); draw();
