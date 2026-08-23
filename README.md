# ClodeBot

A tiny desktop companion for Claude Code. ClodeBot floats on top of your screen
and tells you what Claude is doing while it works in the background, so you are
not staring at a silent terminal wondering whether anything is still alive.

Think Clippy, but it actually knows something useful.

![ClodeBot moving through its states](docs/demo.gif)

The last state in that clip is the one worth having: the Claude Code session
ended while a background task was still running, which kills the task. The
interface can still look perfectly normal when that happens.

## What it shows

![The seven states ClodeBot can be in](docs/estados.png)

| State | When | What you see |
|---|---|---|
| Idle | nothing running | grey, calm, quiet |
| Thinking | you sent a prompt, no tool yet | violet, pulsing antenna |
| Working | a tool is running | orange face, arms waving, tool name and elapsed time |
| Waiting | Claude Code needs your input | red, and the actual notification text |
| Done | the turn finished | green, plus how long the whole thing took |
| Background | a turn ended but left something running (`&` in Bash) | blue — used by no other state, so it's unmistakable — with a live counter |
| Lost | the session died while work was in flight | orange alarm, still, and the bubble forces itself visible |

Below the character, a small dark terminal-style pill shows where the last
activity came from. The top line, `Folder: `, is the project's folder name,
in a fixed neutral grey — it's context, not status, and colouring it would
compete with the character for the same signal. The bottom line,
`Session: `, is a short label for the session itself — the first ~22
characters of whatever you first asked it in that session, frozen from
that point on even as you keep chatting —
coloured to match whatever state the bubble above is currently showing.
Switch between two Claude Code sessions and that line switches label and
colour with it, so a red "needs input" bubble is easy to place: it's
whichever session is named underneath, not necessarily the one you were
just looking at.

That "actual notification text" on Waiting is worth calling out: it's Claude
Code's own message, shown exactly as it sent it, in whatever language that
session was running in. ClodeBot doesn't translate or rewrite it — a
permission prompt in Portuguese stays in Portuguese, even if ClodeBot itself
is set to English. Every other state uses one of ClodeBot's own phrases (see
[Languages](#languages)); Waiting is the one exception, because the actual
question is more useful than a generic "waiting for you".

### Background tasks and lost sessions

When Claude Code launches something with `&` and then closes the turn, it
isn't finished — it just has nothing more to say for now. ClodeBot shows that
as **Background** (blue, counting up) instead of a green "Done", so a
long-running scrape doesn't look completed when it isn't.

Two kinds of background work count here, and only one of them is confirmable.
The first is when Claude Code manages the task itself and gives it an id —
when that task finishes, Claude Code injects a synthetic `<task-notification>`
message containing that same id, and ClodeBot watches for it to clear the
pending state and let the character go back to green. Confirmed with real
captured data, not assumed — only the id and status are read out of it, never
the `<summary>` field, which can contain the original command text. The
second kind is when the command detaches on its own with `nohup` or a
trailing `&` — Claude Code has no idea that task exists at all, so it can
never send a notification for it; ClodeBot only knows it started, never when
it ends (see the manual option below).

ClodeBot also rebuilds its state on startup by replaying the last two hours of
events, so quitting and reopening it mid-run picks up where it left off
instead of showing an idle character while a scrape is still going.

Once a background task is pending, talking to Claude Code doesn't clear it on
its own — asking "is it still running?" doesn't make the task stop existing,
so the character goes back to blue after answering rather than to green,
unless that same exchange happened to carry a completion notification for it.
Untracked (`nohup`/`&`) tasks are never announced, so they clear when the
session dies, when you pick **Mark background task as done** from the right
click menu (which only appears while one is pending), or by the silence
backstop described below — that manual option exists specifically for the
case Claude Code has no way to report on.

Background never raises an alarm just because it's been quiet. A background
task can legitimately run for hours, and Claude Code can miss its own
scheduled check-in and still be perfectly alive — we tried alarming on that
and it produced false positives. The alarm needs proof, not suspicion.

It does, however, eventually stop *claiming* the task is running. The id
based clearing above only covers tasks that finish cleanly. When a task
completes normally the ids do line up — verified from a real hook payload:
Bash returned `backgroundTaskId: bky2hrv15` and the notification that
followed carried `<task-id>bky2hrv15</task-id>`, the same string. But a task
that fails, is killed, or expires may never produce that notification at
all. Without a way out, its id stayed pending forever, and every later turn —
including ones that ran perfectly — came back blue instead of green, with a
counter climbing into the hours.

Two things clear it now. First, if a completion notification arrives for a
task ClodeBot wasn't tracking, that's proof Claude Code is announcing tasks in
this session, so older pending ones that still have no announcement are
dropped. Second, as a backstop, after `BACKGROUND_SILENCIO_MAX` (one hour by
default, at the top of `buddy_core.py`) without a single signal, the
character stops saying the task is running and returns to its normal state.

Note the asymmetry, because it's the whole point: going quiet without proof
is cheap, shouting without proof was not. The pending task itself is not
forgotten when this happens — it still counts towards the `SessionEnd` alarm
below, and can still be cleared from the menu. Raise the constant if you
routinely run silent jobs longer than an hour.

That second case is **Lost**, and it's the one worth having. If the session
dies while a turn is in flight or a background task is pending, ClodeBot goes
orange, stops moving, and forces the bubble open with a warning. This is a
real failure mode — a dead session kills the processes it launched, and
Claude Code's own interface can still look perfectly normal. That proof is `SessionEnd` arriving while work was still in flight.

Note that `SessionEnd` carries `reason: "other"` whether you closed the
window deliberately or it crashed, so ClodeBot distinguishes them by what was
happening at the time: idle when it ends is normal and silent, busy when it
ends is an alarm.

After a handful of finished turns, ClodeBot starts guessing how much longer the
current one has left, based on the median of your own past turns on this machine.
It is a rough guess and it says so. Claude Code does not publish a real ETA, so
nothing here can be better than a guess.

## Install

Requires Python 3.8+ with Tkinter. No pip packages at all.

* macOS: comes with the python.org installer, otherwise `brew install python-tk`
* Ubuntu/Debian: `sudo apt install python3-tk`
* Windows: reinstall Python and tick the `tcl/tk` option

The hooks are wired into Claude Code itself, not into any particular editor
— confirmed working with Claude Code inside VS Code and with the standalone
Claude Code app.

```bash
git clone https://github.com/ethia-ai/ClodeBot.git
cd ClodeBot
python3 install.py          # wires the hooks into ~/.claude/settings.json
```

Restart any Claude Code session you already had open. Hooks are read at
startup, so existing sessions will not report anything until you restart
them. Once that's done, you don't need to run anything else — the next
time Claude Code starts a session, ClodeBot opens by itself. See
[Starting and stopping](#starting-and-stopping) for the details.

Want to try it first, without installing hooks or touching your settings:

```bash
python3 buddy.py --demo
```

### Languages

English is the default. Nine language packs ship with it:

```bash
python3 buddy.py --lang ja
```

| Code | Language | Code | Language | Code | Language |
|---|---|---|---|---|---|
| `en` | English | `fr` | Français | `zh` | 中文 |
| `pt` | Português | `de` | Deutsch | `ja` | 日本語 |
| `es` | Español | `it` | Italiano | `ko` | 한국어 |

You can also switch on the fly from the right click menu, under `Language`.
The choice is remembered.

For Chinese, Japanese and Korean the bubble picks a CJK-capable font family
from a per-platform list, since the default UI font has no glyphs for them.
If none is installed the text falls back to your system default and may show
as boxes. Installing Noto Sans CJK fixes it on Linux.

Install for a single project only, or undo everything:

```bash
python3 install.py --projeto   # writes to ./.claude/settings.json
python3 install.py --remover   # removes only its own hooks
```

`install.py` backs up your `settings.json` before touching it and leaves any
hooks you already had in place.

## Starting and stopping

**It starts itself.** Once installed, ClodeBot opens automatically the next
time Claude Code starts a session — no need to run `python3 buddy.py`
yourself, or to remember to open it before you start working. The
`SessionStart` hook checks whether a ClodeBot is already running (through a
small lock file at `~/.clode/buddy.pid`) and launches one in the
background if not, using the exact same Python `install.py` was run with.
If two Claude Code sessions start at nearly the same moment, only one
ClodeBot ends up running — the second one checks the same lock and quietly
steps aside.

**Pause it, without uninstalling anything.** Right click → `Turn off
ClodeBot`. This closes the current window and stops Claude Code from
reopening it automatically on future sessions, but leaves the hooks and
files in place — nothing to reinstall, no settings to touch. To turn it
back on, run `python3 buddy.py` once by hand and pick `Turn on auto-start
with Claude Code` from the menu; from then on it goes back to opening
itself.

**Close it just for now.** Right click → `Quit`, or `Esc`. If auto-start
is still on, this only closes the current window — it comes back the next
time Claude Code starts a fresh session, since nothing about the
auto-start preference changes.

**Remove it completely.** Three things to undo, in this order:

```bash
python3 install.py --remover          # removes only ClodeBot's own hooks
rm -rf ~/.clode                       # position, language, all saved state
rm -rf /path/to/your/ClodeBot-clone      # the code itself
```

The first line only touches the hook entries ClodeBot added to
`~/.claude/settings.json` — anything else you have configured there is
left alone (see [How it works](#how-it-works)). The second line deletes
`events.jsonl`, `config.json`, and the lock file — all of it stays on your
machine and nothing needs cleaning up elsewhere.

## Support link

There is a "Buy me a coffee" item in the right click menu. It supports the
author of this project, and it stays that way in forks too — if ClodeBot is
useful to you, that support is what keeps it maintained. Setting `LINK_APOIO`
(near the top of `buddy.py`) to an empty string removes the menu item
entirely, along with the reminder described below.

After `APOIO_PRIMEIRO` completed turns (25 by default), and then every
`APOIO_REPETICAO` turns after that (50 by default — so 25, 75, 125...),
the bubble shows a single one-line mention of the coffee button instead
of its usual phrase. The next threshold is remembered in
`~/.clode/config.json`, so it survives restarts and always picks up where
it left off. Set `APOIO_PRIMEIRO = 0` to turn this off entirely and keep
only the menu item.

That specific bubble is clickable — the cursor turns into a hand over it,
and clicking opens `LINK_APOIO` directly. No other bubble is clickable;
this is the one exception, since someone might reasonably miss a menu
item they've never opened. Dragging the character still works as normal
everywhere else, including right up to the edge of that bubble.

## Troubleshooting

Everything below comes from actually hitting these on a real Mac while
building ClodeBot, not from guessing. If you're recording an install video,
these are the two things most likely to come up.

### The window never appears, or the terminal shows an abort with something like `macOS 15 (1507) or later required`

This comes from an outdated Tcl/Tk, most often the Python that ships with
macOS itself and has never been updated (`/usr/bin/python3`). Even the
built-in character is drawn inside a normal window that still has to *ask*
the system for full transparency, and on old Tcl/Tk that ask alone can
abort the whole process — before anything is even drawn, whether it's a
shape or an image.

ClodeBot tests for this itself on first launch, in a disposable subprocess
with a timeout, and caches the result in `~/.clode/config.json`. If the
test fails, ClodeBot never makes that risky request at all — it draws itself
inside a small opaque rounded card instead. Visibly different (a soft
dark card instead of a true desktop cutout), but it won't crash.

If you still hit the abort on a clean install, it means the very first
subprocess probe itself aborted before it could report back. Install
Python from [python.org](https://www.python.org/downloads/) (not Homebrew,
not the system one — those can carry the same old Tcl/Tk) and run ClodeBot
with that Python specifically:

```bash
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 buddy.py
```

### Building your own image-based skin and it shows up invisible

This is the Tk image-over-transparency bug mentioned in
[The character](#the-character). If you're only using the built-in
ClodeBot, you'll never see this — it's shapes only, always safe. It only
comes up if you build a custom PNG skin (see [SKINS.md](SKINS.md)) on a
Mac with the same outdated Tcl/Tk. The opaque card handles this
automatically for image skins, so "invisible" shouldn't happen; if it
does, check `pip install pillow` is done for the same Python you're
running ClodeBot with.

## The character

ClodeBot has one character, **ClodeBot**, drawn entirely in code — no image
files, no dependencies beyond Tkinter itself.

```bash
python3 buddy.py
```

That's a deliberate choice, not a limitation. Early on this project shipped
an AI-generated PNG version of ClodeBot instead, and it turned out to be the
wrong default: some Tcl/Tk builds on macOS (most often whatever Python ships
with the OS, if it's never been updated) have a real bug where a fully
transparent window renders shapes correctly but silently drops bitmap
images. The generated art would just... not appear, while the speech bubble
floated there on its own. Chasing that down is what taught us most of what's
in [Troubleshooting](#troubleshooting) below.

The code-drawn ClodeBot sidesteps the whole problem, since it's shapes all
the way down: a white body, a dark screen for a face, glowing eyes and
mouth in the state colour, a small vertical bar on the chest, a small
antenna. It's simpler than the original artwork, and that simplicity is
the point — it's what makes it safe to
render as a true cutout over your desktop on every Mac.

If you'd rather build your own image-based character anyway (a different
look, your own art), that's still fully supported — drop it in
`~/.clode/skins/` and it shows up in the right click menu under
`Character`, alongside ClodeBot. Full guide, including why image skins need
a small opaque card behind them on some systems and how to work around
that: **[SKINS.md](SKINS.md)**.

## Controls

* Drag with the left button to move it
* Double click for the next think bubble
* Right click for the menu:
  * Hide/show the think bubble
  * Hide/show the project bar — the `Folder:` / `Session:` pill below
    the character. Hiding it leaves the card the same size, with the
    space just empty, rather than shrinking the window
  * Mark background task as done — only appears while a background task
    is pending; clears it so the character can leave the blue state
  * View another session — only shows once ClodeBot has seen more than one
    session; cycles the pill below the character to that session's most
    recent snapshot for 10 seconds, marked with a small 👁 so it's clear
    you're looking at something other than the live session
  * Language and Character, if you've got more than the default
  * Speed — Slow, Normal or Fast, how quickly the character bobs up and
    down; Working always bobs faster than the other states, at whatever
    level you pick
  * Snap to corner — back to the default screen position
  * Toggle always on top
  * Reset time estimate — clears the duration history used for the
    "maybe X left" guess, if it's drifted off after an unusual day
  * Check for updates — a quick GitHub check, opens the release page if
    there's a newer one
  * Support link
  * Turn off ClodeBot — see [Starting and stopping](#starting-and-stopping)
  * Quit
* `Esc` to quit

Position, language, character, speed, bubble state, project bar visibility,
always-on-top, auto-start
and timing history are remembered in `~/.clode/config.json`.


## How it works

Claude Code can run a shell command on every lifecycle event. `install.py`
registers `hook.py` for seven of them. `hook.py` reduces each event to one JSON
line in `~/.clode/events.jsonl`. `buddy.py` tails that file and animates
accordingly.

```
Claude Code ──hook──▶ hook.py ──▶ ~/.clode/events.jsonl ──tail──▶ buddy.py
```

The hook does no network calls, writes nothing to stdout, swallows every
exception and always exits 0, because a hook that fails is a hook that breaks
your Claude Code session.

Nothing leaves your machine. The event log holds event names, tool names, the
current folder name and the first 8 characters of the session id. For Bash
commands it also inspects the command text just long enough to tell whether
it launched something in the background, then throws it away — only a
true/false ever reaches disk. When a background task Claude Code manages
itself finishes, it reports back through a synthetic prompt; ClodeBot reads
only the task's id and status word out of that (`completed`, `failed`, …) and
discards the rest, since the full message can contain the original command
text. It also
holds the first ~80 characters of your first prompt in each session,
truncated further to 40 for display — just enough to tell two sessions
apart in the project pill below the character (see
[What it shows](#what-it-shows)). No file contents, no tool output, no full
prompts, nothing sent anywhere.

## Files

| File | What it does |
|---|---|
| `buddy.py` | the floating window, the character, the animation |
| `buddy_core.py` | state machine, phrasing, log tailing (no GUI, easy to test) |
| `hook.py` | called by Claude Code; appends one line per event, and launches ClodeBot on `SessionStart` if it isn't already running |
| `install.py` | merges and removes the hooks in `settings.json` |
| `skins.py` | finds, validates and loads any custom image skins added |
| `tools/gerar_legenda.py` | regenerates `docs/estados.png` by reading the colours straight out of `buddy.py` — run it after changing any state colour so the README image doesn't drift |
| `tools/gerar_social.py` | regenerates `docs/social-preview.png`, the card GitHub shows when the repo link is shared (upload it under Settings → Social preview) |
| `tools/gerar_gif.py` | regenerates `docs/demo.gif`, the animation at the top of this file |

## Making it yours

* Phrases and tool descriptions live in `IDIOMAS` in `buddy_core.py`. Adding a
  language is copying one block and translating the strings. If yours needs a
  particular font, add it to `FAMILIAS` in `buddy.py`. Pull requests with new
  languages are welcome.
* The character is drawn with plain Tkinter canvas primitives in
  `Clode._desenhar_corpo` and `_desenhar_cara`. Custom image skins are also
  supported and loaded from a skin folder instead. See [SKINS.md](SKINS.md)
  for both routes.
* Colours per state are the `CORES` dict at the top of `buddy.py`.

## Known limits

* One ClodeBot window still shows only whatever Claude Code session sent the
  most recent event — there's no live view of multiple sessions at once.
  Run two at the same time and the character, its state and its bubble
  jump between them as events interleave. "View another session" in the
  menu (see [Controls](#controls)) lets you manually peek at any other
  known session's last snapshot for 10 seconds, but it's a snapshot, not
  live — if that session is still doing something, the peek won't update
  to show it.
* Linux window managers vary a lot on transparency. The window falls back to a
  dark rounded background where colour keying is not supported.
* Some outdated macOS Tcl/Tk builds can't do true window transparency at
  all (see [Troubleshooting](#troubleshooting)). ClodeBot detects this and
  falls back to the same opaque card automatically.
* The ETA is a median of your own past turns, nothing more. A long turn after a
  run of short ones will blow straight past it.
* Elapsed time for a backgrounded bash command tracks the tool call, not the
  process the tool launched.
* ClodeBot has no way to check whether a background process is actually
  alive. The `PostToolUse` payload for a backgrounded Bash call contains
  only `stdout`, `stderr`, `interrupted`, `isImage`, `noOutputExpected` and
  `backgroundTaskId` — no PID, and no path to the output file (the
  `/private/tmp/...` path Claude Code prints on screen never reaches the
  hook). So liveness can only be inferred from announcements and silence
  (see [Background tasks](#background-tasks-and-lost-sessions)). A genuinely
  long, genuinely silent job will stop being shown after an hour even though
  it's still running.

## License

MIT.
