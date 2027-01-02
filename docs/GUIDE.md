# The full guide

*[Em português](../LEIA-ME.md)* | *[Back to the front page](../README.md)*

Everything VBT-Motion does and how to set it up. You don't need to read it all: find your case in the table and go from there.

> **What has been tested.** Webcam tracking was used for real in VRChat, in version 4. Everything new in version 5 passed the app's own tests, in simulation. **Not tried on real devices yet:** Quest, VR Box, SlimeVR trackers, owoTrack, the Android app, joysticks, game profiles, adaptive switches, messages inside SteamVR, VRChat on Linux, calibrating two cameras by walking, turning and walking with your body, and games other than VRChat. If something fails, use *Help > Copy error report*.

## Find your case

| What you have | What you get | Go to |
|---|---|---|
| A webcam or phone, no headset | Body, hands, fingers and face, playing on your monitor | [Install](#install-once) |
| A Quest, playing on the Quest itself | Hips and feet on the Quest, with no game on the PC | [Quest](#quest) |
| A Quest connected to the PC, Index or Vive | Hips and feet in SteamVR without buying trackers | [Quest](#quest) |
| A VR Box and a phone | The phone becomes a headset | [VR Box](#vr-box) |
| SlimeVR trackers or an old phone | Legs that stay right even when the camera can't see them | [Sensors](#sensors-slimevr-owotrack-and-old-phones) |
| Two cameras | Depth that is measured instead of estimated | [Two cameras](#two-cameras) |
| A VTuber avatar or Blender, no game | Body, fingers and basic expressions live, without SteamVR | [VTubing and animation](#vtubing-and-animation) |

**If you're going to buy something**, go in this order: nothing (try the phone you have), a tripod, a 1080p webcam to add to the phone, SlimeVR trackers for your legs. 720p works up close and 1080p is enough. 4K does no harm but doesn't help, because the AI shrinks the picture before looking at it. Good light beats resolution.

## What to expect from depth

A flat picture doesn't contain distance. With **one camera**, the app estimates it and corrects it using the size of your bones and hands. That's good enough to play, but it's never a measurement. With **two cameras 60° apart**, it is measured. In simulation, the error was close to 5 mm in the ideal case, and 17 to 29 mm with the AI's usual mistakes.

## Install (once)

1. Download **[VBT-Motion-Setup.exe](https://github.com/richard1410/VBT-Motion/releases/latest)** and open it. You choose the folder, and it doesn't ask for an administrator password.
2. Tell it how you want to play. It offers to download the other programs you need, all of them free:
   - **SteamVR**, through Steam. If you play on a **standalone Quest**, or don't play at all, you don't need any of these.
   - **[VRto3D](https://github.com/oneup03/VRto3D/releases)**, which stands in for the headset. Only if you don't have one.
   - **[VMT](https://github.com/gpsnmeajp/VirtualMotionTracker/releases)**, which creates the hands and trackers.
3. Open SteamVR once and close it. If VMT is still missing, click *Install VMT* in the window. You never need to open VMT Manager.

Skipped one? That's fine. The list on the right side of the app shows what's missing and has a button to install it.

Windows may say it doesn't recognise the app, because digital signatures cost money. Click *More info*, then *Run anyway*.

**On Linux**, see [Linux](#linux).

When Windows asks about the firewall, allow **private networks**. Phones, trackers and the Quest need it.

## Using it

1. Using your phone as the camera? *Cameras > Connect your phone*, and follow the screen. See [Phone as the camera](#phone-as-the-camera). A regular webcam just needs to be plugged in.
2. Open **VBT-Motion**, click the picture from your camera and type your height. If it's sideways, mirrored or upside down, there's a button for each. In a small room, stand the camera upright and use *Rotate*, so your body fits from closer up.
3. The app starts with the setup you chose when installing. To change it: *Settings > Where you'll use it*.
4. Look at the list on the right. Anything with a `!` says what's missing, and there's a button when it can be fixed from there.
5. Go to your spot and **raise both hands above your head**, or use *Calibrate pose*. Stand straight until you hear a sound. Going up means calibrated. Going down means it didn't work, and the screen says why.
6. Calibrate your body in the game. In VRChat that's *Calibrate FBT*.

**Before you buy a webcam to play without a headset**, use *Mocap > Try without a camera*. If the dummy doesn't move your view, hands and fingers in the game, a webcam won't fix that.

While you play, short messages show up inside SteamVR when they matter, like the calibration countdown or a lost camera, and go away on their own. To turn them off: *Settings > Show messages inside the game*.

Keys: `C` calibrates, `P` pauses, `R` recenters, `F11` goes full screen so you can read it from far away, `F1` shows the controls.

The app remembers all of it: your camera, even in another USB port, how you turned the picture, your height, the calibration and every setting. Next time, just open it.

## Updating

When there's a new version, a button shows up at the top of the window. Click it, then *Update now*: it downloads, installs and opens again, and everything stays the way you left it. Nothing is downloaded until you ask. To check yourself, or to turn the notice off, use the *Help* menu.

Version 5.3 and older don't have the button, so [download it](https://github.com/richard1410/VBT-Motion/releases/latest) one last time and install over the old one. The Android app tells you when there's a new one, and you install it over the old one too. If you run it from the source code, download the new code and run the install script again.

## Phone as the camera

The Android app sends your phone's camera to the PC in up to 1080p at 60 fps, if the phone can film that, over Wi-Fi or a cable. You don't need Iriun or any other program, but they still work.

1. On the PC, *Cameras > Connect your phone*. *Android app* shows a QR code that downloads `VBT-Motion.apk`. It needs Android 7 or newer. It isn't on the Play Store, so Android asks whether your browser may install it.
2. Open the app, tap *Scan the PC's QR code* and choose **Camera**. Next time, *Connect to the same PC as before* is enough.
3. Rest the phone on something steady, with your whole body in the picture and good light. *Rotate*, *Mirror*, *Upside down* and *Switch camera* are on the screen. If your phone has them, *Wide lens* helps in a small room and *Light* in a dark one. *Turn the screen off* saves battery and keeps filming.

*Connect your phone* gives you three ways:

| Way | When to use it |
|---|---|
| **Same network** | The usual one. The PC can be on a cable and the phone on Wi-Fi, as long as it's the same router |
| **Over the internet** | When your network blocks the connection, or the phone is on mobile data. It works like a video call: more delay, about 1 GB per hour, and the picture goes through Cloudflare's servers. The first time, the app downloads `cloudflared`. No account needed |
| **USB cable** | The fastest, and the phone charges. Plug in the cable and turn on *USB tethering* in the phone settings. No adb and no developer mode. Keep Wi-Fi on in the phone: without it, the PC may use your mobile data |

The QR code also opens in the phone's browser, with nothing to install. Nobody has tested that on an iPhone yet: if it doesn't work, use a webcam app such as Iriun or Camo.

## Quest

The Quest keeps handling your head and hands. The app adds hips and feet, plus knees, elbows and chest if you turn them on under *Trackers*. Your face is left out, because the headset covers your eyes.

### Playing on the Quest itself
The PC only watches the camera. The game runs on the Quest and receives your body over Wi-Fi.

1. Put the Quest and the PC on the same Wi-Fi.
2. On the Quest, inside VRChat, open the radial menu: *Options > OSC > Enabled*.
3. In the app: *Settings > Where you'll use it > Standalone Quest*. Click **Find**. If it doesn't find the Quest, type the address shown on the Quest under *Settings > Wi-Fi*, in the connected network.
4. Stand where the camera sees all of you and calibrate your pose in the app.
5. In VRChat, use *Calibrate FBT*.

If your body ends up facing sideways, look straight ahead and press `R`.

### Playing on the PC with a Quest, Index or Vive
The game runs on the PC and reaches the headset through Steam Link, Air Link or Virtual Desktop.

1. Install SteamVR and VMT. You don't need VRto3D. If you already installed it, turn it off in *SteamVR > Settings > Startup > Manage Add-ons*.
2. Open SteamVR from the headset.
3. In the app: *Settings > Where you'll use it > Headset on this PC*.
4. Calibrate your pose in the app, then in VRChat.

The app reads where the headset is from SteamVR and fits the trackers to it. There's nothing to line up by hand.

### Hands without controllers, using the Quest's cameras
The Quest already sees your hands and fingers, and VRChat accepts them. You don't need root or anything extra installed on it. VBT-Motion only handles your body and leaves your hands alone.

1. On the Quest, under *Settings > Movement tracking*, turn on hand and body tracking.
2. **Playing on the Quest itself:** put the controllers down and the game switches to your hands.
3. **Playing on the PC:** turn that on before opening **Steam Link**, which passes your hands to SteamVR. In **Virtual Desktop**, also turn on *Emulate Index Controllers*. Over a Quest Link cable, your fingers may not reach the game.
4. For *Calibrate FBT*, use the controllers, because VRChat confirms with both triggers. Then put them down.

On the PC, VRChat uses these gestures: touching thumb and index finger on the left hand clicks, or opens the menu if your palm faces you. Touching thumb and middle finger walks with the left hand and turns with the right.

Quest hands together with VBT-Motion's body tracking haven't been tried on a real device yet. If you try it, [tell us how it went](https://github.com/richard1410/VBT-Motion/issues).

## VR Box

The phone shows the game and follows your head. The webcam sees where you are. **The phone inside the VR Box can't be the camera at the same time**, so use a webcam or a second phone.

1. *Settings > Where you'll use it > Phone in a VR Box*. On the *View* line, click *Fix* and restart SteamVR.
2. *Cameras > Connect your phone*: point the phone's camera at the QR code.
3. The browser warns that the page isn't secure, because your own PC made the certificate. Tap *Advanced*, then *Continue*.
4. Choose **Inside a VR Box**, adjust the size and distance until the two pictures become one, and enter the game.
5. Touch the screen with two fingers to recenter.

**A cable is faster:** turn on *USB tethering* on the phone and use *Cameras > Connect your phone > USB cable*.

**Joystick:** pair it over Bluetooth with the phone, not the PC. Put it in game mode, usually by holding `@` and `B` while turning it on. On the page, *Set up the joystick* asks for each action and you press whichever button you want.

A VR Box won't turn into a Quest. There's more delay and the picture is worse. Start with a few minutes, sitting down, and stop if you feel sick. On an iPhone the page may not connect, because of the certificate.

## Linux

| Use | Does it work on Linux? |
|---|---|
| Standalone Quest | Yes, same as on Windows |
| VRChat on the PC with a headset (SteamVR, ALVR, WiVRn) | Yes. Your body goes straight to the game over OSC, without VMT or VRto3D. Turn OSC on in VRChat |
| Sensors, phone as a sensor, avatar parts, VMC | Yes |
| No headset, or a phone in a VR Box | No. It needs VMT, which creates the virtual hands and only exists for Windows |

**Ubuntu 22.04, Linux Mint 21 or newer:** [download VBT-Motion.deb](https://github.com/richard1410/VBT-Motion/releases/latest), double-click it and press *Install*. The icon shows up on your desktop and in the menu. You don't need Python or a terminal.

**Any other Linux:** download the code, install Python 3.12 or 3.13 and run `sh instalar.sh`. It tests everything and adds **VBT-Motion** to your menu.

If you have a firewall on, open ports `6969/udp`, `39539/udp` and `8766/tcp`.

## Sensors: SlimeVR, owoTrack and old phones

A camera measures position but loses a leg it can't see. A sensor knows how a limb is tilted even when it's hidden, but its rotation slowly drifts. Together, each corrects the other. In simulation, with the foot hidden, the error dropped from 30 cm to around 2 cm.

| Device | How to connect it |
|---|---|
| SlimeVR tracker | Give it your Wi-Fi once, using SlimeVR Server. Close the server and open this app: the tracker connects on its own |
| SlimeVR with the server open | In the server, turn on VMC output to `127.0.0.1`, port `39539` |
| owoTrack | Use the address shown in *Devices* and port `6969` |
| Any old phone | *Devices*, scan the QR code and choose **Attached to my body**. In the browser there's nothing to install; with the app, it keeps working with the screen off |

In *Mocap > Devices*, move a device to see which one it is, then choose where it's attached. There are 15 body parts, and you can add your own. Strap it on firmly, calibrate your pose and bend each limb once in front of the camera, which is how the app works out which way the sensor is turned. If it slips, calibrate again.

### Avatar parts: tail, ears, wings

In *Devices*, choose **Another avatar part** and give it a name, like `Tail`. The app sends these to your avatar:

| Parameter | Type | Value |
|---|---|---|
| `Tail_X`, `Tail_Y`, `Tail_Z` | Float | -1 to 1, meaning -90° to 90°, relative to your hips, chest or head |
| `Tail_Toque` | Bool | A tap on the tracker (*toque* is "touch" in Portuguese) |
| `Tail_Flex` | Float | Flex sensor, if there is one |
| `MocapGestoE`, `MocapGestoD` | Int | Pose of the left (`E`) and right (`D`) hand, from 1 to 14 |

In Unity, with the VRChat SDK:
1. In *Expression Parameters*, create `Tail_X` as a Float. Each synced Float costs 8 bits, so only create the axes you'll use.
2. In the *FX Controller*, create the same parameter and a 1D *Blend Tree* that uses it: tail to one side at -1, still at 0, to the other side at 1.
3. Upload the avatar. In VRChat, turn OSC on. If the avatar already used OSC, use *Options > OSC > Reset Config*.

## Two cameras

Put one in front of you and the other **60° to your right**, both at chest height, about 2.5 m away, with your whole body in both.

1. *Cameras > Choose camera*: pick the front one first, then the other.
2. *Cameras > Calibrate both cameras*, then walk slowly for 20 seconds. The app works out where they are by watching you, and tells you the angle between them.
3. Don't move them after that. If one gets bumped, the app tells you, and you calibrate again.

Want more precision? Choose *Use printed board* on the same screen. Print it on A4 at actual size from *Cameras > Save board to print*, glue it to something stiff and check that each square measures 38 mm. Afterwards, use *Cameras > Sync both cameras*.

You can use a phone in front and a webcam to the side, two phones, or two webcams on different USB ports. If you rotate or mirror a picture later, calibrate both again.

## Controls, without a headset

An **Xbox controller** is the easiest way. Turn it on and play, and the gestures stop by themselves. Without one, use the keyboard and mouse with the game window (VRto3D or VRChat) in front.

| On the VR controller | Xbox controller | Keyboard and mouse |
|---|---|---|
| Left thumbstick (walk) | Left stick | W A S D |
| Right thumbstick (turn) | Right stick | Arrows, Q and E, or drag with the middle button |
| Trigger | RT (LT for the left hand) | Left button (F for the left hand) |
| Grip | RB (LB for the left hand) | Right button (G for the left hand) |
| B button | B (Y or Menu for the left hand) | R |
| A button | A (X for the left hand) | Space (V for the left hand) |
| Press the thumbstick | Press the stick (or View for the left hand) | T |

**VRChat's radial menu (Action Menu) with the Xbox controller:**

| Button | What it does |
|---|---|
| View | Opens and closes the menu |
| D-pad or left stick | Points |
| A | Picks |
| B | Goes back |

While the menu is open, A doesn't jump and B doesn't open the quick menu. They go back to normal when you close it, turn, or leave it alone for 8 seconds. VRChat already picks an option when you push the stick all the way, or press the D-pad. If you'd rather point first and pick with A, turn off *Options > Action Menu > Flick Select* in the radial menu. To use the right hand's menu, press the right stick.

The controller vibrates when the game makes your hands vibrate. You can turn that off in *Help > Controls*. If your avatar walks or turns on its own, raise the *Xbox stick dead zone* there.

A PlayStation controller needs DS4Windows open.

While you type in another window, the gestures wait, so your fingers on the keyboard don't click in the game.

**With just your hands:** pinching with your index finger pulls the trigger, and a closed fist squeezes the grip. *Mocap > Gestures* has 14 poses and 6 facial expressions, each with the button you choose. If your pinch doesn't register, or clicks on its own, change *Pinch sensitivity* in *Help > Controls*. To walk with smaller hand movements, lower the drag distance there. If your face can't make the whole expression, lower *Expression strength* in *Gestures*.

### A profile for each game

Every game uses the buttons its own way. In *Help > Controls* (`F1`) you choose the game and see what each button does there, and how to press it with your hand, an Xbox controller or the keyboard. Press something and its row lights up.

- **VRChat:** *Hang loose* opens the radial menu, and moving your hand points at it. Three fingers open the quick menu, and the little finger turns your microphone on and off. VRChat doesn't use these poses, so your avatar's expressions stay free.
- **VRChat, talking in sign language:** no hand gesture presses anything. The buttons stay on the keyboard, the controller or your face.
- **Resonite** and **ChilloutVR:** based on each game's own controls page.
- **Another game:** the game sees a pair of Valve Index controllers. Look up what each button does in its settings and write it in the table.

If you change a ready-made profile, your copy is saved and you can always go back to the original. *New profile* makes another one from the profile you're using.

## Turning and walking, without a headset

On a monitor, turning your whole body would make you lose sight of the screen. So you only need to **twist your torso and keep looking at the monitor**, and the view keeps turning until you face forward again. If you really turn around, head included, the game just follows you.

*Mocap > Turning and walking* shows your own body in front of the monitor, live, while you choose:

- **How far to twist** before it starts turning, and the **speed**. Does it turn by accident when you reach out? Raise the first one.
- **Turning with your head**, if you can't twist your torso, or only with keyboard and controller.
- **View turning:** how much the view follows your head.
- **Walking**, by marching in place standing up or by leaning, which also works sitting down. It's off by default.

## Accessibility

*Mocap > Accessibility* has everything on one screen:

- **Hands.** Use only one, with every button on it. The missing arm rests, and calibration doesn't ask for it.
- **Sitting or in a wheelchair.** Only your head and shoulders need to be visible.
- **Steady a shaky hand.** The higher it is, the steadier your hand gets.
- **Soften sudden movements.** Your avatar's hand doesn't shoot off, and what you were holding doesn't fall. The stronger it is, the slower the hand moves.
- **Arm reach.** Your avatar can reach up to 4 times further, with both arms or just one.
- **Click by holding still.** For when you can't pinch.
- **Time to get in position.** Up to 20 seconds before calibration.
- **Adaptive switches.** Up to two, each with the action you choose. Pick the key your switch sends (Space, Enter or F1 to F12). Works on Windows, with the game in front.
- **Remind me to rest.** Every 30 or 60 minutes.
- **Bigger text**, and a **screen that flashes** with every sound.

If you don't use your hands, your mouth, eyebrows, cheeks and smile can be buttons, in *Gestures*. Calibration also has a button on screen, the `C` key, and can be set to a pose.

## Face, without a headset

1. In VRChat, open the radial menu: *Options > OSC > Enabled*. Then change avatars once.
2. Calibrate your pose with a relaxed face, because that becomes the zero.

Looking around and blinking work on avatars with eyes set up. Mouth and eyebrows only work on avatars with **face tracking**, the ones made for VRCFaceTracking. On the others, the mouth follows your microphone. Don't have VRCFaceTracking open at the same time.

## VTubing and animation

Not playing? In *Settings > Where you'll use it*, choose *No game*. It sends your body, fingers, mouth, blinks and smile, and you don't need SteamVR. It works on Linux too.

To use it along with the game, *Settings > Also send to VSeeFace, Warudo and Blender* sends your body and fingers over VMC to `127.0.0.1`, port `39540`. Is the receiving program on another PC at home, or on a different port? Change it in *Receiving program*. VSeeFace, Warudo, and Blender with a VMC add-on can receive it.

*Mocap > Record motion* saves your body and fingers to a BVH file, which Blender and most animation programs can open. Your pose needs to be calibrated first.

## Another language

The app follows your computer's language. You can change it in *Settings*. If yours isn't there, [you can add it](../README.md#bring-your-language) without programming, and we'd love the help.

## Changing the sounds

In *Help > Open the settings, sounds and languages folder*, create a folder called `sons` and put your own `.wav` in it with one of these names: `certo` (it worked), `errado` (it didn't), `conta` (countdown), `gesto` (gesture), `passo` (step) or `centro` (recenter).

## If something goes wrong

| What you see | What to do |
|---|---|
| Hands move, but the view is stuck | Click *Fix* on the View line and restart SteamVR |
| Hands don't move at all in the game | Look at the *Hands, body* line. If it says *SteamVR got your hands*, the problem is in the game: start it in VR mode, close the SteamVR menu and turn off any real controllers. If it says *Turned off in SteamVR*, close SteamVR, click *Turn on* and open it again: SteamVR turns VMT off by itself after a crash. If VMT isn't answering, restart SteamVR and allow `vrserver.exe` through the firewall. If it says *Body only* and you have no headset, change it in *Settings, Where you'll use it*. On Linux the virtual hands don't exist, because VMT is Windows only |
| Hands have no buttons in VRChat | *Controller Binding > VRChat*: use the "Index Controller" default |
| A tracker has the wrong type, or you changed the extra trackers | Restart SteamVR |
| *Find* doesn't find the Quest | Is OSC on? Same Wi-Fi? Some routers keep devices apart, so type the address |
| Your body is far away or crooked on the Quest | Press `R` while looking straight ahead and do *Calibrate FBT* again |
| The phone doesn't open the page | *Connect your phone* tells you if it's a VPN or the firewall. If that doesn't fix it, use *Over the internet* or *USB cable* |
| VR Box with a black screen | The page says what's missing: SteamVR closed, or VRto3D without a window |
| SlimeVR tracker doesn't show up | Close SlimeVR Server and open this app again |
| VRChat doesn't open with VRto3D | Known alternative: Driver4VR's virtual headset (paid) |
| Your stretched hand doesn't reach forward | Calibrate again with both hands visible and relaxed, because that's when your hand size is measured |
| Your face doesn't move | Is OSC on? Did you change avatars afterwards? The *Face* line says what the avatar accepts |
| Movement shakes or lags | More light in front of you helps the most, then coming closer to the camera. After that, *Settings > Smoothing*: higher is smoother and slower |
| The camera is slow | *Settings > Tracking > Light*. If that's not enough, lower the *Camera picture* |
| You don't want the picture brightened in the dark | *Settings > Brighten when it's dark*, or *Don't brighten* in the *Camera* line |
| A warning about strong light behind you | Close the curtain, or face the window |
| The update doesn't install | The screen says why. You can always [download it](https://github.com/richard1410/VBT-Motion/releases/latest) and install over the old one. Nothing is lost |
| The avatar follows someone else | Calibrate again with only you in the picture, or wear a colour that stands out from theirs |
| Anything else | *Help > Copy error report*, and [send it to us](https://github.com/richard1410/VBT-Motion/issues). Read it first: your user name is removed, but folder names and device names from your PC may show up |

## What it can't do

- One camera estimates depth. To measure it, use two or add sensors.
- Fingers that are covered or sideways to the camera get lost. When you stop suddenly, your hand may overshoot a little.
- With your back to the camera, position gets worse. Sensors help.
- It follows one person, by the clothes. If someone walks in front of you, it takes about a second to find you again.
- On Linux you need a headset to play.

## Privacy

The camera picture is analysed on your PC. It isn't recorded and doesn't leave it. The exception is if you choose *Over the internet* when connecting your phone: the video then goes from the phone to the PC through Cloudflare's servers, and stops when you pick another way or close the app. When it opens, the app asks GitHub which version is the newest. It sends nothing about you, and you can turn that off in the *Help* menu. There is no account, no ads and no usage statistics. Only two things travel over your home network: movement and angles, to the device you chose, and the game picture, to the phone that scanned your QR code. The code changes every time the app opens.

Want to understand it or help? Read [how to help](../CONTRIBUTING.md). Credits are in [AVISOS.md](AVISOS.md).

Sources: [OSC trackers in VRChat](https://docs.vrchat.com/docs/osc-trackers), [OSC in VRChat](https://docs.vrchat.com/docs/osc-overview), [OSC and VMC in SlimeVR](https://docs.slimevr.dev/server/osc-information.html).
