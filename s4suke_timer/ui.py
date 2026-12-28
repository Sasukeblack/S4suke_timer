"""Interactive terminal key reading and highlighted button widgets.

Supports bare ESC exit detection (distinguished from arrow key escape
sequences), arrow-key/WASD/hjkl navigation, hotkeys, and reverse-video
highlighted buttons with graceful non-TTY fallback.

copyright (C) 2026 Neal Goko/ sasukeblack
"""

from __future__ import annotations

import select
import sys
from typing import List, Optional, Sequence, Tuple

from .themes import BOLD, DIM, RESET, Styler

try:
    import termios
    import tty
    HAS_TERMIOS = True
except ImportError:
    HAS_TERMIOS = False

REVERSE = "\033[7m"
HIDE_CURSOR = "\033[?25l"
SHOW_CURSOR = "\033[?25h"


def _read_char_timeout(fd: int, timeout: float) -> Optional[str]:
    rlist, _, _ = select.select([fd], [], [], timeout)
    if not rlist:
        return None
    import os
    data = os.read(fd, 1)
    if not data:
        return None
    return data.decode("utf-8", errors="ignore")


def read_key(timeout: Optional[float] = None) -> Optional[str]:
    """Read a single logical key press from raw/cbreak stdin.

    Returns tokens like: 'ESC', 'UP', 'DOWN', 'LEFT', 'RIGHT', 'ENTER',
    'SPACE', 'TAB', 'BACKSPACE', 'CTRL_C', or a single lowercase/original char.
    Returns None if timeout expires with no input.
    """
    if not HAS_TERMIOS or not sys.stdin.isatty():
        return None
    fd = sys.stdin.fileno()
    if timeout is not None:
        ch = _read_char_timeout(fd, timeout)
        if ch is None:
            return None
    else:
        import os
        data = os.read(fd, 1)
        if not data:
            return None
        ch = data.decode("utf-8", errors="ignore")

    if ch == "\x03":
        return "CTRL_C"
    if ch in ("\r", "\n"):
        return "ENTER"
    if ch == " ":
        return "SPACE"
    if ch == "\t":
        return "TAB"
    if ch in ("\x7f", "\b"):
        return "BACKSPACE"
    if ch == "\x1b":
        # Wait briefly to distinguish bare ESC from ANSI arrow/function sequences
        nxt = _read_char_timeout(fd, 0.04)
        if nxt is None:
            return "ESC"
        if nxt in ("[", "O"):
            code = _read_char_timeout(fd, 0.04)
            mapping = {
                "A": "UP",
                "B": "DOWN",
                "C": "RIGHT",
                "D": "LEFT",
                "Z": "SHIFT_TAB",
            }
            if code in mapping:
                return mapping[code]
            # Drain remaining CSI bytes if e.g. Home/End/PgUp
            while _read_char_timeout(fd, 0.015) is not None:
                pass
            return "UNKNOWN_ESC"
        return "ESC"
    return ch


def render_button(
    label: str,
    styler: Styler,
    *,
    active: bool = False,
    hotkey: str = "",
    role: str = "primary",
) -> str:
    """Render a button with crisp highlight styling when active."""
    tag = f"[{hotkey}] " if hotkey else ""
    text = f" {tag}{label} "
    if not styler.color_enabled:
        return f">>{text}<<" if active else f"  {text}  "
    if active:
        color = getattr(styler.theme, role, styler.theme.primary)
        return f"{BOLD}{REVERSE}{color}{text}{RESET}"
    color = getattr(styler.theme, "muted", styler.theme.text)
    key_col = styler.c(f"[{hotkey}]", "secondary", bold=True) + " " if hotkey else ""
    return f"{color} {RESET}{key_col}{styler.c(label, 'text')}{color} {RESET}"


def _clear_lines(n: int) -> None:
    for _ in range(n):
        sys.stdout.write("\033[1A\033[2K")


def interactive_button_menu(
    title: str,
    options: Sequence[Tuple[str, str, str]],
    styler: Styler,
    *,
    header_lines: Optional[List[str]] = None,
    columns: int = 2,
    hint: str = "Arrows/Tab move  Enter select  Hotkeys work  ESC exit",
    initial_index: int = 0,
) -> Optional[str]:
    """Render a bordered menu with live highlighted buttons.

    `options` is a list of `(key_id, hotkey_char, label)` tuples.
    Returns the chosen `key_id`, or `None` if the user pressed ESC / Ctrl-C.
    """
    if not options:
        return None

    # Non-TTY fallback
    if not (sys.stdin.isatty() and sys.stdout.isatty() and HAS_TERMIOS):
        lines = list(header_lines or [])
        if lines:
            lines.append(styler.c(styler.shape.h * (styler.width - 4), "muted"))
        for _, hk, lbl in options:
            lines.append(f"  [{hk}] {lbl}")
        print(styler.box(lines, title=title))
        try:
            raw = input("  Select > ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return None
        for key_id, hk, _ in options:
            if raw == hk.lower() or raw == key_id.lower():
                return key_id
        return None

    idx = max(0, min(initial_index, len(options) - 1))
    hotkey_map = {hk.lower(): key_id for key_id, hk, _ in options if hk}
    inner_w = styler.width - 4
    col_w = max(20, inner_w // max(1, columns))

    def build_lines(selected: int) -> List[str]:
        out: List[str] = []
        if header_lines:
            out.extend(header_lines)
            out.append(styler.c(styler.shape.h * inner_w, "muted"))

        for row_start in range(0, len(options), columns):
            row_items = options[row_start: row_start + columns]
            cells: List[str] = []
            for offset, (key_id, hk, lbl) in enumerate(row_items):
                cur_i = row_start + offset
                is_sel = cur_i == selected
                role = "danger" if key_id in ("quit", "delete", "clear", "discard") else (
                    "warning" if key_id in ("overwrite_ao5", "reset", "plus2") else "primary"
                )
                marker = styler.c("▸", role, bold=True) if is_sel else " "
                btn = render_button(lbl, styler, active=is_sel, hotkey=hk, role=role)
                cell = f"{marker}{btn}"
                if offset < len(row_items) - 1:
                    cell = styler.pad_visible(cell, col_w)
                cells.append(cell)
            out.append("".join(cells))

        out.append(styler.c(styler.shape.h * inner_w, "muted"))
        out.append(styler.c(hint, "muted"))
        return out

    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    rendered_lines = 0

    try:
        tty.setcbreak(fd)
        sys.stdout.write(HIDE_CURSOR)
        while True:
            box_str = styler.box(build_lines(idx), title=title)
            if rendered_lines > 0:
                _clear_lines(rendered_lines)
            sys.stdout.write(box_str + "\n")
            sys.stdout.flush()
            rendered_lines = box_str.count("\n") + 1

            key = read_key()
            if key in ("ESC", "CTRL_C"):
                return None
            if key == "ENTER":
                return options[idx][0]
            if key in ("DOWN", "j", "J", "s", "S"):
                # Move down by row if multi-column
                if columns > 1 and idx + columns < len(options):
                    idx += columns
                else:
                    idx = (idx + 1) % len(options)
            elif key in ("UP", "k", "K", "w", "W"):
                if columns > 1 and idx - columns >= 0:
                    idx -= columns
                else:
                    idx = (idx - 1) % len(options)
            elif key in ("RIGHT", "l", "L", "d", "D", "TAB"):
                idx = (idx + 1) % len(options)
            elif key in ("LEFT", "h", "H", "a", "A", "SHIFT_TAB"):
                idx = (idx - 1) % len(options)
            elif key and key.lower() in hotkey_map:
                chosen = hotkey_map[key.lower()]
                # Briefly flash highlighted button on chosen hotkey
                for i, (kid, _, _) in enumerate(options):
                    if kid == chosen:
                        idx = i
                        break
                box_str = styler.box(build_lines(idx), title=title)
                _clear_lines(rendered_lines)
                sys.stdout.write(box_str + "\n")
                sys.stdout.flush()
                return chosen
    finally:
        sys.stdout.write(SHOW_CURSOR)
        sys.stdout.flush()
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


def interactive_action_bar(
    prompt: str,
    actions: Sequence[Tuple[str, str, str, str]],
    styler: Styler,
    initial_index: int = 0,
) -> str:
    """Horizontal highlighted button bar for post-solve actions.

    `actions` entries: `(action_id, hotkey, label, color_role)`.
    Returns selected `action_id`; pressing ESC returns `'quit'`.
    """
    if not (sys.stdin.isatty() and sys.stdout.isatty() and HAS_TERMIOS):
        return actions[initial_index][0]

    idx = max(0, min(initial_index, len(actions) - 1))
    hotkey_map = {hk.lower(): aid for aid, hk, _, _ in actions if hk}
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)

    try:
        tty.setcbreak(fd)
        sys.stdout.write(HIDE_CURSOR)
        while True:
            btns: List[str] = []
            for i, (_, hk, lbl, role) in enumerate(actions):
                btns.append(render_button(lbl, styler, active=(i == idx), hotkey=hk, role=role))
            line = f"\r  {styler.c(prompt, 'muted')} " + " ".join(btns) + f"  {styler.c('(←/→, Enter, ESC=exit)', 'muted')}"
            sys.stdout.write("\033[2K" + line)
            sys.stdout.flush()

            key = read_key()
            if key in ("ESC", "CTRL_C"):
                sys.stdout.write("\n")
                return "quit"
            if key == "ENTER":
                sys.stdout.write("\n")
                return actions[idx][0]
            if key in ("RIGHT", "TAB", "l", "L"):
                idx = (idx + 1) % len(actions)
            elif key in ("LEFT", "SHIFT_TAB", "h", "H"):
                idx = (idx - 1) % len(actions)
            elif key == "SPACE":
                sys.stdout.write("\n")
                return actions[idx][0]
            elif key and key.lower() in hotkey_map:
                chosen = hotkey_map[key.lower()]
                for i, (aid, _, _, _) in enumerate(actions):
                    if aid == chosen:
                        idx = i
                        break
                btns = [
                    render_button(lbl, styler, active=(i == idx), hotkey=hk, role=role)
                    for i, (_, hk, lbl, role) in enumerate(actions)
                ]
                sys.stdout.write("\r\033[2K  " + styler.c(prompt, "muted") + " " + " ".join(btns) + "\n")
                sys.stdout.flush()
                return chosen
    finally:
        sys.stdout.write(SHOW_CURSOR)
        sys.stdout.flush()
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
