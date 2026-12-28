"""Argparse CLI and interactive hub for S4suke_timer.

copyright (C) 2026 Neal Goko/ sasukeblack
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from . import APP_NAME, AUTHOR, COPYRIGHT_NOTE, GITHUB_HANDLE, LICENSE, VERSION
from .animations import animate_cube_scramble_reveal, animate_loading
from .config import (
    DEFAULT_CONF_TEXT,
    VALID_ANIM_SPEEDS,
    VALID_ANIM_STYLES,
    VALID_EVENTS,
    Config,
)
from .scrambles import generate_scramble
from .stats import (
    effective_time,
    format_seconds,
    format_solve,
    list_ao5_windows,
    parse_time_input,
    rolling_averages,
    session_summary,
)
from .storage import Store
from .themes import ASCII_BANNERS, SHAPES, THEMES, Styler, render_banner
from .timer import run_single_solve
from .ui import interactive_action_bar, interactive_button_menu


class AppContext:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        cfg_path = Path(args.config) if args.config else None
        self.config = Config(cfg_path).load()
        self._store: Optional[Store] = None
        self.rebuild_styler()

        # Print any config validation warnings gently
        for w in self.config.warnings:
            print(self.styler.c(f"  [config warning] {w}", "warning"))

    @property
    def store(self) -> Store:
        if self._store is None:
            data_dir = Path(self.config.get("storage", "data_dir"))
            csv_path = Path(self.args.csv).expanduser() if self.args.csv else Path(self.config.get("storage", "csv_path"))
            auto_csv = bool(self.config.get("storage", "auto_export_csv"))
            default_event = (self.args.event or self.config.get("timer", "default_event")).lower()
            self._store = Store(
                data_dir=data_dir,
                csv_path=csv_path,
                auto_export_csv=auto_csv,
                default_event=default_event,
                decimals=self.decimals,
            )
        return self._store

    def rebuild_styler(self) -> None:
        theme = self.args.theme or self.config.get("appearance", "theme")
        shape = self.args.shape or self.config.get("appearance", "shape")
        self.theme_name = theme
        self.shape_name = shape
        self.ascii_style = self.config.get("appearance", "ascii_style")
        self.show_ascii = self.config.get("appearance", "show_ascii") and not self.args.no_ascii
        self.decimals = int(self.config.get("appearance", "decimal_places"))
        self.anim_enabled = bool(self.config.get("animations", "enabled")) and not self.args.no_anim
        self.anim_style = str(self.config.get("animations", "style"))
        self.anim_speed = str(self.config.get("animations", "speed"))
        self.anim_duration = float(self.config.get("animations", "duration"))
        color_enabled = self.config.get("appearance", "color_enabled") and not self.args.no_color and _supports_color()
        term_cols = shutil.get_terminal_size(fallback=(76, 24)).columns
        box_width = min(int(self.config.get("appearance", "box_width")), max(44, term_cols - 2))
        self.styler = Styler(theme, shape, color_enabled=color_enabled, width=box_width)
        if self._store is not None:
            self._store.decimals = self.decimals

    def load_anim(self, message: str, done_text: str = "Ready", duration_scale: float = 1.0) -> None:
        animate_loading(
            message,
            self.styler,
            enabled=self.anim_enabled,
            style=self.anim_style,
            speed=self.anim_speed,
            duration=self.anim_duration * duration_scale,
            done_text=done_text,
        )

    def current_event(self) -> str:
        if self.args.event:
            return self.args.event.lower()
        sess = self.store.get_session()
        return sess.get("event", self.config.get("timer", "default_event")).lower()

    def current_inspection(self) -> int:
        if self.args.inspection is not None:
            return max(0, min(60, int(self.args.inspection)))
        return int(self.config.get("timer", "inspection_seconds"))

    def current_hold_to_ready(self) -> bool:
        if getattr(self.args, "no_hold", False):
            return False
        return bool(self.config.get("timer", "hold_to_ready", True))

    def current_hold_seconds(self) -> float:
        if getattr(self.args, "hold_seconds", None) is not None:
            return max(0.2, min(5.0, float(self.args.hold_seconds)))
        return float(self.config.get("timer", "hold_seconds", 1.0))

    def current_release_starts(self) -> bool:
        return bool(self.config.get("timer", "release_starts_timer", True))

    def print_greeting(self) -> None:
        st = self.styler
        if self.show_ascii:
            print()
            for line in render_banner(self.ascii_style, st):
                print("  " + line)
        sess = self.store.active_session_name
        ev = self.current_event()
        n = len(self.store.get_solves())
        insp = self.current_inspection()
        insp_tag = f"insp:{insp}s" if insp > 0 else "insp:off"
        meta = (
            f"  {st.bullet()} {st.c(f'v{VERSION}', 'secondary', bold=True)}  "
            f"{st.c('|', 'muted')} session: {st.c(sess, 'highlight')} ({ev}, {n} solves, {insp_tag})  "
            f"{st.c('|', 'muted')} {st.c(self.theme_name, 'secondary')}/{st.c(self.shape_name, 'secondary')}"
        )
        print(meta)
        print(f"  {st.c(COPYRIGHT_NOTE, 'muted')}")
        print()


def _supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _confirm(prompt: str, auto_yes: bool = False) -> bool:
    if auto_yes:
        return True
    if not sys.stdin.isatty():
        return False
    try:
        ans = input(f"{prompt} [y/N]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return ans in ("y", "yes")


# ---- Feature handlers ----

def show_stats(ctx: AppContext, *, animate: bool = True) -> None:
    if animate:
        ctx.load_anim("Crunching session statistics", "Done", 0.7)
    st = ctx.styler
    sess_name = ctx.store.active_session_name
    sess = ctx.store.get_session()
    solves = sess["solves"]
    summary = session_summary(solves)
    d = ctx.decimals

    def fmt(val) -> str:
        return "-" if val is None else format_seconds(val, d)

    def kv(label: str, value: str, val_role: str = "highlight", bold: bool = False, extra: str = "") -> str:
        lbl = st.pad_visible(st.c(label, "secondary"), 16)
        return f"{lbl} {st.c(value, val_role, bold=bold)}{extra}"

    best_ws = summary["best_window_start"]
    best_ws_extra = f"  {st.c(f'(solves #{best_ws}-#{best_ws + 4})', 'muted')}" if best_ws else ""

    lines = [
        f"{st.c('Session:', 'muted')} {st.c(sess_name, 'highlight', bold=True)}  "
        f"{st.c('Event:', 'muted')} {st.c(sess.get('event', '3x3'), 'secondary')}  "
        f"{st.c('Solves:', 'muted')} {st.c(str(summary['count']), 'success', bold=True)}",
        f"{st.c('Penalties:', 'muted')} OK={summary['ok_count']}  +2={summary['plus2_count']}  DNF={summary['dnf_count']}",
        st.c(st.shape.h * (st.width - 4), "muted"),
        kv("Best Single:", fmt(summary["best"]), "success", bold=True),
        kv("Worst Single:", fmt(summary["worst"]), "danger"),
        kv("Session Mean:", fmt(summary["mean"]), "highlight"),
        kv("Current mo3:", fmt(summary["mo3"]), "text"),
        kv("Current ao5:", fmt(summary["ao5"]), "highlight", bold=True),
        kv("Best ao5:", fmt(summary["best_ao5"]), "success", bold=True, extra=best_ws_extra),
        kv("Current ao12:", fmt(summary["ao12"]), "highlight"),
        kv("Best ao12:", fmt(summary["best_ao12"]), "success"),
        kv("Current ao50:", fmt(summary["ao50"]), "text"),
        kv("Best ao50:", fmt(summary["best_ao50"]), "success"),
        kv("Current ao100:", fmt(summary["ao100"]), "text"),
        kv("Best ao100:", fmt(summary["best_ao100"]), "success"),
        st.c(st.shape.h * (st.width - 4), "muted"),
        f"{st.c('CSV Output:', 'muted')} {ctx.store.csv_path}",
    ]
    print(st.box(lines, title=f"{APP_NAME} Stats"))
    print()


def show_ao5_windows(ctx: AppContext, show_all: bool = False) -> None:
    ctx.load_anim("Scanning rolling ao5 windows", "Loaded", 0.6)
    st = ctx.styler
    solves = ctx.store.get_solves()
    windows = list_ao5_windows(solves)
    d = ctx.decimals

    if not windows:
        print(st.box([
            st.c(f"Need at least 5 solves to compute ao5 (currently {len(solves)}).", "warning"),
            st.c("Record more solves with `S4suke_timer -t` or `S4suke_timer -a <time>`.", "muted"),
        ], title="ao5 Windows"))
        return

    display_windows = windows if show_all else windows[-15:]
    lines: List[str] = []
    if not show_all and len(windows) > len(display_windows):
        lines.append(st.c(f"Showing latest {len(display_windows)} of {len(windows)} ao5 windows (use --all for all).", "muted"))

    for win in display_windows:
        times_str = ", ".join(format_solve(s, d) for s in win["solves"])
        avg_str = format_seconds(win["ao5"], d)
        tag = st.c(" [OW]", "warning") if win["overwritten"] else ""
        idx_tag = st.c(f"#{win['start']:>3}-#{win['end']:<3}", "secondary")
        lines.append(f"{idx_tag}  ao5={st.c(f'{avg_str:>7}', 'highlight', bold=True)}{tag}  [{times_str}]")

    lines.append(st.c(st.shape.h * (st.width - 4), "muted"))
    lines.append(st.c("Tip: Overwrite any window with `--overwrite-ao5 <start_idx>` or `last`.", "muted"))
    print(st.box(lines, title=f"ao5 Windows ({ctx.store.active_session_name})"))
    print()


def show_history(ctx: AppContext, limit: Optional[int] = 20, show_all: bool = False) -> None:
    ctx.load_anim("Loading solve history", "Done", 0.55)
    st = ctx.styler
    solves = ctx.store.get_solves()
    d = ctx.decimals

    if not solves:
        print(st.box([
            st.c("No solves recorded in this session yet.", "muted"),
            st.c("Start timing with `S4suke_timer -t` or log a time with `S4suke_timer -a 12.34`.", "muted"),
        ], title=f"History ({ctx.store.active_session_name})"))
        return

    eff = [effective_time(s) for s in solves]
    ao5s = rolling_averages(eff, 5)
    ao12s = rolling_averages(eff, 12)

    start_idx = 0
    if not show_all and limit is not None and len(solves) > limit:
        start_idx = len(solves) - limit

    lines: List[str] = [
        st.c(f"{'#':>4}  {'Time':>8}  {'ao5':>7}  {'ao12':>7}  {'Event':<8} {'Flags':<6} {'Comment'}", "secondary", bold=True),
        st.c(st.shape.h * (st.width - 4), "muted"),
    ]
    if start_idx > 0:
        lines.append(st.c(f"... {start_idx} earlier solves hidden (use --history all or --all) ...", "muted"))

    for i in range(start_idx, len(solves)):
        s = solves[i]
        t_str = format_solve(s, d)
        role = "danger" if s.get("penalty") == "DNF" else ("warning" if s.get("penalty") == "+2" else "highlight")
        ao5_str = "-" if ao5s[i] is None else format_seconds(ao5s[i], d)
        ao12_str = "-" if ao12s[i] is None else format_seconds(ao12s[i], d)
        flags = "OW" if s.get("overwritten") else ""
        if s.get("penalty") == "+2":
            flags = (flags + " +2").strip()
        elif s.get("penalty") == "DNF":
            flags = (flags + " DNF").strip()
        cmt = s.get("comment", "")
        if len(cmt) > 16:
            cmt = cmt[:13] + "..."
        lines.append(
            f"{i + 1:>4}  {st.c(f'{t_str:>8}', role)}  {ao5_str:>7}  {ao12_str:>7}  "
            f"{s.get('event', '3x3'):<8} {flags:<6} {st.c(cmt, 'muted')}"
        )

    print(st.box(lines, title=f"History: {ctx.store.active_session_name} ({len(solves)} total)"))
    print()


def show_sessions(ctx: AppContext) -> None:
    ctx.load_anim("Loading sessions", "Done", 0.5)
    st = ctx.styler
    d = ctx.decimals
    active = ctx.store.active_session_name
    lines: List[str] = [
        st.c(f"{'':2}{'Session':<18} {'Event':<9} {'Solves':>6} {'Best':>8} {'ao5':>8} {'Mean':>8}", "secondary", bold=True),
        st.c(st.shape.h * (st.width - 4), "muted"),
    ]
    for name in ctx.store.list_sessions():
        sess = ctx.store.get_session(name)
        sm = session_summary(sess["solves"])
        marker = st.c(st.shape.bullet, "success", bold=True) if name == active else " "
        best_s = "-" if sm["best"] is None else format_seconds(sm["best"], d)
        ao5_s = "-" if sm["ao5"] is None else format_seconds(sm["ao5"], d)
        mean_s = "-" if sm["mean"] is None else format_seconds(sm["mean"], d)
        name_fmt = st.c(f"{name:<18}", "highlight" if name == active else "text", bold=(name == active))
        lines.append(
            f"{marker} {name_fmt} {sess.get('event', '3x3'):<9} {sm['count']:>6} {best_s:>8} {ao5_s:>8} {mean_s:>8}"
        )
    print(st.box(lines, title="Sessions"))
    print()


def run_timer_loop(ctx: AppContext, count: Optional[int] = None) -> None:
    ctx.load_anim("Initializing live timer", "Go!", 0.7)
    st = ctx.styler
    event = ctx.current_event()
    inspection = ctx.current_inspection()
    scramble_enabled = bool(ctx.config.get("timer", "scramble_enabled"))
    show_stats_after = bool(ctx.config.get("timer", "show_stats_after_solve"))
    sound_bell = bool(ctx.config.get("timer", "sound_bell"))

    recorded = 0
    print(
        f"  {st.c('Live Timer Session:', 'secondary', bold=True)} {st.c(ctx.store.active_session_name, 'highlight')} "
        f"({event}, {inspection}s inspection, {ctx.current_hold_seconds():.1f}s red→green hold) — "
        f"press {st.c('ESC', 'danger', bold=True)} anytime to exit.\n"
    )

    while count is None or recorded < count:
        solves = ctx.store.get_solves()
        solve_num = len(solves) + 1
        scramble = generate_scramble(event) if scramble_enabled else ""
        if scramble:
            animate_cube_scramble_reveal(scramble, st, enabled=ctx.anim_enabled, speed=ctx.anim_speed)
            print()

        label = f"Solve #{solve_num}" + (f" ({recorded + 1}/{count})" if count else "")
        time_raw, penalty, cancelled = run_single_solve(
            st,
            scramble="" if (scramble and ctx.anim_enabled and sys.stdout.isatty()) else scramble,
            inspection_seconds=inspection,
            hold_to_ready=ctx.current_hold_to_ready(),
            hold_seconds=ctx.current_hold_seconds(),
            release_starts_timer=ctx.current_release_starts(),
            decimals=ctx.decimals,
            sound_bell=sound_bell,
            solve_label=label,
        )
        if cancelled:
            print(f"  {st.c('Exited timer.', 'muted')}\n")
            break

        # Post-solve highlighted button bar (ESC = save & exit)
        comment = ""
        if sys.stdin.isatty() and sys.stdout.isatty():
            action = interactive_action_bar(
                "Action:",
                [
                    ("save", "s", "Save", "success"),
                    ("plus2", "+", "+2", "warning"),
                    ("dnf", "d", "DNF", "danger"),
                    ("comment", "c", "Comment", "secondary"),
                    ("discard", "x", "Discard", "danger"),
                    ("quit", "q", "Save & Exit", "primary"),
                ],
                st,
                initial_index=0,
            )
            if action == "discard":
                print(f"  {st.c('Solve discarded.', 'warning')}\n")
                continue
            elif action == "plus2":
                penalty = "+2"
            elif action == "dnf":
                penalty = "DNF"
            elif action == "comment":
                try:
                    comment = input(f"  {st.c('Comment:', 'secondary')} ").strip()
                except (EOFError, KeyboardInterrupt):
                    comment = ""
            elif action == "quit":
                ctx.store.add_solve(time_raw=time_raw, penalty=penalty, scramble=scramble, comment=comment, event=event)
                recorded += 1
                print(f"  {st.c(f'Saved #{solve_num}! Returning to menu.', 'success')}\n")
                break

        saved = ctx.store.add_solve(time_raw=time_raw, penalty=penalty, scramble=scramble, comment=comment, event=event)
        recorded += 1
        disp = format_solve(saved, ctx.decimals)
        print(f"  {st.c('✔ Saved', 'success', bold=True)} #{solve_num}: {st.c(disp, 'highlight', bold=True)}  {st.c(f'(CSV synced)', 'muted')}")

        if show_stats_after:
            sm = session_summary(ctx.store.get_solves())
            parts = [
                f"n={sm['count']}",
                f"best={format_seconds(sm['best'], ctx.decimals)}",
            ]
            if sm["ao5"] is not None:
                parts.append(f"ao5={format_seconds(sm['ao5'], ctx.decimals)}")
            if sm["ao12"] is not None:
                parts.append(f"ao12={format_seconds(sm['ao12'], ctx.decimals)}")
            parts.append(f"mean={format_seconds(sm['mean'], ctx.decimals)}")
            print(f"  {st.c('Stats:', 'secondary')} {' | '.join(parts)}")
        print()


def handle_add_solve(ctx: AppContext, raw_time: str, comment: str = "", scramble: str = "") -> None:
    ctx.load_anim("Recording solve", "Saved", 0.35)
    time_raw, penalty = parse_time_input(raw_time)
    if ctx.args.penalty:
        penalty = ctx.args.penalty
    ev = ctx.current_event()
    if not scramble and bool(ctx.config.get("timer", "scramble_enabled")):
        scramble = generate_scramble(ev)
    solve = ctx.store.add_solve(
        time_raw=time_raw,
        penalty=penalty,
        scramble=scramble,
        comment=comment,
        event=ev,
    )
    solves = ctx.store.get_solves()
    idx = len(solves)
    sm = session_summary(solves)
    st = ctx.styler
    disp = format_solve(solve, ctx.decimals)
    print(f"  {st.c('✔ Recorded solve', 'success', bold=True)} #{idx} in '{ctx.store.active_session_name}': {st.c(disp, 'highlight', bold=True)}")
    if sm["ao5"] is not None:
        print(f"  {st.c('Current ao5:', 'secondary')} {format_seconds(sm['ao5'], ctx.decimals)}  |  {st.c('Best:', 'secondary')} {format_seconds(sm['best'], ctx.decimals)}")
    print(f"  {st.c('CSV updated:', 'muted')} {ctx.store.csv_path}\n")


def resolve_ao5_start(solves: Sequence[dict], target: str) -> int:
    if len(solves) < 5:
        raise ValueError(f"Need at least 5 solves in the active session to overwrite an ao5 (currently {len(solves)}).")
    t = (target or "last").strip().lower()
    if t in ("last", "latest", "current", ""):
        return len(solves) - 4
    start = int(t)
    if start < 1 or start + 4 > len(solves):
        raise ValueError(f"ao5 start index must be between 1 and {len(solves) - 4} (got {start}).")
    return start


def handle_overwrite_ao5(ctx: AppContext, target: str, times_csv: Optional[str] = None) -> None:
    ctx.load_anim("Opening ao5 overwrite manager", "Ready", 0.6)
    st = ctx.styler
    solves = ctx.store.get_solves()
    start_idx = resolve_ao5_start(solves, target)
    end_idx = start_idx + 4
    old_window = solves[start_idx - 1: end_idx]
    old_ao5 = session_summary(old_window)["ao5"]
    d = ctx.decimals

    print(st.box([
        f"Target window: {st.c(f'solves #{start_idx}-#{end_idx}', 'highlight', bold=True)} "
        f"in session '{ctx.store.active_session_name}'",
        f"Previous solves: {', '.join(format_solve(s, d) for s in old_window)}",
        f"Previous ao5:    {st.c(format_seconds(old_ao5, d), 'warning', bold=True)}",
    ], title="Overwrite ao5"))

    entries: List[Tuple[Optional[float], str]] = []
    if times_csv:
        parts = [p.strip() for p in times_csv.split(",") if p.strip()]
        if len(parts) != 5:
            raise ValueError(f"--times must contain exactly 5 comma-separated times (got {len(parts)}).")
        for p in parts:
            entries.append(parse_time_input(p))
    else:
        print(f"  {st.c('Enter 5 replacement solves (e.g. 8.45, 10.12+, DNF). Press Enter to keep existing solve, or type \"t\" to time live:', 'muted')}")
        for offset in range(5):
            cur = old_window[offset]
            cur_disp = format_solve(cur, d)
            slot = start_idx + offset
            while True:
                raw = input(f"  Solve #{slot} [{cur_disp}]: ").strip()
                if raw == "":
                    entries.append((cur.get("time_raw"), cur.get("penalty", "OK")))
                    break
                if raw.lower() in ("t", "time", "live"):
                    scramble = cur.get("scramble") or generate_scramble(ctx.current_event())
                    tr, pen, cancelled = run_single_solve(
                        st,
                        scramble=scramble,
                        inspection_seconds=ctx.current_inspection(),
                        hold_to_ready=ctx.current_hold_to_ready(),
                        hold_seconds=ctx.current_hold_seconds(),
                        release_starts_timer=ctx.current_release_starts(),
                        decimals=d,
                        sound_bell=bool(ctx.config.get("timer", "sound_bell")),
                        solve_label=f"Overwrite #{slot}",
                    )
                    if cancelled:
                        print(f"  {st.c('Overwrite cancelled; keeping original.', 'warning')}")
                        entries.append((cur.get("time_raw"), cur.get("penalty", "OK")))
                    else:
                        entries.append((tr, pen))
                    break
                try:
                    entries.append(parse_time_input(raw))
                    break
                except ValueError as exc:
                    print(f"  {st.c(f'Invalid time: {exc}', 'danger')}")

    updated = ctx.store.overwrite_ao5(start_idx, entries)
    new_ao5 = session_summary(updated)["ao5"]
    print(st.box([
        f"New solves: {', '.join(format_solve(s, d) for s in updated)}",
        f"Old ao5 -> New ao5: {st.c(format_seconds(old_ao5, d), 'muted')} -> {st.c(format_seconds(new_ao5, d), 'success', bold=True)}",
        f"CSV synced: {ctx.store.csv_path}",
    ], title="ao5 Overwritten"))
    print()


def handle_overwrite_solve(ctx: AppContext, index: int, new_time: Optional[str], penalty_override: Optional[str], comment: Optional[str]) -> None:
    ctx.load_anim(f"Updating solve #{index}", "Done", 0.35)
    solves = ctx.store.get_solves()
    if not (1 <= index <= len(solves)):
        raise IndexError(f"Solve index #{index} out of range (1..{len(solves)}).")
    existing = solves[index - 1]
    if new_time:
        tr, pen = parse_time_input(new_time)
    else:
        tr, pen = existing.get("time_raw"), existing.get("penalty", "OK")
    if penalty_override:
        pen = penalty_override
    old_disp = format_solve(existing, ctx.decimals)
    updated = ctx.store.overwrite_solve(index, tr, pen, comment=comment)
    new_disp = format_solve(updated, ctx.decimals)
    st = ctx.styler
    print(f"  {st.c('✔ Overwrote solve', 'success', bold=True)} #{index}: {st.c(old_disp, 'muted')} -> {st.c(new_disp, 'highlight', bold=True)}\n")


def show_config(ctx: AppContext) -> None:
    ctx.load_anim("Reading configuration file", "Loaded", 0.45)
    st = ctx.styler
    lines: List[str] = [
        f"{st.c('Config file:', 'muted')} {ctx.config.path}",
        st.c(st.shape.h * (st.width - 4), "muted"),
    ]
    for sec, opts in ctx.config.values.items():
        lines.append(st.c(f"[{sec}]", "secondary", bold=True))
        for k, v in opts.items():
            lines.append(f"  {k:<24} = {st.c(str(v), 'highlight')}")
    lines.append(st.c(st.shape.h * (st.width - 4), "muted"))
    lines.append(st.c("Edit with: S4suke_timer --config-set theme=nord shape=double", "muted"))
    lines.append(st.c("Or open:   S4suke_timer --config-edit", "muted"))
    print(st.box(lines, title="S4suke_timer.conf"))
    print()


def show_themes_and_shapes(ctx: AppContext) -> None:
    ctx.load_anim("Rendering themes and shapes", "Done", 0.5)
    st = ctx.styler
    print(st.c(f"  Available Themes ({len(THEMES)}):", "secondary", bold=True))
    for name, th in THEMES.items():
        sw = Styler(name, ctx.shape_name, color_enabled=st.color_enabled, width=st.width)
        tag = " (active)" if name == ctx.theme_name else ""
        print(
            f"    {sw.c('███', 'primary')} {sw.c('███', 'secondary')} {sw.c('███', 'highlight')}  "
            f"{sw.c(f'{name:<12}', 'primary', bold=True)}{sw.c(tag, 'success')} {st.c(th.description, 'muted')}"
        )
    print()
    print(st.c(f"  Available Border Shapes ({len(SHAPES)}):", "secondary", bold=True))
    for name, sh in SHAPES.items():
        sample = f"{sh.tl}{sh.h * 5}{sh.tr} {sh.bullet} {sh.bl}{sh.h * 5}{sh.br}"
        tag = " (active)" if name == ctx.shape_name else ""
        print(f"    {st.c(sample, 'primary')}  {st.c(f'{name:<10}', 'highlight', bold=True)}{st.c(tag, 'success')} {st.c(sh.description, 'muted')}")
    print()
    print(st.c(f"  ASCII Banner Styles:", "secondary", bold=True), ", ".join(ASCII_BANNERS.keys()))
    print(st.c(f"  Animation Styles:   ", "secondary", bold=True), ", ".join(VALID_ANIM_STYLES))
    print(st.c(f"  Animation Speeds:   ", "secondary", bold=True), ", ".join(VALID_ANIM_SPEEDS))
    print()


def edit_config_in_editor(ctx: AppContext) -> int:
    ctx.config.ensure_exists()
    editor = os.environ.get("EDITOR") or os.environ.get("VISUAL")
    if not editor:
        for candidate in ("nano", "vim", "vi"):
            if shutil.which(candidate):
                editor = candidate
                break
    if not editor:
        print(ctx.styler.c(f"No editor found. Edit manually: {ctx.config.path}", "warning"))
        return 1
    ctx.load_anim(f"Opening {ctx.config.path.name} in {editor}", "Editing", 0.4)
    res = subprocess.call([editor, str(ctx.config.path)])
    ctx.config = Config(ctx.config.path).load()
    ctx.rebuild_styler()
    return res


def interactive_config_menu(ctx: AppContext) -> None:
    while True:
        st = ctx.styler
        choice = interactive_button_menu(
            "Config (.conf)",
            [
                ("theme", "1", "Change Theme"),
                ("shape", "2", "Change Shape"),
                ("ascii", "3", "ASCII Banner"),
                ("anim", "4", "Animation Style"),
                ("hold", "5", "Timer & Hold"),
                ("set", "6", "Set key=value"),
                ("preview", "7", "Preview Styles"),
                ("edit", "8", "Open in Editor"),
                ("show", "s", "Show Full .conf"),
                ("reset", "r", "Reset Defaults"),
                ("back", "b", "Back"),
            ],
            st,
            header_lines=[
                f"{st.c('File:', 'muted')} {ctx.config.path}",
                f"{st.c('Theme:', 'secondary')} {st.c(ctx.theme_name, 'highlight')}  "
                f"{st.c('Shape:', 'secondary')} {st.c(ctx.shape_name, 'highlight')}  "
                f"{st.c('ASCII:', 'secondary')} {st.c(ctx.ascii_style, 'highlight')}  "
                f"{st.c('Insp:', 'secondary')} {st.c(f'{ctx.current_inspection()}s', 'highlight')}",
            ],
            columns=2,
            hint="Arrows/Tab move  Enter select  Hotkeys work  ESC back",
        )
        if choice in (None, "back"):
            return
        try:
            if choice == "theme":
                picked = interactive_button_menu(
                    "Select Theme",
                    [(name, str((i + 1) % 10), name) for i, name in enumerate(THEMES.keys())],
                    st,
                    columns=2,
                    hint="Arrows/Tab move  Enter apply  ESC back",
                )
                if picked:
                    _apply_config_set(ctx, f"theme={picked}")
            elif choice == "shape":
                picked = interactive_button_menu(
                    "Select Border Shape",
                    [(name, str(i + 1), name) for i, name in enumerate(SHAPES.keys())],
                    st,
                    columns=2,
                    hint="Arrows/Tab move  Enter apply  ESC back",
                )
                if picked:
                    _apply_config_set(ctx, f"shape={picked}")
            elif choice == "ascii":
                picked = interactive_button_menu(
                    "Select ASCII Banner",
                    [(name, str(i + 1), name) for i, name in enumerate(ASCII_BANNERS.keys())],
                    st,
                    columns=2,
                    hint="Arrows/Tab move  Enter apply  ESC back",
                )
                if picked:
                    _apply_config_set(ctx, f"ascii_style={picked}")
            elif choice == "anim":
                opts = [(name, str(i + 1), name) for i, name in enumerate(VALID_ANIM_STYLES)] + [("off", "0", "Disable")]
                picked = interactive_button_menu(
                    "Animation Style",
                    opts,
                    st,
                    columns=2,
                    hint="Arrows/Tab move  Enter apply  ESC back",
                )
                if picked == "off":
                    _apply_config_set(ctx, "animations.enabled=false")
                elif picked:
                    _apply_config_set(ctx, "animations.enabled=true")
                    _apply_config_set(ctx, f"animation_style={picked}")
            elif choice == "hold":
                insp = input(f"  Inspection seconds [{ctx.current_inspection()}]: ").strip()
                if insp:
                    _apply_config_set(ctx, f"inspection_seconds={insp}")
                hs = input(f"  Red→Green hold seconds [{ctx.current_hold_seconds()}]: ").strip()
                if hs:
                    _apply_config_set(ctx, f"hold_seconds={hs}")
                rel = input(f"  Release starts timer immediately? (true/false) [{ctx.current_release_starts()}]: ").strip()
                if rel:
                    _apply_config_set(ctx, f"release_starts_timer={rel}")
            elif choice == "set":
                pair = input("  Enter key=value: ").strip()
                if pair:
                    _apply_config_set(ctx, pair)
            elif choice == "preview":
                show_themes_and_shapes(ctx)
            elif choice == "edit":
                edit_config_in_editor(ctx)
            elif choice == "show":
                show_config(ctx)
            elif choice == "reset":
                if _confirm("  Reset .conf to defaults?", ctx.args.yes):
                    ctx.config.reset()
                    ctx.rebuild_styler()
                    print(f"  {ctx.styler.c('✔ Config reset to defaults.', 'success')}\n")
        except (ValueError, KeyError) as exc:
            print(f"  {ctx.styler.c(f'Error: {exc}', 'danger')}\n")


def _apply_config_set(ctx: AppContext, pair: str) -> None:
    if "=" not in pair:
        raise ValueError(f"Expected KEY=VALUE format, got '{pair}'.")
    key, val = pair.split("=", 1)
    sec, field, parsed = ctx.config.set_pair(key, val)
    ctx.config.save()
    ctx.rebuild_styler()
    print(f"  {ctx.styler.c('✔ Updated', 'success', bold=True)} [{sec}] {field} = {ctx.styler.c(str(parsed), 'highlight')}")


def interactive_session_menu(ctx: AppContext) -> None:
    while True:
        st = ctx.styler
        show_sessions(ctx)
        ch = interactive_button_menu(
            "Session Manager",
            [
                ("switch", "s", "Switch Session"),
                ("new", "n", "New Session"),
                ("rename", "r", "Rename"),
                ("delete", "d", "Delete Session"),
                ("clear", "c", "Clear Solves"),
                ("back", "b", "Back"),
            ],
            st,
            columns=2,
            hint="Arrows/Tab move  Enter select  Hotkeys work  ESC back",
        )
        if ch in (None, "back"):
            return
        try:
            if ch == "switch":
                names = ctx.store.list_sessions()
                picked = interactive_button_menu(
                    "Switch Session",
                    [(nm, str(i + 1) if i < 9 else "", nm) for i, nm in enumerate(names)],
                    st,
                    columns=2,
                    hint="Arrows/Tab move  Enter switch  ESC back",
                )
                if picked:
                    ctx.store.switch_session(picked)
                    ctx.load_anim(f"Switching to {picked}", "Active", 0.45)
            elif ch == "new":
                name = input("  New session name: ").strip()
                ev = input(f"  Event [{ctx.config.get('timer', 'default_event')}]: ").strip() or None
                if name:
                    ctx.store.create_session(name, event=ev, switch=True)
                    ctx.load_anim(f"Creating session {name}", "Created", 0.45)
            elif ch == "rename":
                old = input("  Rename which session: ").strip()
                new = input("  New name: ").strip()
                if old and new:
                    ctx.store.rename_session(old, new)
                    print(f"  {st.c('✔ Renamed.', 'success')}")
            elif ch == "delete":
                name = input("  Delete which session: ").strip()
                if name and _confirm(f"  Delete session '{name}'?", ctx.args.yes):
                    ctx.store.delete_session(name)
                    print(f"  {st.c('✔ Deleted.', 'success')}")
            elif ch == "clear":
                if _confirm(f"  Clear all solves in '{ctx.store.active_session_name}'?", ctx.args.yes):
                    removed = ctx.store.clear_session()
                    print(f"  {st.c(f'✔ Cleared {removed} solves.', 'success')}")
        except (KeyError, ValueError) as exc:
            print(f"  {st.c(str(exc), 'danger')}")


def run_interactive_hub(ctx: AppContext) -> int:
    ctx.load_anim(f"Booting {APP_NAME}", "Welcome!", 0.7)
    last_choice_idx = 0
    menu_options = [
        ("timer", "t", "Start Timer"),
        ("add", "a", "Add Solve"),
        ("overwrite_ao5", "o", "Overwrite ao5"),
        ("edit", "e", "Edit Solve"),
        ("sessions", "s", "Sessions"),
        ("stats", "v", "Stats & ao5"),
        ("history", "h", "Solve History"),
        ("scrambles", "g", "Scrambles"),
        ("export", "x", "Export CSV"),
        ("config", "c", "Config (.conf)"),
        ("quit", "q", "Quit"),
    ]
    while True:
        st = ctx.styler
        sm = session_summary(ctx.store.get_solves())
        ao5_str = "-" if sm["ao5"] is None else format_seconds(sm["ao5"], ctx.decimals)
        best_str = "-" if sm["best"] is None else format_seconds(sm["best"], ctx.decimals)
        insp = ctx.current_inspection()
        header = [
            f"{st.c('Session:', 'muted')} {st.c(ctx.store.active_session_name, 'highlight', bold=True)}  "
            f"Solves: {st.c(str(sm['count']), 'success')}  Best: {best_str}  ao5: {ao5_str}  "
            f"Insp: {insp}s",
        ]
        choice = interactive_button_menu(
            f"{APP_NAME} Hub",
            menu_options,
            st,
            header_lines=header,
            columns=2,
            hint="Arrows/Tab move  Enter select  Hotkeys work  ESC exit",
            initial_index=last_choice_idx,
        )
        if choice is None or choice == "quit":
            print(f"  {st.c('Goodbye! Happy cubing!', 'secondary')}\n")
            return 0

        for i, (kid, _, _) in enumerate(menu_options):
            if kid == choice:
                last_choice_idx = i
                break

        try:
            if choice == "timer":
                run_timer_loop(ctx)
            elif choice == "add":
                raw = input(f"  {st.c('Time (e.g. 12.34, 10.5+, DNF):', 'secondary')} ").strip()
                if raw:
                    cmt = input(f"  {st.c('Comment (optional):', 'muted')} ").strip()
                    handle_add_solve(ctx, raw, comment=cmt)
            elif choice == "overwrite_ao5":
                show_ao5_windows(ctx, show_all=False)
                if len(ctx.store.get_solves()) >= 5:
                    target = input(f"  {st.c('ao5 start index (or Enter for last):', 'secondary')} ").strip() or "last"
                    handle_overwrite_ao5(ctx, target)
            elif choice == "edit":
                show_history(ctx, limit=15)
                if ctx.store.get_solves():
                    idx_s = input(f"  {st.c('Solve # to overwrite:', 'secondary')} ").strip()
                    if idx_s:
                        idx = int(idx_s)
                        new_t = input(f"  {st.c('New time (e.g. 9.87, 11.2+, DNF):', 'secondary')} ").strip() or None
                        cmt = input(f"  {st.c('Comment (Enter to keep):', 'muted')} ")
                        handle_overwrite_solve(ctx, idx, new_t, None, cmt if cmt != "" else None)
            elif choice == "sessions":
                interactive_session_menu(ctx)
            elif choice == "stats":
                show_stats(ctx)
                show_ao5_windows(ctx, show_all=False)
            elif choice == "history":
                show_history(ctx, limit=25)
            elif choice == "scrambles":
                cnt_s = input(f"  {st.c('How many scrambles [5]:', 'secondary')} ").strip()
                cnt = int(cnt_s) if cnt_s else 5
                ctx.load_anim(f"Generating {cnt} {ctx.current_event()} scrambles", "Done", 0.45)
                for i in range(1, cnt + 1):
                    print(f"  {st.c(f'{i:>2}.', 'secondary')} {st.c(generate_scramble(ctx.current_event()), 'highlight')}")
                print()
            elif choice == "export":
                dest_s = input(f"  {st.c(f'CSV path [{ctx.store.csv_path}]:', 'secondary')} ").strip()
                dest = Path(dest_s).expanduser() if dest_s else ctx.store.csv_path
                ctx.load_anim("Exporting solves to CSV", "Exported", 0.55)
                out = ctx.store.export_csv(dest)
                print(f"  {st.c('✔ Exported CSV with copyright header to:', 'success')} {out}\n")
            elif choice == "config":
                interactive_config_menu(ctx)
        except (ValueError, KeyError, IndexError, FileNotFoundError) as exc:
            print(f"  {st.c(f'Error: {exc}', 'danger')}\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=APP_NAME,
        description=(
            f"{APP_NAME} - CLI speedcubing timer with unlimited solves, ao5 overwriting, "
            f"sessions, CSV export, loading animations, and Linux .conf theming."
        ),
        epilog=f"{COPYRIGHT_NOTE} | {LICENSE} | @{GITHUB_HANDLE}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    timer_grp = parser.add_argument_group("Timer & Solves")
    timer_grp.add_argument("-t", "--time", action="store_true", help="Start live interactive timer")
    timer_grp.add_argument("-n", "--count", type=int, default=None, help="Number of live solves to record (default: unlimited)")
    timer_grp.add_argument("-a", "--add", metavar="TIME", help="Manually log a solve (e.g. 12.34, 10.5+, 1:02.45, DNF)")
    timer_grp.add_argument("-c", "--comment", default="", help="Optional comment for --add or --overwrite-solve")
    timer_grp.add_argument("--scramble-used", default="", help="Optional scramble string when using --add")
    timer_grp.add_argument("-e", "--event", choices=VALID_EVENTS, help="Cube event (default from .conf)")
    timer_grp.add_argument("-i", "--inspection", type=int, default=None, help="Override WCA inspection seconds (default: 15, 0 to disable)")
    timer_grp.add_argument("--hold-seconds", type=float, default=None, help="Override red→green SPACE hold duration in seconds (default: 1.0)")
    timer_grp.add_argument("--no-hold", action="store_true", help="Disable red→green hold-to-start for this run")
    timer_grp.add_argument("--scramble", nargs="?", const=1, type=int, metavar="COUNT", help="Generate 1 or COUNT scrambles")

    edit_grp = parser.add_argument_group("ao5 Overwriting & Solve Editing")
    edit_grp.add_argument(
        "--overwrite-ao5",
        nargs="?",
        const="last",
        metavar="TARGET",
        help="Overwrite an ao5 window ('last' or 1-based start solve index)",
    )
    edit_grp.add_argument(
        "--times",
        metavar="T1,T2,T3,T4,T5",
        help="Comma-separated 5 replacement times for --overwrite-ao5",
    )
    edit_grp.add_argument("--overwrite-solve", type=int, metavar="INDEX", help="Overwrite a single solve by 1-based session index")
    edit_grp.add_argument("--new-time", metavar="TIME", help="Replacement time for --overwrite-solve")
    edit_grp.add_argument("--penalty", choices=["OK", "+2", "DNF"], help="Set penalty (OK/+2/DNF) on last solve or --overwrite-solve INDEX")
    edit_grp.add_argument("--delete-solve", type=int, metavar="INDEX", help="Delete solve #INDEX from active session")
    edit_grp.add_argument("--ao5", "--ao5-list", dest="ao5_list", action="store_true", help="List rolling ao5 windows")

    sess_grp = parser.add_argument_group("Sessions")
    sess_grp.add_argument("-s", "--session", metavar="NAME", help="Switch to session NAME (creates if missing with --add/--time)")
    sess_grp.add_argument("--new-session", metavar="NAME", help="Create and switch to a new session")
    sess_grp.add_argument("--sessions", action="store_true", help="List all sessions and summary stats")
    sess_grp.add_argument("--rename-session", nargs=2, metavar=("OLD", "NEW"), help="Rename an existing session")
    sess_grp.add_argument("--delete-session", metavar="NAME", help="Delete a session")
    sess_grp.add_argument("--clear-session", action="store_true", help="Clear all solves in active session")

    stats_grp = parser.add_argument_group("Stats & History")
    stats_grp.add_argument("--stats", action="store_true", help="Display detailed statistics for active session")
    stats_grp.add_argument("--history", nargs="?", const="20", metavar="LIMIT", help="Show solve history (number or 'all')")
    stats_grp.add_argument("--all", action="store_true", help="Show all solves/windows without truncation")

    csv_grp = parser.add_argument_group("CSV Export / Import")
    csv_grp.add_argument("--export", nargs="?", const="__DEFAULT__", metavar="PATH", help="Export solves to CSV with copyright note")
    csv_grp.add_argument("--import-csv", metavar="PATH", help="Import solves from a CSV file")
    csv_grp.add_argument("--csv", metavar="PATH", help="Override CSV file path for this run")

    cfg_grp = parser.add_argument_group("Config (.conf) & Customization")
    cfg_grp.add_argument("--config", metavar="PATH", help="Use custom .conf file path")
    cfg_grp.add_argument("--config-show", action="store_true", help="Show current .conf settings and path")
    cfg_grp.add_argument("--config-set", action="append", metavar="KEY=VALUE", help="Update a setting in .conf (repeatable)")
    cfg_grp.add_argument("--config-edit", action="store_true", help="Open .conf file in your terminal editor")
    cfg_grp.add_argument("--config-reset", action="store_true", help="Reset .conf file to defaults")
    cfg_grp.add_argument("--theme", choices=list(THEMES.keys()), help="Temporarily override theme")
    cfg_grp.add_argument("--shape", choices=list(SHAPES.keys()), help="Temporarily override border shape")
    cfg_grp.add_argument("--list-themes", action="store_true", help="List and preview all themes, shapes, and styles")

    misc_grp = parser.add_argument_group("General")
    misc_grp.add_argument("--no-anim", action="store_true", help="Disable loading animations")
    misc_grp.add_argument("--no-ascii", action="store_true", help="Hide ASCII greeting banner")
    misc_grp.add_argument("--no-color", action="store_true", help="Disable ANSI colors")
    misc_grp.add_argument("-y", "--yes", action="store_true", help="Skip confirmation prompts")
    misc_grp.add_argument("-v", "--version", action="store_true", help="Show version and copyright notice")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.version:
        print(f"{APP_NAME} v{VERSION}")
        print(f"Made by {AUTHOR} (@{GITHUB_HANDLE}) | {LICENSE}")
        print(COPYRIGHT_NOTE)
        return 0

    ctx = AppContext(args)

    try:
        # Handle config mutations early so subsequent output uses new settings
        if args.config_reset:
            if _confirm(f"Reset {ctx.config.path} to defaults?", args.yes or True):
                ctx.config.reset()
                ctx.rebuild_styler()
                print(f"  {ctx.styler.c('✔ Reset config to defaults:', 'success')} {ctx.config.path}")

        if args.config_set:
            for pair in args.config_set:
                _apply_config_set(ctx, pair)

        if args.config_edit:
            return edit_config_in_editor(ctx)

        # Print greeting banner for all normal command modes
        ctx.print_greeting()

        acted = bool(
            args.config_reset
            or args.config_set
        )

        # Session setup / switching
        if args.new_session:
            ctx.load_anim(f"Creating session '{args.new_session}'", "Created", 0.45)
            ctx.store.create_session(args.new_session, event=args.event, switch=True)
            print(f"  {ctx.styler.c('✔ Active session:', 'success')} {ctx.store.active_session_name}\n")
            acted = True

        if args.session:
            create_ok = bool(args.add or args.time or args.import_csv)
            if args.session not in ctx.store.list_sessions() and not create_ok:
                ctx.store.switch_session(args.session, create_if_missing=False)
            else:
                ctx.store.switch_session(args.session, create_if_missing=create_ok, event=args.event)
            if not (args.add or args.time):
                ctx.load_anim(f"Switched to session '{ctx.store.active_session_name}'", "Active", 0.35)
                acted = True

        if args.rename_session:
            old, new = args.rename_session
            ctx.store.rename_session(old, new)
            print(f"  {ctx.styler.c('✔ Renamed session:', 'success')} {old} -> {new}\n")
            acted = True

        if args.delete_session:
            if _confirm(f"  Delete session '{args.delete_session}'?", args.yes):
                ctx.store.delete_session(args.delete_session)
                print(f"  {ctx.styler.c('✔ Deleted session:', 'success')} {args.delete_session}\n")
            acted = True

        if args.clear_session:
            if _confirm(f"  Clear all solves in '{ctx.store.active_session_name}'?", args.yes):
                removed = ctx.store.clear_session()
                print(f"  {ctx.styler.c(f'✔ Cleared {removed} solves.', 'success')}\n")
            acted = True

        if args.list_themes:
            show_themes_and_shapes(ctx)
            acted = True

        if args.config_show:
            show_config(ctx)
            acted = True

        if args.import_csv:
            ctx.load_anim(f"Importing CSV {args.import_csv}", "Imported", 0.55)
            n = ctx.store.import_csv(Path(args.import_csv), default_session=args.session)
            print(f"  {ctx.styler.c(f'✔ Imported {n} solves from {args.import_csv}', 'success')}\n")
            acted = True

        if args.add:
            handle_add_solve(ctx, args.add, comment=args.comment, scramble=args.scramble_used)
            acted = True

        if args.overwrite_ao5 is not None:
            handle_overwrite_ao5(ctx, args.overwrite_ao5, times_csv=args.times)
            acted = True

        if args.overwrite_solve is not None:
            cmt = args.comment if args.comment else None
            handle_overwrite_solve(ctx, args.overwrite_solve, args.new_time, args.penalty, cmt)
            acted = True
        elif args.penalty and not args.add:
            updated = ctx.store.set_penalty(args.penalty)
            idx = len(ctx.store.get_solves())
            print(f"  {ctx.styler.c('✔ Updated penalty on solve', 'success')} #{idx}: {format_solve(updated, ctx.decimals)}\n")
            acted = True

        if args.delete_solve is not None:
            removed = ctx.store.delete_solve(args.delete_solve)
            print(f"  {ctx.styler.c('✔ Deleted solve', 'success')} #{args.delete_solve} ({format_solve(removed, ctx.decimals)})\n")
            acted = True

        if args.scramble is not None:
            ev = ctx.current_event()
            cnt = max(1, int(args.scramble))
            ctx.load_anim(f"Generating {cnt} {ev} scramble(s)", "Done", 0.45)
            for i in range(1, cnt + 1):
                scr = generate_scramble(ev)
                prefix = f"{i:>2}. " if cnt > 1 else ""
                print(f"  {ctx.styler.c(prefix, 'secondary')}{ctx.styler.c(scr, 'highlight', bold=True)}")
            print()
            acted = True

        if args.sessions:
            show_sessions(ctx)
            acted = True

        if args.stats:
            show_stats(ctx)
            acted = True

        if args.ao5_list:
            show_ao5_windows(ctx, show_all=args.all)
            acted = True

        if args.history is not None:
            if args.all or str(args.history).lower() == "all":
                show_history(ctx, limit=None, show_all=True)
            else:
                show_history(ctx, limit=int(args.history), show_all=False)
            acted = True

        if args.export is not None:
            dest = ctx.store.csv_path if args.export == "__DEFAULT__" else Path(args.export).expanduser()
            ctx.load_anim("Exporting CSV output", "Saved", 0.55)
            out = ctx.store.export_csv(dest)
            print(f"  {ctx.styler.c('✔ CSV exported to:', 'success', bold=True)} {out}")
            print(f"  {ctx.styler.c(f'Header note: # {COPYRIGHT_NOTE}', 'muted')}\n")
            acted = True

        if args.time:
            run_timer_loop(ctx, count=args.count)
            acted = True

        if not acted:
            return run_interactive_hub(ctx)

        return 0
    except (ValueError, KeyError, IndexError, FileNotFoundError) as exc:
        print(ctx.styler.c(f"  Error: {exc}", "danger", bold=True), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print(f"\n  {ctx.styler.c('Interrupted.', 'muted')}")
        return 130
