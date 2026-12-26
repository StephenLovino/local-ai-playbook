// The chat in the opening: a cloud plan runs out mid-answer, then a switch hands the work to the card at home.
// It is a drawing of a chat app, not the real one: nothing is sent anywhere.
import { sound } from "./sound.js";
const $ = id => document.getElementById(id), wait = ms => new Promise(r => setTimeout(r, ms));
const box = $("demo"), talk = $("talk"), limit = $("limit"), flip = $("local"), end = $("demo-end");
const ASK = "Give my app a dark mode", HALF = "Sure. I'll start with the colours, then add the", REST = "Picking up where it stopped. Here's your dark mode:", CODE = "body {\n  background: #160409;\n  color: #fff;\n}";
const JOKES = ["So, we wait.", "Maybe water the plants?", "Five hours. That's a decent nap.", "Your card is right there, you know."];
let run = 0, left = 5 * 3600 - 1, done = false, onLocal = () => {}, joke = 0, clock;

const line = who => { const p = document.createElement("p"); p.className = who; talk.append(p); return p; };
async function type(p, text, ms, id) { for (const w of text.split(/(?<=\s)/)) { if (id !== run) return; p.append(w); talk.scrollTop = 9999; await wait(ms); } }
const time = () => { $("reset").textContent = [left / 3600, left / 60 % 60, left % 60].map(n => String(Math.floor(n)).padStart(2, "0")).join(":").replace(/^0/, ""); };
function tick(on) { clearInterval(clock); if (on) { let n = 0; clock = setInterval(() => { left--; time(); if (++n % 4 === 0) $("joke").textContent = JOKES[++joke % JOKES.length]; }, 1000); } }

export async function play(local) {
  onLocal = local; const id = ++run; done = false; joke = 0; left = 5 * 3600 - 1; tick(false);
  talk.textContent = ""; limit.hidden = end.hidden = true; box.classList.remove("own", "night"); flip.setAttribute("aria-checked", "false"); flip.disabled = true; $("who").textContent = "Claude"; $("joke").textContent = JOKES[0]; box.hidden = false;
  await wait(900); if (id !== run) return; await type(line("me"), ASK, 90, id);
  await wait(600); if (id !== run) return; await type(line("ai"), HALF, 80, id);
  await wait(500); if (id !== run) return; time(); limit.hidden = false; flip.disabled = false; tick(true); talk.scrollTop = 9999;
}
async function toLocal() {
  const id = ++run; tick(false); limit.hidden = true; box.classList.add("own"); $("who").textContent = "Qwen4, on your card"; onLocal(true);
  if (done) { end.hidden = false; return; }
  await wait(700); if (id !== run) return; const p = line("ai"); await type(p, REST, 34, id); if (id !== run) return;
  const c = document.createElement("pre"); talk.append(c); await type(c, CODE, 60, id); if (id !== run) return;
  await wait(250); if (id !== run) return; box.classList.add("night"); await wait(700); if (id !== run) return;
  await type(line("ai"), "Done. There's no reset to wait for, because this runs on your own card.", 34, id); if (id !== run) return;
  done = true; end.hidden = false; talk.scrollTop = 9999;
}
function toCloud() {
  ++run; box.classList.remove("own", "night"); $("who").textContent = "Claude"; onLocal(false); end.hidden = true;
  if (!done) { const p = talk.querySelectorAll(".ai,pre"); p.forEach((x, i) => i && x.remove()); }
  $("joke").textContent = "Still resetting. Missed me?"; time(); limit.hidden = false; tick(true);
}
flip.addEventListener("click", () => { const on = flip.getAttribute("aria-checked") !== "true"; flip.setAttribute("aria-checked", on); sound.click(on); on ? toLocal() : toCloud(); });
export function stop() { ++run; tick(false); box.hidden = true; }
