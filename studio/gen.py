"""Generate takes of a line in a cloned voice with VoxCPM2 (local model, no network).

  .venv/bin/python gen.py "Line to say." --ref refs/voice.wav --name test --takes 6
                          [--style "calm, conversational"] [--seed 1]

Cloning uses the reference clip only: adding a prompt clip makes the model read
the style instruction aloud. Pitch varies by seed, so make several takes; they
are listed by distance from the target median pitch: the reference's own, unless you give --target-hz. That does not check the words:
listen to (or transcribe) a take before using it.
"""
import argparse, json, os, sys, time
from pathlib import Path
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import librosa, numpy as np, soundfile as sf, torch
from voxcpm import VoxCPM

sys.path.insert(0, str(Path(__file__).resolve().parent))      # python3 -I leaves this folder out
from settings import HERE, VOICE_MODEL

p = argparse.ArgumentParser()
p.add_argument("text"); p.add_argument("--name", default="take")
p.add_argument("--takes", type=int, default=6); p.add_argument("--seed", type=int, default=1)
p.add_argument("--ref", required=True)
p.add_argument("--style", default=""); p.add_argument("--target-hz", type=float)
a = p.parse_args()

def pitch(y, sr, n=1024, h=160):
    """Median pitch by windowed autocorrelation (pyin found too few voiced frames)."""
    F = librosa.util.frame(y, frame_length=n, hop_length=h).T
    F = F - F.mean(1, keepdims=True)
    e, win = (F**2).mean(1), np.hanning(n)
    ac = np.fft.irfft(abs(np.fft.rfft(F * win, 2 * n))**2)[:, :n]
    w = np.fft.irfft(abs(np.fft.rfft(win, 2 * n))**2)[:n]
    r = ac / (ac[:, :1] + 1e-12) / (w / w[0] + 1e-6)
    lo, hi = sr // 300, sr // 60
    k = r[:, lo:hi].argmax(1) + lo
    ok = (r[np.arange(len(r)), k] > .6) & (e > np.percentile(e, 95) * .01)
    return float(np.median(sr / k[ok])) if ok.any() else float("nan")

y, sr = librosa.load(a.ref, sr=16000)
own = pitch(y, sr); target = a.target_hz or own
print(f"reference median pitch {own:.1f} Hz", flush=True)
t = time.time()
m = VoxCPM(str(VOICE_MODEL), zipenhancer_model_path=None, enable_denoiser=False, optimize=False)
rate = m.tts_model.sample_rate
print(f"loaded in {time.time()-t:.1f}s, {rate} Hz", flush=True)
text = f"({a.style}){a.text}" if a.style else a.text
out = HERE / "out" / a.name; out.mkdir(parents=True, exist_ok=True)
rows = []
for s in range(a.seed, a.seed + a.takes):
    torch.manual_seed(s); torch.cuda.manual_seed_all(s)
    t = time.time(); w = np.asarray(m.generate(text=text, reference_wav_path=a.ref)).squeeze()
    el = time.time() - t; f = out / f"{a.name}-s{s}.wav"; sf.write(f, w, rate)
    hz = pitch(librosa.resample(w, orig_sr=rate, target_sr=16000), 16000)
    rows.append(dict(file=f.name, seed=s, seconds=round(len(w)/rate, 2), gen_s=round(el, 1),
                     hz=round(hz, 1), semitones_off=round(float(12*np.log2(hz/target)), 2), peak=round(float(abs(w).max()), 3)))
    print(rows[-1], flush=True)
# takes with no measurable pitch (whispered or noisy) go last
rows.sort(key=lambda r: abs(r["semitones_off"]) if r["semitones_off"] == r["semitones_off"] else 1e9)
(out / "takes.json").write_text(json.dumps(dict(text=text, ref=a.ref, takes=rows), indent=1))
print("closest to target:", rows[0]["file"], "| peak GPU GB", round(torch.cuda.max_memory_allocated()/1e9, 1))
