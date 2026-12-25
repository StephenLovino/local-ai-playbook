#!/usr/bin/env python3
"""Make a talking clip of one person with MiniMax H3 in ComfyUI: one photo + one voice sample + the words.

  gpu-run --evict -- python3 -I h3_clip.py "The words." --name hook --image refs/me.png \
      --voice refs/voice.wav --seconds 7 [--mp 0.4] [--full] [--seed 1] [--scene "..."]

With --speech line.wav instead of --voice, the photo becomes the first frame and the finished recording drives the lips
(FL2VA model, better picture). The clip then carries that exact recording, so the words cannot come out wrong:

  gpu-run --evict -- python3 -I h3_clip.py "The words." --name hook --image refs/me.png --speech hook.wav

Always run it through gpu-run: it starts its own ComfyUI, makes the clip, then stops that ComfyUI so the GPU is free.
Default is a turbo LoRA (4 steps, or 8 with --speech); --full uses 20 steps. --speech uses the FITQ build of H3; --int8 the older one. Clips land in out/h3/.
Only use the face and voice of someone who agreed to it. The built-in prompts describe a man at a podcast desk: edit SCENE and
the prompt text below for anyone or anywhere else.
"""
import argparse, json, math, os, shutil, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent))      # python3 -I leaves this folder out
from settings import COMFY, FITQ_DIR, PORT, comfy_env

SCENE = ("He sits at a podcast desk with a microphone on a boom arm, in a dark studio with a softly blurred monitor behind "
         "him and warm light from the left. Close-up, looking straight into the camera, relaxed and confident, small natural "
         "head movements and hand gestures. Static camera, one continuous shot. Only one person.")

a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument("words"); a.add_argument("--name", required=True)
a.add_argument("--image", required=True); a.add_argument("--voice")
a.add_argument("--speech", help="finished recording of the words; the lips follow it and --seconds is ignored")
a.add_argument("--seconds", type=float, default=7); a.add_argument("--mp", type=float, default=0.4)
a.add_argument("--full", action="store_true"); a.add_argument("--seed", type=int, default=1)
a.add_argument("--motion", help="2-15 s video of the person talking; the clip copies how they move")
a.add_argument("--int8", action="store_true", help="with --speech: use the older 34 GB model instead of FITQ (quicker with turbo)")
a.add_argument("--scene", default=SCENE); a.add_argument("--port", type=int, default=PORT)
a = a.parse_args()
if bool(a.voice) == bool(a.speech): sys.exit("give either --voice or --speech")
a.fitq = bool(a.speech) and not a.int8
if a.speech and a.motion: sys.exit("--motion only works with --voice")
if a.speech:
    a.seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                      HERE / a.speech], capture_output=True, text=True, check=True).stdout)
steps = 20 if a.full else 8 if a.speech else 4

BASE = f"http://127.0.0.1:{a.port}"
def call(path, body=None):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode() if body is not None else None,
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)

try:
    call("/system_stats"); sys.exit(f"port {a.port} is already in use; pick another with --port")
except (urllib.error.URLError, OSError): pass

w = round(math.sqrt(a.mp * 1e6 * 9 / 16) / 32) * 32
h = round(w * 16 / 9 / 32) * 32
frames = max(1, math.ceil((a.seconds * 24 - 5) / 17)) * 17 + 5      # H3 wants 17n+5 frames at 24 fps
for src in filter(None, (a.image, a.voice, a.speech, a.motion)): shutil.copy(HERE / src, COMFY / "input" / Path(src).name)

prompt = (f"The man in <Picture 1> speaks to the camera with the voice from <Audio 1>. {a.scene} "
          f'He says clearly, in English: "{a.words}" He starts speaking right away and says only these words. '
          "Clean close microphone sound. No music, no subtitles, no on-screen text.")
if a.motion:
    prompt += (" He moves the way the man in <Video 1> moves: the same calm posture, small head movements, natural blinks "
               "and pauses. Do not copy the words or the background of <Video 1>.")
if a.speech:   # layout from MiniMax's own prompt guide for first-frame video
    prompt = f"""For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.

integrated_multimodal_description: [Shot 1] Live-action footage in realistic photographic style, a real podcast recording filmed on a full-frame camera with a 50mm lens. A medium close-up of the young man in <Picture 1>, keeping his exact face, hair, clothing, microphone, background and lighting. Single continuous shot, one take, no cuts. The camera holds a static shot. The young man (S1), an adult male with a calm, warm mid-low voice and a conversational pace, looks into the lens and says: <d>[English] {a.words}</d> His lips, jaw and cheeks follow the cadence of the spoken audio exactly. He talks like someone explaining something to a friend: his head stays mostly still with slight, irregular nods on stressed words, his eyebrows lift a little and relax, he blinks naturally, and he takes a small breath between sentences. His shoulders move subtly with his breathing and his hands stay resting on the desk. Natural skin texture with visible pores and fine hair detail. When he finishes speaking he closes his mouth and holds a relaxed look at the lens.

overall_soundscape: Close, dry studio microphone sound with very quiet room tone.

non_diegetic_music: N/A"""
n = lambda cls, **i: {"class_type": cls, "inputs": i}
g = {
    "unet": n("UNETLoader", unet_name="minimax_h3_ref2va_pruned_int8_convrot.safetensors", weight_dtype="default"),
    "clip": n("CLIPLoader", clip_name="qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", type="minimax", device="default"),
    "vae": n("VAELoader", vae_name="minimax_h3_video_vae_int8_convrot.safetensors"),
    "avae": n("VAELoader", vae_name="minimax_h3_audio_vae_fp32.safetensors"),
    "img": n("LoadImage", image=Path(a.image).name),
    "aud": n("LoadAudio", audio=Path(a.voice or a.speech).name),
    "ref": n("MiniMaxH3ReferenceToVideo", clip=["clip", 0], vae=["vae", 0], audio_vae=["avae", 0], prompt=prompt,
             width=w, height=h, length=frames, ref_image_size="match",
             **{"ref_images.ref_image_0": ["img", 0], "ref_audios.ref_audio_0": ["aud", 0]}),
    "sampler": n("KSamplerSelect", sampler_name="res_multistep"),
    "noise": n("RandomNoise", noise_seed=a.seed),
    "lora": n("LoraLoaderModelOnly", model=["unet", 0], strength_model=1.0,
              lora_name="minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors"),
}
if a.motion:
    g["mvid"] = n("LoadVideo", file=Path(a.motion).name)
    g["mfrm"] = n("GetVideoComponents", video=["mvid", 0])
    g["ref"]["inputs"]["ref_videos.ref_video_0"] = ["mfrm", 0]
if a.speech:
    g["unet"]["inputs"]["unet_name"] = "minimax_h3_fl2va_int8_convrot.safetensors"
    if a.fitq: g["unet"]["inputs"]["unet_name"] = "minimax_h3_fl2va_pruned-fitq-compact-gptaq.safetensors"
    g["lora"]["inputs"]["lora_name"] = "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors"
    g["aud"]["inputs"]["audio"] = Path(a.speech).name
    g["fit"] = n("ImageScale", image=["img", 0], upscale_method="lanczos", width=w, height=h, crop="center")
    g["ref"] = n("MiniMaxH3ImageToVideo", clip=["clip", 0], vae=["vae", 0], prompt=prompt, width=w, height=h,
                 length=frames, first_frame=["fit", 0])
    g["lip"] = n("MiniMaxH3AddGuide", positive=["ref", 0], latent=["ref", 1], audio_vae=["avae", 0], audio=["aud", 0],
                 frame_idx=0)
model = ["unet", 0] if a.full else ["lora", 0]
if a.full: del g["lora"]
g |= {
    "sig": n("BasicScheduler", model=model, scheduler="simple", steps=steps, denoise=1.0),
    "guide": n("BasicGuider", model=model, conditioning=["lip" if a.speech else "ref", 0]),
    "run": n("SamplerCustomAdvanced", noise=["noise", 0], guider=["guide", 0], sampler=["sampler", 0],
             sigmas=["sig", 0], latent_image=["ref", 1]),
}

log = open(HERE / "h3-comfy.log", "w")
# The FITQ model and its add-on live outside ComfyUI, so only FITQ runs ever load that add-on.
extra = ["--extra-model-paths-config", str(FITQ_DIR / "paths.yaml"),
         "--whitelist-custom-nodes", "ComfyUI-FITQ", "--disable-cuda-malloc"] if a.fitq else []
srv = subprocess.Popen([COMFY / "venv/bin/python", "main.py", "--port", str(a.port), "--disable-all-custom-nodes", *extra],
                       cwd=COMFY, env=comfy_env(), stdout=log, stderr=subprocess.STDOUT)
try:
    for _ in range(120):
        if srv.poll() is not None: sys.exit("ComfyUI stopped while starting; see h3-comfy.log")
        try: call("/system_stats"); break
        except (urllib.error.URLError, OSError): time.sleep(1)
    else: sys.exit("ComfyUI did not start in 2 minutes; see h3-comfy.log")
    # the node wiring for picture+sound latents comes from the installed template, so it follows ComfyUI's own version
    t = json.loads(next(COMFY.glob("venv/lib/python3*/site-packages/comfyui_workflow_templates_json/templates/"
                                   "video_minimax_h3_r2v.json")).read_text())
    nodes = {x["id"]: x for x in t["nodes"]}; links = {l[0]: l for l in t["links"]}
    def origin(ident, slot_name):
        node = next(x for x in t["nodes"] if x["type"] == ident)
        l = links[next(i["link"] for i in node["inputs"] if i["name"] == slot_name)]
        return nodes[l[1]], l[2]
    names = {"SamplerCustomAdvanced": "run", "MiniMaxH3ReferenceToVideo": "ref"}
    def wire(ident):
        src, slot = origin(ident, "samples")
        if src["type"] in names: return [names[src["type"]], slot]
        key = src["type"].lower()
        inp = src["inputs"][0]; l = links[inp["link"]]
        g[key] = n(src["type"], **{inp["name"]: [names[nodes[l[1]]["type"]], l[2]]})
        return [key, slot]
    g["dv"] = n("VAEDecode", samples=wire("VAEDecode"), vae=["vae", 0])
    g["da"] = n("VAEDecodeAudio", samples=wire("VAEDecodeAudio"), vae=["avae", 0])
    g["mk"] = n("CreateVideo", images=["dv", 0], audio=["da", 0], fps=24)
    g["save"] = n("SaveVideo", video=["mk", 0], filename_prefix=f"h3/{a.name}", format="auto", codec="auto")
    t0 = time.time()
    try: pid = call("/prompt", {"prompt": g})["prompt_id"]
    except urllib.error.HTTPError as e: sys.exit("ComfyUI refused the job: " + e.read().decode()[:3000])
    print(f"{w}x{h}, {frames} frames ({frames/24:.1f}s), {steps} steps{'' if a.full else ' turbo'}", flush=True)
    while True:
        if srv.poll() is not None: sys.exit("ComfyUI died, probably out of memory; see h3-comfy.log")
        try: hist = call(f"/history/{pid}").get(pid)
        except (urllib.error.URLError, OSError): hist = None
        if hist: break
        time.sleep(3)
    if hist["status"]["status_str"] != "success":
        sys.exit("failed: " + json.dumps([m for m in hist["status"]["messages"] if m[0] == "execution_error"])[:3000])
    files = [f for o in hist["outputs"].values() for v in o.values() if isinstance(v, list) for f in v if isinstance(f, dict) and "filename" in f]
    out = HERE / "out/h3"; out.mkdir(parents=True, exist_ok=True)
    for f in files:
        dst = out / f"{a.name}-s{a.seed}{'-full' if a.full else ''}{'-fitq' if a.fitq else ''}{Path(f['filename']).suffix}"
        made = COMFY / "output" / f["subfolder"] / f["filename"]
        if a.speech:   # H3 re-creates the sound, so put the real recording back
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", made, "-i", HERE / a.speech, "-map", "0:v",
                            "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-af", "apad", "-shortest", dst], check=True)
            shutil.copy(made, dst.with_name(dst.stem + "-h3sound" + dst.suffix))
        else: shutil.copy(made, dst)
        print(f"{dst}  ({time.time()-t0:.0f}s)")
finally:
    srv.terminate()
    try: srv.wait(20)
    except subprocess.TimeoutExpired: srv.kill()
