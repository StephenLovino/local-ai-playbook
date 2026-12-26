# Make a talking video from one photo

**What you get:** a short vertical video where you talk, with captions and graphics, without filming it again.
**What you need:** a photo of yourself, about 20 seconds of your voice, and Claude Code or another coding agent for the edit.
**What it costs:** nothing extra to edit. The talking clip uses your own card, or credits in an online tool.

My last one is 28 seconds long, and my face is on screen for about 7 of them. The rest is graphics made in code. So you only need a few seconds of AI video.

## The steps

1. **Write the script.** Say the hook and the ending on camera. Let graphics show everything in between.
2. **Record or make the voice.** Read it yourself, or use [your own cloned voice](your-voice.md). Finish the voice first, because the lips follow it.
3. **Make the talking clips**, one for the hook and one for the ending:
   - **On your own card:** [`h3_clip.py`](../studio/README.md#make-a-talking-clip) takes one photo and your recording. A 6-second clip took about 10 minutes on an RTX 5060 Ti. It needs Linux, and the model's licence leaves out the EU, UK, South Korea and US. [Check that first](../studio/README.md#before-you-start-the-video-models-licence).
   - **Online:** [Google Flow](google-flow.md) works on any computer. I liked its face movement more.
4. **Check the clip.** Watch the eyes and mouth, and listen to every word. AI clips can stumble or add words.
5. **Join the clips and the voice** into one recording.
6. **Edit it with your coding agent.** [HyperFrames](https://github.com/heygen-com/hyperframes) is a free, open-source tool that turns web pages into video, and it comes with skills for talking videos. Install them with `npx skills add heygen-com/hyperframes`, then give your agent the prompt below.
7. **Watch the whole thing** before you post it.

## What makes the edit work

- The face announces an idea. The screen then shows it.
- Change the picture every 2 to 3 seconds.
- Use five words or fewer per caption, with the most important word big.
- Play one quiet sound per scene change, not per word.

My edit used a free Claude Code kit called Canvas, which is built on HyperFrames. It isn't mine, so it isn't included here.

## Be fair

Use only your own face and voice, or ones you have clear permission to use. Tell people when a clip is AI-made; many platforms require a label.

## Prompt for your coding agent

```text
Edit my talking video at [path] into a 9:16 short with HyperFrames (https://github.com/heygen-com/hyperframes). First transcribe it and show me a plan: which words stay on my face, and which graphic shows each of the other ideas. Keep my face for the hook and the ending only. Change the picture every 2 to 3 seconds. Use captions of five words or fewer with the key word large, and one quiet sound per scene change. Wait for my OK before you build. Then show me still frames before the full render. Don't upload or post anything.
```

You do this [at your own risk](../README.md#at-your-own-risk).
