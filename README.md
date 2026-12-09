# Haven 🏡

![Pamuk on the desktop](docs/bunny.png)

> A cozy desktop companion: meet **Pamuk**, a pixel-art bunny who hatches from an egg, grows up with your care, roams your screen, digs for snacks, naps, and has to watch out for a sneaky fox.

Haven is a Windows desktop pet built with Python and PySide6. Pamuk lives in a transparent, always-on-top window. She starts life as an egg, hatches into a tiny bunny and grows up as you feed her, finish daily quests and keep her safe. Every few minutes a fox shows up and tries to catch her, so click it away or make sure her burrow is close by.

## 🐰 Meet Pamuk

<table>
  <tr>
    <td align="center"><img src="assets/bunny/idle_open.png" height="110" alt="Idle"><br><sub>Idle</sub></td>
    <td align="center"><img src="assets/bunny/walk_1.png" height="110" alt="Hopping"><br><sub>Hopping</sub></td>
    <td align="center"><img src="assets/bunny/look_up.png" height="110" alt="Looking up"><br><sub>Looking up</sub></td>
    <td align="center"><img src="assets/bunny/yawn.png" height="110" alt="Yawning"><br><sub>Yawning</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="assets/bunny/dig_2.png" height="110" alt="Digging"><br><sub>Digging</sub></td>
    <td align="center"><img src="assets/bunny/dig_found.png" height="110" alt="Found something"><br><sub>Found something!</sub></td>
    <td align="center"><img src="assets/bunny/look_right.png" height="110" alt="Looking around"><br><sub>Looking around</sub></td>
    <td align="center"><img src="assets/bunny/sleeping.png" height="110" alt="Napping"><br><sub>Napping</sub></td>
  </tr>
</table>

## 🥚 ...her egg, her burrow and the fox

<table>
  <tr>
    <td align="center"><img src="assets/egg/egg_idle.png" height="90" alt="Egg"><br><sub>Egg</sub></td>
    <td align="center"><img src="assets/egg/egg_crack_3.png" height="90" alt="About to hatch"><br><sub>About to hatch</sub></td>
    <td align="center"><img src="assets/burrow/burrow_peek.png" height="70" alt="Hiding in the burrow"><br><sub>Hiding in the burrow</sub></td>
    <td align="center"><img src="assets/fox/fox_sneak_1.png" height="80" alt="Sneaking fox"><br><sub>Sneaking</sub></td>
    <td align="center"><img src="assets/fox/fox_run_1.png" height="80" alt="Chasing fox"><br><sub>Chasing</sub></td>
  </tr>
</table>

## ✨ Features

### Growing up
- 🥚 **Starts as an egg** that warms up on its own (about 10 minutes); clicking it warms it faster. It wobbles more and more, cracks appear, and then it hatches.
- 🐣 **Baby → 🐰 Teen → 🐇 Adult**: Pamuk grows with care points from feeding (+5), quests (+15), the daily basket (+10) and escaping the fox (+5). She gets bigger at each stage.
- ⚠️ **Growth pauses** while she's starving, so keep her fed
- 🚫 Babies can't dig yet; that comes with being a teen
- 🔁 **Start over** from the right-click menu to raise her again from an egg (inventory and stats are kept)

### Pamuk the bunny
- 🫧 **Alive when idle**: gentle breathing float, blinking, ear wiggles, yawns and look-arounds
- 🐾 **Hop-based walking** with direction-aware sprites
- 🗺️ **Roams the screen**: choose whether she stays on one line, wanders the bottom half (default) or uses the whole screen
- 📍 **Remembers where you left her** between sessions
- ⛏️ **Digging**: every now and then she digs in the dirt, and sometimes pops up with a snack
- 👀 **Cursor awareness**: turns toward your cursor, looks up or down, and hops away if you get too close
- 💤 **Naps** after a period of inactivity
- ❤️ **Click** her for a happy jump, **drag** her anywhere on screen
- 💬 **Emoji speech bubbles** for moods, finds and reactions

### The fox 🦊 and the burrow 🕳️
- 🐾 **Sneaks in** from the edge of the screen every few minutes and creeps up on Pamuk
- 🏃 **Chases and pounces**: Pamuk spots it and runs. A sleeping Pamuk doesn't notice until it's too late.
- 🕳️ **Burrow**: a little burrow sits on your desktop; drag it wherever you like. If the way is clear, Pamuk runs into it and hides while the fox sniffs around and gives up.
- 🖱️ **Click the fox** to scare it off and save her
- 🩹 **If it catches her**: it steals 1–3 snacks and her hunger drops by 10. She flashes red, a few cartoon blood drops fall, she's dazed for a moment and keeps a bandage until you feed her.
- 📊 **Fox tab**: times caught, rescued, hidden and outran, plus a safe streak and your best streak

### Care & progression
- 🥕 **Hunger** (0–100) that drops over time and changes her mood (full, normal, hungry, starving). Hungry bunnies ask for food with bubbles.
- 🌙 **Offline-friendly**: hunger keeps dropping while the app is closed, but never below 48%, so a night away doesn't leave her starving
- 🍓 **Four foods** with different fill values: carrot (+8), strawberry (+12), apple (+15), daisy (+5, rare)
- 🎁 **Daily basket**: 6 carrots and 2 strawberries guaranteed, plus a chance for an apple or a daisy
- 🔥 **Daily streak** with bonus rewards at 3, 7, 14 and 30 days
- 🎲 **Random finds** when she's clicked, finishes a walk, looks around or digs. Mostly carrots, sometimes strawberries and apples, rarely daisies.
- 🎯 **Daily quests**: 3 quests a day drawn from a pool of 10, tracked automatically and rewarded on completion. Finish all three to unlock a second round. Quests refresh at midnight, even if the app stays open.

### Control panel
Open it from the tray icon or by right-clicking Pamuk.
- 🐾 **Main**: status, growth progress, today's quests, hunger bar with feeding buttons and cooldown, inventory summary, quick commands, rename your bunny
- ⚙️ **Settings**: sliders and toggles for walk frequency, roaming area, nap timer, bubble frequency, hunger speed, size, cursor tracking and fleeing, plus a reset button
- 🎒 **Inventory**: detailed food cards, daily basket, streak tracker and tips
- 🦊 **Fox**: encounter stats, safe streak and tips
- ℹ️ **About**: a full how-to-play guide
- 🌐 **TR / EN** language switch at the bottom of the sidebar (English translation in progress)

### Under the hood
- 🪟 **Transparent overlay** using Windows layered windows with color-key transparency
- 📥 **System tray** integration (show/hide, sleep/wake, control panel, quit)
- 💾 **Persistent state**: growth, hunger, inventory, streak, quests, fox stats, positions and settings are saved to a local `user_settings.json`
- 🔌 **Data-driven pets**: sprites and behaviors live in `assets/<pet>/pet.json`, so new behaviors need no animation code

## 🚀 Getting Started

### Requirements
- Windows 10 or later
- Python 3.10+

### Installation

```powershell
git clone https://github.com/nimeslug/Haven.git
cd Haven
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### Run

```powershell
python src\main.py
```

## 🎮 Usage

| Action | Result |
|---|---|
| Click the egg | Warms it up a little faster |
| Left-click Pamuk | Happy jump ❤️ (and a chance to find food) |
| Left-click + drag | Move her (or the burrow) around |
| Right-click Pamuk | Menu: control panel, sleep/wake, summon the fox, start over, quit |
| Click the fox | It runs away and Pamuk is safe |
| Tray icon left-click | Show / hide |
| Tray icon right-click | All controls |
| Move your cursor near her | She turns to look, and hops away if you get too close |

## 📁 Project Structure

```
Haven/
├── assets/
│   ├── bunny/              # Pamuk's sprites and pet.json (behaviors, timings)
│   ├── egg/                # Egg frames (wobble, cracks, hatched shell)
│   ├── burrow/             # The burrow (empty, and with Pamuk's ears peeking out)
│   └── fox/                # The fox's sprites
├── docs/                   # README images
├── src/
│   ├── main.py             # App entry point: wiring, tray, quests, rewards, fox, growth
│   ├── animator.py         # Animation & behavior engine (idle, walk, sleep, dig, escape)
│   ├── overlay.py          # Transparent draggable window, speech bubbles, hurt effects
│   ├── egg.py              # The egg: warming up, wobbling, cracking, hatching
│   ├── growth.py           # Growth stages, sizes and care points
│   ├── fox.py              # The fox: sneaking, chasing, pouncing, sniffing the burrow
│   ├── burrow.py           # Pamuk's draggable burrow
│   ├── pet_loader.py       # Loads a pet from its assets folder
│   ├── inventory.py        # Foods, daily basket, streaks, random finds
│   ├── quests.py           # Daily quest pool, progress and rounds
│   ├── i18n.py             # TR / EN strings
│   ├── user_settings.py    # Persistent state and preferences
│   └── panel/              # Control panel window and tabs
├── tools/
│   └── clean_alpha.py      # Removes semi-transparent edges from new sprites
└── requirements.txt
```

## 🎨 Art

Pamuk's sprites were generated with ChatGPT in a single session to keep the style consistent, then cleaned up by hand. The egg, the burrow and the fox were drawn pixel by pixel in code. Every frame goes through `tools/clean_alpha.py`, which turns soft, semi-transparent edges into crisp pixels so they render cleanly on the color-keyed window:

```powershell
pip install pillow
python tools\clean_alpha.py assets\bunny dig_1.png dig_2.png
```

## 🗺️ Roadmap

- [x] Transparent overlay, idle behaviors, hop walking, naps
- [x] Cursor tracking (left/right, up/down) and fleeing
- [x] System tray and tabbed control panel
- [x] Hunger, feeding, four food types and inventory
- [x] Daily basket, streaks and random finds
- [x] Daily quests with a bonus round
- [x] Digging for food
- [x] Roaming freely around the screen
- [x] A sneaky fox that chases Pamuk and steals snacks
- [x] A burrow to hide in, and fox stats
- [x] Hatching from an egg and growing up with care
- [ ] Full English translation of the panel
- [ ] Appearance, chat and reminder tabs
- [ ] Standalone `.exe` build

---

Built with care and a lot of `QPainter`. 🐰