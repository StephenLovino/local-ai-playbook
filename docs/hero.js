// The opening: a real photo of an RTX 3060 as a 3D object under a layer of dust that visitors wipe off.
import * as THREE from "./vendor/three.module.min.js";
import { sound } from "./sound.js";

const hero = document.querySelector(".hero"), canvas = document.getElementById("stage"), hint = document.getElementById("hint");
const W = 6, H = W * 1076 / 2400, FAN = [1855 / 2400, 1 - 376 / 1076], RING = 288 / 2400;       // the fan, measured in the photo
const small = matchMedia("(max-width:820px)"), clamp = THREE.MathUtils.clamp, lerp = THREE.MathUtils.lerp;

export async function start() {
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "high-performance" });
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(32, 1, .1, 60), card = new THREE.Group(), pose = new THREE.Group();
  camera.position.z = 12; pose.add(card); scene.add(pose);

  const photo = await new THREE.TextureLoader().loadAsync(small.matches ? "img/rtx-3060-small.webp" : "img/rtx-3060.webp");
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
        float cloud=fbm(v*A*5.), fine=fbm(v*A*190.), speck=h(floor(v*A*900.)), lum=dot(t.rgb,vec3(.33)), hair=smoothstep(.80,.86,fbm(vec2(v.x*30.+cloud*9.,v.y*7.)*1.4));
        float left=texture2D(dust,v).r-gone*(1.25+.5*cloud);
        float k=smoothstep(.12,.62,left+(cloud-.5)*.55+(fine-.5)*.3);
        vec3 d=mix(vec3(.50,.455,.42),vec3(.86,.81,.76),fine*.8+speck*.16+cloud*.12)*(.62+.5*l+.55*lum+.12*v.y)+hair*.1;
        c=mix(c,d,k*clamp(.66+.24*cloud+.12*v.y,0.,.93));
        c+=vec3(.12,.10,.09)*k*(1.-k)*2.;                                                   // a small ridge where the cloth stopped
        gl_FragColor=vec4(c,t.a);
      }` }));
  card.add(front);
  // Its thickness: the outline of the photo, repeated behind it.
  for (let i = 1; i <= 22; i++) {
    const m = new THREE.Mesh(front.geometry, new THREE.MeshBasicMaterial({ map: photo, alphaTest: .6, color: new THREE.Color().setScalar(i > 20 ? .5 : .13) }));
    m.position.z = -i * .024; m.renderOrder = -i; card.add(m);
  }
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(W * 1.5, H * 2.3), new THREE.ShaderMaterial({ transparent: true, depthWrite: false,
    vertexShader: "varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
    fragmentShader: "varying vec2 v;void main(){vec2 q=abs(v-.5)*2.;float d=1.-smoothstep(.1,1.,length(pow(q,vec2(1.6))));float n=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453);gl_FragColor=vec4(.10,0.,.03,d*d*.85+(n-.5)*.02*step(.01,d));}" }));
  shadow.position.set(.15, -.5, -1.4); shadow.renderOrder = -50; pose.add(shadow);

  // Dust in the air: some always drifts, the rest is thrown up by wiping.
  const N = small.matches ? 700 : 1500, DRIFT = 90, pos = new Float32Array(N * 3), vel = new Float32Array(N * 3), look = new Float32Array(N * 2), life = new Float32Array(N); let next = DRIFT;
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

  let last = null, touched = false, done = false, wipedAt = 0;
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
    if (done) return; done = true; hint.textContent = "Good as new. Now scroll.";
    sound.burst();
    for (let k = 0; k < 24; k++) puff({ x: Math.random(), y: Math.random() }, rnd(.5), rnd(.3), small.matches ? 12 : 26, 7);
    gsap.to(u.gone, { value: 1, duration: 1.5, ease: "power2.out" }); gsap.to(u.speed, { value: 17, duration: 3.2, ease: "power2.in" });
    gsap.fromTo(card.rotation, { z: 0 }, { z: .025, duration: .12, yoyo: true, repeat: 3, ease: "sine.inOut" });
  }

  const ray = new THREE.Raycaster(), mouse = new THREE.Vector2(), aim = new THREE.Vector2(); let box = { width: 1, height: 1 };
  hero.addEventListener("pointermove", e => {
    const b = canvas.getBoundingClientRect(); mouse.set((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2); aim.copy(mouse);
    ray.setFromCamera(mouse, camera); const hit = ray.intersectObject(front)[0];
    if (hit) { if (!touched) { touched = true; demo?.kill(); last = null; } u.light.value.copy(hit.uv); if (!done) wipe(hit.uv); } else last = null;
  });
  hero.addEventListener("pointerleave", () => { last = null; });

  let base = 1;
  function size() {
    box = canvas.getBoundingClientRect(); renderer.setPixelRatio(Math.min(devicePixelRatio, small.matches ? 1.75 : 2)); renderer.setSize(box.width, box.height, false);
    camera.aspect = box.width / box.height; camera.updateProjectionMatrix(); px.value = renderer.getPixelRatio() * box.height / 620;
    const vh = 2 * camera.position.z * Math.tan(THREE.MathUtils.degToRad(16)), vw = vh * camera.aspect;
    base = small.matches ? vw * 1.12 / W : Math.min(vw * .66 / W, vh * .56 / H); pose.scale.setScalar(base);
    pose.position.set(small.matches ? vw * .1 : vw * .5 - W * base * .445, small.matches ? -vh * .035 : -vh * .215, 0);
  }
  new ResizeObserver(size).observe(canvas); size();

  // Entrance, then one stroke across the name to show what to do.
  const enter = { y: -1.5, x: .5, slide: 5 }, away = { p: 0 };
  gsap.to(enter, { y: 0, x: 0, slide: 0, duration: 1.9, ease: "expo.out", delay: .15 });
  const hand = { t: 0 }, demo = gsap.to(hand, { t: 1, duration: 1.5, delay: 1.7, ease: "sine.inOut", onUpdate() { if (!touched) wipe({ x: .06 + hand.t * .5, y: .63 + Math.sin(hand.t * 9) * .07 }); }, onComplete() { last = null; } });
  gsap.to(away, { p: 1, ease: "none", scrollTrigger: { trigger: hero, start: "top top", end: "bottom top", scrub: .6 } });

  let on = true, t0 = performance.now(), time = 0; new IntersectionObserver(([e]) => { on = e.isIntersecting; if (!on) sound.fan(0, 0); t0 = performance.now(); if (on) requestAnimationFrame(frame); }).observe(hero);
  let queued = false;
  function frame(now) {
    queued = false; if (!on) return; const dt = Math.min(.05, (now - t0) / 1000); t0 = now; time += dt;
    u.turn.value -= u.speed.value * dt; sound.fan(u.speed.value, Math.max(0, 1 - away.p * 1.15));
    card.rotation.y += (enter.y + aim.x * .22 - .16 - away.p * 1.1 + Math.sin(time * .5) * .025 - card.rotation.y) * Math.min(1, dt * 6);
    card.rotation.x += (enter.x - aim.y * .16 + .05 + away.p * .5 + Math.cos(time * .6) * .02 - card.rotation.x) * Math.min(1, dt * 6);
    card.position.set(enter.slide, away.p * 1.1 + Math.sin(time * .8) * .035, away.p * 1.5); pose.rotation.z = .065 + away.p * .16;
    for (let i = 0; i < N; i++) {
      if (life[i] <= 0) continue; const j = i * 3;
      if (i >= DRIFT) { life[i] -= dt * .55; const drag = Math.exp(-2.1 * dt); vel[j] *= drag; vel[j + 1] = vel[j + 1] * drag - .22 * dt; vel[j + 2] *= drag; look[i * 2] = Math.max(0, life[i]) * .85; }
      else if (Math.abs(pos[j]) > 7) pos[j] *= -.98; else if (Math.abs(pos[j + 1]) > 4.4) pos[j + 1] *= -.98;
      pos[j] += (vel[j] + Math.sin(time * 1.3 + i) * .05) * dt; pos[j + 1] += vel[j + 1] * dt; pos[j + 2] += vel[j + 2] * dt;
    }
    geo.attributes.position.needsUpdate = geo.attributes.look.needsUpdate = true;
    renderer.render(scene, camera); if (!queued) { queued = true; requestAnimationFrame(frame); }
  }
  requestAnimationFrame(frame); hero.classList.add("live");
  sound.attach(hint);
  hint.addEventListener("click", finish);                            // also works without a pointer that can wipe
}
