"""Where things are on this PC. Copy settings.example.json to settings.json and change what differs.

Every script reads the same file, so gpu-run, the video queue and the voice tools agree on the lock and the limits.
STUDIO_SETTINGS can point at another file.
"""
import json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULTS = {
    "comfy_dir": "~/ComfyUI",                    # ComfyUI, with its Python in venv/
    "fitq_dir": "",                              # folder with FITQ's paths.yaml; empty: next to ComfyUI, in ComfyUI-fitq
    "python_headers": "",                        # only when Python.h is missing: a folder that holds python3.12/Python.h
    "voice_model": "VoxCPM2",                    # folder of the VoxCPM2 model, from this folder or absolute
    "router_url": "http://127.0.0.1:8092",       # the program that loads your LLM (docs/router.md); fine if none runs
    "comfy_port": 8199,                          # our own ComfyUI; keep it different from the one you open yourself (8188)
    "other_comfy_url": "http://127.0.0.1:8188",  # a ComfyUI you open yourself; asked to free its memory when it is idle
    "lock": "~/.local/state/gpu-turn.lock",      # one lock for everything that uses the card
    "free_mib": 2500,                            # below this much used memory the card counts as free
    "quiet_seconds": 15,                         # how long the LLM must be idle before it is unloaded
    "card_wait_seconds": 900,                    # give up when something else keeps the card this long
}


def _load():
    path = Path(os.environ.get("STUDIO_SETTINGS") or HERE / "settings.json").expanduser()
    try: mine = json.loads(path.read_text())
    except FileNotFoundError:
        if "STUDIO_SETTINGS" in os.environ: sys.exit(f"settings: {path} does not exist")
        mine = {}
    except ValueError as e: sys.exit(f"settings: {path} is not valid JSON: {e}")
    unknown = sorted(set(mine) - set(DEFAULTS))
    if unknown: sys.exit(f"settings: {path} has unknown names: {', '.join(unknown)}")
    return DEFAULTS | mine


_s = _load()
COMFY = Path(_s["comfy_dir"]).expanduser()
FITQ_DIR = Path(_s["fitq_dir"]).expanduser() if _s["fitq_dir"] else COMFY.parent / "ComfyUI-fitq"
VOICE_MODEL = HERE / Path(_s["voice_model"]).expanduser()
ROUTER = os.environ.get("GPU_ROUTER") or _s["router_url"].rstrip("/")
OTHER_COMFY = _s["other_comfy_url"].rstrip("/")
LOCK = os.path.expanduser(os.environ.get("GPU_LOCK") or _s["lock"])
FREE_MIB = int(os.environ.get("GPU_FREE_MIB") or _s["free_mib"])
PORT, QUIET, CARD_WAIT = _s["comfy_port"], _s["quiet_seconds"], _s["card_wait_seconds"]
HELD = "GPU_TURN_HELD"      # gpu-run and the queue set this for what they start, so nothing inside waits for its own turn


def comfy_env():
    """ComfyUI compiles small helpers and needs Python.h; this adds unpacked headers when the system has none."""
    h = _s["python_headers"] and str(Path(_s["python_headers"]).expanduser())
    return os.environ | ({"CPATH": f"{h}/python3.12:{h}"} if h else {})
