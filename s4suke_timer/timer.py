"""Live interactive stopwatch for S4suke_timer using Python stdlib.

Features:
- Stackmat-style SPACE hold: red light -> green light (~1s) -> release to start
- 15-second WCA inspection countdown (configurable, with 8s / 12s / +2 / DNF cues)
- Bare ESC exits cleanly from every phase (ready, inspection, hold, timing)
- Graceful Enter-to-start/stop fallback when stdin/stdout is not a TTY

copyright (C) 2026 Neal Goko/ sasukeblack
"""

from __future__ import annotations

import select
import sys
import time
from typing import Optional, Tuple

from .stats import format_seconds
from .themes import BOLD, RESET, Styler
from .ui import HIDE_CURSOR, SHOW_CURSOR, read_key

try:
    import termios
    import tty
    HAS_TERMIOS = True
except ImportError:
    HAS_TERMIOS = False

BG_RED = "\033[41;97;1m"
BG_GREEN = "\033[42;30;1m"
BG_YELLOW = "\033[43;30;1m"
BG_GRAY = "\033[100;97;1m"


def _flush_input() -> None:
    if not HAS_TERMIOS or not sys.stdin.isatty():
        return
    fd = sys.stdin.fileno()
    while True:
        rlist, _, _ = select.select([fd], [], [], 0.0)
        if not rlist:
            break
        import os
        if not os.read(fd, 1):
            break


def _ring_bell(enabled: bool) -> None:
    if enabled:
        sys.stdout.write("\a")
        sys.stdout.flush()


def _lamp(color_bg: str, label: str, styler: Styler) -> str:
    if not styler.color_enabled:
        return f"[{label}]"
    return f"{color_bg} {label} {RESET}"


def _progress_bar(ratio: float, styler: Styler, role: str = "danger", width: int = 12) -> str:
    ratio = max(0.0, min(1.0, ratio))
    filled = int(round(ratio * width))
    return styler.c("█" * filled, role) + styler.c("░" * (width - filled), "muted")


def _fallback_line_timer(styler: Styler, decimals: int) -> Tuple[Optional[float], str, bool]:
    """Simple Enter-to-start, Enter-to-stop fallback when TTY raw mode isn't available."""
    try:
        ans = input(f"  {styler.bullet()} Press Enter to start (or type 'q' to exit): ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return None, "OK", True
    if ans == "q":
        return None, "OK", True
    start = time.perf_counter()
    try:
        input(f"  {styler.c('TIMING...', 'highlight', bold=True)} Press Enter to stop ")
    except (EOFError, KeyboardInterrupt):
        return None, "OK", True
    elapsed = round(time.perf_counter() - start, 3)
    print(f"  {styler.c(format_seconds(elapsed, decimals), 'highlight', bold=True)}")
    return elapsed, "OK", False


def _hold_to_green_loop(
    styler: Styler,
    *,
    hold_seconds: float,
    release_starts_timer: bool,
    inspection_deadline: Optional[float] = None,
    sound_bell: bool = False,
) -> Tuple[str, str]:
    """Run the RED -> GREEN Spacebar hold sequence.

    Returns `(outcome, penalty)` where outcome is:
      - `'start'`     : start the stopwatch now!
      - `'cancelled'` : user pressed ESC / Ctrl-C
      - `'early'`     : user released before turning green (return to idle/inspection)
      - `'dnf'`       : WCA inspection expired past +2 window
    """
    hold_start = time.perf_counter()
    last_space = hold_start
    saw_repeat = False
    turned_green = False
    penalty = "OK"

    # OS key-repeat initial delay is typically 250-550ms; allow up to 0.75s before
    # deciding a single tap was released, then tighten gap once repeats arrive.
    initial_gap = 0.75
    repeat_gap = 0.19

    while True:
        now = time.perf_counter()
        held = now - hold_start

        # Track inspection penalty live while holding
        insp_tag = ""
        if inspection_deadline is not None:
            rem = inspection_deadline - now
            if rem <= -2.0:
                sys.stdout.write(f"\r\033[2K  {_lamp(BG_RED, '● INSPECTION DNF', styler)}  {styler.c('Too late!', 'danger', bold=True)}\n")
                sys.stdout.flush()
                return "dnf", "DNF"
            elif rem <= 0.0:
                penalty = "+2"
                insp_tag = f"  {_lamp(BG_YELLOW, '+2', styler)}"
            else:
                insp_tag = f"  {styler.c(f'insp {rem:4.1f}s', 'warning' if rem > 3 else 'danger')}"

        if not turned_green:
            ratio = held / hold_seconds
            bar = _progress_bar(ratio, styler, role="danger", width=10)
            line = (
                f"\r\033[2K  {_lamp(BG_RED, '● RED - HOLD SPACE', styler)} "
                f"[{bar}] {styler.c(f'{min(held, hold_seconds):.1f}/{hold_seconds:.1f}s', 'danger', bold=True)}"
                f"{insp_tag}  {styler.c('ESC exit', 'muted')}"
            )
            sys.stdout.write(line)
            sys.stdout.flush()

            if held >= hold_seconds:
                turned_green = True
                _ring_bell(sound_bell)
                continue
        else:
            if saw_repeat:
                msg = (
                    "Release SPACE to start!"
                    if release_starts_timer
                    else "Release SPACE to arm timer!"
                )
            else:
                msg = (
                    "Release or press SPACE/ENTER to start!"
                    if release_starts_timer
                    else "Ready! Press SPACE/ENTER when ready!"
                )
            line = (
                f"\r\033[2K  {_lamp(BG_GREEN, '● GREEN - READY!', styler)} "
                f"{styler.c(msg, 'success', bold=True)}"
                f"{insp_tag}  {styler.c('ESC exit', 'muted')}"
            )
            sys.stdout.write(line)
            sys.stdout.flush()

        key = read_key(timeout=0.03)
        now = time.perf_counter()

        if key in ("ESC", "CTRL_C"):
            sys.stdout.write("\n")
            return "cancelled", "OK"

        if key == "SPACE":
            if not saw_repeat and (now - hold_start) > 0.08:
                saw_repeat = True
            last_space = now
            continue

        if key == "ENTER":
            # Allow instant start with ENTER once pressed
            return "start", penalty

        if key is None:
            gap = now - last_space
            if not turned_green:
                limit = repeat_gap if saw_repeat else initial_gap
                if gap >= limit:
                    # Released too early (or single tap without hold)
                    return "early", penalty
            else:
                if saw_repeat and gap >= repeat_gap:
                    # Released SPACE after green!
                    if release_starts_timer:
                        return "start", penalty
                    return "armed", penalty
                elif not saw_repeat and gap >= 0.05:
                    # Terminal likely has key-repeat disabled; wait cleanly for a tap
                    pass


def _wait_armed_start(styler: Styler, inspection_deadline: Optional[float], penalty: str) -> Tuple[str, str]:
    """Wait after releasing green when `release_starts_timer = false`."""
    _flush_input()
    while True:
        now = time.perf_counter()
        insp_tag = ""
        if inspection_deadline is not None:
            rem = inspection_deadline - now
            if rem <= -2.0:
                sys.stdout.write(f"\r\033[2K  {_lamp(BG_RED, '● INSPECTION DNF', styler)}\n")
                sys.stdout.flush()
                return "dnf", "DNF"
            elif rem <= 0.0:
                penalty = "+2"
                insp_tag = f"  {_lamp(BG_YELLOW, '+2', styler)}"
            else:
                insp_tag = f"  {styler.c(f'insp {rem:4.1f}s', 'warning' if rem > 3 else 'danger')}"

        line = (
            f"\r\033[2K  {_lamp(BG_GREEN, '● ARMED - GREEN', styler)} "
            f"{styler.c('Press SPACE or ENTER whenever ready to start!', 'success', bold=True)}"
            f"{insp_tag}  {styler.c('ESC exit', 'muted')}"
        )
        sys.stdout.write(line)
        sys.stdout.flush()

        key = read_key(timeout=0.04)
        if key in ("ESC", "CTRL_C"):
            sys.stdout.write("\n")
            return "cancelled", "OK"
        if key in ("SPACE", "ENTER"):
            return "start", penalty


def run_single_solve(
    styler: Styler,
    *,
    scramble: str = "",
    inspection_seconds: int = 15,
    hold_to_ready: bool = True,
    hold_seconds: float = 1.0,
    release_starts_timer: bool = True,
    decimals: int = 2,
    sound_bell: bool = False,
    solve_label: str = "",
) -> Tuple[Optional[float], str, bool]:
    """Run one live solve. Returns (time_raw_seconds, penalty, cancelled)."""
    print(f"  {styler.bullet()} {styler.c(solve_label or 'Ready', 'secondary', bold=True)}")
    if scramble:
        print(f"  {styler.c('Scramble:', 'muted')} {styler.c(scramble, 'highlight', bold=True)}")

    if inspection_seconds > 0:
        ctrl_hint = (
            f"{styler.c('[SPACE]', 'secondary')} start {inspection_seconds}s inspection / hold ~{hold_seconds:.1f}s for red→green  "
            f"{styler.c('[ENTER]', 'secondary')} instant start  "
            f"{styler.c('[ESC]', 'danger')} exit"
        )
    else:
        ctrl_hint = (
            f"{styler.c('[HOLD SPACE]', 'secondary')} ~{hold_seconds:.1f}s red→green, release to start  "
            f"{styler.c('[ENTER]', 'secondary')} instant start  "
            f"{styler.c('[ESC]', 'danger')} exit"
        )
    print(f"  {styler.c('Controls:', 'muted')} {ctrl_hint}")

    if not sys.stdin.isatty() or not sys.stdout.isatty() or not HAS_TERMIOS:
        return _fallback_line_timer(styler, decimals)

    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    penalty = "OK"
    inspection_deadline: Optional[float] = None
    in_inspection = False
    warned_8 = False
    warned_12 = False
    early_msg_until = 0.0

    try:
        tty.setcbreak(fd)
        sys.stdout.write(HIDE_CURSOR)
        _flush_input()

        while True:
            now = time.perf_counter()

            # Inspection phase rendering
            if in_inspection and inspection_deadline is not None:
                elapsed_insp = inspection_seconds - (inspection_deadline - now)
                remaining = inspection_deadline - now

                if elapsed_insp >= 8 and not warned_8 and inspection_seconds >= 10:
                    warned_8 = True
                    _ring_bell(sound_bell)
                if elapsed_insp >= 12 and not warned_12 and inspection_seconds >= 14:
                    warned_12 = True
                    _ring_bell(sound_bell)

                if remaining <= -2.0:
                    sys.stdout.write(f"\r\033[2K  {_lamp(BG_RED, '● INSPECTION DNF', styler)}  {styler.c('Exceeded +2 window.', 'danger', bold=True)}\n")
                    sys.stdout.flush()
                    return None, "DNF", False
                elif remaining <= 0.0:
                    penalty = "+2"
                    badge = _lamp(BG_YELLOW, "● +2 PENALTY!", styler)
                    sub = f"{styler.c(f'over {abs(remaining):3.1f}s', 'warning')} — hold SPACE to solve!"
                elif remaining <= 3.0:
                    badge = _lamp(BG_RED, f"● INSPECT {remaining:4.1f}s", styler)
                    sub = styler.c("Hold SPACE now (red→green)!", "danger")
                else:
                    badge = _lamp(BG_YELLOW, f"● INSPECT {remaining:4.1f}s", styler)
                    sub = styler.c("Hold SPACE (red→green), release to start  |  ESC exit", "muted")

                if now < early_msg_until:
                    sub = styler.c("Released early! Keep holding until GREEN.", "warning", bold=True)
                sys.stdout.write(f"\r\033[2K  {badge}  {sub}")
                sys.stdout.flush()

                key = read_key(timeout=0.04)
                if key in ("ESC", "CTRL_C", "q", "Q"):
                    sys.stdout.write("\n")
                    return None, "OK", True
                if key == "ENTER":
                    break
                if key == "SPACE":
                    if not hold_to_ready:
                        break
                    outcome, penalty = _hold_to_green_loop(
                        styler,
                        hold_seconds=hold_seconds,
                        release_starts_timer=release_starts_timer,
                        inspection_deadline=inspection_deadline,
                        sound_bell=sound_bell,
                    )
                    if outcome == "cancelled":
                        return None, "OK", True
                    if outcome == "dnf":
                        return None, "DNF", False
                    if outcome == "early":
                        early_msg_until = time.perf_counter() + 1.2
                        continue
                    if outcome == "armed":
                        outcome2, penalty = _wait_armed_start(styler, inspection_deadline, penalty)
                        if outcome2 == "cancelled":
                            return None, "OK", True
                        if outcome2 == "dnf":
                            return None, "DNF", False
                    break
                continue

            # Idle phase (before inspection or direct hold)
            if now < early_msg_until:
                status = styler.c("Released early! Hold SPACE until GREEN (~1s).", "warning", bold=True)
            elif inspection_seconds > 0:
                status = styler.c(f"Press SPACE for {inspection_seconds}s inspect (or hold for red→green)  |  ESC exit", "muted")
            else:
                status = styler.c("Hold SPACE (~1s red→green), release to start  |  ESC exit", "muted")

            idle_lamp = _lamp(BG_GRAY, "● 0.00", styler)
            sys.stdout.write(f"\r\033[2K  {idle_lamp}  {status}")
            sys.stdout.flush()

            key = read_key(timeout=0.05)
            if key in ("ESC", "CTRL_C", "q", "Q"):
                sys.stdout.write("\n")
                return None, "OK", True
            if key == "ENTER":
                break
            if key == "SPACE":
                if inspection_seconds > 0:
                    # Wait briefly to distinguish tap (start 15s inspection) from hold (direct red->green)
                    press_t = time.perf_counter()
                    # Enter inspection immediately on tap OR go straight to red->green on hold
                    held_check_key = read_key(timeout=0.35)
                    if held_check_key in ("ESC", "CTRL_C"):
                        sys.stdout.write("\n")
                        return None, "OK", True
                    if held_check_key == "SPACE" and hold_to_ready:
                        # User is holding SPACE -> direct red->green!
                        outcome, penalty = _hold_to_green_loop(
                            styler,
                            hold_seconds=hold_seconds,
                            release_starts_timer=release_starts_timer,
                            inspection_deadline=None,
                            sound_bell=sound_bell,
                        )
                        if outcome == "cancelled":
                            return None, "OK", True
                        if outcome == "early":
                            early_msg_until = time.perf_counter() + 1.2
                            continue
                        if outcome == "armed":
                            outcome2, penalty = _wait_armed_start(styler, None, penalty)
                            if outcome2 == "cancelled":
                                return None, "OK", True
                        break
                    else:
                        # Tapped SPACE -> start 15-second WCA inspection!
                        _ring_bell(sound_bell)
                        in_inspection = True
                        inspection_deadline = press_t + inspection_seconds
                        continue
                else:
                    if not hold_to_ready:
                        break
                    outcome, penalty = _hold_to_green_loop(
                        styler,
                        hold_seconds=hold_seconds,
                        release_starts_timer=release_starts_timer,
                        inspection_deadline=None,
                        sound_bell=sound_bell,
                    )
                    if outcome == "cancelled":
                        return None, "OK", True
                    if outcome == "early":
                        early_msg_until = time.perf_counter() + 1.2
                        continue
                    if outcome == "armed":
                        outcome2, penalty = _wait_armed_start(styler, None, penalty)
                        if outcome2 == "cancelled":
                            return None, "OK", True
                    break

        # ---- Active timing loop ----
        _flush_input()
        start = time.perf_counter()
        _ring_bell(sound_bell)
        while True:
            elapsed = time.perf_counter() - start
            disp = styler.c(format_seconds(elapsed, decimals), "highlight", bold=True)
            sys.stdout.write(
                f"\r\033[2K  {_lamp(BG_GREEN, '● SOLVING', styler)}  >>>  {disp}  <<<   "
                f"{styler.c('SPACE/ENTER stop  |  ESC cancel', 'muted')}"
            )
            sys.stdout.flush()
            key = read_key(timeout=0.025)
            if key is not None:
                if key in ("ESC", "CTRL_C"):
                    sys.stdout.write("\n")
                    return None, "OK", True
                final_time = round(time.perf_counter() - start, 3)
                break

        _ring_bell(sound_bell)
        suffix = "+" if penalty == "+2" else ""
        final_display = format_seconds(final_time + (2.0 if penalty == "+2" else 0.0), decimals) + suffix
        sys.stdout.write(
            f"\r\033[2K  {_lamp(BG_GREEN, '✔ SOLVED', styler)}  "
            f"{styler.c(final_display, 'highlight', bold=True)}\n"
        )
        sys.stdout.flush()
        return final_time, penalty, False
    finally:
        sys.stdout.write(SHOW_CURSOR)
        sys.stdout.flush()
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
