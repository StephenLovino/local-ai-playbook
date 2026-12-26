// The sounds of the opening, made live: a brush on dust that follows the hand, and a fan that follows its speed.
// Browsers keep a page silent until the first click or tap, so nothing plays before that.
const KEY = "sound", clamp = (v, a, b) => Math.min(b, Math.max(a, v));
let ctx, out, dustGain, dustTone, dustPan, fanGain, fanTone, hum, hum2, humGain, white, muted = false, fanSince = 0;
try { muted = localStorage.getItem(KEY) === "off"; } catch {}

function noise(brown) {
  const n = ctx.sampleRate * 3, b = ctx.createBuffer(1, n, ctx.sampleRate), d = b.getChannelData(0); let v = 0;
  for (let i = 0; i < n; i++) { const w = Math.random() * 2 - 1; if (brown) { v = (v + .02 * w) / 1.02; d[i] = v * 3.5; } else d[i] = w; }
  if (brown) for (let i = 0, f = 4000; i < f; i++) d[i] = d[i] * i / f + d[n - f + i] * (1 - i / f);      // hide the seam of the loop
  const s = ctx.createBufferSource(); s.buffer = b; s.loop = true; if (brown) s.loopEnd = (n - 4000) / ctx.sampleRate; s.start(); return s;
}
const make = (type, set) => { const n = ctx["create" + type](); for (const k in set) n[k]?.setValueAtTime ? n[k].value = set[k] : n[k] = set[k]; return n; };

function build() {
  ctx = new (window.AudioContext || window.webkitAudioContext)();
  out = make("Gain", { gain: 0 }); const limit = make("DynamicsCompressor", { threshold: -14, ratio: 8 }); out.connect(limit).connect(ctx.destination);
  white = noise(false); const brown = noise(true);

  // Dust: hiss through a band that opens with speed, broken up by a slow rumble so it sounds gritty.
  dustGain = make("Gain", { gain: 0 }); dustTone = make("BiquadFilter", { type: "bandpass", frequency: 2200, Q: .8 }); dustPan = make("StereoPanner", {});
  const grit = make("Gain", { gain: .55 }), slow = make("BiquadFilter", { type: "lowpass", frequency: 38 }), depth = make("Gain", { gain: 9 });
  brown.connect(slow).connect(depth).connect(grit.gain); white.connect(dustTone).connect(grit).connect(dustGain).connect(dustPan).connect(out);

  // Fan: a stream of air plus the faint note of the blades passing.
  fanGain = make("Gain", { gain: 0 }); fanTone = make("BiquadFilter", { type: "lowpass", frequency: 300, Q: .4 }); brown.connect(fanTone).connect(fanGain).connect(out);
  const air = make("BiquadFilter", { type: "bandpass", frequency: 1500, Q: .5 }), airGain = make("Gain", { gain: .05 }); white.connect(air).connect(airGain).connect(fanGain);
  humGain = make("Gain", { gain: 0 }); hum = make("Oscillator", { type: "triangle", frequency: 40 }); hum2 = make("Oscillator", { type: "sine", frequency: 81 });
  hum.connect(humGain); hum2.connect(humGain); humGain.connect(out); hum.start(); hum2.start();
}

const heard = () => !!ctx && ctx.state === "running" && !muted && !document.hidden;
const level = () => out && out.gain.setTargetAtTime(muted || document.hidden || document.querySelector("dialog[open]") ? 0 : .8, ctx.currentTime, .12);
async function wake() { if (!ctx) build(); if (ctx.state !== "running") await ctx.resume(); level(); draw(); }

const button = document.createElement("button"); button.id = "sound"; button.type = "button"; button.setAttribute("role", "switch"); button.setAttribute("aria-label", "Sound");
button.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9z"/><path class="waves" d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/><path class="cut" d="m17 9.500 5 5m0-5-5 5"/></svg><span></span>';
const draw = () => { const on = heard(); button.lastChild.textContent = on ? "Sound on" : "Sound off"; button.setAttribute("aria-checked", on); };
button.addEventListener("click", () => {
  muted = heard(); try { localStorage.setItem(KEY, muted ? "off" : "on"); } catch {}
  if (muted) { level(); draw(); } else wake();
});
// The first click or tap anywhere also starts the sound, unless it was switched off before.
const first = e => { if (e.target.closest?.("#sound")) return; if (muted || heard()) return; wake(); };
for (const t of ["pointerup", "keydown"]) addEventListener(t, first);
document.addEventListener("visibilitychange", () => { if (ctx) { level(); draw(); } });

function tap(freq, loud, len) {
  if (!heard()) return; const t = ctx.currentTime, g = make("Gain", { gain: 0 }), f = make("BiquadFilter", { type: "bandpass", frequency: freq, Q: 1.6 });
  white.connect(f).connect(g).connect(out); g.gain.setValueAtTime(loud, t); g.gain.exponentialRampToValueAtTime(.001, t + len * 4); setTimeout(() => { white.disconnect(f); g.disconnect(); }, 600);
}
function thump(from, to, loud, len) {
  if (!heard()) return; const t = ctx.currentTime, o = make("Oscillator", { type: "sine", frequency: from }), g = make("Gain", { gain: 0 });
  o.connect(g).connect(out); o.frequency.setValueAtTime(from, t); o.frequency.exponentialRampToValueAtTime(to, t + len); g.gain.setValueAtTime(loud, t); g.gain.exponentialRampToValueAtTime(.001, t + len * 1.6); o.start(t); o.stop(t + len * 2);
}

export const sound = {
  attach(bar) { bar.append(button); draw(); const d = document.querySelector("dialog"); if (d) new MutationObserver(() => ctx && level()).observe(d, { attributes: true, attributeFilter: ["open"] }); },
  // speed: how far the hand moved, x: where, 0 to 1
  wipe(speed, x) {
    if (!heard()) return; const t = ctx.currentTime, s = clamp(speed / 26, 0, 1), g = dustGain.gain;
    g.cancelScheduledValues(t); g.setTargetAtTime(.12 + s * .5, t, .018); g.setTargetAtTime(0, t + .07, .075);
    dustTone.frequency.setTargetAtTime(1500 + s * 2600, t, .03); dustPan.pan.setTargetAtTime(clamp(x * 1.2 - .5, -.7, .7), t, .03);
  },
  // The last of the dust flies off in one long breath.
  burst() {
    if (!heard()) return; const t = ctx.currentTime, g = make("Gain", { gain: 0 }), f = make("BiquadFilter", { type: "bandpass", frequency: 500, Q: .6 });
    white.connect(f).connect(g).connect(out); g.gain.setTargetAtTime(.5, t, .05); g.gain.setTargetAtTime(0, t + .25, .38);
    f.frequency.setTargetAtTime(3400, t, .16); f.frequency.setTargetAtTime(700, t + .35, .5); setTimeout(() => { white.disconnect(f); g.disconnect(); }, 3000);
  },
  // Metal on metal, then the weight of the card landing.
  clunk() { tap(900, .5, .05); setTimeout(() => tap(2600, .25, .03), 70); thump(120, 45, .7, .22); },
  click(on) { tap(on ? 2400 : 1700, .35, .018); setTimeout(() => tap(on ? 3300 : 1200, .2, .014), 45); },
  // speed: 0 to 17 as drawn, near: 1 at the top of the page and 0 once scrolled past
  fan(speed, near) {
    if (!ctx) return; const t = ctx.currentTime, s = clamp(speed / 17, 0, 1);
    if (s > .97) fanSince ||= t; else fanSince = 0;
    const calm = fanSince && t - fanSince > 2.5 ? .4 : 1, v = s * near * calm;      // a roar when it starts, then it settles
    fanGain.gain.setTargetAtTime(v * .85, t, calm < 1 ? .9 : .12); fanTone.frequency.setTargetAtTime(180 + s * 900, t, .12);
    humGain.gain.setTargetAtTime(v * .05, t, calm < 1 ? .9 : .12); hum.frequency.setTargetAtTime(38 + s * 190, t, .1); hum2.frequency.setTargetAtTime(77 + s * 383, t, .1);
  }
};
