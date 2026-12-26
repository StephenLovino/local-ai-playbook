import "./worth.js";
const $ = id => document.getElementById(id), root = document.documentElement;
const calm = root.classList.contains("flat"), gsap = window.gsap; gsap.registerPlugin(window.ScrollTrigger);

// Speeds come from the measured table in qwen4-local-setup.
const CARDS = [
  { img: "laptop", title: "A laptop can still chat",
    text: "With 16 GB of RAM or more, a local AI runs on the processor. It's slow, but private and free to try.",
    can: { Chat: "Yes, about 8–15 tokens a second (estimate)", Code: "Too slow for big projects", Voice: "Not tested", Video: "Use Google Flow" } },
  { img: "gtx-1660-ti", title: "Good for everyday chat",
    text: "This is a GTX 1660 Ti. Most of the model sits in your PC's memory, so have at least 16 GB of RAM.",
    can: { Chat: "Yes, about 8–30 tokens a second (estimate)", Code: "Small scripts, with patience", Voice: "Probably too small", Video: "Use Google Flow" } },
  { img: "rtx-3070", title: "A solid chat machine",
    text: "Cards like this RTX 3070 or an RTX 4060, with 32 GB of RAM.",
    can: { Chat: "Yes, about 30 tokens a second (measured)", Code: "Small jobs. Big projects load slowly", Voice: "Should fit, not tested", Video: "Not tested. Google Flow works" } },
  { img: "rtx-3060", title: "Fast enough to code with",
    text: "Cards like this RTX 3060 12 GB or an RTX 4070, with 32 GB of RAM.",
    can: { Chat: "Yes, about 70 tokens a second (simulated on a larger card)", Code: "Yes, everyday work", Voice: "Should fit, not tested", Video: "Not tested. Google Flow works" } },
  { img: "rtx-5060-ti", title: "This one does it all",
    text: "Cards like this RTX 5060 Ti 16 GB or an RTX 4080. It's what I use and test on.",
    can: { Chat: "Yes, about 130–150 tokens a second (measured)", Code: "Yes, up to about 240 tokens a second (measured)", Voice: "Yes, tested", Video: "Yes, tested. A 3-second shot takes about 5 minutes" } },
  { img: "rtx-3090", title: "You have room to spare",
    text: "Cards like this RTX 3090 or an RTX 4090. They fit larger, more precise models.",
    can: { Chat: "Yes, 300 or more tokens a second (reported by others)", Code: "Yes", Voice: "Should work, not tested", Video: "Should work, not tested" } },
];

let picked = 4;
function facts(c) {
  $("r-title").textContent = c.title; $("r-text").textContent = c.text;
  $("r-can").replaceChildren(...Object.entries(c.can).map(([k, v]) => { const li = document.createElement("li"), b = document.createElement("b"), s = document.createElement("span"); b.textContent = k; s.textContent = v; li.append(b, s); return li; }));
}
document.querySelector(".sizes").addEventListener("change", e => {
  const up = +e.target.value > picked ? 1 : -1, c = CARDS[picked = +e.target.value], old = document.querySelector(".show img:last-child"); facts(c);
  const img = new Image(); img.alt = ""; img.src = `img/${c.img}.webp`;
  img.decode().catch(() => {}).then(() => {
    if (CARDS[picked] !== c) return;
    const box = document.querySelector(".show"); [...box.children].forEach(x => x !== old && x.remove()); box.append(img);
    if (calm) return old.remove();
    gsap.to(old, { yPercent: -70 * up, rotationX: 50 * up, rotation: -8 * up, autoAlpha: 0, duration: .5, ease: "power2.in", overwrite: true, onComplete: () => old.remove() });
    gsap.fromTo(img, { yPercent: 80 * up, rotationX: -55 * up, rotation: 10 * up, scale: .8, autoAlpha: 0 }, { yPercent: 0, rotationX: 0, rotation: 0, scale: 1, autoAlpha: 1, duration: 1, delay: .22, ease: "expo.out" });
    gsap.from("#r-can li", { x: 40, autoAlpha: 0, stagger: .05, duration: .6, ease: "power3.out" });
  });
});
facts(CARDS[picked]);

let layer = 1;
function scene(k) {
  const box = document.querySelector(".scene"), old = box.querySelector(".now"), img = box.querySelector(`[data-k=${k}]`); if (old === img) return;
  img.loading = "eager"; old.classList.remove("now"); img.classList.add("now"); if (calm) return;
  gsap.killTweensOf([old, img]); gsap.set(old, { visibility: "visible" });
  gsap.fromTo(img, { zIndex: ++layer, clipPath: "inset(100% 0 0 0)", scale: 1.25 }, { clipPath: "inset(0% 0 0 0)", scale: 1, duration: 1, ease: "expo.inOut", onComplete: () => old.classList.contains("now") || gsap.set(old, { clearProps: "all" }) });
  gsap.to(old, { yPercent: -18, duration: 1, ease: "expo.inOut" }); gsap.set(img, { yPercent: 0 });
}
const tabs = [...document.querySelectorAll("[role=tab]")];
function open(t, focus) {
  scene(t.id.slice(2));
  tabs.forEach(x => { const on = x === t; x.setAttribute("aria-selected", on); x.tabIndex = on ? 0 : -1; $(x.getAttribute("aria-controls")).hidden = !on; });
  if (focus) t.focus();
}
tabs.forEach((t, i) => {
  t.addEventListener("click", () => { open(t); history.replaceState(null, "", "#" + t.id.slice(2)); });
  t.addEventListener("keydown", e => {
    const to = { ArrowDown: i + 1, ArrowUp: i - 1, ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
    if (to !== undefined) { e.preventDefault(); open(tabs[(to + tabs.length) % tabs.length], true); }
  });
});
function fromLink() { const t = $("t-" + location.hash.slice(1)); if (t) { open(t); $("do").scrollIntoView(); } }     // so other pages can link to #video, #image, #voice, #code
addEventListener("hashchange", fromLink); fromLink();

document.querySelectorAll(".copy").forEach(b => b.addEventListener("click", async () => {
  const q = b.parentNode.querySelector("blockquote");
  try { await navigator.clipboard.writeText(q.textContent); b.textContent = "Copied"; }
  catch { getSelection().selectAllChildren(q); b.textContent = "Selected, now copy it"; }
  setTimeout(() => b.textContent = "Copy prompt", 2200);
}));

// The smart plug: switch the home PC on and off. Messages only travel while the picture is on screen.
const rig = $("my-setup"), plug = $("plug");
const power = on => {
  rig.classList.toggle("on", on); plug.setAttribute("aria-checked", on);
  $("plug-say").textContent = on ? "The PC is on. Your laptop sends the question, and the PC does the work." : "The PC is off, so nothing answers. Turn the plug on to wake it.";
};
plug.addEventListener("click", () => power(!rig.classList.contains("on")));
if (!calm) new IntersectionObserver(([e]) => rig.classList.toggle("live", e.isIntersecting)).observe(rig.querySelector(".map"));

// Every "get started" link opens the window. Without JavaScript they go to the setup section.
const setup = $("setup"), openSetup = () => { if (!setup.open) { setup.showModal(); setup.scrollTop = 0; } };
document.addEventListener("click", e => {
  const a = e.target.closest('a[href="#start"],a[data-setup]');
  if (a && !(e.metaKey || e.ctrlKey || e.shiftKey)) { e.preventDefault(); openSetup(); }
});
setup.addEventListener("click", e => { if (e.target === setup || e.target.closest(".x")) setup.close(); });
setup.addEventListener("close", () => { setup.querySelector(".said").textContent = ""; if (location.hash === "#setup") history.replaceState(null, "", location.pathname + location.search); });
$("setup-copy").addEventListener("click", async () => {
  const q = $("setup-q"), say = t => setup.querySelector(".said").textContent = t;
  try { await navigator.clipboard.writeText(q.textContent); say("Copied. Now paste it into your AI."); }
  catch { getSelection().selectAllChildren(q); say("Selected. Copy it, then paste it into your AI."); }
});
const setupLink = () => { if (location.hash === "#setup") openSetup(); };      // so a shared link can open it
addEventListener("hashchange", setupLink); setupLink();

// Nothing is loaded from YouTube until someone presses play.
document.querySelectorAll(".shorts [data-v]").forEach(a => a.addEventListener("click", e => {
  if (e.metaKey || e.ctrlKey || e.shiftKey || a.querySelector("iframe")) return;
  e.preventDefault();
  document.querySelectorAll(".shorts iframe").forEach(f => f.remove());
  const f = document.createElement("iframe");
  f.src = `https://www.youtube-nocookie.com/embed/${a.dataset.v}?autoplay=1&playsinline=1&rel=0`;
  f.title = a.textContent.trim(); f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.referrerPolicy = "strict-origin-when-cross-origin";
  a.querySelector("span").append(f);
}));

const shown = { year: 0 };
function sums() {
  const v = id => Math.max(0, parseFloat($(id).value) || 0), cur = $("cur").value;
  const money = (n, d) => cur + Math.abs(n).toLocaleString("en", { minimumFractionDigits: d, maximumFractionDigits: d });
  const el = v("watt") / 1000 * Math.min(24, v("hrs")) * 30.4 * v("kwh"), keep = v("sub") - el, put = () => { $("o-year").textContent = money(shown.year, 0); };
  $("o-text").textContent = `${keep >= 0 ? "saved a year" : "more a year than the subscription"}. Electricity would cost about ${money(el, 2)} a month.`;
  // The button promises only what the sum above it shows.
  const save = Math.round(keep * 12) > 0, k = $("keep"); k.href = save ? "#start" : "#do"; k.lastElementChild.textContent = save ? `Keep my ${money(keep * 12, 0)}` : "See what else it can do";
  if (calm) { shown.year = keep * 12; put(); } else gsap.to(shown, { year: keep * 12, duration: .9, ease: "power3.out", overwrite: true, onUpdate: put });
}
$("calc").addEventListener("input", sums); $("calc").addEventListener("submit", e => e.preventDefault()); sums();

if (!calm) {
  // The headline waits until the card has left the shelf.
  const intro = gsap.timeline({ paused: true }).from(".hero h1 b", { yPercent: 115, rotation: 3, transformOrigin: "0 100%", duration: 1.3, stagger: .1, ease: "expo.out" }).from(".hero aside", { autoAlpha: 0, duration: 1.2 }, .5);

  // The opening stays in place while you scroll through it. hero.js reads how far you are.
  const hero = document.querySelector(".hero"), run = window.ScrollTrigger.create({ trigger: hero, start: () => hero.offsetHeight > innerHeight + 1 ? "bottom bottom" : "top top", end: "+=200%", pin: true, invalidateOnRefresh: true });

  const [a, b, c] = document.querySelectorAll(".chip p");
  gsap.timeline({ defaults: { ease: "none" }, scrollTrigger: { trigger: ".chip", start: "top top", end: "+=260%", pin: true, scrub: .8 } })
    .fromTo(".chip .far", { scale: .72, rotation: -14 }, { scale: 3.4, rotation: 6, duration: 6, ease: "power2.in" }, 0)
    .to(a, { autoAlpha: 0, y: -60, duration: .6 }, 1.9).fromTo(b, { autoAlpha: 0, y: 60 }, { autoAlpha: 1, y: 0, duration: .6 }, 2.5)
    .fromTo(".chip .close", { autoAlpha: 0, scale: 1.05 }, { autoAlpha: 1, duration: 1.6 }, 4).to(".chip .close", { scale: 1.75, rotation: 4, duration: 5, ease: "power1.in" }, 4)
    .to(b, { autoAlpha: 0, y: -60, duration: .6 }, 5.2).fromTo(c, { autoAlpha: 0, y: 60 }, { autoAlpha: 1, y: 0, duration: .6 }, 5.8).to({}, { duration: .4 });

  gsap.from(".show", { xPercent: 45, rotation: 7, ease: "none", scrollTrigger: { trigger: ".pick", start: "top bottom", end: "top 5%", scrub: .8 } });
  gsap.fromTo(".start img", { yPercent: -9 }, { yPercent: 9, ease: "none", scrollTrigger: { trigger: ".start", scrub: true } });
  gsap.fromTo(".nologo .bar", { strokeDasharray: "1 1", strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: .55, ease: "power4.in", scrollTrigger: { trigger: ".nologo", start: "top 55%", toggleActions: "play none none reverse" } });
  gsap.utils.toArray(".dash>*").forEach(c => gsap.from(c, { rotationX: -32, y: 30, transformOrigin: "50% 0%", ease: "none", scrollTrigger: { trigger: c, start: "top bottom", end: "top 45%", scrub: .6 } }));
  // Each price swells as you reach it.
  gsap.utils.toArray(".story li:not(.own) b").forEach(b => gsap.from(b, { scale: .45, ease: "none", scrollTrigger: { trigger: b.parentNode, start: "top 95%", end: "top 50%", scrub: .6 } }));
  gsap.utils.toArray(".open img, .story li img, .two figure img").forEach(i => gsap.fromTo(i, { yPercent: -6 }, { yPercent: 6, ease: "none", scrollTrigger: { trigger: i.parentNode, scrub: true } }));
  gsap.from(".notes img", { rotation: 14, xPercent: 70, stagger: .15, ease: "none", scrollTrigger: { trigger: ".notes", start: "top bottom", end: "bottom bottom", scrub: .5 } });
  // The cloud copy crosses the line as you scroll; the local one never moves.
  gsap.from(".lane.out i", { x: () => -innerWidth * .5, ease: "none", scrollTrigger: { trigger: ".lanes", start: "top 85%", end: "top 35%", scrub: .6, invalidateOnRefresh: true } });
  if (innerWidth > 820) gsap.from(".shorts li", { y: i => 70 + i * 70, ease: "none", scrollTrigger: { trigger: ".shorts ul", start: "top bottom", end: "top 25%", scrub: .8 } });
  if (innerWidth > 820) gsap.from(".strip li", { y: i => i % 2 ? 130 : -70, ease: "none", scrollTrigger: { trigger: ".strip", start: "top bottom", end: "top 35%", scrub: .8 } });
  gsap.from(".bar", { scaleX: 0, transformOrigin: "0 50%", ease: "none", scrollTrigger: { trigger: ".bar", start: "top bottom", end: "top 60%", scrub: .6 } });
  gsap.fromTo(".waste img", { yPercent: -10 }, { yPercent: 10, ease: "none", scrollTrigger: { trigger: ".waste", scrub: true } });
  const n = { v: 0 }; gsap.to(n, { v: 62, ease: "none", onUpdate: () => { $("tonnes").textContent = Math.round(n.v); }, scrollTrigger: { trigger: ".waste", start: "top 70%", end: "top 5%", scrub: .5 } });
  gsap.from(".follow img", { xPercent: 45, rotation: 14, ease: "none", scrollTrigger: { trigger: ".follow", start: "top bottom", end: "bottom bottom", scrub: .5 } });
  gsap.from("footer .mark i", { xPercent: 30, ease: "none", scrollTrigger: { trigger: "footer", start: "top bottom", end: "bottom bottom", scrub: .8 } });

  import("./hero.js").then(h => h.start(intro, run)).catch(e => { console.warn("The 3D card could not start, so the plain version is shown.", e); plain(hero, run, intro); });
  document.fonts.ready.then(() => ScrollTrigger.refresh()); addEventListener("load", () => { ScrollTrigger.refresh(); if (location.hash.length > 1) (document.getElementById(location.hash.slice(1)) || ($("t" + location.hash.replace("#", "-")) && $("do")))?.scrollIntoView(); });
}

// The recipe opens after a follow. A static page can't check that, so it takes your word for it.
const free = $("freebies"), unlocked = () => { try { return localStorage.getItem("recipe") === "yes"; } catch { return false; } };
const unlock = jump => { free.classList.remove("locked"); try { localStorage.setItem("recipe", "yes"); } catch {} if (jump) free.querySelector(".prompt").focus({ preventScroll: true }); };
if (!unlocked()) free.classList.add("locked");
$("follow-get").addEventListener("click", () => setTimeout(unlock, 300, true)); $("already").addEventListener("click", () => unlock(true));
setup.querySelector(".own-risk a").addEventListener("click", () => setup.close());

// Without a graphics chip there is no 3D: a photo of the card, with the same button, scroll and chat.
async function plain(hero, run, intro) {
  const [{ play, stop, guide }, { sound }] = await Promise.all([import("./demo.js"), import("./sound.js")]), plugin = $("plugin"), walk = guide(run); let on = false, rest = 0;
  document.querySelector(".shelf").remove(); $("stage").remove(); document.querySelector(".still").loading = "eager"; hero.classList.add("ready", "clean", "plain"); intro.play(); plugin.hidden = false; sound.attach(hero.querySelector(".top"));
  const go = () => { if (on) return; on = true; plugin.hidden = true; hero.classList.add("docked"); sound.clunk(); play(() => {}); };
  plugin.addEventListener("click", go); $("again").addEventListener("click", () => { stop(); on = false; rest = Date.now() + 1200; plugin.hidden = false; hero.classList.remove("docked"); });
  setInterval(() => { if (!on && run.progress > .2 && scrollY < run.end && Date.now() > rest) go(); walk(on); }, 200);
}
