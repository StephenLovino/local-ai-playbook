#!/usr/bin/env python3
"""Make drawn stills and animated shots with MiniMax H3 in ComfyUI, from a JSON list of jobs. No faces or voices of real people.

  python3 -I jobs.py start examples/one-slot.json --stage sheets              # asks first, and loads the model again afterwards
  ./gpu-run --evict -- python3 -I anim.py examples/one-slot.json sheets       # or keys, or shots: one stage at a time, look in between

Each job: {"name", "prompt", "refs": [images], "first": image, "frames": 5|22|39|56|73|90|107|124, "mp": 0.7, "seed": 1, "steps": 20}
  frames 5 (the default) saves a still; more saves an mp4 with H3's own sound. "first" pins the first frame (FL2VA model),
  "refs" are <Picture 1>, <Picture 2>... (Ref2VA model). {{STYLE}} in a prompt is replaced by the file's "style".
Always run it through jobs.py or gpu-run: it starts its own ComfyUI and stops it afterwards. Results land in out/anim/<file name>/.
Progress goes to the same state file as jobs.py, so `jobs.py status` shows it.
"""
import json, math, os, re, shutil, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent))      # python3 -I leaves this folder out
from settings import COMFY, PORT, comfy_env

spec, stage = Path(sys.argv[1]), sys.argv[2]
only = sys.argv[3].split(",") if len(sys.argv) > 3 else None
doc = json.loads((HERE / spec).read_text()); BASE = f"http://127.0.0.1:{PORT}"
OUT = HERE / "out/anim" / spec.stem; OUT.mkdir(parents=True, exist_ok=True)
jobs = [j for j in doc[stage] if not only or j["name"] in only]

BOARD = HERE / "out/jobs"; BOARD.mkdir(parents=True, exist_ok=True); ANSWER = BOARD / "answer"; NAME = f"{spec.stem}-{stage}"
state = {"phase": "starting", "note": f"{NAME}: starting ComfyUI", "spec": NAME, "pid": os.getpid(), "started": time.time(), "ended": None,
         "llm": None, "llm_title": None, "step": 0, "steps": 0, "job_started": None,
         "jobs": [{"name": j["name"], "status": "waiting", "file": None, "seconds": None} for j in jobs]}
def tell(note=None, **kw):   # the same state file and log as jobs.py
    state.update(kw)
    if note:
        state["note"] = note
        with open(BOARD / f"{NAME}.log", "a") as f: f.write(f"{time.strftime('%H:%M:%S')} {note}\n")
    tmp = BOARD / f"{NAME}.state.tmp"; tmp.write_text(json.dumps(state)); tmp.replace(BOARD / f"{NAME}.state.json")
def stopped():
    try: a = ANSWER.read_text().strip()
    except OSError: return False
    ANSWER.unlink(missing_ok=True); return a == "stop"
def step(since, steps):      # ComfyUI only prints its steps to its log
    with open(HERE / "anim-comfy.log", "rb") as f: f.seek(since); hits = re.findall(rb"(\d+)/%d \[" % steps, f.read())
    return int(hits[-1]) if hits else 0

def call(path, body=None):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode() if body is not None else None,
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)
def n(cls, **i): return {"class_type": cls, "inputs": i}
def put(name):   # pictures are named by the job that made them; a path falls back to refs/ beside this script
    src = next((p for p in (OUT / f"{name}.png", HERE / name, HERE / "refs" / name) if p.exists()), OUT / f"{name}.png")
    dst = f"{spec.stem}-{Path(name).name}"; shutil.copy(src, COMFY / "input" / dst); return dst

T = json.loads(next(COMFY.glob("venv/lib/python3*/site-packages/comfyui_workflow_templates_json/templates/"
                               "video_minimax_h3_r2v.json")).read_text())
def graph(j):
    frames, mp = j.get("frames", 5), j.get("mp", doc.get("mp", 0.7)); still = frames == 5
    aw, ah = j.get("aspect", [9, 16])
    w = round(math.sqrt(mp * 1e6 * aw / ah) / 32) * 32; h = round(w * ah / aw / 32) * 32
    first = "first" in j; steps = j.get("steps", 20); prompt = j["prompt"].replace("{{STYLE}}", doc["style"])
    g = {"unet": n("UNETLoader", weight_dtype="default", unet_name="minimax_h3_fl2va_int8_convrot.safetensors" if first
                   else "minimax_h3_ref2va_pruned_int8_convrot.safetensors"),
         "clip": n("CLIPLoader", clip_name="qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", type="minimax", device="default"),
         "vae": n("VAELoader", vae_name="minimax_h3_video_vae_int8_convrot.safetensors"),
         "avae": n("VAELoader", vae_name="minimax_h3_audio_vae_fp32.safetensors"),
         "sampler": n("KSamplerSelect", sampler_name="res_multistep"), "noise": n("RandomNoise", noise_seed=j.get("seed", 1))}
    if first:
        g["img"] = n("LoadImage", image=put(j["first"]))
        g["fit"] = n("ImageScale", image=["img", 0], upscale_method="lanczos", width=w, height=h, crop="center")
        prompt = ("For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.\n\n" + prompt)
        g["ref"] = n("MiniMaxH3ImageToVideo", clip=["clip", 0], vae=["vae", 0], prompt=prompt, width=w, height=h, length=frames,
                     first_frame=["fit", 0])
    else:
        g["ref"] = n("MiniMaxH3ReferenceToVideo", clip=["clip", 0], vae=["vae", 0], audio_vae=["avae", 0], prompt=prompt,
                     width=w, height=h, length=frames, ref_image_size="match")
        for i, r in enumerate(j.get("refs", [])):
            g[f"img{i}"] = n("LoadImage", image=put(r)); g["ref"]["inputs"][f"ref_images.ref_image_{i}"] = [f"img{i}", 0]
    model = ["unet", 0]
    if steps <= 8:
        g["lora"] = n("LoraLoaderModelOnly", model=model, strength_model=1.0, lora_name="minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors"
                      if first else "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors"); model = ["lora", 0]
    g |= {"sig": n("BasicScheduler", model=model, scheduler="simple", steps=steps, denoise=1.0),
          "guide": n("BasicGuider", model=model, conditioning=["ref", 0]),
          "run": n("SamplerCustomAdvanced", noise=["noise", 0], guider=["guide", 0], sampler=["sampler", 0], sigmas=["sig", 0], latent_image=["ref", 1])}
    nodes = {x["id"]: x for x in T["nodes"]}; links = {l[0]: l for l in T["links"]}
    names = {"SamplerCustomAdvanced": "run", "MiniMaxH3ReferenceToVideo": "ref"}
    def wire(ident):   # the picture/sound split follows ComfyUI's own template
        node = next(x for x in T["nodes"] if x["type"] == ident)
        l = links[next(i["link"] for i in node["inputs"] if i["name"] == "samples")]; src, slot = nodes[l[1]], l[2]
        if src["type"] in names: return [names[src["type"]], slot]
        inp = src["inputs"][0]; l = links[inp["link"]]
        g[src["type"].lower()] = n(src["type"], **{inp["name"]: [names[nodes[l[1]]["type"]], l[2]]})
        return [src["type"].lower(), slot]
    g["dv"] = n("VAEDecode", samples=wire("VAEDecode"), vae=["vae", 0]); prefix = f"anim/{spec.stem}-{j['name']}"
    if still: g["save"] = n("SaveImage", images=["dv", 0], filename_prefix=prefix)
    else:
        g["da"] = n("VAEDecodeAudio", samples=wire("VAEDecodeAudio"), vae=["avae", 0])
        g["mk"] = n("CreateVideo", images=["dv", 0], audio=["da", 0], fps=24)
        g["save"] = n("SaveVideo", video=["mk", 0], filename_prefix=prefix, format="auto", codec="auto")
    return g, f"{w}x{h}, {frames} frames, {steps} steps"

try: call("/system_stats"); sys.exit(f"port {PORT} is already in use")
except (urllib.error.URLError, OSError): pass
srv = subprocess.Popen([COMFY / "venv/bin/python", "main.py", "--port", str(PORT), "--disable-all-custom-nodes"], cwd=COMFY,
                       env=comfy_env(), stdout=open(HERE / "anim-comfy.log", "w"), stderr=subprocess.STDOUT)
bad = 0; row = None; why = None
try:
    if "JOBS_LOG" not in os.environ: (BOARD / f"{NAME}.log").unlink(missing_ok=True)      # jobs.py keeps one log for both
    ANSWER.unlink(missing_ok=True); tell(state["note"])
    for _ in range(120):
        if srv.poll() is not None: sys.exit("ComfyUI stopped while starting; see anim-comfy.log")
        try: call("/system_stats"); break
        except (urllib.error.URLError, OSError): time.sleep(1)
    else: sys.exit("ComfyUI did not start; see anim-comfy.log")
    for i, j in enumerate(jobs):
        t0 = time.time(); g, info = graph(j); steps = j.get("steps", 20); row = state["jobs"][i]; row["status"] = "rendering"
        since = (HERE / "anim-comfy.log").stat().st_size
        tell(f"{j['name']} ({i + 1} of {len(jobs)}): {info}", phase="render", step=0, steps=steps, job_started=t0)
        try: pid = call("/prompt", {"prompt": g})["prompt_id"]
        except urllib.error.HTTPError as e: sys.exit("ComfyUI refused the job: " + e.read().decode()[:3000])
        while True:
            if srv.poll() is not None: sys.exit("ComfyUI died, probably out of memory; see anim-comfy.log")
            try: hist = call(f"/history/{pid}").get(pid)
            except (urllib.error.URLError, OSError): hist = None
            if hist: break
            if stopped(): why = "you stopped it"; sys.exit("stopped on request")
            now = step(since, steps)
            if now != state["step"]: tell(step=now)
            time.sleep(2)
        if hist["status"]["status_str"] != "success":
            print(j["name"], "failed:", json.dumps([m for m in hist["status"]["messages"] if m[0] == "execution_error"])[:1500], flush=True); bad += 1; row["status"] = "failed"; tell(f"{j['name']}: failed"); continue
        files = [f for o in hist["outputs"].values() for v in o.values() if isinstance(v, list) for f in v if isinstance(f, dict) and "filename" in f]
        f = files[len(files) // 2]; made = COMFY / "output" / f["subfolder"] / f["filename"]
        dst = OUT / (j["name"] + made.suffix); shutil.copy(made, dst); print(f"{dst}  {info}  ({time.time()-t0:.0f}s)", flush=True)
        row.update(status="done", file=dst.name, seconds=round(time.time() - t0)); tell(f"{j['name']}: done in {row['seconds']} s, {dst.name}")
except BaseException as e:
    why = why or str(e)[:200] or type(e).__name__; raise
finally:
    srv.terminate()
    try: srv.wait(20)
    except subprocess.TimeoutExpired: srv.kill()
    if why:
        if row and row["status"] == "rendering": row["status"] = "stopped" if why == "you stopped it" else "failed"
        tell(f"Stopped: {why}. The card is free.", phase="stopped" if why == "you stopped it" else "failed", ended=time.time())
    elif bad: tell(f"{bad} of {len(jobs)} failed. The card is free.", phase="failed", ended=time.time())
    else: tell(f"All {len(jobs)} are done. The card is free.", phase="done", ended=time.time())
sys.exit(bad)
