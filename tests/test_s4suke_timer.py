"""Automated test suite for S4suke_timer."""

from __future__ import annotations

import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from s4suke_timer import COPYRIGHT_NOTE
from s4suke_timer.config import Config
from s4suke_timer.scrambles import generate_scramble
from s4suke_timer.stats import (
    format_seconds,
    format_solve,
    list_ao5_windows,
    parse_time_input,
    session_summary,
    trimmed_average,
)
from s4suke_timer.storage import Store

BIN = ROOT / "S4suke_timer"


class TestStatsAndParsing(unittest.TestCase):
    def test_parse_time_inputs(self):
        self.assertEqual(parse_time_input("12.34"), (12.34, "OK"))
        self.assertEqual(parse_time_input("10.5+"), (10.5, "+2"))
        self.assertEqual(parse_time_input("10.5+2"), (10.5, "+2"))
        self.assertEqual(parse_time_input("1:05.23"), (65.23, "OK"))
        self.assertEqual(parse_time_input("1:05.23+"), (65.23, "+2"))
        self.assertEqual(parse_time_input("DNF"), (None, "DNF"))
        self.assertEqual(parse_time_input("dnf(11.12)"), (11.12, "DNF"))

    def test_format_seconds_and_solve(self):
        self.assertEqual(format_seconds(9.876, 2), "9.88")
        self.assertEqual(format_seconds(65.23, 2), "1:05.23")
        self.assertEqual(format_seconds(math.inf, 2), "DNF")
        self.assertEqual(format_solve({"time_raw": 10.0, "penalty": "+2"}, 2), "12.00+")
        self.assertEqual(format_solve({"time_raw": 10.0, "penalty": "DNF"}, 2), "DNF")

    def test_wca_ao5_rules(self):
        # 5 normal solves: drop 8 and 14, avg(10, 11, 12) = 11
        self.assertAlmostEqual(trimmed_average([8.0, 10.0, 11.0, 12.0, 14.0]), 11.0)
        # 1 DNF counts as worst: drop 8 and DNF, avg(10, 11, 12) = 11
        self.assertAlmostEqual(trimmed_average([8.0, 10.0, 11.0, 12.0, math.inf]), 11.0)
        # 2 DNFs => ao5 is DNF
        self.assertTrue(math.isinf(trimmed_average([8.0, 10.0, 11.0, math.inf, math.inf])))


class TestScrambles(unittest.TestCase):
    def test_no_consecutive_duplicate_faces(self):
        for ev in ("2x2", "3x3", "4x4", "5x5", "pyraminx", "skewb"):
            scr = generate_scramble(ev, seed=42)
            tokens = scr.split()
            self.assertGreater(len(tokens), 5)
            prev_base = ""
            for tok in tokens:
                base = tok.rstrip("'2")
                self.assertNotEqual(base, prev_base, f"Duplicate face in {ev}: {scr}")
                prev_base = base


class TestStorageAndOverwrite(unittest.TestCase):
    def test_unlimited_solves_and_csv_copyright(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            csv_path = t / "solves.csv"
            store = Store(t / "data", csv_path, auto_export_csv=False)
            for i in range(1200):
                store.add_solve(10.0 + (i % 50) * 0.1, "OK", sync_csv=False)
            store.save(sync_csv=True)
            sm = session_summary(store.get_solves())
            self.assertEqual(sm["count"], 1200)
            self.assertIsNotNone(sm["ao100"])
            text = csv_path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith(f"# {COPYRIGHT_NOTE}\n"))
            self.assertEqual(len(text.strip().splitlines()), 1202)  # copyright + header + 1200

            # Import into a fresh store
            store2 = Store(t / "data2", t / "out2.csv", auto_export_csv=False)
            imported = store2.import_csv(csv_path)
            self.assertEqual(imported, 1200)

    def test_overwrite_ao5_and_sessions(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            csv_path = t / "solves.csv"
            store = Store(t / "data", csv_path, auto_export_csv=True)
            for val in (15.0, 14.0, 13.0, 12.0, 11.0, 20.0):
                store.add_solve(val, "OK")
            old_windows = list_ao5_windows(store.get_solves())
            self.assertEqual(len(old_windows), 2)
            self.assertAlmostEqual(old_windows[0]["ao5"], 13.0)

            store.overwrite_ao5(1, [(8.0, "OK"), (9.0, "OK"), (10.0, "OK"), (11.0, "OK"), (12.0, "OK")])
            new_windows = list_ao5_windows(store.get_solves())
            self.assertAlmostEqual(new_windows[0]["ao5"], 10.0)
            self.assertTrue(new_windows[0]["overwritten"])

            # Verify CSV reflects overwritten flag and copyright
            lines = csv_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(lines[0], f"# {COPYRIGHT_NOTE}")
            self.assertIn(",yes,", lines[2])

            # Session CRUD
            store.create_session("OH", event="3x3", switch=True)
            self.assertEqual(store.active_session_name, "OH")
            store.rename_session("OH", "OneHanded")
            self.assertEqual(store.active_session_name, "OneHanded")
            store.delete_session("OneHanded")
            self.assertEqual(store.active_session_name, "default")


class TestCLI(unittest.TestCase):
    def _run(self, *args: str, env_extra: dict | None = None) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["NO_COLOR"] = "1"
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [str(BIN), *args],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            cfg = t / "test.conf"
            csv_file = t / "solves.csv"
            data_dir = t / "data"

            # Version check includes exact copyright note
            ver = self._run("--version")
            self.assertEqual(ver.returncode, 0, ver.stderr)
            self.assertIn(COPYRIGHT_NOTE, ver.stdout)

            # Configure via --config-set
            r = self._run(
                "--config", str(cfg),
                "--config-set", "theme=matrix",
                "--config-set", "shape=double",
                "--config-set", f"data_dir={data_dir}",
                "--config-set", f"csv_path={csv_file}",
                "--config-set", "animations.enabled=false",
                "--no-anim",
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            loaded = Config(cfg).load()
            self.assertEqual(loaded.get("appearance", "theme"), "matrix")
            self.assertEqual(loaded.get("appearance", "shape"), "double")

            # Add 6 solves
            for val in ("12.00", "11.50", "13.25+", "10.90", "DNF", "11.80"):
                add_r = self._run("--config", str(cfg), "--add", val, "--no-anim")
                self.assertEqual(add_r.returncode, 0, add_r.stderr)

            # ASCII greeting should show the default S4suke_timer cube banner (no chidori)
            self.assertIn("T I M E R", add_r.stdout)
            self.assertNotIn("*(O)*", add_r.stdout)
            self.assertEqual(loaded.get("appearance", "ascii_style"), "cube")
            self.assertEqual(loaded.get("timer", "inspection_seconds"), 15)
            self.assertAlmostEqual(loaded.get("timer", "hold_seconds"), 1.0)
            self.assertTrue(loaded.get("timer", "hold_to_ready"))

            # Verify .conf header includes S4suke_timer ASCII art
            conf_text = cfg.read_text(encoding="utf-8")
            self.assertIn("~ T I M E R ~", conf_text)
            self.assertIn("| R | W |", conf_text)

            # Stats & ao5 list
            st_r = self._run("--config", str(cfg), "--stats", "--ao5", "--no-anim")
            self.assertEqual(st_r.returncode, 0, st_r.stderr)
            self.assertIn("Current ao5:", st_r.stdout)
            self.assertIn("#  2-#6", st_r.stdout)

            # Overwrite last ao5
            ow_r = self._run(
                "--config", str(cfg),
                "--overwrite-ao5", "last",
                "--times", "9.00,9.50,10.00,10.50,11.00",
                "--no-anim",
            )
            self.assertEqual(ow_r.returncode, 0, ow_r.stderr)
            self.assertIn("10.00", ow_r.stdout)

            # Export CSV & verify exact copyright header
            export_path = t / "exported.csv"
            ex_r = self._run("--config", str(cfg), "--export", str(export_path), "--no-anim")
            self.assertEqual(ex_r.returncode, 0, ex_r.stderr)
            content = export_path.read_text(encoding="utf-8")
            self.assertTrue(content.startswith(f"# {COPYRIGHT_NOTE}\n"))

            # Themes & shapes preview
            th_r = self._run("--config", str(cfg), "--list-themes", "--no-anim")
            self.assertEqual(th_r.returncode, 0, th_r.stderr)
            self.assertIn("cyberpunk", th_r.stdout)
            self.assertIn("rounded", th_r.stdout)

            # Check invalid --times length fails cleanly
            bad_r = self._run(
                "--config", str(cfg),
                "--overwrite-ao5", "last",
                "--times", "9.00,10.00",
                "--no-anim",
            )
            self.assertNotEqual(bad_r.returncode, 0)
            self.assertIn("exactly 5", bad_r.stderr)


class TestUIAndBanner(unittest.TestCase):
    def test_banner_and_button_highlight(self):
        from s4suke_timer.themes import ASCII_BANNERS, Styler, render_banner
        from s4suke_timer.ui import render_button

        self.assertNotIn("chidori", ASCII_BANNERS)
        st_color = Styler("cyberpunk", "rounded", color_enabled=True, width=68)
        banner = render_banner("cube", st_color)
        self.assertGreaterEqual(len(banner), 6)
        joined = "\n".join(banner)
        self.assertIn("T I M E R", joined)
        self.assertIn("\033[", joined)

        active_btn = render_button("Start Timer", st_color, active=True, hotkey="t")
        idle_btn = render_button("Start Timer", st_color, active=False, hotkey="t")
        self.assertIn("\033[7m", active_btn)  # reverse-video highlight
        self.assertNotIn("\033[7m", idle_btn)

        st_plain = Styler("mono", "ascii", color_enabled=False, width=68)
        self.assertIn(">>", render_button("Start", st_plain, active=True, hotkey="t"))

        # Verify README.md contains the S4suke_timer ASCII art
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("~ T I M E R ~", readme)
        self.assertIn("| R | W |", readme)

    def test_read_key_bare_esc_vs_arrow(self):
        import io
        import unittest.mock as mock
        from s4suke_timer import ui

        with mock.patch.object(ui, "HAS_TERMIOS", True), \
             mock.patch.object(ui.sys, "stdin", mock.Mock(isatty=lambda: True, fileno=lambda: 0)):
            # Bare ESC followed by timeout
            with mock.patch("os.read", return_value=b"\x1b"), \
                 mock.patch.object(ui, "_read_char_timeout", return_value=None):
                self.assertEqual(ui.read_key(), "ESC")

            # Arrow UP sequence: ESC [ A
            seq = iter(["[", "A"])
            with mock.patch("os.read", return_value=b"\x1b"), \
                 mock.patch.object(ui, "_read_char_timeout", side_effect=lambda fd, t: next(seq, None)):
                self.assertEqual(ui.read_key(), "UP")

            # SPACE key
            with mock.patch("os.read", return_value=b" "):
                self.assertEqual(ui.read_key(), "SPACE")


if __name__ == "__main__":
    unittest.main()
