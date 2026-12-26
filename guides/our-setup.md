# One PC at home, used from anywhere

**What you get:** your graphics card stays in one PC at home, and you use it from a laptop or phone wherever you are.
**What you need:** a PC with the graphics card, any everyday device, [Tailscale](https://tailscale.com/download) and, if you want to switch the PC on from outside, a smart plug.
**What it costs:** Tailscale's [personal plan](https://tailscale.com/pricing) is free. The plug is the only thing to buy.

```text
 laptop or phone  ---- Tailscale ---->  PC at home (the graphics card)
        |                                     ^
        +------ smart plug app ---> plug -----+  turns the power on
```

Think of the PC as your own server. It does the heavy work. The device in your hands only sends the request and shows the answer, so an old laptop is fine.

## Linux or Windows?

Mine runs Linux. Windows works too for chat and coding models: see the [setup guide](https://github.com/StephenLovino/qwen4-local-setup). The video and voice scripts in this repo are only tested on Linux.

## Set it up

1. **Get a model running on the PC first**, while you're sitting at it.
2. **Install Tailscale on the PC and on your laptop or phone**, and sign in with the same account. Each device gets a private address that works from anywhere.
   - On Windows, turn on [Run unattended](https://tailscale.com/kb/1088/run-unattended), so it stays connected when nobody is signed in. On Linux it already does.
   - Sign-ins expire. For the PC, you can [turn that off](https://tailscale.com/kb/1028/key-expiry), so it doesn't drop off while you're away.
3. **Turn on a way in.**
   - *SSH*, for commands and for connecting apps. Linux: install `openssh-server`. Windows 10 and 11: [Microsoft's guide](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse).
   - *Remote desktop*, to see the screen. On Windows, the built-in one [needs the Pro edition](https://support.microsoft.com/en-us/windows/how-to-use-remote-desktop-5fe128d5-8fb1-7a23-3b8a-41e636865e8c) on the PC.
4. **Make the PC start its AI by itself.** On Linux, a user service plus `loginctl enable-linger` starts it at boot, with nobody signed in.
5. **Stop the PC from sleeping** while you need it.
6. **Test it away from home.** Turn off Wi-Fi on your laptop, use your phone's hotspot, and connect. Do this before you travel.

## Why Tailscale?

Your laptop normally finds the PC only on your home Wi-Fi. Tailscale puts your own devices on one private network, wherever they are.

You don't open any ports on your router, and you shouldn't. An open remote desktop or AI server is visible to the whole internet.

## Why a smart plug?

A PC that is off can't answer, not even through Tailscale. The plug has its own app, so you can give the PC power from anywhere.

1. In the PC's BIOS, find the setting for what happens after a power cut. It's often called *Restore on AC Power Loss* or *AC Back*. Set it to **Power On**.
2. **Shut the PC down properly**, wait until it's off, then switch the plug off.
3. Switch the plug on. The PC should start by itself. Give it a few minutes.

**Be careful with the power.** Never switch the plug off while the PC is running: you can lose files. Use a plug, cord and voltage regulator rated for more than your PC draws under load, and don't chain extension cords. If anything gets hot, buzzes or smells, stop using it.

## Good to know

- An open remote desktop also uses graphics memory. On my PC, that was more than 2 GB. Sign out before a big job; closing the window may not be enough.
- If your home internet or power is down, you can't reach the PC. Nothing here fixes that.
- Whoever can sign in to your Tailscale account can reach your PC. Turn on two-step verification for the account you sign in with.

## Ask your AI to set it up

```text
Help me use my home PC's graphics card from my laptop and phone, wherever I am. Read https://github.com/StephenLovino/local-ai-playbook/blob/main/guides/our-setup.md first. Ask what system my PC runs and which devices I use. Then guide me one step at a time through Tailscale, a way to connect, and switching the PC on with a smart plug. Never ask me to open a port on my router. Finish by testing it from my phone's hotspot.
```

You do this [at your own risk](../README.md#at-your-own-risk).
