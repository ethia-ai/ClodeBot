# Drawing your own ClodeBot

There are three ways to give ClodeBot a face. Pick the one that matches how you
like to work.

---

## 1. Change the built-in one (no image files)

The default character is drawn in code with plain Tkinter canvas shapes, in
`buddy.py`, in `_desenhar_corpo` and `_desenhar_cara`. Ovals, lines and arcs,
nothing else. Changing it means changing numbers.

Colours per state live in `CORES` near the top of the file:

```python
CORES = {
    IDLE:     {"corpo": "#8a8f98", "aura": "#6b6f76"},
    THINKING: {"corpo": "#3b82f6", "aura": "#2563cb"},
    WORKING:  {"corpo": "#ef7f2c", "aura": "#c4611b"},
    WAITING:  {"corpo": "#e0403a", "aura": "#b32e29"},
    DONE:     {"corpo": "#4caf68", "aura": "#3a8a51"},
}
```

The shapes themselves are in `_desenhar_corpo` and `_desenhar_cara`. Good
first edits: change the body from a circle to a rounded rectangle for a boxy
robot, or delete the antenna lines and add two `create_arc` calls for horns.

This is the character ClodeBot ships with, and on purpose: it needs no
dependencies, no image files, and it is the only route that is always safe
to render as a true cutout over the desktop (see "Why the default character
has no image files" below). It is also the only one where the character can
react to things a static image cannot, like the pupils drifting while a tool
runs.

### Why the default character has no image files

This isn't just a style choice. Some Tcl/Tk builds on macOS (commonly the
Python that ships with the OS itself, if it hasn't been updated) have a real
rendering bug: a fully transparent window draws shapes correctly but silently
drops bitmap images. A PNG-based character would render invisible on those
systems while everything else, the speech bubble, the shadow, kept working
fine, since those are shapes too. We hit this ourselves and spent a good
while chasing it before finding the actual cause.

There's a second, rarer failure mode on some very outdated Tcl/Tk builds:
just *requesting* window transparency at all can abort the whole process
with a cryptic `macOS 15 (1507) or later required` error, regardless of
what gets drawn afterwards. ClodeBot tests for this safely on first launch, in
a disposable subprocess with a timeout, and caches the result. If the test
fails, ClodeBot falls back to drawing itself inside a small opaque rounded
card instead of a true desktop cutout — visibly different, but it never
crashes. You'll find this logic in `testar_transparencia()` and
`_aplicar_visual()` in `buddy.py`, and the fallback card colours in
`CARTAO_FUNDO` / `CARTAO_BORDA`. If you build your own skin using shapes
only (no images), you get this same safety net automatically.

---

## 2. Make a skin (image files)

A skin is a folder with a `skin.json` and some PNGs. Drop it in
`~/.clode/skins/` and it shows up in the right click menu under `Character`.

```
~/.clode/skins/my-buddy/
  skin.json
  idle.png
  thinking.png
  working-1.png
  working-2.png
  waiting.png
  done.png
```

```json
{
  "name": "My Buddy",
  "author": "your name",
  "height": 96,
  "fps": 4,
  "bob": true,
  "shadow": true,
  "states": {
    "idle":     ["idle.png"],
    "thinking": ["thinking.png"],
    "working":  ["working-1.png", "working-2.png"],
    "waiting":  ["waiting.png"],
    "done":     ["done.png"]
  }
}
```

| Field | Meaning |
|---|---|
| `height` | on-screen height in pixels. The image is scaled to this, keeping its ratio |
| `fps` | how fast to cycle frames in states that have more than one |
| `bob` | whether the character floats up and down. Set `false` for something that should sit still |
| `shadow` | whether the app draws a soft contact shadow under the character. It shrinks as the character rises, which is what sells the floating look. Set `false` only if your PNGs already have a shadow baked in |
| `states` | one or more frames per state |

Only `idle` is required. Any state you leave out falls back to `idle`, so a
skin can be a single image.

Then:

```bash
python3 buddy.py --list-skins
python3 buddy.py --skin my-buddy
```

ClodeBot doesn't bundle any image skin itself, only the native character
described above, for the reasons in "Why the default character has no image
files". If you make one, it's just a folder under `~/.clode/skins/`, nothing
to register anywhere else.

### Rules that matter

* **Do not bake a drop shadow into the PNG.** The app draws one for you and it
  breathes with the float, which reads as hovering. A baked static shadow stays
  the same size while the character moves, and the illusion breaks. If you
  really want your own, set `"shadow": false` so they do not stack.
* **PNG with a real alpha channel.** A white background will show up as a white
  box on your desktop. Export with transparency, and check it against a dark
  wallpaper before you ship it.
* **Draw at 2x or 3x the display height** and let the code scale down. 192 or
  288 pixels tall for a `height` of 96. Scaling down looks fine, scaling up
  does not.
* **Keep the character inside the frame** with a couple of pixels of margin.
  The speech bubble anchors to the top edge of the image, so a lot of empty
  space above the head pushes the bubble away from it.
* **Same canvas size for every frame.** Different sizes make the character jump
  between states.
* Pillow is optional. With it (`pip install pillow`) scaling is smooth. Without
  it, Tkinter can only scale by whole numbers, so export at exactly 1x, 2x or
  3x of your `height` to avoid a blurry mess.

### What each state should read as at a glance

| State | When it shows | What to draw |
|---|---|---|
| `idle` | nothing running | calm, neutral, muted colour |
| `thinking` | prompt sent, no tool yet | attentive, looking up or away |
| `working` | a tool is running | busy. This is the one worth animating with 2 frames |
| `waiting` | Claude Code needs you | alert, looking straight at you, loudest colour |
| `done` | turn finished | happy, relaxed |

Colour does most of the work here. Somebody glancing sideways at their second
monitor should tell `waiting` from `working` without reading anything.

---

## Troubleshooting your skin

Everything here actually happened while building one. Work through these in
order — they're roughly the order you'll hit them.

**Nothing shows up, no error, the app just runs.** Confirm ClodeBot found the
skin at all before looking anywhere else:

```bash
python3 buddy.py --list-skins
```

If your skin isn't in that list, the folder is in the wrong place or
`skin.json` isn't valid JSON. It must be `~/.clode/skins/<your-skin-id>/skin.json`
— the folder name becomes the skin's id. A trailing comma or a missing
quote in `skin.json` makes the whole skin silently disappear from this list
rather than error loudly; paste it through any JSON validator if unsure.

**Skin shows up in `--list-skins`, but picking it from the `Character` menu
does nothing, or the native character stays on screen.** `states.idle` is
missing, or every file it points to is missing from the folder — `idle` is
the one required state and the whole skin falls back silently without it.
Check the filenames in `skin.json` match exactly what's in the folder,
including case.

**You added the skin folder while ClodeBot was already running, and it's not
in the menu.** Skins are only scanned once, at startup. Quit and relaunch
`buddy.py` after adding or editing a skin folder.

**The character is invisible, but the speech bubble and shadow still show
up fine.** This shouldn't be possible with a skin added through the normal
route above — any image-based skin always renders inside the opaque card
(see the next entry), and the app never even attempts real window
transparency for one, precisely because of this bug. If you're seeing this,
something more unusual is going on (a modified `buddy.py`, perhaps); the
relevant logic is `raster = self.skin is not None` in `_aplicar_visual()`,
worth checking first.

**The character shows up, but inside a dark rounded card instead of a true
cutout over the desktop, even though it used to be transparent with the
native character.** This is expected, not a bug — any image-based skin
always renders inside the opaque card, on every platform, because the
transparency-over-images bug can't be reliably detected per-image, only
avoided entirely. Shapes-only (the native character) is the only route that
gets a true desktop cutout. See "Why the default character has no image
files" above for the full reasoning.

**The image loads but looks like a solid grey or white box.** No alpha
channel. Check it directly:

```bash
python3 -c "
from PIL import Image
im = Image.open('idle.png')
print(im.mode, im.size)
"
```

If `mode` isn't `RGBA`, re-export with transparency from your image editor.
A JPEG can never have this — PNG only.

**Colours look faded, or the image is missing a background you expected to
be transparent, but only partially.** Semi-transparent edge pixels left over
from a soft-edged cutout. Harden the alpha channel:

```bash
python3 -c "
from PIL import Image
im = Image.open('idle.png').convert('RGBA')
r, g, b, a = im.split()
a = a.point(lambda p: 255 if p > 128 else 0)
Image.merge('RGBA', (r, g, b, a)).save('idle.png')
"
```

**The character looks blurry or pixelated compared to the source art.**
Pillow isn't installed for the Python running ClodeBot, so scaling falls back
to Tkinter's own whole-number-only resizing. Confirm:

```bash
python3 -c "import PIL; print(PIL.__version__)"
```

If that fails, `pip install pillow` — using the *same* `python3` you use to
run `buddy.py`. On a machine with more than one Python installed (common on
macOS with both a system Python and one from python.org or Homebrew), it is
easy to install Pillow for one and run ClodeBot with another. Check which
Python you're actually running with `which python3`, and use the full path
to `pip install pillow` for that exact one if you're not sure.

**The character jumps or resizes slightly between states.** Frames aren't
all the same canvas size. `height` scales every frame to the same on-screen
height, but if the source PNGs have different width-to-height ratios or
padding, the character shifts sideways as it switches frames. Re-export
every frame from the same fixed canvas size.

**A path in `skin.json` doesn't load, and there's no error at all.**
Filenames are resolved only inside the skin's own folder — `../` or an
absolute path is silently stripped down to just the filename, on purpose,
so a skin can never read files outside itself. Keep every PNG directly
inside the skin folder, referenced by filename only.

---

## 3. Generate one with an image model

This is the fast route, and it works well, but the whole job is in the cleanup.

1. Generate the character **facing forward, full body, on a plain background**,
   in one consistent style. Ask for a flat background colour rather than a
   scene, it makes the next step much easier.
2. Generate the expression variants **from the same base image** using an edit
   or reference feature, not from scratch. Five separate generations of "a cute
   robot" give you five different robots.
3. Cut the background out and export PNG with alpha.
4. Resize all frames to the same canvas, same height, character in the same
   spot. This step is what separates a skin that looks deliberate from one that
   twitches.

A prompt shape that works: *character description, front view, full body,
centred, flat solid background, consistent line weight, simple silhouette, no
text, no shadow*.

Simple silhouettes survive being 96 pixels tall. Fine detail does not, so
resist the urge to add texture.

---

## Sharing a skin

Skins are just folders. Zip yours and it works on anyone's machine.

If you would like it included in the repo, open a pull request adding
`skins/your-skin-name/` with the PNGs, the `skin.json` filled in with your name
in `author`, and a line in the table in the README. Please only submit artwork
you made or that you are allowed to redistribute.
