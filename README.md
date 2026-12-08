# Haven 🏡

![Pamuk on the desktop](docs/bunny.png)

> A cozy desktop companion: meet **Pamuk**, a pixel-art bunny who lives on your screen, hops around, digs for snacks, naps, and reacts to your cursor.

Haven is a Windows desktop pet built with Python and PySide6. Pamuk lives in a transparent, always-on-top window. You feed her, complete daily quests and keep a streak going, and a tabbed control panel lets you tune how she behaves.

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

## ✨ Features

### Pamuk the bunny
- 🫧 **Alive when idle**: gentle breathing float, blinking, ear wiggles, yawns and look-arounds
- 🐾 **Hop-based walking** with direction-aware sprites
- ⛏️ **Digging**: every now and then she digs in the dirt, and sometimes pops up with a snack
- 👀 **Cursor awareness**: turns toward your cursor, looks up or down, and hops away if you get too close
- 💤 **Naps** after a period of inactivity
- ❤️ **Click** her for a happy jump, **drag** her anywhere on screen
- 💬 **Emoji speech bubbles** for moods, finds and reactions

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
- 🐾 **Main**: status, today's quests, hunger bar with feeding buttons and cooldown, inventory summary, quick commands, rename your bunny
- ⚙️ **Settings**: sliders and toggles for walk frequency, nap timer, bubble frequency, hunger speed, size, cursor tracking and fleeing, plus a reset button
- 🎒 **Inventory**: detailed food cards, daily basket, streak tracker and tips
- ℹ️ **About**: a full how-to-play guide

### Under the hood
- 🪟 **Transparent overlay** using Windows layered windows with color-key transparency
- 📥 **System tray** integration (show/hide, sleep/wake, control panel, quit)
- 💾 **Persistent state**: hunger, inventory, streak, quests and settings are saved to a local `user_settings.json`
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
| Left-click Pamuk | Happy jump ❤️ (and a chance to find food) |
| Left-click + drag | Move her around |
| Right-click Pamuk | Menu: control panel, sleep/wake, quit |
| Tray icon left-click | Show / hide |
| Tray icon right-click | All controls |
| Move your cursor near her | She turns to look, and hops away if you get too close |

## 📁 Project Structure

```
Haven/
├── assets/
│   └── bunny/              # Pamuk's sprites and pet.json (behaviors, timings)
├── docs/                   # README images
├── src/
│   ├── main.py             # App entry point: wiring, tray, quests, rewards
│   ├── animator.py         # Animation & behavior engine (idle, walk, sleep, dig)
│   ├── overlay.py          # Transparent draggable window + speech bubbles
│   ├── pet_loader.py       # Loads a pet from its assets folder
│   ├── inventory.py        # Foods, daily basket, streaks, random finds
│   ├── quests.py           # Daily quest pool, progress and rounds
│   ├── user_settings.py    # Persistent state and preferences
│   └── panel/              # Control panel window and tabs
├── tools/
│   └── clean_alpha.py      # Removes semi-transparent edges from new sprites
└── requirements.txt
```

## 🎨 Art

Sprites were generated with ChatGPT in a single session to keep the style consistent, then cleaned up by hand. New frames go through `tools/clean_alpha.py`, which turns soft, semi-transparent edges into crisp pixels so they render cleanly on the color-keyed window:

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
- [ ] Roaming freely around the screen
- [ ] A sneaky fox that occasionally tries to chase Pamuk
- [ ] Appearance, chat and reminder tabs
- [ ] Standalone `.exe` build

---

Built with care and a lot of `QPainter`. 🐰