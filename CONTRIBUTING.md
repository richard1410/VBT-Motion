# Helping out

*[Em português](docs/CONTRIBUINDO.md)*

You don't need to know how to code. Any of these helps:

- **Try it on a real device** and [tell us](https://github.com/richard1410/VBT-Motion/issues) what you used, what you did and what happened. The Android app on your phone, Quest, VR Box, SlimeVR, owoTrack, adaptive switches and unusual webcams are the ones we know least about.
- **Translate it.** [Here's how](README.md#bring-your-language). Half a translation is fine, and so is fixing one sentence.
- **Tell us what doesn't fit you.** If the app assumes a body, a room or a budget you don't have, we want to know.

Write in any language you like.

## Changing the code

```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r app/requisitos.txt
.venv\Scripts\python app/teste.py
.venv\Scripts\python app/abrir.py
```

On Linux: `sh instalar.sh`, then `.venv/bin/python app/teste.py`.

The code lives in `app`, with names and comments in Portuguese. If that gets in your way, ask, or write yours in English. The tests need no camera, SteamVR or internet, and anything new should come with one.

A few things we hold on to:

- Text on screen is short and plain, goes inside `T("...")`, and has its English version in `app/idiomas/en.json`.
- Every error says what to do next.
- No picture ever leaves the PC.
- No AI models with non-commercial licenses, since they don't fit the GPL.
- If it wasn't tested on a real device, we say so.

By contributing you agree to publish under the GPL-3.0.
