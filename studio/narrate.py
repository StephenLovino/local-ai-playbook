"""Generate several takes of each line in a script, matched to an approved take.
  .venv/bin/python narrate.py examples/voice.json out/name --takes 5
lines.json: {"ref","prompt","prompt_text","lines":[{"id","text","max_s"}]}
"""
import argparse, json, os, sys
os.environ.setdefault("HF_HUB_OFFLINE", "1")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))      # python3 -I leaves this folder out
from settings import VOICE_MODEL
import numpy as np, soundfile as sf, torch
from voxcpm import VoxCPM
p = argparse.ArgumentParser(); p.add_argument("spec"); p.add_argument("out")
p.add_argument("--takes", type=int, default=5); p.add_argument("--seed", type=int, default=1); a = p.parse_args()
c = json.load(open(a.spec)); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
m = VoxCPM(str(VOICE_MODEL), zipenhancer_model_path=None, enable_denoiser=False, optimize=False)
sr = m.tts_model.sample_rate
for l in c["lines"]:
    for s in range(a.seed, a.seed + a.takes):
        torch.manual_seed(s); torch.cuda.manual_seed_all(s)
        w = np.asarray(m.generate(text=l["text"], reference_wav_path=c["ref"], prompt_wav_path=c["prompt"], prompt_text=c["prompt_text"])).squeeze()
        loud = np.flatnonzero(abs(w) > .01 * abs(w).max() + .004)
        spoken = (loud[-1] - loud[0]) / sr if loud.size else 0
        sf.write(out / f"{l['id']}-s{s}.wav", w, sr)
        print(f"{l['id']}-s{s} spoken {spoken:.2f}s / {l['max_s']}s {'fits' if spoken <= l['max_s'] else 'LONG'}", flush=True)
