#!/usr/bin/env python3
"""Render a file of prompts with the FITQ build of MiniMax H3, one after another.

  python3 -I jobs.py start jobs/x.json          # in the background; asks before it unloads anything
  python3 -I jobs.py start jobs/x.json --yes    # the user already said yes
  python3 -I jobs.py answer yes|no|stop         # answers the question, or stops the queue
  python3 -I jobs.py status
  python3 -I jobs.py wait                       # returns when the queue is over and the model is back; exit 1 unless all went well
  python3 -I jobs.py start anime/x.json --stage keys --only k1,k2     # an anim.py stage, with the same care

The file: {"jobs": [{"name": "k1", "image": "refs/x.png", "prompt": "...", "seconds": 5, "steps": 8, "seed": 1,
                     "mp": 0.7, "aspect": [9, 16], "silent": false}]}
  "image" is the first frame: a path from this folder, or the name of a still that anim.py drew.
  "steps" is 8 (turbo) or 20 (full quality). "silent" drops the sound that H3 makes.

Order: ask, take the shared GPU lock, wait until the loaded model has been quiet for a while, unload it, render every
job, stop ComfyUI, let go of the lock, load the model again that was unloaded (not with --no-reload). While the lock is held the router cannot load a model, so nothing collides.
It runs as the user service h3-jobs, so it goes on when the AI session that started it loses its model.
A job whose clip exists is skipped: change its name or seed to make another. Everything lands in out/jobs/.
Do not wrap it in gpu-run: it takes the card itself, and inside gpu-run it would wait for its own turn forever.
"""
import argparse, fcntl, json, math, os, re, shutil, signal, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent))      # python3 -I leaves this folder out
from settings import CARD_WAIT, COMFY, FITQ_DIR, FREE_MIB, HELD, LOCK, OTHER_COMFY, PORT, QUIET, ROUTER, comfy_env

OUT = HERE / "out/jobs"
ANSWER = OUT / "answer"
UNIT = "h3-jobs"
KIND = {8: "turbo", 20: "full"}


class Stop(Exception):
    """The user said no or stop."""


class Fail(Exception):
    """The run cannot go on."""


def fetch(url, body=None, method=None, timeout=30):
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None,
                                 {"Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"null")


def comfy(path, body=None):
    return fetch(f"http://127.0.0.1:{PORT}{path}", body)


def router_status():
    """The router's status, or {} when it is not running. It can be silent for up to 3 minutes while a chat waits."""
    end = time.time() + 240
    while True:
        try:
            return fetch(ROUTER + "/router/status", timeout=10)
        except (urllib.error.URLError, OSError) as e:
            if isinstance(getattr(e, "reason", e), ConnectionRefusedError):
                return {}
            if time.time() > end:
                raise Fail(f"the model router does not answer: {e}")
            time.sleep(2)


def used_mib():
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True, timeout=20, check=True).stdout
    return int(out.split()[0])


def picture(name):
    for p in (HERE / name, HERE / "refs" / name):
        if p.is_file():
            return p
    drawn = sorted((HERE / "out/anim").glob(f"*/{Path(name).stem}.png"), key=lambda p: p.stat().st_mtime)
    if drawn:
        return drawn[-1]
    raise Fail(f"no picture called {name}")


def clip_path(j):
    return OUT / f"{j['name']}-s{j.get('seed', 1)}-{KIND[j.get('steps', 8)]}.mp4"


def load(path):
    """Read the job file and refuse mistakes now, before anything is unloaded for them."""
    try:
        jobs = json.loads(Path(path).read_text())["jobs"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Fail(f"cannot read {path}: {e!r}")
    if not jobs:
        raise Fail(f"{path} has no jobs")
    seen = set()
    for j in jobs:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", j.get("name", "")):
            raise Fail(f"a job needs a name of letters, digits, - and _: {j.get('name')!r}")
        if j.get("steps", 8) not in KIND:
            raise Fail(f"{j['name']}: steps must be 8 or 20")
        if not j.get("prompt") or not j.get("image"):
            raise Fail(f"{j['name']}: needs a prompt and an image")
        if clip_path(j) in seen:
            raise Fail(f"{j['name']}: two jobs would write the same clip")
        seen.add(clip_path(j)); picture(j["image"])
    return jobs


def size(j):
    mp, (aw, ah) = j.get("mp", 0.7), j.get("aspect", [9, 16])
    w = round(math.sqrt(mp * 1e6 * aw / ah) / 32) * 32
    frames = max(0, math.ceil((j.get("seconds", 5) * 24 - 5) / 17)) * 17 + 5      # H3 wants 17n+5 frames at 24 fps
    return w, round(w * ah / aw / 32) * 32, frames


def graph(j, image):
    n = lambda cls, **i: {"class_type": cls, "inputs": i}
    w, h, frames = size(j); steps = j.get("steps", 8)
    prompt = ("For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.\n\n"
              + j["prompt"])
    g = {"unet": n("UNETLoader", unet_name="minimax_h3_fl2va_pruned-fitq-compact-gptaq.safetensors", weight_dtype="default"),
         "clip": n("CLIPLoader", clip_name="qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", type="minimax", device="default"),
         "vae": n("VAELoader", vae_name="minimax_h3_video_vae_int8_convrot.safetensors"),
         "avae": n("VAELoader", vae_name="minimax_h3_audio_vae_fp32.safetensors"),
         "img": n("LoadImage", image=image),
         "fit": n("ImageScale", image=["img", 0], upscale_method="lanczos", width=w, height=h, crop="center"),
         "ref": n("MiniMaxH3ImageToVideo", clip=["clip", 0], vae=["vae", 0], prompt=prompt, width=w, height=h,
                  length=frames, first_frame=["fit", 0]),
         "sampler": n("KSamplerSelect", sampler_name="res_multistep"),
         "noise": n("RandomNoise", noise_seed=j.get("seed", 1))}
    model = ["unet", 0]
    if steps == 8:          # the turbo add-on is only for 8 steps; full quality runs the plain model
        g["lora"] = n("LoraLoaderModelOnly", model=model, strength_model=1.0,
                      lora_name="minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors")
        model = ["lora", 0]
    g |= {"sig": n("BasicScheduler", model=model, scheduler="simple", steps=steps, denoise=1.0),
          "guide": n("BasicGuider", model=model, conditioning=["ref", 0]),
          "run": n("SamplerCustomAdvanced", noise=["noise", 0], guider=["guide", 0], sampler=["sampler", 0],
                   sigmas=["sig", 0], latent_image=["ref", 1])}
    # how picture and sound are split follows ComfyUI's own template, as in anim.py
    t = json.loads(next(COMFY.glob("venv/lib/python3*/site-packages/comfyui_workflow_templates_json/templates/"
                                   "video_minimax_h3_r2v.json")).read_text())
    nodes = {x["id"]: x for x in t["nodes"]}; links = {l[0]: l for l in t["links"]}
    names = {"SamplerCustomAdvanced": "run", "MiniMaxH3ReferenceToVideo": "ref"}
    def wire(ident):
        node = next(x for x in t["nodes"] if x["type"] == ident)
        l = links[next(i["link"] for i in node["inputs"] if i["name"] == "samples")]; src, slot = nodes[l[1]], l[2]
        if src["type"] in names: return [names[src["type"]], slot]
        inp = src["inputs"][0]; l = links[inp["link"]]
        g[src["type"].lower()] = n(src["type"], **{inp["name"]: [names[nodes[l[1]]["type"]], l[2]]})
        return [src["type"].lower(), slot]
    g["dv"] = n("VAEDecode", samples=wire("VAEDecode"), vae=["vae", 0])
    g["mk"] = n("CreateVideo", images=["dv", 0], fps=24)
    if not j.get("silent"):
        g["da"] = n("VAEDecodeAudio", samples=wire("VAEDecodeAudio"), vae=["avae", 0])
        g["mk"]["inputs"]["audio"] = ["da", 0]
    g["save"] = n("SaveVideo", video=["mk", 0], filename_prefix=f"jobs/{j['name']}", format="auto", codec="auto")
    return g


def start_comfy(log, lock):
    """ComfyUI with only the FITQ add-on. It inherits the lock, so the card stays ours even if this script is killed."""
    return subprocess.Popen([COMFY / "venv/bin/python", "main.py", "--port", str(PORT), "--disable-all-custom-nodes",
                             "--extra-model-paths-config", str(FITQ_DIR / "paths.yaml"),
                             "--whitelist-custom-nodes", "ComfyUI-FITQ", "--disable-cuda-malloc"],
                            cwd=COMFY, env=comfy_env(),
                            stdout=log, stderr=subprocess.STDOUT, pass_fds=[lock.fileno()])


def load_stage(path, stage, only):
    """The names of the drawings or shots that anim.py will make."""
    try: names = [j["name"] for j in json.loads(Path(path).read_text())[stage]]
    except (OSError, ValueError, KeyError, TypeError) as e: raise Fail(f"cannot read {stage} from {path}: {e!r}")
    lost = [n for n in only or [] if n not in names]
    if lost: raise Fail(f"{path} has no {stage} called {', '.join(lost)}")
    if not names: raise Fail(f"{path} has no {stage}")
    return [n for n in names if not only or n in only]


class Run:
    def __init__(self, path, yes, reload=True, stage=None, only=None):
        self.path, self.yes, self.approved = Path(path), yes, None
        self.reload, self.unloaded, self.stage, self.only = reload, None, stage, only
        self.name = f"{self.path.stem}-{stage}" if stage else self.path.stem      # the names anim.py uses too
        self.log = OUT / f"{self.name}.log"; self.clog = OUT / f"{self.name}.comfy.log"
        self.s = {"phase": "starting", "note": "", "spec": self.name, "pid": os.getpid(), "started": time.time(),
                  "ended": None, "llm": None, "llm_title": None, "step": 0, "steps": 0, "job_started": None, "jobs": []}

    def save(self, **kw):
        if kw.get("note") and kw["note"] != self.s["note"]:
            line = time.strftime("%H:%M:%S ") + kw["note"]
            print(line, flush=True)
            with open(self.log, "a") as f: f.write(line + "\n")
        self.s.update(kw)
        tmp = OUT / f".{self.name}.tmp"
        tmp.write_text(json.dumps(self.s)); tmp.replace(OUT / f"{self.name}.state.json")

    def answer(self):
        try: a = ANSWER.read_text().strip()
        except OSError: return None
        ANSWER.unlink(missing_ok=True)
        if a in ("no", "stop"): raise Stop("you said not now" if a == "no" else "you stopped it")
        return a

    def pause(self, seconds):
        self.answer(); time.sleep(seconds)

    def ask(self, st):
        """One question, about the model that is loaded now. A different model later is a new question."""
        ANSWER.unlink(missing_ok=True)
        n = sum(j["status"] == "waiting" for j in self.s["jobs"])
        what = f"unload {st['title']} and make" if st.get("active") else "use the graphics card to make"
        kind = {None: "clip", "shots": "shot"}.get(self.stage, "drawing")
        back = " I'll load it again afterwards." if st.get("active") and self.reload else ""
        self.save(phase="asking", note=f"Can I {what} {n} {kind}{'s' * (n != 1)}?{back}",
                  llm=st.get("active"), llm_title=st.get("title"))
        while self.answer() != "yes": time.sleep(1)
        self.approved = st.get("active") or ""

    def take_card(self):
        """Hold the lock with permission for whatever is loaded. Never asks while holding it."""
        while True:
            st = router_status()
            if not self.yes and (self.approved is None or st.get("active") not in (None, self.approved)): self.ask(st)
            f = open(LOCK, "a+")
            while True:
                try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); break
                except BlockingIOError:
                    f.seek(0); self.save(phase="waiting", note=f"Waiting for another job: {f.read().strip() or 'unknown'}")
                    self.pause(2)
            f.seek(0); f.truncate(); f.write(f"jobs.py {self.path.name} (pid {os.getpid()})"); f.flush()
            st = router_status()
            if self.yes or st.get("active") in (None, self.approved): return f, st
            f.seek(0); f.truncate(); f.close()

    def free_card(self, st):
        if st.get("active"):
            title = st["title"]; self.save(phase="waiting", llm=st["active"], llm_title=title,
                                           note=f"Waiting until {title} has been quiet for {QUIET} seconds")
            quiet = time.time()
            while time.time() - quiet < QUIET:
                st = router_status()
                if not st.get("active"): break
                if st.get("inflight") or st.get("phase") == "loading": quiet = time.time()
                self.pause(1)
            self.save(phase="unloading", note=f"Unloading {title}")
            try: fetch(ROUTER + "/router/stop", method="POST", timeout=600)
            except (urllib.error.URLError, OSError) as e: raise Fail(f"could not unload {title}: {e}")
            self.unloaded = (self.s["llm"], title)
        try:       # a ComfyUI opened by hand: ask it to let go of its models, but only when it is idle
            q = fetch(OTHER_COMFY + "/queue", timeout=3)
            if not q["queue_running"] and not q["queue_pending"]:
                fetch(OTHER_COMFY + "/free", {"unload_models": True, "free_memory": True}, timeout=10)
        except (urllib.error.URLError, OSError, ValueError, KeyError): pass
        t0 = time.time()
        while (used := used_mib()) > FREE_MIB:
            if time.time() - t0 > CARD_WAIT: raise Fail(f"something else still uses {used} MiB of the card")
            if time.time() - t0 > 20:
                self.save(phase="waiting", note="Waiting for the card: something else is using it (a remote desktop can be enough)")
            self.pause(2)

    def load_again(self):
        """Put back the model we unloaded, unless someone loaded one meanwhile. Returns what to add to the last note."""
        key, title = self.unloaded
        try:
            st = router_status()
            if st.get("active"): return f" {st['title']} is loaded."
            self.save(phase="reloading", note=f"Loading {title} again")
            fetch(f"{ROUTER}/router/switch?to={key}", method="POST", timeout=900)
            return f" {title} is loaded again."
        except urllib.error.HTTPError as e:
            try: why = json.loads(e.read())["error"]
            except (ValueError, KeyError, TypeError): why = str(e)
        except (Fail, urllib.error.URLError, OSError, ValueError) as e: why = str(e)
        return f" But {title} did not load again: {why}"

    def draw(self, lock):
        """Let anim.py do its stage while we hold the lock. It writes the same state file, so read that back at the end."""
        cmd = [sys.executable, "-I", str(HERE / "anim.py"), str(self.path.resolve()), self.stage]
        if self.only: cmd.append(",".join(self.only))
        mine = {k: self.s[k] for k in ("llm", "llm_title", "started", "pid")}
        code = subprocess.run(cmd, cwd=HERE, env=os.environ | {"JOBS_LOG": "keep", HELD: f"jobs.py, pid {os.getpid()}"}, pass_fds=[lock.fileno()]).returncode
        st = json.loads((OUT / f"{self.name}.state.json").read_text())
        if st["pid"] == mine["pid"]: raise Fail("anim.py stopped before it began")
        self.s = st | mine
        return code, st["phase"], st["note"].replace(" The card is free.", "").rstrip(".")

    def progress(self, offset, steps):
        with open(self.clog, "rb") as f:
            f.seek(offset); found = re.findall(rb"(\d+)/%d \[" % steps, f.read())
        return int(found[-1]) if found else 0

    def render(self, j, row, srv):
        src = picture(j["image"]); image = f"jobs-{j['name']}{src.suffix}"
        shutil.copy(src, COMFY / "input" / image)
        steps, offset, t0 = j.get("steps", 8), self.clog.stat().st_size, time.time()
        row["status"] = "rendering"; w, h, frames = size(j)
        self.save(phase="render", step=0, steps=steps, job_started=t0,
                  note=f"{j['name']}: {w}x{h}, {frames / 24:.1f} s, {steps} steps")
        try: pid = comfy("/prompt", {"prompt": graph(j, image)})["prompt_id"]
        except urllib.error.HTTPError as e: raise ValueError("ComfyUI refused it: " + e.read().decode()[:600])
        while True:
            self.pause(2)
            if srv.poll() is not None: raise Fail(f"ComfyUI stopped, probably out of memory; see {self.clog.name}")
            step = self.progress(offset, steps)
            if step != self.s["step"]: self.save(step=step)
            try: hist = comfy(f"/history/{pid}").get(pid)
            except (urllib.error.URLError, OSError): continue
            if hist: break
        if hist["status"]["status_str"] != "success":
            errors = [m[1].get("exception_message", "") for m in hist["status"]["messages"] if m[0] == "execution_error"]
            raise ValueError("render failed: " + " ".join(errors)[:600])
        made = [f for o in hist["outputs"].values() for v in o.values() if isinstance(v, list)
                for f in v if isinstance(f, dict) and str(f.get("filename", "")).endswith(".mp4")]
        if not made: raise ValueError("ComfyUI finished but saved no clip")
        shutil.copy(COMFY / "output" / made[-1]["subfolder"] / made[-1]["filename"], clip_path(j))
        row.update(status="done", file=clip_path(j).name, seconds=round(time.time() - t0))
        self.save(step=steps, note=f"{j['name']}: done in {row['seconds']} s, {row['file']}")

    def main(self):
        self.log.write_text(""); lock = srv = None; phase, note = "failed", "stopped unexpectedly"
        try:
            jobs = [{"name": n} for n in load_stage(self.path, self.stage, self.only)] if self.stage else load(self.path)
            self.s["jobs"] = [{"name": j["name"], "status": "waiting", "file": None, "seconds": None} for j in jobs]
            for j, row in zip(jobs, self.s["jobs"]):
                if not self.stage and clip_path(j).exists(): row.update(status="skipped", file=clip_path(j).name)
            todo = [(j, r) for j, r in zip(jobs, self.s["jobs"]) if r["status"] == "waiting"]
            if not todo: phase, note = "done", "Every job already has a clip"; return 0
            lock, st = self.take_card()
            self.free_card(st)
            if self.stage:
                code, phase, note = self.draw(lock); return 1 if code and phase != "stopped" else 0
            self.save(phase="starting", note="Starting ComfyUI")
            try: comfy("/system_stats"); raise Fail(f"another ComfyUI already uses port {PORT}")
            except (urllib.error.URLError, OSError): pass
            with open(self.clog, "w") as log: srv = start_comfy(log, lock)
            for _ in range(180):
                self.pause(1)
                if srv.poll() is not None: raise Fail(f"ComfyUI stopped while starting; see {self.clog.name}")
                try: comfy("/system_stats"); break
                except (urllib.error.URLError, OSError): pass
            else: raise Fail(f"ComfyUI did not start; see {self.clog.name}")
            for j, row in todo:
                try: self.render(j, row, srv)
                except ValueError as e: row["status"] = "failed"; self.save(note=f"{j['name']}: {e}")
            bad = sum(r["status"] == "failed" for r in self.s["jobs"])
            phase, note = ("failed", f"{bad} of {len(todo)} clips failed") if bad else ("done", "All clips are done")
            return 1 if bad else 0
        except Stop as e: phase, note = "stopped", f"Stopped: {e}"; return 0
        except Fail as e: note = f"Failed: {e}"; return 1
        except SystemExit: self.reload = False; phase, note = "stopped", "Stopped from outside"; raise
        except Exception as e: note = f"Failed: {e!r}"; raise
        finally:
            if srv:
                srv.terminate()
                try: srv.wait(20)
                except subprocess.TimeoutExpired: srv.kill(); srv.wait()
            if lock: lock.seek(0); lock.truncate(); lock.close()
            ANSWER.unlink(missing_ok=True)
            for r in self.s["jobs"]:
                if r["status"] == "rendering": r["status"] = "stopped"
            back = self.load_again() if self.unloaded and self.reload else " The card is free." if lock else ""
            self.save(phase=phase, note=note + "." * bool(back) + back, ended=time.time())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for c in ("start", "run"):
        q = sub.add_parser(c); q.add_argument("file"); q.add_argument("--yes", action="store_true")
        q.add_argument("--no-reload", action="store_true"); q.add_argument("--stage", choices=["sheets", "keys", "shots", "panels"])
        q.add_argument("--only", type=lambda v: v.split(","))
    sub.add_parser("answer").add_argument("what", choices=["yes", "no", "stop"]); sub.add_parser("status"); sub.add_parser("wait")
    a = p.parse_args(); OUT.mkdir(parents=True, exist_ok=True)
    active = lambda: subprocess.run(["systemctl", "--user", "is-active", "-q", UNIT]).returncode == 0
    if a.cmd in ("start", "run", "wait") and os.environ.get(HELD):
        sys.exit(f"jobs: this runs inside {os.environ[HELD]}, which already holds the card, so the queue would wait for itself "
                 "forever. Run jobs.py without gpu-run: it takes the card on its own.")
    if a.cmd == "start":
        try: load_stage(a.file, a.stage, a.only) if a.stage else load(a.file)
        except Fail as e: sys.exit(f"jobs: {e}")
        if active(): sys.exit("jobs: a queue is already running; see jobs.py status")
        return subprocess.run(["systemd-run", "--user", "--collect", "-q", f"--unit={UNIT}", f"--working-directory={HERE}",
                               *[f"--setenv={k}={os.environ[k]}" for k in ("STUDIO_SETTINGS", "GPU_LOCK", "GPU_ROUTER", "GPU_FREE_MIB") if k in os.environ],
                               sys.executable, "-I", str(Path(__file__).resolve()), "run", str(Path(a.file).resolve())]
                              + ["--yes"] * a.yes + ["--no-reload"] * a.no_reload + (["--stage", a.stage] if a.stage else [])
                              + (["--only", ",".join(a.only)] if a.only else [])).returncode
    if a.cmd == "run":
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
        return Run(a.file, a.yes, not a.no_reload, a.stage, a.only).main()
    if a.cmd == "answer":
        if not active(): sys.exit("jobs: no queue is running")
        ANSWER.write_text(a.what); return 0
    if a.cmd == "wait":
        while active(): time.sleep(3)
    states = sorted(OUT.glob("*.state.json"), key=lambda f: f.stat().st_mtime)
    print(("running\n" if active() else "not running\n") + (states[-1].read_text() if states else "no queue yet"))
    # so "wait && start the next one" does not go on after a stop or a failure
    return int(a.cmd == "wait" and bool(states) and json.loads(states[-1].read_text())["phase"] != "done")


if __name__ == "__main__": sys.exit(main())
