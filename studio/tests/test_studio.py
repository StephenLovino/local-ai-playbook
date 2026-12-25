"""The whole queue against a pretend card, router, systemd and ComfyUI. No GPU, no models, nothing of yours is touched.

  python3 -m unittest discover tests
"""
import fcntl, json, os, socket, subprocess, sys, tempfile, threading, time, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

COMFY = '''
import json, os, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
here = os.path.dirname(os.path.abspath(__file__)); t = {}
class H(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def out(s, o): b = json.dumps(o).encode(); s.send_response(200); s.end_headers(); s.wfile.write(b)
    def do_POST(s):
        g = json.loads(s.rfile.read(int(s.headers["Content-Length"])))["prompt"]; t["p"] = time.time()
        t["ext"] = "png" if g["save"]["class_type"] == "SaveImage" else "mp4"
        open(here + "/prompts.jsonl", "a").write(json.dumps(g) + "\\n")
        print(" 50%| 4/8 [00:01<00:01]\\n 50%| 10/20 [00:01<00:01]", flush=True); s.out({"prompt_id": "p"})
    def do_GET(s):
        if "history" not in s.path: return s.out({})
        if os.path.exists(here + "/hang") or time.time() - t["p"] < 1: return s.out({})
        s.out({"p": {"status": {"status_str": "success", "messages": []},
                     "outputs": {"o": {"images": [{"filename": "a." + t["ext"], "subfolder": ""}]}}}})
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[sys.argv.index("--port") + 1])), H).serve_forever()
'''
NODES = {"nodes": [{"id": 1, "type": "SamplerCustomAdvanced", "inputs": []},
                   {"id": 2, "type": "SplitAV", "inputs": [{"name": "av_latent", "link": 1}]},
                   {"id": 3, "type": "VAEDecode", "inputs": [{"name": "samples", "link": 2}]},
                   {"id": 4, "type": "VAEDecodeAudio", "inputs": [{"name": "samples", "link": 3}]}],
         "links": [[1, 1, 0, 2, 0, "LATENT"], [2, 2, 0, 3, 0, "LATENT"], [3, 2, 1, 4, 0, "LATENT"]]}


def port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]


class Studio(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); t = self.t = Path(tmp.name)
        for f in REPO.iterdir():                                  # a copy, so results never land in the real out/
            if f.is_file(): (t / f.name).write_bytes(f.read_bytes())
        c = self.comfy = t / "ComfyUI"; tpl = c / "venv/lib/python3.12/site-packages/comfyui_workflow_templates_json/templates"
        for d in (tpl, c / "venv/bin", c / "input", c / "output", t / "bin"): d.mkdir(parents=True)
        (tpl / "video_minimax_h3_r2v.json").write_text(json.dumps(NODES)); (c / "main.py").write_text(COMFY)
        for e in ("mp4", "png"): (c / f"output/a.{e}").write_bytes(b"made by the pretend ComfyUI")
        self.script(c / "venv/bin/python", f'exec "{sys.executable}" "$@"')
        self.script(t / "bin/nvidia-smi", f'cat "{t}/used"'); (t / "used").write_text("14600\n")
        self.script(t / "bin/systemctl", f'[ -f "{t}/unit" ] && kill -0 "$(cat "{t}/unit")" 2>/dev/null')
        (t / "bin/systemd-run").write_text(f'''#!{sys.executable}
import os, subprocess, sys
a = sys.argv[1:]; env = {{k: v for k, v in os.environ.items() if k not in ("STUDIO_SETTINGS", "GPU_TURN_HELD")}}   # a service inherits nothing
while a[0].startswith("-"):
    o = a.pop(0)
    if o.startswith("--setenv="): k, v = o[9:].split("=", 1); env[k] = v
# double fork, so a finished queue is not a zombie that still looks alive
if os.fork() == 0:
    os.setsid(); n = os.open(os.devnull, os.O_RDWR); [os.dup2(n, i) for i in range(3)]     # let go of the caller's pipes
    p = subprocess.Popen(a, env=env, stdout=open("{t}/unit.log", "w"), stderr=subprocess.STDOUT)
    open("{t}/unit", "w").write(str(p.pid)); p.wait(); os._exit(0)
import time; time.sleep(.5)
''')
        (t / "bin/systemd-run").chmod(0o755)
        r = self.router = {"active": "qwen", "events": [], "fail": False}; test = self

        class R(BaseHTTPRequestHandler):
            def log_message(s, *a): pass
            def out(s, code, o): b = json.dumps(o).encode(); s.send_response(code); s.end_headers(); s.wfile.write(b)
            def do_GET(s): s.out(200, {"active": r["active"], "title": r["active"] and "Qwen", "phase": "ready", "inflight": 0})
            def do_POST(s):
                load = "switch" in s.path; r["events"].append(("load" if load else "stop", test.held()))
                if load and r["fail"]: return s.out(503, {"error": "only 3 GB of RAM free"})
                r["active"] = "qwen" if load else None; (t / "used").write_text("14600\n" if load else "500\n"); s.out(200, {})
        h = ThreadingHTTPServer(("127.0.0.1", 0), R); threading.Thread(target=h.serve_forever, daemon=True).start()
        self.addCleanup(h.server_close); self.addCleanup(h.shutdown)
        self.lock = t / "state/gpu.lock"; self.lock.parent.mkdir()
        (t / "s.json").write_text(json.dumps({"comfy_dir": str(c), "router_url": f"http://127.0.0.1:{h.server_port}", "lock": str(self.lock),
                                              "comfy_port": port(), "other_comfy_url": f"http://127.0.0.1:{port()}", "quiet_seconds": 1}))
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GPU_")} | {
            "STUDIO_SETTINGS": str(t / "s.json"), "PATH": f"{t}/bin:{os.environ['PATH']}"}
        (t / "refs").mkdir(); (t / "refs/x.png").write_bytes(b"x")
        self.clips(["a"])
        self.addCleanup(lambda: self.sh("jobs.py", "answer", "stop"))

    def script(self, path, body): path.write_text(f"#!/bin/sh\n{body}\n"); path.chmod(0o755)
    def clips(self, names, **kw):
        (self.t / "clips.json").write_text(json.dumps({"jobs": [{"name": n, "image": "x.png", "prompt": "p", "seconds": 3} | kw for n in names]}))
    def sh(self, script, *args, **env):
        return subprocess.run([sys.executable, "-I", script, *args], cwd=self.t, env=self.env | env, capture_output=True, text=True, timeout=60)
    def held(self):
        with open(self.lock, "a+") as f:
            try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return False
            except BlockingIOError: return True
    def state(self, name="clips"): return json.loads((self.t / f"out/jobs/{name}.state.json").read_text())
    def until(self, phase, name="clips"):
        end = time.time() + 20
        while time.time() < end:
            try:
                if self.state(name)["phase"] == phase: return
            except (OSError, ValueError): pass
            time.sleep(.05)
        self.fail(f"never reached {phase}: {self.state(name)}")

    def test_ask_unload_render_reload(self):
        self.clips(["a", "b"]); self.assertEqual(self.sh("jobs.py", "start", "clips.json").returncode, 0)
        self.until("asking"); self.assertEqual(self.router["events"], []); self.assertFalse(self.held())
        self.sh("jobs.py", "answer", "yes"); w = self.sh("jobs.py", "wait"); s = self.state()
        self.assertEqual((w.returncode, s["phase"]), (0, "done"), w.stdout)
        self.assertEqual([j["status"] for j in s["jobs"]], ["done", "done"])
        self.assertEqual(self.router["events"], [("stop", True), ("load", False)])      # unloaded in our turn, loaded after it
        self.assertTrue((self.t / "out/jobs/a-s1-turbo.mp4").exists()); self.assertFalse(self.held())
        self.router["events"].clear(); self.sh("jobs.py", "start", "clips.json", "--yes"); self.sh("jobs.py", "wait")
        self.assertEqual(self.router["events"], [])                                     # clips exist, so nothing is unloaded

    def test_no_means_nothing_happens(self):
        self.sh("jobs.py", "start", "clips.json"); self.until("asking"); self.sh("jobs.py", "answer", "no")
        self.assertEqual(self.sh("jobs.py", "wait").returncode, 1); self.assertEqual(self.router["events"], [])

    def test_stop_loads_the_model_again_and_ends_a_chain(self):
        (self.comfy / "hang").touch(); self.sh("jobs.py", "start", "clips.json", "--yes"); self.until("render")
        self.sh("jobs.py", "answer", "stop"); self.assertEqual(self.sh("jobs.py", "wait").returncode, 1)
        self.assertEqual((self.state()["phase"], self.router["active"]), ("stopped", "qwen")); self.assertFalse(self.held())

    def test_failed_reload_is_reported(self):
        self.router["fail"] = True; self.sh("jobs.py", "start", "clips.json", "--yes"); self.sh("jobs.py", "wait")
        self.assertIn("did not load again: only 3 GB of RAM free", self.state()["note"])

    def test_works_without_a_router(self):
        s = json.loads((self.t / "s.json").read_text()); (self.t / "s.json").write_text(json.dumps(s | {"router_url": f"http://127.0.0.1:{port()}"}))
        (self.t / "used").write_text("500\n"); self.sh("jobs.py", "start", "clips.json", "--yes")
        self.assertEqual(self.sh("jobs.py", "wait").returncode, 0, self.state()["note"])

    def test_drawings(self):
        (self.t / "x.json").write_text(json.dumps({"style": "s", "keys": [{"name": "k1", "prompt": "{{STYLE}}"}, {"name": "k2", "prompt": "p"}]}))
        self.sh("jobs.py", "start", "x.json", "--yes", "--stage", "keys", "--only", "k2")
        self.assertEqual(self.sh("jobs.py", "wait").returncode, 0, (self.t / "unit.log").read_text())
        self.assertEqual([j["name"] for j in self.state("x-keys")["jobs"]], ["k2"])
        self.assertTrue((self.t / "out/anim/x/k2.png").exists()); self.assertEqual(self.router["active"], "qwen")

    def test_talking_clip(self):
        r = self.sh("gpu-run", "--evict", "--", sys.executable, "-I", "h3_clip.py", "Hello.", "--name", "hi", "--image", "refs/x.png", "--voice", "refs/x.png")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertTrue((self.t / "out/h3/hi-s1.mp4").exists())

    def test_queue_refuses_to_wait_for_itself(self):
        for cmd in (["start", "clips.json", "--yes"], ["run", "clips.json", "--yes"], ["wait"]):
            r = self.sh("gpu-run", "--evict", "--", sys.executable, "-I", "jobs.py", *cmd)
            self.assertNotEqual(r.returncode, 0); self.assertIn("Run jobs.py without gpu-run", r.stderr)
        self.assertFalse((self.t / "unit").exists()); self.assertFalse(self.held())

    def test_gpu_run_refuses_to_nest(self):
        r = self.sh("gpu-run", "--evict", "--", sys.executable, "-I", "gpu-run", "--", "true")
        self.assertEqual(r.returncode, 6); self.assertIn("without gpu-run", r.stderr)

    def test_gpu_run(self):
        r = self.sh("gpu-run", "--", "true"); self.assertEqual(r.returncode, 3); self.assertEqual(self.router["events"], [])
        self.assertEqual(self.sh("gpu-run", "--evict", "--", "sh", "-c", "exit 7").returncode, 7)
        self.assertEqual(self.router["events"], [("stop", True)]); self.assertFalse(self.held())
        with open(self.lock, "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX); self.assertEqual(self.sh("gpu-run", "--wait", "1", "--", "true").returncode, 4)

    def test_mistakes_are_refused_before_anything_starts(self):
        for kw in ({"steps": 4}, {"image": "nope.png"}, {"name": "../x"}, {"prompt": ""}):
            self.clips(["a"], **kw); self.assertNotEqual(self.sh("jobs.py", "start", "clips.json", "--yes").returncode, 0, kw)
        self.clips(["a", "a"]); self.assertNotEqual(self.sh("jobs.py", "start", "clips.json", "--yes").returncode, 0)
        (self.t / "s.json").write_text('{"comfy_dri": "x"}'); self.assertIn("comfy_dri", self.sh("jobs.py", "status").stderr)

    def test_examples_and_settings_agree(self):
        d = json.loads((REPO / "examples/one-slot.json").read_text()); s = json.loads((REPO / "examples/one-slot-shots.json").read_text())
        keys = {f"out/anim/one-slot/{k['name']}.png" for k in d["keys"]}
        self.assertEqual({j["image"] for j in s["jobs"]}, keys)
        os.environ["STUDIO_SETTINGS"] = str(REPO / "settings.example.json"); import settings
        self.assertEqual(json.loads((REPO / "settings.example.json").read_text()), settings.DEFAULTS)


if __name__ == "__main__": unittest.main()
