"""Solve time parsing, formatting, and WCA statistics for S4suke_timer.

Handles unlimited solve counts, +2 penalties, DNFs, mo3, ao5, ao12, ao50,
ao100, and rolling ao5 windows for inspecting and overwriting ao5s.

copyright (C) 2026 Neal Goko/ sasukeblack
"""

from __future__ import annotations

import math
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

DNF_VALUE = math.inf


def parse_time_input(raw: str) -> Tuple[Optional[float], str]:
    """Parse a user-supplied solve time string.

    Examples:
        "12.34"     -> (12.34, "OK")
        "12.34+"    -> (12.34, "+2")
        "12.34+2"   -> (12.34, "+2")
        "1:05.23"   -> (65.23, "OK")
        "1:05.23+"  -> (65.23, "+2")
        "DNF"       -> (None, "DNF")
        "DNF(12.34)"-> (12.34, "DNF")
    """
    text = raw.strip()
    if not text:
        raise ValueError("Time cannot be empty.")

    upper = text.upper()
    if upper == "DNF":
        return None, "DNF"
    if upper.startswith("DNF(") and upper.endswith(")"):
        inner = text[4:-1].strip()
        if not inner:
            return None, "DNF"
        val, _ = parse_time_input(inner)
        return val, "DNF"

    penalty = "OK"
    if upper.endswith("+2"):
        penalty = "+2"
        text = text[:-2].strip()
    elif text.endswith("+"):
        penalty = "+2"
        text = text[:-1].strip()

    seconds = _parse_numeric_duration(text)
    if seconds < 0:
        raise ValueError("Time must be non-negative.")
    return round(seconds, 3), penalty


def _parse_numeric_duration(text: str) -> float:
    parts = text.split(":")
    if len(parts) == 1:
        return float(parts[0])
    if len(parts) == 2:
        mins = int(parts[0])
        secs = float(parts[1])
        if mins < 0 or secs < 0 or secs >= 60:
            raise ValueError(f"Invalid mm:ss.xx time: '{text}'")
        return mins * 60.0 + secs
    if len(parts) == 3:
        hrs = int(parts[0])
        mins = int(parts[1])
        secs = float(parts[2])
        if hrs < 0 or mins < 0 or secs < 0 or mins >= 60 or secs >= 60:
            raise ValueError(f"Invalid hh:mm:ss.xx time: '{text}'")
        return hrs * 3600.0 + mins * 60.0 + secs
    raise ValueError(f"Invalid time format: '{text}'")


def effective_time(solve: Dict) -> float:
    """Return effective seconds for sorting/averaging, or math.inf for DNF."""
    penalty = solve.get("penalty", "OK")
    if penalty == "DNF":
        return DNF_VALUE
    raw = solve.get("time_raw")
    if raw is None:
        return DNF_VALUE
    val = float(raw)
    if penalty == "+2":
        val += 2.0
    return val


def format_seconds(seconds: Optional[float], decimals: int = 2) -> str:
    """Format a float number of seconds as SS.xx or M:SS.xx."""
    if seconds is None or math.isinf(seconds) or math.isnan(seconds):
        return "DNF"
    if seconds < 0:
        seconds = 0.0
    if seconds >= 60.0:
        total_mins = int(seconds // 60)
        rem = seconds - total_mins * 60
        if total_mins >= 60:
            hrs = total_mins // 60
            mins = total_mins % 60
            return f"{hrs}:{mins:02d}:{rem:0{decimals + 3}.{decimals}f}"
        return f"{total_mins}:{rem:0{decimals + 3}.{decimals}f}"
    return f"{seconds:.{decimals}f}"


def format_solve(solve: Dict, decimals: int = 2) -> str:
    """Format a solve dict for display (handles +2 suffix and DNF)."""
    penalty = solve.get("penalty", "OK")
    raw = solve.get("time_raw")
    if penalty == "DNF":
        return "DNF"
    if raw is None:
        return "DNF"
    eff = effective_time(solve)
    base = format_seconds(eff, decimals)
    return f"{base}+" if penalty == "+2" else base


def trimmed_average(values: Sequence[float]) -> Optional[float]:
    """Calculate WCA trimmed average of a window of effective times.

    - For N == 3 (mo3): mean of all 3; DNF if any is DNF.
    - For N >= 5: trims ceil(N * 0.05) best and worst.
      Returns math.inf (DNF) if DNF count exceeds trim count.
    """
    n = len(values)
    if n == 0:
        return None
    if n < 5:
        if any(math.isinf(v) for v in values):
            return DNF_VALUE
        return sum(values) / n

    trim = math.ceil(n * 0.05)
    dnfs = sum(1 for v in values if math.isinf(v))
    if dnfs > trim:
        return DNF_VALUE
    ordered = sorted(values)
    core = ordered[trim: n - trim]
    if not core:
        return DNF_VALUE
    return sum(core) / len(core)


def rolling_averages(eff_times: Sequence[float], size: int) -> List[Optional[float]]:
    """Return list of rolling averages of `size` aligned with `eff_times`."""
    out: List[Optional[float]] = []
    n = len(eff_times)
    for i in range(n):
        if i + 1 < size:
            out.append(None)
        else:
            out.append(trimmed_average(eff_times[i + 1 - size: i + 1]))
    return out


def best_value(values: Iterable[Optional[float]]) -> Optional[float]:
    valid = [v for v in values if v is not None and not math.isinf(v)]
    if not valid:
        has_any = any(v is not None for v in values)
        return DNF_VALUE if has_any else None
    return min(valid)


def worst_value(values: Iterable[Optional[float]]) -> Optional[float]:
    valid = [v for v in values if v is not None]
    if not valid:
        return None
    if any(math.isinf(v) for v in valid):
        return DNF_VALUE
    return max(valid)


def session_summary(solves: Sequence[Dict]) -> Dict[str, Optional[float] | int]:
    """Compute comprehensive stats for any number of solves (0 to infinity)."""
    count = len(solves)
    if count == 0:
        return {
            "count": 0,
            "ok_count": 0,
            "plus2_count": 0,
            "dnf_count": 0,
            "best": None,
            "worst": None,
            "mean": None,
            "mo3": None,
            "ao5": None,
            "best_ao5": None,
            "ao12": None,
            "best_ao12": None,
            "ao50": None,
            "best_ao50": None,
            "ao100": None,
            "best_ao100": None,
            "best_window_start": None,
        }

    eff = [effective_time(s) for s in solves]
    finite = [v for v in eff if not math.isinf(v)]
    ok_count = sum(1 for s in solves if s.get("penalty", "OK") == "OK")
    plus2_count = sum(1 for s in solves if s.get("penalty") == "+2")
    dnf_count = sum(1 for s in solves if s.get("penalty") == "DNF")

    ao5_list = rolling_averages(eff, 5)
    ao12_list = rolling_averages(eff, 12)
    ao50_list = rolling_averages(eff, 50)
    ao100_list = rolling_averages(eff, 100)

    best_ao5_val = best_value(ao5_list)
    best_window_start: Optional[int] = None
    if best_ao5_val is not None:
        for idx, val in enumerate(ao5_list):
            if val == best_ao5_val:
                # 1-based starting solve index of this 5-solve window
                best_window_start = idx - 3
                break

    return {
        "count": count,
        "ok_count": ok_count,
        "plus2_count": plus2_count,
        "dnf_count": dnf_count,
        "best": min(finite) if finite else DNF_VALUE,
        "worst": worst_value(eff),
        "mean": (sum(finite) / len(finite)) if finite else DNF_VALUE,
        "mo3": trimmed_average(eff[-3:]) if count >= 3 else None,
        "ao5": ao5_list[-1] if count >= 5 else None,
        "best_ao5": best_ao5_val,
        "ao12": ao12_list[-1] if count >= 12 else None,
        "best_ao12": best_value(ao12_list),
        "ao50": ao50_list[-1] if count >= 50 else None,
        "best_ao50": best_value(ao50_list),
        "ao100": ao100_list[-1] if count >= 100 else None,
        "best_ao100": best_value(ao100_list),
        "best_window_start": best_window_start,
    }


def list_ao5_windows(solves: Sequence[Dict]) -> List[Dict]:
    """Return every rolling ao5 window in a session with 1-based indices."""
    eff = [effective_time(s) for s in solves]
    windows: List[Dict] = []
    for end_idx in range(4, len(solves)):
        start_idx = end_idx - 4
        win_eff = eff[start_idx: end_idx + 1]
        avg = trimmed_average(win_eff)
        windows.append({
            "start": start_idx + 1,
            "end": end_idx + 1,
            "ao5": avg,
            "solves": list(solves[start_idx: end_idx + 1]),
            "overwritten": any(bool(s.get("overwritten", False)) for s in solves[start_idx: end_idx + 1]),
        })
    return windows
