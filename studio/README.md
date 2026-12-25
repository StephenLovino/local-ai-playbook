# One-GPU Studio

Run a local chat model, a voice model and a video model on **one graphics card**, without them fighting over it.

A 16 GB card holds one of them at a time. So the studio makes them take turns:

1. It asks before it touches anything.
2. It waits until your chat model has been quiet for a while, then unloads it.
3. It renders everything in your list: drawings, animated shots or clips.
4. It loads the same chat model again.

An AI agent on your local model can start a render, step aside for it, and carry on afterwards.

> **Status, December 2026:** these scripts come from a setup that renders on my PC. This cleaned-up copy passes its tests, but hasn't done a full render yet. If something breaks, please open an issue.

## What is in it

| Script | What it does |
|---|---|
| `jobs.py` | The queue: renders a list of clips or drawings with MiniMax H3, with the steps above |
| `anim.py` | Drawn animation in three stages: character sheets, first frames, animated shots |
| `h3_clip.py` | A talking clip from one photo and a recording. The recording drives the lips |
| `gen.py`, `narrate.py` | Speech in a cloned voice with VoxCPM2 |
| `score.py`, `ending.py` | Checks takes for wrong words, endings that rise like a question, and length. No GPU needed |
| `pipeline.py` | Generates every line of a script, checks it, and makes only the failed lines again |
| `gpu-run` | Runs any other command in turn |

No models are included; you download them from their makers.

## Before you start: the video model's licence

MiniMax H3 has its own licence. Read [the full text](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE). As of December 2026:

- **It does not cover the European Union, the United Kingdom, South Korea or the United States.** That includes showing what you made
  with it there. MiniMax takes [applications for a licence](https://platform.minimax.io/h3-license) from those places.
- A commercial product that uses it must show the name "MiniMax H3". Above 20 million US dollars of yearly revenue you need written permission.

The MIT licence of this repository covers only the scripts here.

## What you need

- Linux with systemd and an NVIDIA card. Developed on one PC: RTX 5060 Ti 16 GB, 30 GB of RAM.
- Python 3.12 or newer for the scripts. They use only the standard library, apart from the voice and checking tools.
- [ComfyUI](https://github.com/comfyanonymous/ComfyUI) installed in a `venv` inside its own folder, for pictures and video.
- `ffmpeg` for talking clips.
- Optional: a server for your chat model that can load and unload on request. See [docs/router.md](docs/router.md). To get a model
  running first, see [qwen4-local-setup](https://github.com/StephenLovino/qwen4-local-setup).

## Set up

```bash
cp settings.example.json settings.json
```

Open `settings.json` and set `comfy_dir` to your ComfyUI folder. What each setting means is explained in [settings.py](settings.py).

### Video models

Put these in ComfyUI's `models` folder, in the subfolder named in the table. From [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3):

| File | Folder | Size | Used by |
|---|---|---|---|
| `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | `text_encoders` | 15.7 GB | everything |
| `minimax_h3_video_vae_int8_convrot.safetensors` | `vae` | 2.8 GB | everything |
| `minimax_h3_audio_vae_fp32.safetensors` | `vae` | 0.6 GB | everything |
| `minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors` | `loras` | 2.0 GB | clips and shots with 8 steps |
| `minimax_h3_ref2va_pruned_int8_convrot.safetensors` | `diffusion_models` | 21.0 GB | drawings, and `h3_clip.py --voice` |
| `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors` | `loras` | 2.0 GB | `h3_clip.py --voice` without `--full`, and drawings with 8 steps or fewer |
| `minimax_h3_fl2va_int8_convrot.safetensors` | `diffusion_models` | 34.0 GB | `anim.py` shots, and `h3_clip.py --int8` |

The queue and `h3_clip.py --speech` use a much smaller build, FITQ. Keep it in a folder of its own, so ComfyUI loads its add-on only for these jobs:

```
ComfyUI-fitq/
  paths.yaml
  models/minimax_h3_fl2va_pruned-fitq-compact-gptaq.safetensors
  custom_nodes/ComfyUI-FITQ/
```

- The model (11.8 GB) is at [IHaBiS/MiniMax-H3-FITQ](https://huggingface.co/IHaBiS/MiniMax-H3-FITQ).
- The add-on is at [IHaBiS02/ComfyUI-FITQ](https://github.com/IHaBiS02/ComfyUI-FITQ). It is code that runs on your PC, so look at it first.
- `paths.yaml` holds the full path of that folder:

```yaml
fitq:
  base_path: /path/to/ComfyUI-fitq
  diffusion_models: models
  custom_nodes: custom_nodes
```

The folder is expected next to ComfyUI. Set `fitq_dir` if it is somewhere else.

### Voice

Download [openbmb/VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) into a folder named `VoxCPM2` here. Then make two environments,
because the checks and the voice model need different packages:

```bash
python3 -m venv .venv && .venv/bin/pip install voxcpm==2.0.3 torch==2.11.0 torchaudio==2.11.0 librosa soundfile
```

```bash
python3 -m venv .venv-checks && .venv-checks/bin/pip install faster-whisper soundfile numpy
```

Keep torch at 2.11.0: newer versions broke `voxcpm` 2.0.3 here.

## Use it

### Render a list of clips

```bash
python3 -I jobs.py start clips.json
```

```json
{"jobs": [{"name": "k1", "image": "refs/start.png", "prompt": "What happens in the shot.", "seconds": 5}]}
```

`image` is the first frame. Other options are at the top of [jobs.py](jobs.py). The queue asks before it unloads anything; answer with:

```bash
python3 -I jobs.py answer yes
```

`answer stop` ends a running queue, `status` shows where it is, and `wait` returns when it is over. Clips land in `out/jobs/`. A clip that
already exists is skipped, so you can start the same list again after a stop.

### Make a drawn short

[examples/one-slot.json](examples/one-slot.json) holds the characters and first frames of a one-minute story,
[examples/one-slot-shots.json](examples/one-slot-shots.json) the 15 shots, and [examples/one-slot.md](examples/one-slot.md) the script. Look at the results in
`out/anim/one-slot/` after each step:

```bash
python3 -I jobs.py start examples/one-slot.json --stage sheets
```

```bash
python3 -I jobs.py start examples/one-slot.json --stage keys
```

```bash
python3 -I jobs.py start examples/one-slot-shots.json
```

Add `--only k3,k4` to the drawing stages to redo single pictures; give them another `seed` first.

### Make a talking clip

```bash
./gpu-run --evict -- python3 -I h3_clip.py "The words." --name hook --image refs/me.png --speech refs/hook.wav --mp 0.7
```

The built-in description is of a man at a podcast desk. Edit the prompt in [h3_clip.py](h3_clip.py) for anyone else. `--evict` unloads your chat
model; unlike the queue, `gpu-run` does not load it again.

### Make narration

Copy [examples/voice.json](examples/voice.json), point it at your recording and its exact words, then:

```bash
python3 -I pipeline.py my-script.json --name my-video
```

## How long it takes

Measured on the RTX 5060 Ti at 640x1152:

| Job | Time |
|---|---|
| 3 s shot, FITQ, 8 steps | about 5 minutes |
| 4.5 s shot, FITQ, 8 steps | about 7 minutes |
| 5.9 s talking clip, FITQ, 8 steps | about 10 minutes |
| 5.9 s talking clip, FITQ, 20 steps (`--full`) | about 16 minutes |

## Good to know

- **Do not wrap `jobs.py` in `gpu-run`.** The queue takes the card itself and refuses to run inside another turn.
- A remote desktop can hold enough of the card to block a render. The queue waits 15 minutes, then gives up.
- A ComfyUI you open yourself does not take the lock. The queue asks it to free its memory when it is idle, but do not render in both.
- H3 adds gibberish when a talking clip has spare time. Transcribe the result.
- H3 draws text badly. Add titles and buttons in your video editor.
- If ComfyUI fails on `Python.h`, install `python3.12-dev`, or unpack its headers and set `python_headers`.

## Use it responsibly

Use only faces and voices of people who agreed to it, and say when something is AI-made.

## Tests

```bash
python3 -m unittest discover tests
```

They run the queue against a pretend card, chat server and ComfyUI, so they need no GPU and no models.
