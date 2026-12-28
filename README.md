# S4suke_timer v.0.1.0

```text
      .-------.      ____  _  _              _          
     /   /   /|     / ___|| || |  ___ _   _ | | _____   
    /___/___/ |     \___ \| || |_/ __| | | || |/ / _ \  
   | R | W |  |      ___) |__   _\__ \ |_| ||   <  __/  
   |___|___| /      |____/   |_| |___/\__,_||_|\_\___|  
   | G | B |/             ~ T I M E R ~                 
   '-------'                                            
```

Open-source CLI speedcubing timer made by **Neal Goko (`@sasukeblack`)**.  
Licensed under the **GNU General Public License v3.0**.
Enjoy my first project :) - sasukeblack
`copyright (C) 2026 Neal Goko/ sasukeblack`

Zero external dependencies — pure Python 3 stdlib.

## Features

- **Executable CLI (`S4suke_timer`)** with full `argparse` flag support and an interactive hub menu
- **Highlighted buttons** navigated with Arrow keys, `Tab`, `WASD`, `hjkl`, `Enter`, or hotkeys (including a horizontal post-solve action bar)
- **Press `ESC` to exit** cleanly from menus, submenus, and every timer phase
- **ASCII greeting banner** (4 styles: `cube`, `block`, `slant`, `compact`)
- **Stackmat-style live stopwatch**:
  - **15-second WCA inspection** countdown (default `inspection_seconds = 15`) with 8s/12s cues, `+2` (15–17s), and `DNF` (17s+)
  - **Hold `SPACE` (~1s)**: **RED light** charges up → turns **GREEN** → **release `SPACE`** to start whenever you're ready (`hold_to_ready`, `hold_seconds`, `release_starts_timer` configurable in `.conf`)
  - Post-solve actions: `Save`, `+2`, `DNF`, `Comment`, `Discard`, `Save & Exit`
- **Unlimited solves** recorded per session with WCA statistics (`best`, `worst`, `mean`, `mo3`, `ao5`, `ao12`, `ao50`, `ao100`)
- **Overwrite ao5s** (`--overwrite-ao5 last` or any starting solve index, interactively or with `--times`) plus single-solve editing
- **Session tracking** (create, switch, list, rename, delete, clear)
- **CSV output** auto-synced on every save with header note:
  ```csv
  # copyright (C) 2026 Neal Goko/ sasukeblack
  ```
- **Loading animations** when opening features (`cube`, `spinner`, `bar`, `dots`, `wave`, `bounce`)
- **Linux `.conf` customization** at `~/.config/S4suke_timer/S4suke_timer.conf` for `theme`, `shape`, `ascii_style`, animation settings, inspection/hold timing, decimals, and CSV paths

## Installation

```bash
git clone https://github.com/Sasukeblack/S4suke_timer.git
cd S4suke_timer
chmod +x install.sh
./install.sh
```

Make sure `~/.local/bin` is on your `PATH`, then run `S4suke_timer` from any directory.

## Quick Usage

```bash
# Launch interactive hub (Arrow keys / Tab / Enter / hotkeys, ESC to exit)
S4suke_timer

# Start live timer (unlimited solves, 15s inspection, ~1s red->green hold)
S4suke_timer -t

# Record exactly 5 solves with custom hold/inspection
S4suke_timer -t -n 5 -i 15 --hold-seconds 1.0 -e 3x3

# Disable red->green hold for instant start
S4suke_timer -t --no-hold

# Manually add solves (supports +2, mm:ss.xx, DNF)
S4suke_timer -a 10.42
S4suke_timer -a 11.15+ -c "corner twist"
S4suke_timer -a DNF

# View rolling ao5 windows & stats
S4suke_timer --stats
S4suke_timer --ao5
S4suke_timer --history all

# Overwrite the latest ao5 directly
S4suke_timer --overwrite-ao5 last --times 9.10,8.75,10.02+,9.50,DNF

# Overwrite the ao5 starting at solve #3 interactively
S4suke_timer --overwrite-ao5 3

# Overwrite a single solve
S4suke_timer --overwrite-solve 2 --new-time 8.99

# Sessions
S4suke_timer --new-session "OH-grind" -e 3x3
S4suke_timer --sessions
S4suke_timer -s default

# Export / import CSV (includes # copyright (C) 2026 Neal Goko/ sasukeblack)
S4suke_timer --export ~/solves_backup.csv
S4suke_timer --import-csv ~/solves_backup.csv

# Customize via Linux .conf
S4suke_timer --list-themes
S4suke_timer --config-set theme=matrix --config-set shape=double --config-set animation_style=bar
S4suke_timer --config-edit
S4suke_timer --config-show
S4suke_timer --config-reset
```

## Configuration (`S4suke_timer.conf`)

Stored at `~/.config/S4suke_timer/S4suke_timer.conf` (or custom path via `--config`).

- **Themes**: `cyberpunk`, `matrix`, `nord`, `solarized`, `ocean`, `sakura`, `retro`, `fire`, `lavender`, `mono`
- **Shapes**: `rounded`, `sharp`, `double`, `heavy`, `ascii`, `dots`, `blocks`, `minimal`
- **ASCII Styles**: `cube`, `block`, `slant`, `compact`
- **Animation Styles**: `cube`, `spinner`, `bar`, `dots`, `wave`, `bounce`
- **Events**: `2x2`, `3x3`, `4x4`, `5x5`, `pyraminx`, `skewb`
- **Timer Options**: `inspection_seconds` (`15`), `hold_to_ready` (`true`), `hold_seconds` (`1.0`), `release_starts_timer` (`true`)
