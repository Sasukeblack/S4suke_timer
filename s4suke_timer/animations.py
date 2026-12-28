"""Terminal loading animations for S4suke_timer.

Automatically disables escape-sequence animations when output is not a TTY
or when animations are turned off in the .conf file / via --no-anim.

copyright (C) 2026 Neal Goko/ sasukeblack
"""

from __future__ import annotations

import sys
import time
from typing import List

from .themes import Styler

FRAMES: dict[str, List[str]] = {
    "cube": [
        "[■□□]",
        "[■■□]",
        "[□■■]",
        "[□□■]",
        "[■□■]",
        "[▣▣▣]",
        "[◆◇◆]",
        "[◇◆◇]",
    ],
    "spinner": ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"],
    "dots": ["●○○", "○●○", "○○●", "○●○"],
    "wave": [
        "▁▂▃▄▅",
        "▂▃▄▅▆",
        "▃▄▅▆▇",
        "▄▅▆▇█",
        "▅▆▇█▆",
        "▆▇█▆▅",
        "▇█▆▅▃",
        "█▆▅▃▂",
    ],
    "bounce": [
        "[=   ]",
        "[==  ]",
        "[ == ]",
        "[  ==]",
        "[   =]",
        "[  ==]",
        "[ == ]",
        "[==  ]",
    ],
}

SPEED_DELAY: dict[str, float] = {
    "slow": 0.11,
    "normal": 0.065,
    "fast": 0.035,
}


def animate_loading(
    message: str,
    styler: Styler,
    *,
    enabled: bool = True,
    style: str = "cube",
    speed: str = "normal",
    duration: float = 0.65,
    done_text: str = "Ready",
) -> None:
    """Display a short themed loading animation before entering a feature."""
    if not enabled or duration <= 0 or not sys.stdout.isatty():
        return

    delay = SPEED_DELAY.get(speed.lower(), 0.065)
    start = time.monotonic()

    try:
        if style == "bar":
            bar_len = 20
            steps = max(8, int(duration / delay))
            for i in range(steps + 1):
                filled = int((i / steps) * bar_len)
                bar = styler.c("█" * filled, "primary") + styler.c("░" * (bar_len - filled), "muted")
                pct = int((i / steps) * 100)
                line = f"\r  {styler.bullet()} {styler.c(message, 'secondary')} [{bar}] {styler.c(f'{pct:3d}%', 'highlight')}"
                sys.stdout.write(line)
                sys.stdout.flush()
                if i < steps:
                    time.sleep(delay)
        else:
            frames = FRAMES.get(style.lower(), FRAMES["cube"])
            idx = 0
            while (time.monotonic() - start) < duration:
                frame = styler.c(frames[idx % len(frames)], "primary", bold=True)
                line = f"\r  {frame} {styler.c(message, 'secondary')}   "
                sys.stdout.write(line)
                sys.stdout.flush()
                idx += 1
                time.sleep(delay)

        clear = "\r" + (" " * (len(message) + 46)) + "\r"
        sys.stdout.write(clear)
        if done_text:
            sys.stdout.write(
                f"  {styler.c('✔', 'success', bold=True)} {styler.c(message, 'muted')} "
                f"{styler.c(done_text, 'success')}\n"
            )
        sys.stdout.flush()
    except KeyboardInterrupt:
        sys.stdout.write("\r" + (" " * (len(message) + 46)) + "\r")
        sys.stdout.flush()


def animate_cube_scramble_reveal(scramble: str, styler: Styler, *, enabled: bool = True, speed: str = "normal") -> None:
    """Briefly shuffle scramble characters into place on a TTY."""
    if not enabled or not sys.stdout.isatty() or not scramble:
        return
    delay = SPEED_DELAY.get(speed.lower(), 0.065) * 0.45
    tokens = scramble.split()
    shown: List[str] = []
    try:
        for tok in tokens:
            shown.append(tok)
            sys.stdout.write(f"\r  {styler.bullet()} {styler.c('Scramble:', 'secondary', bold=True)} {styler.c(' '.join(shown), 'highlight')}")
            sys.stdout.flush()
            time.sleep(delay)
        sys.stdout.write("\n")
        sys.stdout.flush()
    except KeyboardInterrupt:
        sys.stdout.write(f"\r  {styler.bullet()} {styler.c('Scramble:', 'secondary', bold=True)} {styler.c(scramble, 'highlight')}\n")
        sys.stdout.flush()
