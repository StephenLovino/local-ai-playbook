# Make videos faster with Google Flow

**What you get:** short videos in minutes instead of a long local render.
**What you need:** a Google account. Any computer works.
**What it costs:** free up to a daily limit. As of December 2026, Google gives 50 Flow credits a day without a subscription. How many videos that makes
depends on the model you pick. See [Google's page about credits](https://support.google.com/flow/answer/16526234).

Let your local AI do the part that needs no limit, the writing, and spend the credits only on the final shots.

1. **Plan with your local model.** Give it the prompt below. It writes a shot list and one prompt per shot.
2. **Make the first frame of each shot as an image** and fix it until it looks right. A wrong picture makes a wrong video.
3. **Open [Google Flow](https://labs.google/fx/tools/flow)**, add the first frame, paste that shot's prompt, and generate.
4. **Start with the shot that matters most**, in case the credits run out.
5. **Edit the clips together** and add your own voice. See [your voice](your-voice.md).

## Good to know

- Without a subscription, video can be unavailable from about 2 to 5 PM UTC. Images still work then.
- This goes through Google, so don't upload anything private.
- **Click the buttons yourself.** Google's [terms](https://policies.google.com/terms) limit automated access and forbid bypassing its protections. We could not
  confirm that a browser robot is allowed in Flow, and it could cost you your Google account. The same goes for switching accounts to get around the limit.

## Prompt for your local AI

```text
Write a shot list for a [30]-second vertical video about [topic]. For each shot give: length in seconds, what we see in the first frame, what moves, the camera, and the narration. Then write one image prompt for the first frame and one video prompt for each shot. Describe the same character with exactly the same words every time. Put no readable text in the pictures. Mark the three most important shots.
```
