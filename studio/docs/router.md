# Working with your LLM server

The studio asks a small program, the *router*, which model is loaded, and tells it to unload or load one. Without a router
everything still works, but then you stop your LLM yourself before a render.

Any server can take this role if it answers on `router_url` (default `http://127.0.0.1:8092`):

| Request | What it must do |
|---|---|
| `GET /router/status` | Answer `{"active": "qwen", "title": "Qwen4 Base", "phase": "ready", "inflight": 0}`. `active` and `title` are `null` when nothing is loaded. `phase` is `loading` while a model loads. `inflight` counts requests that are being answered. |
| `POST /router/stop` | Finish the running requests, unload the model, then answer. |
| `POST /router/switch?to=qwen` | Load that model and answer when it is ready. On failure, answer 503 with `{"error": "why"}`. |

## Share the lock

The router should also take the lock before it loads a model. Otherwise a chat message in the middle of a render loads a model
on top of it. In Python:

```python
import fcntl, os, time
f = open(os.path.expanduser("~/.local/state/gpu-turn.lock"), "a+")
end = time.time() + 180
while True:
    try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); break
    except BlockingIOError:
        if time.time() > end:
            f.seek(0); raise RuntimeError(f"the GPU is busy with {f.read()}")
        time.sleep(.5)
f.seek(0); f.truncate(); f.write(f"llm (pid {os.getpid()})"); f.flush()
# load the model here, then f.close()
```

Hold it only while loading. A loaded model does not keep the lock, which is how a render can take it and ask for the unload.
