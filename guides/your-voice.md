# Narrate in your own voice

**What you get:** narration that sounds like you, from about 20 seconds of recording.
**What you need:** Linux and an NVIDIA card. The voice model, VoxCPM2, used about 6.6 GB of graphics memory here.
**What it costs:** electricity. VoxCPM2 is free under the Apache 2.0 licence.

1. **Record yourself for about 20 seconds** in a quiet room, talking the way you want to sound. A stiff recording gives a stiff voice.
2. **Write down the exact words** you said.
3. **[Set up the voice tools](../studio/README.md#voice)** in the studio.
4. **Write your script in short sentences.** Set a maximum length for each line, so it fits its scene.
5. **Run the pipeline.** It makes several takes of each line, checks them, and makes the failed lines again.
6. **Listen before you use one.** The checks find wrong words and odd endings. Only your ears can tell whether it sounds natural.

Clone only your own voice, or one you have clear permission to use, and tell people when a voice is AI-made.

## Ask your AI to set it up

```text
Help me make narration in my own voice on my PC. Read https://github.com/StephenLovino/local-ai-playbook/blob/main/guides/your-voice.md and the "Voice" section of studio/README.md first. Confirm that the voice is mine or that I have permission, check my graphics card, then guide me one step at a time.
```
