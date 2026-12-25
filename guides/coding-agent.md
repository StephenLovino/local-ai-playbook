# Code with your own model

**What you get:** a coding agent that works in your files and runs on your graphics card, with no usage limits.
**What you need:** a running local model. If you don't have one, start with [qwen4-local-setup](https://github.com/StephenLovino/qwen4-local-setup).
**What it costs:** electricity.

## Pick your agent

- **Codex:** follow [Codex, through opencodex](https://github.com/StephenLovino/qwen4-local-setup#codex-app-or-cli-through-opencodex) in the setup guide.
- **Claude Code:** use the script below. It keeps its own settings and history, so your normal Claude Code stays as it is.

## Claude Code on a local model (Linux and Mac)

Your model server must offer Anthropic's `/v1/messages` address. This was tested with Basalt. Check your server's documentation for others.

```bash
LOCAL_AI_URL=http://127.0.0.1:8092 LOCAL_AI_MODEL=your-model-name ./tools/claude-local
```

Set `LOCAL_AI_CONTEXT` to the context size your server was started with, or long chats will fail.

## What to expect

- **Good at:** small features, tests, explaining code, renaming, scripts, and work you want to keep on your PC.
- **Weaker at:** big changes across many files, unfamiliar libraries, and long plans. Use a frontier model for those.
- **Commit first.** A smaller model makes more mistakes, and git lets you undo them.
- On cards with 8 GB or less, reading a large project can take minutes. Chat works better there.

## Ask your AI to set it up

```text
Help me use my local AI model as a coding agent. Read https://github.com/StephenLovino/local-ai-playbook/blob/main/guides/coding-agent.md first. Ask which model server I run and which agent I want, then guide me one step at a time. Back up any settings file before you change it.
```
