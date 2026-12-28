"""Persistent session storage and CSV export/import for S4suke_timer.

Stores unlimited solves across named sessions in atomic JSON and keeps a CSV
file synchronized with the required copyright notice:
    copyright (C) 2026 Neal Goko/ sasukeblack
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from . import APP_NAME, COPYRIGHT_NOTE, VERSION
from .stats import effective_time, format_seconds, format_solve, parse_time_input, rolling_averages

CSV_COLUMNS = [
    "solve_id",
    "session",
    "session_index",
    "event",
    "time_raw",
    "penalty",
    "time_effective",
    "display_time",
    "ao5",
    "ao12",
    "scramble",
    "comment",
    "overwritten",
    "timestamp",
]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class Store:
    """Manages sessions, solves (unlimited), ao5 overwrites, and CSV output."""

    def __init__(
        self,
        data_dir: Path,
        csv_path: Path,
        auto_export_csv: bool = True,
        default_event: str = "3x3",
        decimals: int = 2,
    ):
        self.data_dir = Path(data_dir).expanduser()
        self.state_path = self.data_dir / "sessions.json"
        self.csv_path = Path(csv_path).expanduser()
        self.auto_export_csv = auto_export_csv
        self.default_event = default_event
        self.decimals = decimals

        self.data: Dict = {
            "app": APP_NAME,
            "version": VERSION,
            "copyright": COPYRIGHT_NOTE,
            "active_session": "default",
            "next_solve_id": 1,
            "sessions": {
                "default": {
                    "event": self.default_event,
                    "created_at": _utc_now_iso(),
                    "solves": [],
                }
            },
        }
        self.load()

    def load(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if not self.state_path.exists():
            self.save()
            return
        try:
            loaded = json.loads(self.state_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and "sessions" in loaded and loaded["sessions"]:
                self.data = loaded
                self.data.setdefault("next_solve_id", self._compute_next_id())
                if self.data.get("active_session") not in self.data["sessions"]:
                    self.data["active_session"] = next(iter(self.data["sessions"]))
        except (OSError, json.JSONDecodeError):
            backup = self.state_path.with_suffix(".corrupt.bak")
            if self.state_path.exists():
                try:
                    backup.write_bytes(self.state_path.read_bytes())
                except OSError:
                    pass
            self.save()

    def _compute_next_id(self) -> int:
        max_id = 0
        for sess in self.data.get("sessions", {}).values():
            for solve in sess.get("solves", []):
                try:
                    max_id = max(max_id, int(solve.get("id", 0)))
                except (TypeError, ValueError):
                    pass
        return max_id + 1

    def _atomic_write(self, path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".s4suke_", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                handle.write(content)
            os.replace(tmp_name, path)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    def save(self, sync_csv: Optional[bool] = None) -> None:
        self.data["copyright"] = COPYRIGHT_NOTE
        payload = json.dumps(self.data, indent=2)
        self._atomic_write(self.state_path, payload)
        should_sync = self.auto_export_csv if sync_csv is None else sync_csv
        if should_sync:
            self.export_csv(self.csv_path)

    # ---- Session operations ----

    @property
    def active_session_name(self) -> str:
        return self.data["active_session"]

    def list_sessions(self) -> List[str]:
        return list(self.data["sessions"].keys())

    def get_session(self, name: Optional[str] = None) -> Dict:
        target = name or self.active_session_name
        if target not in self.data["sessions"]:
            raise KeyError(f"Session '{target}' does not exist.")
        return self.data["sessions"][target]

    def get_solves(self, name: Optional[str] = None) -> List[Dict]:
        return self.get_session(name)["solves"]

    def create_session(self, name: str, event: Optional[str] = None, switch: bool = True) -> Dict:
        clean = name.strip()
        if not clean:
            raise ValueError("Session name cannot be empty.")
        if clean in self.data["sessions"]:
            raise ValueError(f"Session '{clean}' already exists.")
        sess = {
            "event": (event or self.default_event).lower(),
            "created_at": _utc_now_iso(),
            "solves": [],
        }
        self.data["sessions"][clean] = sess
        if switch:
            self.data["active_session"] = clean
        self.save()
        return sess

    def switch_session(self, name: str, create_if_missing: bool = False, event: Optional[str] = None) -> Dict:
        clean = name.strip()
        if clean not in self.data["sessions"]:
            if create_if_missing:
                return self.create_session(clean, event=event, switch=True)
            raise KeyError(f"Session '{clean}' does not exist.")
        self.data["active_session"] = clean
        self.save(sync_csv=False)
        return self.data["sessions"][clean]

    def rename_session(self, old_name: str, new_name: str) -> None:
        old = old_name.strip()
        new = new_name.strip()
        if old not in self.data["sessions"]:
            raise KeyError(f"Session '{old}' does not exist.")
        if not new:
            raise ValueError("New session name cannot be empty.")
        if new in self.data["sessions"]:
            raise ValueError(f"Session '{new}' already exists.")
        self.data["sessions"][new] = self.data["sessions"].pop(old)
        if self.data["active_session"] == old:
            self.data["active_session"] = new
        self.save()

    def delete_session(self, name: str) -> None:
        target = name.strip()
        if target not in self.data["sessions"]:
            raise KeyError(f"Session '{target}' does not exist.")
        if len(self.data["sessions"]) == 1:
            # Keep at least one session by clearing it instead of leaving zero sessions
            self.data["sessions"][target]["solves"] = []
        else:
            del self.data["sessions"][target]
            if self.data["active_session"] == target:
                self.data["active_session"] = next(iter(self.data["sessions"]))
        self.save()

    def clear_session(self, name: Optional[str] = None) -> int:
        sess = self.get_session(name)
        removed = len(sess["solves"])
        sess["solves"] = []
        self.save()
        return removed

    # ---- Solve operations ----

    def add_solve(
        self,
        time_raw: Optional[float],
        penalty: str = "OK",
        scramble: str = "",
        comment: str = "",
        event: Optional[str] = None,
        session_name: Optional[str] = None,
        timestamp: Optional[str] = None,
        sync_csv: Optional[bool] = None,
    ) -> Dict:
        if penalty not in ("OK", "+2", "DNF"):
            raise ValueError(f"Invalid penalty '{penalty}'.")
        sess_name = session_name or self.active_session_name
        sess = self.get_session(sess_name)
        solve_id = int(self.data.get("next_solve_id", 1))
        self.data["next_solve_id"] = solve_id + 1
        solve = {
            "id": solve_id,
            "time_raw": round(float(time_raw), 3) if time_raw is not None else None,
            "penalty": penalty,
            "event": (event or sess.get("event") or self.default_event).lower(),
            "scramble": scramble,
            "comment": comment,
            "overwritten": False,
            "overwrite_count": 0,
            "timestamp": timestamp or _utc_now_iso(),
        }
        sess["solves"].append(solve)
        self.save(sync_csv=sync_csv)
        return solve

    def overwrite_solve(
        self,
        index_1based: int,
        time_raw: Optional[float],
        penalty: str = "OK",
        comment: Optional[str] = None,
        scramble: Optional[str] = None,
        session_name: Optional[str] = None,
        sync_csv: Optional[bool] = None,
    ) -> Dict:
        """Overwrite a single solve by 1-based session index."""
        solves = self.get_solves(session_name)
        if not (1 <= index_1based <= len(solves)):
            raise IndexError(f"Solve index #{index_1based} out of range (1..{len(solves)}).")
        solve = solves[index_1based - 1]
        solve["time_raw"] = round(float(time_raw), 3) if time_raw is not None else None
        solve["penalty"] = penalty
        if comment is not None:
            solve["comment"] = comment
        if scramble is not None:
            solve["scramble"] = scramble
        solve["overwritten"] = True
        solve["overwrite_count"] = int(solve.get("overwrite_count", 0)) + 1
        solve["updated_at"] = _utc_now_iso()
        self.save(sync_csv=sync_csv)
        return solve

    def set_penalty(
        self,
        penalty: str,
        index_1based: Optional[int] = None,
        session_name: Optional[str] = None,
    ) -> Dict:
        if penalty not in ("OK", "+2", "DNF"):
            raise ValueError(f"Invalid penalty '{penalty}'. Use OK, +2, or DNF.")
        solves = self.get_solves(session_name)
        if not solves:
            raise IndexError("No solves in the active session.")
        idx = len(solves) if index_1based is None else index_1based
        if not (1 <= idx <= len(solves)):
            raise IndexError(f"Solve index #{idx} out of range (1..{len(solves)}).")
        solve = solves[idx - 1]
        solve["penalty"] = penalty
        solve["updated_at"] = _utc_now_iso()
        self.save()
        return solve

    def overwrite_ao5(
        self,
        start_index_1based: int,
        new_entries: Sequence[Tuple[Optional[float], str]],
        session_name: Optional[str] = None,
        note: str = "ao5 overwrite",
    ) -> List[Dict]:
        """Overwrite a contiguous 5-solve ao5 window starting at start_index_1based."""
        if len(new_entries) != 5:
            raise ValueError("Overwriting an ao5 requires exactly 5 solves.")
        solves = self.get_solves(session_name)
        end_index = start_index_1based + 4
        if start_index_1based < 1 or end_index > len(solves):
            raise IndexError(
                f"ao5 window #{start_index_1based}-#{end_index} out of range (session has {len(solves)} solves)."
            )
        updated: List[Dict] = []
        now = _utc_now_iso()
        for offset, (time_raw, penalty) in enumerate(new_entries):
            solve = solves[start_index_1based - 1 + offset]
            solve["time_raw"] = round(float(time_raw), 3) if time_raw is not None else None
            solve["penalty"] = penalty
            solve["overwritten"] = True
            solve["overwrite_count"] = int(solve.get("overwrite_count", 0)) + 1
            solve["updated_at"] = now
            if note and note not in solve.get("comment", ""):
                prev = solve.get("comment", "").strip()
                solve["comment"] = f"{prev} [{note}]".strip() if prev else f"[{note}]"
            updated.append(solve)
        self.save()
        return updated

    def delete_solve(self, index_1based: int, session_name: Optional[str] = None) -> Dict:
        solves = self.get_solves(session_name)
        if not (1 <= index_1based <= len(solves)):
            raise IndexError(f"Solve index #{index_1based} out of range (1..{len(solves)}).")
        removed = solves.pop(index_1based - 1)
        self.save()
        return removed

    # ---- CSV export & import ----

    def export_csv(self, output_path: Optional[Path] = None, session_only: Optional[str] = None) -> Path:
        """Write solves to CSV prefixed with the exact required copyright note."""
        target = Path(output_path).expanduser() if output_path else self.csv_path
        target.parent.mkdir(parents=True, exist_ok=True)

        import io
        buf = io.StringIO()
        buf.write(f"# {COPYRIGHT_NOTE}\n")
        writer = csv.writer(buf)
        writer.writerow(CSV_COLUMNS)

        session_names = [session_only] if session_only else list(self.data["sessions"].keys())
        for sess_name in session_names:
            sess = self.get_session(sess_name)
            solves = sess["solves"]
            eff = [effective_time(s) for s in solves]
            ao5_vals = rolling_averages(eff, 5)
            ao12_vals = rolling_averages(eff, 12)
            for idx, s in enumerate(solves):
                raw_val = s.get("time_raw")
                pen = s.get("penalty", "OK")
                eff_val = eff[idx]
                eff_str = "DNF" if pen == "DNF" or raw_val is None else f"{eff_val:.3f}"
                raw_str = "" if raw_val is None else f"{float(raw_val):.3f}"
                ao5_str = "" if ao5_vals[idx] is None else format_seconds(ao5_vals[idx], self.decimals)
                ao12_str = "" if ao12_vals[idx] is None else format_seconds(ao12_vals[idx], self.decimals)
                writer.writerow([
                    s.get("id", idx + 1),
                    sess_name,
                    idx + 1,
                    s.get("event", sess.get("event", self.default_event)),
                    raw_str,
                    pen,
                    eff_str,
                    format_solve(s, self.decimals),
                    ao5_str,
                    ao12_str,
                    s.get("scramble", ""),
                    s.get("comment", ""),
                    "yes" if s.get("overwritten") else "no",
                    s.get("timestamp", ""),
                ])

        self._atomic_write(target, buf.getvalue())
        return target

    def import_csv(self, input_path: Path, default_session: Optional[str] = None) -> int:
        """Import solves from a S4suke_timer CSV file (skips # copyright lines)."""
        path = Path(input_path).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"CSV file not found: {path}")

        raw_lines = [
            ln for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.lstrip().startswith("#")
        ]
        if not raw_lines:
            return 0

        reader = csv.DictReader(raw_lines)
        imported = 0
        for row in reader:
            sess_name = (row.get("session") or default_session or self.active_session_name).strip()
            event = (row.get("event") or self.default_event).strip().lower()
            if sess_name not in self.data["sessions"]:
                self.create_session(sess_name, event=event, switch=False)

            penalty = (row.get("penalty") or "OK").strip().upper()
            if penalty not in ("OK", "+2", "DNF"):
                penalty = "OK"

            raw_str = (row.get("time_raw") or "").strip()
            time_raw: Optional[float] = None
            if raw_str:
                try:
                    time_raw = round(float(raw_str), 3)
                except ValueError:
                    time_raw, penalty = parse_time_input(raw_str)
            elif row.get("display_time"):
                time_raw, penalty = parse_time_input(row["display_time"])

            self.add_solve(
                time_raw=time_raw,
                penalty=penalty,
                scramble=row.get("scramble", ""),
                comment=row.get("comment", ""),
                event=event,
                session_name=sess_name,
                timestamp=row.get("timestamp") or None,
                sync_csv=False,
            )
            if (row.get("overwritten") or "").strip().lower() in ("yes", "true", "1"):
                self.get_solves(sess_name)[-1]["overwritten"] = True
            imported += 1

        self.save(sync_csv=True)
        return imported
