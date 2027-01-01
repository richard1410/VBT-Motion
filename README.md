# VBT-Motion

**Full-body motion capture with the webcam or phone you already own. For VRChat and other SteamVR games, VTubing, Blender, or anything that reads VMC or BVH. Free, open source, and yours to change.**

**[Download](https://github.com/richard1410/VBT-Motion/releases/latest)** for Windows, [Linux](#on-linux) or Android | [Full guide](docs/GUIDE.md) | [Report a problem](https://github.com/richard1410/VBT-Motion/issues) | [Português](LEIA-ME.md)

![The app in test mode: a stick figure waves and bends its fingers, and two drawn hands on the side copy every finger](docs/demo.gif)

*That's the built-in test dummy, so you can check your setup before buying anything. SteamVR's status is simulated in this recording.*

## Why this exists

This started with a phone, a PC and no headset.

Maybe you know the feeling. You see people dancing in VRChat, sitting down next to each other, waving with their real hands, and you want to be there too. Then you look up what it costs. A headset. Trackers. Base stations. For a lot of us, that's simply not going to happen this year, or the next one.

What's left is usually paid camera software: expensive, slow, and sometimes the only option you have. If you have a disability, even that may have been built without ever thinking of you.

We think you deserve better than that. Your body is already enough to be there, whether you dance, sit, use a wheelchair, have one hand, or have hands that shake. And what you can afford shouldn't decide whether you get to move.

So we're building the thing we wished existed, and giving it away:

- **It works with what you have.** A webcam or a phone is enough. No headset needed: you can play on your monitor.
- **It sees all of you.** Body, hands, fingers and face, with no trackers to buy.
- **It's really free.** No trial, no subscription, no account.
- **It's private.** Your camera shows your home and your body. The video stays on your PC. The one exception is if you choose to send your phone's camera over the internet, and the app tells you when that's the case.

## What do you have at home?

| You have | You get |
|---|---|
| A webcam or a phone | Body, hands, fingers and face, playing on your monitor |
| Two cameras | The same, with depth that is measured instead of estimated |
| A Quest, playing on the Quest itself | Hips and feet, sent over Wi-Fi. Hands and fingers come from the Quest |
| A Quest, Index or Vive connected to a PC | Hips and feet inside SteamVR. Hands come from your controllers, or from the Quest's own hand tracking |
| A VR Box style phone holder | Your phone becomes the headset |
| A VTuber avatar or a Blender scene, and no VR at all | Body, fingers and basic face expressions sent live over VMC, without SteamVR |
| SlimeVR trackers, owoTrack or an old phone | Legs that keep tracking when the camera can't see them |

## Is it ready?

Partly. We'd rather tell you now than have you find out after an evening of setup.

**Used for real:** webcam tracking in VRChat on Windows, in version 4.

**New in version 5, tested only in simulation:** Quest, VR Box, SlimeVR, owoTrack, the Android app, joysticks, adaptive switches, the game profiles, the messages inside SteamVR, VRChat on Linux, turning and walking with your body, calibrating two cameras by walking, and games other than VRChat. The automated tests pass, but nobody has tried these on the real devices yet, because we don't have them all.

If you own one, **you can help a lot** just by trying it and [telling us what happened](https://github.com/richard1410/VBT-Motion/issues). "It didn't work" is a useful answer too.

The app speaks **English and Brazilian Portuguese** and follows your computer's language. If your language is missing, [you can add it](#bring-your-language).

## Get started on Windows

1. **[Download VBT-Motion-Setup.exe](https://github.com/richard1410/VBT-Motion/releases/latest)** and open it. You choose where it goes, and it doesn't need an administrator password.
2. Tell it how you want to play. It offers to download the other free programs you need, and skips the ones you don't:

   | Your setup | SteamVR | [VRto3D](https://github.com/oneup03/VRto3D) (virtual headset) | [VMT](https://github.com/gpsnmeajp/VirtualMotionTracker) (virtual hands and trackers) |
   |---|---|---|---|
   | No headset, or VR Box | Yes | Yes | Yes |
   | Headset connected to the PC | Yes | No | Yes |
   | Quest on its own | No | No | No |
   | No game: VTubing, Blender | No | No | No |

3. Open VBT-Motion, click the picture from your camera and type your height. Using your phone? *Cameras > Connect your phone* walks you through it. If the picture is sideways, mirrored or upside down, there's a button for each.
4. If you change setups later, tell the app under *Mocap > Settings*.
5. Get in front of the camera and **raise both hands above your head**, or just click *Calibrate pose*. Playing seated? Click *Play seated* first. Then hold still until you hear a sound. Going up means it worked. Going down means try again, and the screen tells you why.
6. Calibrate your body in the game. In VRChat that's **Calibrate FBT**.

**Windows says it doesn't recognise the app?** That's because a signing certificate costs money we don't have. Click *More info*, then *Run anyway*. The installer is built in the open by [GitHub itself](https://github.com/richard1410/VBT-Motion/actions/workflows/instalador.yml), from the code you see here.

While you play, short messages show up inside SteamVR when you need them, like the countdown or a lost camera, and then get out of your way. You can turn them off in *Settings*.

Got stuck? That's normal, there are a lot of moving parts here, and it isn't your fault. The list on the right side of the app shows what's missing, and often has a button that fixes it. If that doesn't help, [ask us](https://github.com/richard1410/VBT-Motion/issues). No question is too basic.

**Before you spend money on a webcam**, open the app and click *Try without a camera*. If the dummy moves your view, hands and fingers in the game, your PC side is ready.

### On Linux

**Ubuntu 22.04, Linux Mint 21 or newer:** [download VBT-Motion.deb](https://github.com/richard1410/VBT-Motion/releases/latest), double-click it and press *Install*. It adds an icon to your desktop and menu, and you don't need Python or a terminal.

**Any other Linux:** [download the code](https://github.com/richard1410/VBT-Motion/archive/refs/heads/main.zip), install Python 3.12 or 3.13, then run `sh instalar.sh`.

It supports a standalone Quest, a headset connected to the PC, or no game at all, sending to other programs. Playing without a headset and VR Box mode are Windows only, because they need VMT and we haven't found a Linux version of it.

## Where to put the camera

![Camera 1 on a tripod right in front of you, about 2.5 metres away. Camera 2 is optional, 60 degrees to your right. Both at chest height](docs/setup.png)

**One camera is enough to play.** A flat picture doesn't contain distance, so the app estimates it from the size of your bones and hands. It's a good estimate, never a measurement.

**Two cameras measure it.** After placing them, walk around slowly for 20 seconds and the app works out where they are.

**Small room?** Stand your phone upright and rotate the picture in the app. Your whole body fits from closer up. If your phone has a wide lens, the Android app can use it.

Dark room, or a window behind you? The app brightens the picture on its own, and you can turn that off. If it's still too dark, or somebody bumps the camera, it tells you.

720p works up close and 1080p is plenty. Spend your effort on good light before you spend money on 4K.

## Your hands are the controller

![The gestures screen: a picture of each hand pose and facial expression. The one you pick shows up large, with a menu for its action](docs/gestures.png)

Your game sees a pair of VR controllers. Pinch to pull the trigger. Make a fist to squeeze the grip. Beyond that, 14 hand poses and 6 facial expressions can each press whichever button you choose.

![The controls screen: every VR controller button, what it does in the chosen game, and which hand pose, Xbox button or key presses it](docs/controls.png)

Every game uses those buttons differently, so there are ready-made profiles for VRChat, Resonite and ChilloutVR. The VRChat one leaves your avatar's expressions free, and there's a version for people who talk in sign language, where your hands never press anything. Change any of them, or make your own for another game.

Prefer buttons? Plug in an Xbox controller and the gestures step aside.

## Turn around without losing the screen

On a monitor, turning your body used to mean turning away from the game. Now you **twist your torso and keep your eyes on the screen**, and the view keeps turning until you face forward again. If you really spin around, the game just follows you.

![The turning screen: your tracked body in front of a monitor. The shoulders are turned past the mark on the floor, the head still faces the screen, and the game view is turning left](docs/turning.png)

You choose how far to twist and how fast it goes, and you see your own body in front of the monitor while you try it. Can't twist? Turn with your head instead. You can also walk by marching in place or leaning, so you don't need a controller across the room.

## Made for the body you have

There's no "right" way to stand in front of the camera. Tell the app how you move, and it adapts to you.

![The accessibility screen: a tracked body shows what each option does, next to settings for reach, shaky hands, adaptive switches and text size](docs/accessibility.png)

- **You use one hand.** Every button moves to it. If you don't have the other arm, your avatar's rests naturally and calibration never asks you to raise it.
- **You sit, or use a wheelchair.** The camera only needs to see your head and shoulders.
- **Your hands shake.** Choose how much to steady them.
- **Your body moves when you didn't ask it to.** Sudden movements are softened, and your avatar won't drop what it's holding.
- **Your arms don't reach far.** Your avatar's can go up to four times further. You can choose just one side.
- **Pinching is hard or it hurts.** Click by holding your hand still.
- **You don't use your hands.** Your mouth, eyebrows, cheeks and smile can click and open menus.
- **You use adaptive switches.** Set up to two of them to click, jump, mute, pause or calibrate.
- **You can't hear the sounds.** The screen can flash with each one.
- **You need bigger text.** There are two larger sizes.
- **You need more time.** Take up to 20 seconds to get in place. Nothing is rushing you.

We won't have thought of everything. If something here doesn't fit you, [tell us](https://github.com/richard1410/VBT-Motion/issues). You know your body better than we ever will, and that's exactly the kind of help this project needs.

## Your phone can be the camera, a sensor or the headset

<img src="docs/phone.png" width="412" alt="The Android app asks how you will use this phone: as the camera, strapped to your body, or inside a VR Box">

The Android app sends your camera to the PC in up to 1080p at 60 fps, if your phone can film that, over Wi-Fi or a USB cable. It can also be a motion sensor strapped to your leg, even with the screen off, or the screen inside a VR Box.

**Ways to connect:** the same network (your PC can be on a cable and the phone on Wi-Fi), a USB cable, or over the internet, like a video call. The internet way works when nothing else does, even from mobile data, with more delay. That video goes through Cloudflare's servers.

[Download the APK](https://github.com/richard1410/VBT-Motion/releases/latest) on the phone, open it, and scan the QR code the PC shows. It isn't on the Play Store, so Android will ask if you trust your browser to install it.

No Android, or don't want to install anything? Scanning the same code with the normal camera opens a web page that does the sensor and VR Box parts.

![The devices screen: a drawing of the body shows where each sensor is, with a tracker on the left foot, an old phone on the right shin and owoTrack driving the avatar's tail](docs/devices.png)

Each sensor can go on any of 15 body parts. It can also drive something your body doesn't have, like your avatar's **tail, ears or wings**.

## Take your moves with you

Dance, act, fall off a chair on purpose. None of this needs a game. *Mocap > Record motion* saves what your body and fingers did as a BVH file, which Blender and most animation programs can open. It can also send your movement live over VMC to VSeeFace, Warudo and Blender. In *Settings*, choose *No game* and SteamVR stays out of the way.

## How it works

```mermaid
flowchart LR
    A[Webcam or phone] --> B[AI finds body,<br>hands and face]
    B --> C[Depth, bones<br>and smoothing]
    S[Sensors on<br>your body] --> C
    C --> D[SteamVR]
    C --> E[Quest over Wi-Fi]
    C --> F[VTuber apps<br>and Blender]
    D --> G[VRChat and<br>other games]
    E --> G
```

The AI is Google's [MediaPipe](https://github.com/google-ai-edge/mediapipe), running on your own computer. About 94% of the time spent on each frame is already fast C++ code. The rest is Python, which keeps the project easy to read and change.

## Bring your language

Being able to read the buttons shouldn't depend on where you were born either. You can add your language without writing any code:

1. Download [`en.json`](app/idiomas/en.json) and name it after your language, like `es.json` or `fr.json`.
2. Change `"nome"` to your language's name, and translate the text on the **right** side of each line. Leave the left side and anything inside `{ }` as it is.
3. In the app, click *Help > Open the settings, sounds and languages folder*. Make a folder called `idiomas` there, put your file in it and open the app again. Your language will be waiting in *Settings*, and the phone page uses it too.

You don't have to finish. Anything missing shows up in English, so half a translation already helps someone. Send it as a pull request or, if you've never used Git, [attach the file to an issue](https://github.com/richard1410/VBT-Motion/issues) and we'll take it from there. Fixing one clumsy sentence counts too, and so does translating the [guide](docs/GUIDE.md).

## Dig deeper

- [Full guide](docs/GUIDE.md): every setup, avatar parameters and troubleshooting *([Portuguese](LEIA-ME.md))*
- [What changed](docs/MUDANCAS.md) in each version *(Portuguese)*
- [How to contribute](CONTRIBUTING.md)

## Help out

You don't need to write code. The most useful things right now are:

1. **Try it on real hardware** and say what happened, good or bad. The menu *Help > Copy error report* copies a report. Read it before posting, since it shows folder names from your PC.
2. **[Translate](#bring-your-language)** the app or the guide.
3. **Show it to someone** who gave up on full-body tracking because of the price, or who was told it wasn't made for them.

Thank you for being here. We hope to see you in there.

## Thanks

This stands on the work of [MediaPipe](https://github.com/google-ai-edge/mediapipe), [OpenCV](https://github.com/opencv/opencv), [VRto3D](https://github.com/oneup03/VRto3D), [VMT](https://github.com/gpsnmeajp/VirtualMotionTracker), [SlimeVR](https://github.com/SlimeVR), [owoTrack](https://github.com/abb128/owoTrackVRSyncMobile) and [Kenney](https://kenney.nl/assets/interface-sounds), who gives away the sounds you hear. [Full credits](docs/AVISOS.md).

Released under the [GPL-3.0](LICENSE): use it, study it, change it and share it, as long as your version stays free too. It comes with no warranty, and it isn't affiliated with VRChat, Valve, Meta or SlimeVR.
