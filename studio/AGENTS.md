# Notes for AI agents

Setup and commands are in [README.md](README.md). These are the rules that prevent the usual accidents.

- **Ask the user before every render.** It unloads their model and slows the desktop. `jobs.py start` asks by itself; use `--yes`
  only when the user has just agreed.
- **Never wrap `jobs.py` in `gpu-run`.** The queue takes the card itself. Wrapped, it would wait for its own turn, so it refuses.
  `gpu-run` is for `h3_clip.py`, `gen.py`, `narrate.py` and other single commands. `pipeline.py` calls it on its own.
- **If you run on the local model yourself, you stop when it unloads.** Start the queue, start `jobs.py wait` as a background task if
  your app can wake you when it ends, tell the user, and end your turn. Do not poll: every request restarts the quiet time the queue
  waits for. The queue is a user service, so it goes on without you and loads the model again at the end.
- **One stage at a time.** For drawings, look at the result of each stage before the next: `sheets`, `keys`, then `shots`.
  `jobs.py wait` exits 1 after a stop or a failure, so a chain with `&&` ends there.
- **Write a shot's prompt from the picture as it was drawn**, not as it was planned.
- **Transcribe every talking clip**, and let the user judge voices and movement. Numbers do not show whether something looks natural.
- **Private files stay in `refs/`, `out/` and `settings.json`**, which git ignores. Never add faces, voices or generated clips to git.
- Run `python3 -m unittest discover tests` after a change. It needs no GPU.
