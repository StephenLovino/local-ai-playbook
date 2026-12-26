// The opening: a real photo of an RTX 3060 as a 3D object under a layer of dust that visitors wipe off.
import * as THREE from "./vendor/three.module.min.js";
import { sound } from "./sound.js";
import { play, stop, guide } from "./demo.js";

const hero = document.querySelector(".hero"), canvas = document.getElementById("stage"), hint = document.getElementById("hint"), plugin = document.getElementById("plugin"), shelf = document.querySelector(".shelf");
const W = 6, H = W * 1076 / 2400, FAN = [1855 / 2400, 1 - 376 / 1076], RING = 288 / 2400;       // the fan, measured in the photo
const small = matchMedia("(max-width:820px)"), clamp = THREE.MathUtils.clamp, lerp = THREE.MathUtils.lerp;

// The motherboard photo, scaled so its long slot is exactly as wide as the card's gold contacts. All measured in the two photos.
const PX = W / 2400, S = PX * 670 / 565, GOLD = .5 - 885 / 1076, SLOT = [795, 1138], CROP = [390, 60, 2110, 1680];

// Slower devices start with fewer pixels, and any device that can't keep up gets fewer as it goes.
const weak = (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4 || !!navigator.connection?.saveData;

export async function start(intro, run) {
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: !weak, powerPreference: "high-performance", failIfMajorPerformanceCaveat: true });      // no graphics chip at all: page.js shows the plain version
  const gl = renderer.getContext(), info = gl.getExtension("WEBGL_debug_renderer_info"), chip = info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : "";
  if (/swiftshader|llvmpipe|softpipe|software|basic render/i.test(chip)) { renderer.dispose(); throw new Error("No graphics chip to draw with"); }
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(32, 1, .1, 60), card = new THREE.Group(), pose = new THREE.Group();
  camera.position.z = 12; pose.add(card); scene.add(pose);

  const load = f => new THREE.TextureLoader().loadAsync(f), sz = small.matches ? "-small" : "";
  const [photo, boardPhoto] = await Promise.all([load(`img/rtx-3060${sz}.webp`), load(`img/board${sz}.webp`), shelf.querySelector("img").decode().catch(() => {})]);
  boardPhoto.colorSpace = THREE.NoColorSpace; boardPhoto.anisotropy = 8;
  photo.colorSpace = THREE.NoColorSpace; photo.anisotropy = 8;

  // What is still dusty: white. Wiping paints black into it.
  const mask = document.createElement("canvas"); mask.width = 384; mask.height = 172;
  const pen = mask.getContext("2d", { willReadFrequently: true }); pen.fillStyle = "#fff"; pen.fillRect(0, 0, mask.width, mask.height);
  const dust = new THREE.CanvasTexture(mask); dust.colorSpace = THREE.NoColorSpace;

  const u = { photo: { value: photo }, dust: { value: dust }, light: { value: new THREE.Vector2(.3, .9) }, turn: { value: 0 }, speed: { value: 0 }, gone: { value: 0 } };
  const front = new THREE.Mesh(new THREE.PlaneGeometry(W, H), new THREE.ShaderMaterial({
    uniforms: u, transparent: true,
    vertexShader: "varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
    fragmentShader: `
      varying vec2 v; uniform sampler2D photo,dust; uniform vec2 light; uniform float turn,speed,gone;
      const vec2 A=vec2(1.,${(1076 / 2400).toFixed(4)}), F=vec2(${FAN[0].toFixed(4)},${FAN[1].toFixed(4)});
      float h(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
      float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
      float fbm(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*n(p);p=mat2(1.6,1.2,-1.2,1.6)*p;a*=.5;}return s;}
      vec3 spin(vec2 q,float a){float c=cos(a),s=sin(a);return texture2D(photo,F+(mat2(c,s,-s,c)*q)/A).rgb;}
      void main(){
        vec4 t=texture2D(photo,v); if(t.a<.02)discard; vec3 c=t.rgb;
        vec2 q=(v-F)*A; float r=length(q), ring=1.-smoothstep(${(RING - .003).toFixed(4)},${RING.toFixed(4)},r);
        if(ring>0.&&(speed>.001||abs(turn)>.001)){vec3 b=vec3(0.);for(int i=0;i<9;i++)b+=spin(q,turn+speed*.011*float(i));c=mix(c,b/9.,ring);}
        float l=exp(-dot((v-light)*A,(v-light)*A)*9.);
        c=pow(c,vec3(.92))*(.9+.42*l)+vec3(1.,.72,.62)*l*l*.04;
        if(gone<.999){                                                                     // the dust is the costly part: skip it once it is gone
        float cloud=fbm(v*A*5.), fine=fbm(v*A*190.), speck=h(floor(v*A*900.)), lum=dot(t.rgb,vec3(.33)), hair=smoothstep(.80,.86,fbm(vec2(v.x*30.+cloud*9.,v.y*7.)*1.4));
        float left=texture2D(dust,v).r-gone*(1.25+.5*cloud);
        float k=smoothstep(.12,.62,left+(cloud-.5)*.55+(fine-.5)*.3);
        vec3 d=mix(vec3(.50,.455,.42),vec3(.86,.81,.76),fine*.8+speck*.16+cloud*.12)*(.62+.5*l+.55*lum+.12*v.y)+hair*.1;
        c=mix(c,d,k*clamp(.66+.24*cloud+.12*v.y,0.,.93));
        c+=vec3(.12,.10,.09)*k*(1.-k)*2.;                                                   // a small ridge where the cloth stopped
        }
        gl_FragColor=vec4(c,t.a);
      }` }));
  card.add(front);
  // Its thickness: the outline of the photo, repeated behind it.
  for (let i = 1; i <= 22; i++) {
    const m = new THREE.Mesh(front.geometry, new THREE.MeshBasicMaterial({ map: photo, alphaTest: .6, color: new THREE.Color().setScalar(i > 20 ? .5 : .13) }));
    m.position.z = -i * .024; m.renderOrder = -i; card.add(m);
  }
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(W * 1.5, H * 2.3), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { fade: { value: 1 } },
    vertexShader: "varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
    fragmentShader: "varying vec2 v;uniform float fade;void main(){vec2 q=abs(v-.5)*2.;float d=1.-smoothstep(.1,1.,length(pow(q,vec2(1.6))));float n=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453);gl_FragColor=vec4(.10,0.,.03,(d*d*.85+(n-.5)*.02*step(.01,d))*fade);}" }));
  shadow.position.set(.15, -.5, -1.4); shadow.renderOrder = -50; pose.add(shadow);

  // The motherboard lies flat, and the card stands in its slot.
  const board = new THREE.Group(), bw = (CROP[2] - CROP[0]) * S, bh = (CROP[3] - CROP[1]) * S, floor = GOLD * H, left = (535 / 2400 - .5) * W;
  const glow = { value: 0 }, flat = new THREE.Mesh(new THREE.PlaneGeometry(bw, bh), new THREE.ShaderMaterial({ uniforms: { photo: { value: boardPhoto }, glow },
    vertexShader: "varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
    fragmentShader: `varying vec2 v;uniform sampler2D photo;uniform float glow;void main(){vec4 t=texture2D(photo,v);if(t.a<.5)discard;
      float y=${(1 - (SLOT[1] - CROP[1]) / (CROP[3] - CROP[1])).toFixed(4)},shade=smoothstep(0.,.34,abs(v.y-y-.09));
      vec3 c=t.rgb*(.42+.5*shade);c+=vec3(1.,.56,.16)*glow*.42*exp(-abs(v.y-y)*9.);gl_FragColor=vec4(c,1.);}` }));
  flat.rotation.x = -Math.PI / 2; flat.position.set(left - (SLOT[0] - (CROP[0] + CROP[2]) / 2) * S, 0, -(SLOT[1] - (CROP[1] + CROP[3]) / 2) * S); board.add(flat);
  const wall = new THREE.Mesh(new THREE.BoxGeometry(640 * S, .13, .05), new THREE.MeshBasicMaterial({ color: 0x55525a })); wall.position.set(left + 305 * S, .065, .045); board.add(wall);
  const rim = new THREE.Mesh(new THREE.BoxGeometry(640 * S, .012, .05), new THREE.MeshBasicMaterial({ color: 0xb9b5bf })); rim.position.set(wall.position.x, .134, .045); board.add(rim);
  board.visible = false; board.traverse(m => { m.renderOrder = -100; }); card.add(board);

  // Dust in the air: some always drifts, the rest is thrown up by wiping.
  const N = weak ? 400 : small.matches ? 700 : 1500, DRIFT = 90, pos = new Float32Array(N * 3), vel = new Float32Array(N * 3), look = new Float32Array(N * 2), life = new Float32Array(N); let next = DRIFT;
  const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.BufferAttribute(pos, 3)); geo.setAttribute("look", new THREE.BufferAttribute(look, 2));
  const rnd = s => (Math.random() - .5) * s;
  for (let i = 0; i < DRIFT; i++) { pos.set([rnd(13), rnd(8), rnd(6) + 1], i * 3); vel.set([rnd(.12), rnd(.08), 0], i * 3); look.set([.35 * Math.random() + .1, Math.random() * 1.3 + .5], i * 2); life[i] = 1; }
  const px = { value: 1 }, air = new THREE.Points(geo, new THREE.ShaderMaterial({
    uniforms: { px }, transparent: true, depthWrite: false,
    vertexShader: "attribute vec2 look;varying float a;uniform float px;void main(){a=look.x;vec4 m=modelViewMatrix*vec4(position,1.);gl_PointSize=look.y*px*34./-m.z;gl_Position=projectionMatrix*m;}",
    fragmentShader: "varying float a;void main(){float d=length(gl_PointCoord-.5);gl_FragColor=vec4(.86,.78,.72,a*smoothstep(.5,.08,d));}" }));
  air.frustumCulled = false; scene.add(air);
  function puff(uv, dx, dy, count, force) {
    for (let k = 0; k < count; k++) {
      const p = card.localToWorld(new THREE.Vector3((uv.x - .5) * W + rnd(.5), (uv.y - .5) * H + rnd(.5), .08)), i = next;
      next = next + 1 < N ? next + 1 : DRIFT; pos.set([p.x, p.y, p.z], i * 3);
      vel.set([dx * force + rnd(1.1), dy * force + rnd(1.1) + .35, Math.random() * 2.2], i * 3);
      look.set([.9, Math.random() ** 2 * 2.6 + .5], i * 2); life[i] = 1;
    }
  }

  let last = null, touched = false, done = false, wipedAt = 0, stage = 0, ready = 0;      // stage 0: on the shelf, 1: in front of you, 2: in the PC
  function wipe(uv) {
    const x = uv.x * mask.width, y = (1 - uv.y) * mask.height, from = last || [x, y], far = Math.hypot(x - from[0], y - from[1]), R = small.matches ? 40 : 30;
    for (let s = 0; s <= far; s += 7) {
      const a = far ? s / far : 0, cx = lerp(from[0], x, a), cy = lerp(from[1], y, a), g = pen.createRadialGradient(cx, cy, 0, cx, cy, R);
      g.addColorStop(0, "rgba(0,0,0,.6)"); g.addColorStop(.6, "rgba(0,0,0,.32)"); g.addColorStop(1, "rgba(0,0,0,0)"); pen.fillStyle = g; pen.fillRect(cx - R, cy - R, R * 2, R * 2);
    }
    if (far > 1 && touched) sound.wipe(far, uv.x);
    if (far > 1) puff(uv, (x - from[0]) / 384, (from[1] - y) / 384, Math.min(14, 2 + far * .5), 26);
    last = [x, y]; dust.needsUpdate = true;
    if (!done && performance.now() - wipedAt > 180) {
      wipedAt = performance.now(); const d = pen.getImageData(0, 0, mask.width, mask.height).data; let sum = 0; for (let i = 0; i < d.length; i += 64) sum += d[i];
      const clean = 1 - sum / (d.length / 64 * 255); gsap.to(u.speed, { value: clean * 2.5, duration: .8 }); if (clean > .52) finish();
    }
  }
  function finish() {
    if (done || stage < 1) return; done = true; ready = performance.now() + 1500; demo?.kill(); hint.textContent = "Good as new."; hero.classList.add("clean"); plugin.hidden = false; gsap.fromTo(plugin, { y: 30, autoAlpha: 0, scale: .9, transition: "none" }, { y: 0, autoAlpha: 1, scale: 1, duration: .7, ease: "back.out(1.8)", delay: .6, clearProps: "all" });
    sound.burst();
    for (let k = 0; k < 24; k++) puff({ x: Math.random(), y: Math.random() }, rnd(.5), rnd(.3), small.matches ? 12 : 26, 7);
    gsap.to(u.gone, { value: 1, duration: 1.5, ease: "power2.out" }); gsap.to(u.speed, { value: 17, duration: 3.2, ease: "power2.in" });
    gsap.fromTo(card.rotation, { z: 0 }, { z: .025, duration: .12, yoyo: true, repeat: 3, ease: "sine.inOut" });
  }

  // The card goes into the board, the headline makes room, and the chat starts.
  let docking; const walk = guide(run), dock = { p: 0, gap: 3.4 }, intoPC = () => {
    if (stage !== 1 || !done) return; stage = 2; board.visible = true; plugin.hidden = true; hero.classList.add("docked");
    docking = gsap.timeline()
      .to(".hero h1, .hero aside", { autoAlpha: 0, y: -30, duration: .5, ease: "power2.in" }, 0)
      .to(dock, { p: 1, duration: 1.5, ease: "expo.inOut" }, .1).to(shadow.material.uniforms.fade, { value: 0, duration: .8 }, .1)
      .to(dock, { gap: .55, duration: 1.5, ease: "expo.out" }, .5)
      .to(dock, { gap: 0, duration: .3, ease: "power4.in" }, 2.1)
      .add(() => { sound.clunk(); for (let k = 0; k < 5; k++) puff({ x: .25 + Math.random() * .3, y: .16 }, rnd(1), .3, 5, 4); }, 2.4)
      .fromTo(card.position, { z: 0 }, { z: .06, duration: .07, yoyo: true, repeat: 3 }, 2.4)
      .to(glow, { value: 1, duration: .25 }, 2.7)
      .add(() => { play(own => { gsap.to(glow, { value: own ? 2.2 : 1, duration: .6 }); gsap.to(u.speed, { value: own ? 17 : 5, duration: 1.6 }); }); gsap.from("#demo", { x: small.matches ? 0 : 90, y: small.matches ? 90 : 0, autoAlpha: 0, duration: .9, ease: "expo.out" }); gsap.to(u.speed, { value: 5, duration: 2 }); }, 3);
  };
  const again = () => {
    stop(); hero.classList.remove("docked"); stage = 1; ready = performance.now() + 2600; plugin.hidden = false; gsap.set(plugin, { clearProps: "all" });
    gsap.to(glow, { value: 0, duration: .3 }); gsap.to(dock, { gap: 3.4, duration: .9, ease: "power3.in", onComplete: () => { if (stage === 1) board.visible = false; } }); gsap.to(dock, { p: 0, duration: 1.2, ease: "expo.inOut", delay: .3 });
    gsap.to(shadow.material.uniforms.fade, { value: 1, duration: .8, delay: .6 }); gsap.to(".hero h1, .hero aside", { autoAlpha: 1, y: 0, duration: .8, delay: .7 }); plugin.focus({ preventScroll: true });
  };
  plugin.addEventListener("click", intoPC); document.getElementById("again").addEventListener("click", again);
  hero.addEventListener("click", e => { if (!e.target.closest("a,button,.app") && ray.intersectObject(front)[0]) intoPC(); });

  const ray = new THREE.Raycaster(), mouse = new THREE.Vector2(), aim = new THREE.Vector2(); let box = { width: 1, height: 1 };
  hero.addEventListener("pointermove", e => {
    const b = canvas.getBoundingClientRect(); mouse.set((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2); aim.copy(mouse);
    ray.setFromCamera(mouse, camera); const hit = ray.intersectObject(front)[0];
    if (stage === 1 && hit) { if (!touched) { touched = true; demo?.kill(); last = null; } u.light.value.copy(hit.uv); if (!done) wipe(hit.uv); } else last = null;
  });
  hero.addEventListener("pointerleave", () => { last = null; });

  // Scrolling does every step as well: dust off, into the PC, then over to local AI.
  function follow() {
    const p = run.progress; if (p < .05 || scrollY > run.end + innerHeight * .35) return;
    if (stage === 0) present.timeScale(2);
    else if (!done) { if (p > .1) finish(); }
    else if (stage === 1) { if (p > .28 && performance.now() > ready) intoPC(); }
    else if (p > .5) docking.timeScale(1.6);                            // someone scrolling fast gets the short version
  }

  let home, pc, old, quality = 1; const out = { t: 0 };
  function size() {
    box = canvas.getBoundingClientRect(); renderer.setPixelRatio(Math.max(.6, Math.min(devicePixelRatio, weak ? 1.25 : small.matches ? 1.75 : 2) * quality)); renderer.setSize(box.width, box.height, false);
    camera.aspect = box.width / box.height; camera.updateProjectionMatrix(); px.value = renderer.getPixelRatio() * box.height / 620;
    const vh = 2 * camera.position.z * Math.tan(THREE.MathUtils.degToRad(16)), vw = vh * camera.aspect;
    const m = small.matches, k = m ? Math.min(vw * 1.12 / W, vh * (box.height < 620 ? .2 : .27) / H) : Math.min(vw * .66 / W, vh * .56 / H), at = (x, y, s) => ({ x, y, s });
    home = at(m ? W * k / 2 - vw * .46 : vw * .5 - W * k * .445, m ? -vh * (vw / vh > .62 ? .09 : .035) : -vh * .215, k);
    pc = m ? at(-vw * .01, vh * .24, Math.min(vw * .9 / W, vh * .36 / 3.4)) : at(-vw * .235, vh * .02, Math.min(vw * .43 / W, vh * .62 / 3.6));
    // Where the shelf's edge is on screen: the photo covers the header, so follow the same crop.
    const cover = Math.max(box.width / 1800, box.height / 1200) * vh / box.height, px0 = (m ? .6 : .56) * 1800, s = 640 * cover / W;
    old = at((px0 - 900) * cover, (600 - 812) * cover + H * s * .36, s);
  }
  new ResizeObserver(size).observe(canvas); size();

  // It waits on the shelf for a moment, then comes to you. One stroke across the name shows what to do.
  const away = { p: 0 }, hand = { t: 0 }; let demo;
  const present = gsap.timeline({ delay: .1 })
    .to(out, { t: 1, duration: 2, ease: "expo.inOut" }, 1.1)
    .to(shelf, { scale: 2.3, duration: 2, ease: "expo.inOut" }, 1.1).to(shelf, { autoAlpha: 0, duration: .8, ease: "power1.inOut" }, 1.8)
    .add(() => intro.play(), 2.1)
    .add(() => { stage = 1; hero.classList.add("live"); if (!touched) demo = gsap.to(hand, { t: 1, duration: 1.5, delay: .7, ease: "sine.inOut", onUpdate() { if (!touched) wipe({ x: .06 + hand.t * .5, y: .63 + Math.sin(hand.t * 9) * .07 }); }, onComplete() { last = null; } }); }, 2.7);
  if (scrollY > run.end) present.progress(1);                 // opened further down the page: skip the show
  gsap.to(away, { p: 1, ease: "none", scrollTrigger: { start: () => run.end, end: () => run.end + innerHeight, invalidateOnRefresh: true, scrub: .6 } });

  let on = true, t0 = performance.now(), time = 0; new IntersectionObserver(([e]) => { on = e.isIntersecting; if (!on) sound.fan(0, 0); t0 = performance.now(); if (on) draw(); }).observe(hero);
  // One loop only, however often it is asked for.
  let pending = 0; const draw = () => { if (!pending) pending = requestAnimationFrame(frame); };
  // Too slow for a while: draw fewer pixels. If that doesn't help, the pixels weren't the problem, so go back.
  let count = 0, spent = 0, before = 0, slow = 0, settled = false;
  function measure(ms) {
    if (settled || ms > 2000) return; spent += ms; if (++count < 24 && spent < 900) return; const mean = spent / count; count = spent = 0;
    if (before && mean > before * .92) { quality /= .7; settled = true; size(); return; }
    before = 0; slow = mean > 23 ? slow + 1 : 0;
    if (slow > 1 || mean > 60) { slow = 0; if (quality < .4) { settled = true; return; } before = mean; quality *= .7; size(); }
  }
  function frame(now) {
    pending = 0; if (!on) return; measure(now - t0); const dt = Math.min(.05, Math.max(0, now - t0) / 1000); t0 = now; time += dt; follow(); walk(stage === 2);
    u.turn.value -= u.speed.value * dt; sound.fan(u.speed.value, Math.max(0, 1 - away.p * 1.15));
    const t = out.t, d = dock.p, mix = (a, b, c) => lerp(lerp(a, b, t), c, d);
    pose.position.set(mix(old.x, home.x, pc.x), mix(old.y, home.y, pc.y), 0); pose.scale.setScalar(mix(old.s, home.s, pc.s));
    const ease = t < 1 ? 1 : Math.min(1, dt * 6), sway = t * (1 - d * .6);
    card.rotation.y += (mix(.1, -.16, .5) + aim.x * .22 * sway - away.p * 1.1 + Math.sin(time * .5) * .025 * t - card.rotation.y) * ease;
    card.rotation.x += (mix(-.1, .05, .5) - aim.y * .16 * sway + away.p * .5 + Math.cos(time * .6) * .02 * t - card.rotation.x) * ease;
    card.position.x = 0; card.position.y = away.p * 1.1 + Math.sin(time * .8) * .035 * t; if (stage < 2) card.position.z = away.p * 1.5;
    pose.rotation.z = mix(-.015, .065, 0) + away.p * .16; board.position.y = floor - dock.gap;
    for (let i = 0; i < N; i++) {
      if (life[i] <= 0) continue; const j = i * 3;
      if (i >= DRIFT) { life[i] -= dt * .55; const drag = Math.exp(-2.1 * dt); vel[j] *= drag; vel[j + 1] = vel[j + 1] * drag - .22 * dt; vel[j + 2] *= drag; look[i * 2] = Math.max(0, life[i]) * .85; }
      else if (Math.abs(pos[j]) > 7) pos[j] *= -.98; else if (Math.abs(pos[j + 1]) > 4.4) pos[j + 1] *= -.98;
      pos[j] += (vel[j] + Math.sin(time * 1.3 + i) * .05) * dt; pos[j + 1] += vel[j + 1] * dt; pos[j + 2] += vel[j + 2] * dt;
    }
    geo.attributes.position.needsUpdate = geo.attributes.look.needsUpdate = true;
    renderer.render(scene, camera); draw();
  }
  draw(); hero.classList.add("ready");
  sound.attach(hero.querySelector(".top"));
  hint.addEventListener("click", finish);                            // also works without a pointer that can wipe
}
