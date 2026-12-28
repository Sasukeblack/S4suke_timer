"""Linux .conf configuration manager for S4suke_timer.

Follows XDG conventions (~/.config/S4suke_timer/S4suke_timer.conf) and allows
editing theme, shape, ASCII banner, animation style, timer, and CSV settings.

copyright (C) 2026 Neal Goko/ sasukeblack
"""

from __future__ import annotations

import configparser
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import APP_NAME, COPYRIGHT_NOTE
from .themes import ASCII_BANNERS, SHAPES, THEMES

VALID_EVENTS = ("2x2", "3x3", "4x4", "5x5", "pyraminx", "skewb")
VALID_ANIM_STYLES = ("cube", "spinner", "bar", "dots", "wave", "bounce")
VALID_ANIM_SPEEDS = ("slow", "normal", "fast")


def default_config_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / APP_NAME / f"{APP_NAME}.conf"


def default_data_dir() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / APP_NAME


DEFAULTS: Dict[str, Dict[str, Any]] = {
    "appearance": {
        "theme": "cyberpunk",
        "shape": "rounded",
        "ascii_style": "cube",
        "show_ascii": True,
        "color_enabled": True,
        "decimal_places": 2,
        "box_width": 68,
    },
    "animations": {
        "enabled": True,
        "style": "cube",
        "speed": "normal",
        "duration": 0.65,
    },
    "timer": {
        "default_event": "3x3",
        "inspection_seconds": 15,
        "hold_to_ready": True,
        "hold_seconds": 1.0,
        "release_starts_timer": True,
        "scramble_enabled": True,
        "show_stats_after_solve": True,
        "sound_bell": False,
    },
    "storage": {
        "data_dir": str(default_data_dir()),
        "csv_path": str(default_data_dir() / "solves.csv"),
        "auto_export_csv": True,
    },
}

ASCII_HEADER_LINES = [
    r"      .-------.      ____  _  _              _          ",
    r"     /   /   /|     / ___|| || |  ___ _   _ | | _____   ",
    r"    /___/___/ |     \___ \| || |_/ __| | | || |/ / _ \  ",
    r"   | R | W |  |      ___) |__   _\__ \ |_| ||   <  __/  ",
    r"   |___|___| /      |____/   |_| |___/\__,_||_|\_\___|  ",
    r"   | G | B |/             ~ T I M E R ~                 ",
    r"   '-------'                                            ",
]
ASCII_HEADER_COMMENT = "\n".join(f"# {ln}" for ln in ASCII_HEADER_LINES)

DEFAULT_CONF_TEXT = f"""{ASCII_HEADER_COMMENT}
# S4suke_timer configuration file
# {COPYRIGHT_NOTE}
# Edit this file directly or use: S4suke_timer --config-set key=value
# Reset to defaults anytime with:  S4suke_timer --config-reset

[appearance]
# Available themes: {', '.join(THEMES.keys())}
theme = cyberpunk

# Available border shapes: {', '.join(SHAPES.keys())}
shape = rounded

# Available ASCII banners: {', '.join(ASCII_BANNERS.keys())}
ascii_style = cube
show_ascii = true
color_enabled = true
decimal_places = 2
box_width = 68

[animations]
enabled = true
# Available animation styles: {', '.join(VALID_ANIM_STYLES)}
style = cube
# Speed: slow, normal, fast
speed = normal
# Approximate duration in seconds when loading a feature
duration = 0.65

[timer]
# Default event: {', '.join(VALID_EVENTS)}
default_event = 3x3
# WCA inspection countdown in seconds (0 = disabled, 15 = standard)
inspection_seconds = 15
# Hold SPACE for ~1s (red light -> green light), release to start
hold_to_ready = true
hold_seconds = 1.0
# true = start immediately when releasing SPACE after green
# false = releasing arms timer; press SPACE/ENTER when ready to start
release_starts_timer = true
scramble_enabled = true
show_stats_after_solve = true
sound_bell = false

[storage]
data_dir = {default_data_dir()}
csv_path = {default_data_dir() / "solves.csv"}
auto_export_csv = true
"""

# Map flat key names to (section, key, type) for `--config-set key=value`
FLAT_KEY_MAP: Dict[str, Tuple[str, str, str]] = {
    "theme": ("appearance", "theme", "str"),
    "shape": ("appearance", "shape", "str"),
    "ascii_style": ("appearance", "ascii_style", "str"),
    "show_ascii": ("appearance", "show_ascii", "bool"),
    "color_enabled": ("appearance", "color_enabled", "bool"),
    "decimal_places": ("appearance", "decimal_places", "int"),
    "box_width": ("appearance", "box_width", "int"),
    "animations": ("animations", "enabled", "bool"),
    "animations.enabled": ("animations", "enabled", "bool"),
    "animation_enabled": ("animations", "enabled", "bool"),
    "animation_style": ("animations", "style", "str"),
    "animations.style": ("animations", "style", "str"),
    "animation_speed": ("animations", "speed", "str"),
    "animations.speed": ("animations", "speed", "str"),
    "animation_duration": ("animations", "duration", "float"),
    "animations.duration": ("animations", "duration", "float"),
    "default_event": ("timer", "default_event", "str"),
    "event": ("timer", "default_event", "str"),
    "inspection_seconds": ("timer", "inspection_seconds", "int"),
    "inspection": ("timer", "inspection_seconds", "int"),
    "hold_to_ready": ("timer", "hold_to_ready", "bool"),
    "hold_seconds": ("timer", "hold_seconds", "float"),
    "release_starts_timer": ("timer", "release_starts_timer", "bool"),
    "scramble_enabled": ("timer", "scramble_enabled", "bool"),
    "show_stats_after_solve": ("timer", "show_stats_after_solve", "bool"),
    "sound_bell": ("timer", "sound_bell", "bool"),
    "data_dir": ("storage", "data_dir", "path"),
    "csv_path": ("storage", "csv_path", "path"),
    "auto_export_csv": ("storage", "auto_export_csv", "bool"),
}


def _parse_bool(val: str) -> bool:
    return val.strip().lower() in ("1", "true", "yes", "on", "y")


class Config:
    """Loaded runtime configuration backed by a Linux INI .conf file."""

    def __init__(self, path: Path | None = None):
        self.path: Path = Path(path).expanduser() if path else default_config_path()
        self.values: Dict[str, Dict[str, Any]] = {
            sec: dict(opts) for sec, opts in DEFAULTS.items()
        }
        self.warnings: List[str] = []

    def ensure_exists(self) -> bool:
        """Create default .conf file if missing. Returns True if created."""
        if not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(DEFAULT_CONF_TEXT, encoding="utf-8")
            return True
        return False

    def load(self) -> "Config":
        self.ensure_exists()
        parser = configparser.ConfigParser()
        try:
            parser.read(self.path, encoding="utf-8")
        except configparser.Error as exc:
            self.warnings.append(f"Could not parse {self.path}: {exc}. Using defaults.")
            return self

        for sec, defaults in DEFAULTS.items():
            if not parser.has_section(sec):
                continue
            for key, default_val in defaults.items():
                if not parser.has_option(sec, key):
                    continue
                raw = parser.get(sec, key).strip()
                try:
                    if isinstance(default_val, bool):
                        self.values[sec][key] = _parse_bool(raw)
                    elif isinstance(default_val, int):
                        self.values[sec][key] = int(raw)
                    elif isinstance(default_val, float):
                        self.values[sec][key] = float(raw)
                    else:
                        self.values[sec][key] = str(Path(raw).expanduser()) if key in ("data_dir", "csv_path") else raw
                except ValueError:
                    self.warnings.append(
                        f"Invalid value '{raw}' for [{sec}] {key}; keeping default '{default_val}'."
                    )

        self._validate()
        return self

    def _validate(self) -> None:
        theme = self.values["appearance"]["theme"].lower()
        if theme not in THEMES:
            self.warnings.append(f"Unknown theme '{theme}'; falling back to 'cyberpunk'.")
            theme = "cyberpunk"
        self.values["appearance"]["theme"] = theme

        shape = self.values["appearance"]["shape"].lower()
        if shape not in SHAPES:
            self.warnings.append(f"Unknown shape '{shape}'; falling back to 'rounded'.")
            shape = "rounded"
        self.values["appearance"]["shape"] = shape

        ascii_style = self.values["appearance"]["ascii_style"].lower()
        if ascii_style not in ASCII_BANNERS:
            self.warnings.append(f"Unknown ascii_style '{ascii_style}'; falling back to 'cube'.")
            ascii_style = "cube"
        self.values["appearance"]["ascii_style"] = ascii_style

        self.values["appearance"]["decimal_places"] = max(1, min(3, int(self.values["appearance"]["decimal_places"])))
        self.values["appearance"]["box_width"] = max(44, min(110, int(self.values["appearance"]["box_width"])))

        style = self.values["animations"]["style"].lower()
        if style not in VALID_ANIM_STYLES:
            self.warnings.append(f"Unknown animation style '{style}'; falling back to 'cube'.")
            style = "cube"
        self.values["animations"]["style"] = style

        speed = self.values["animations"]["speed"].lower()
        if speed not in VALID_ANIM_SPEEDS:
            speed = "normal"
        self.values["animations"]["speed"] = speed

        self.values["animations"]["duration"] = max(0.0, min(5.0, float(self.values["animations"]["duration"])))

        ev = self.values["timer"]["default_event"].lower()
        if ev not in VALID_EVENTS:
            self.warnings.append(f"Unknown default_event '{ev}'; falling back to '3x3'.")
            ev = "3x3"
        self.values["timer"]["default_event"] = ev
        self.values["timer"]["inspection_seconds"] = max(0, min(60, int(self.values["timer"]["inspection_seconds"])))
        self.values["timer"]["hold_seconds"] = max(0.2, min(5.0, float(self.values["timer"]["hold_seconds"])))

    def get(self, section: str, key: str, default: Any = None) -> Any:
        return self.values.get(section, {}).get(key, default)

    def set_pair(self, key: str, raw_value: str) -> Tuple[str, str, Any]:
        """Set a config value using either `section.key` or a short alias key."""
        norm = key.strip().lower()
        if norm in FLAT_KEY_MAP:
            sec, field, kind = FLAT_KEY_MAP[norm]
        elif "." in norm:
            parts = norm.split(".", 1)
            sec, field = parts[0], parts[1]
            if sec not in DEFAULTS or field not in DEFAULTS[sec]:
                raise KeyError(f"Unknown config key '{key}'.")
            dv = DEFAULTS[sec][field]
            if isinstance(dv, bool):
                kind = "bool"
            elif isinstance(dv, int):
                kind = "int"
            elif isinstance(dv, float):
                kind = "float"
            elif field in ("data_dir", "csv_path"):
                kind = "path"
            else:
                kind = "str"
        else:
            raise KeyError(
                f"Unknown config key '{key}'. Try: theme, shape, ascii_style, show_ascii, "
                f"animation_style, animation_speed, animation_duration, default_event, "
                f"inspection_seconds, decimal_places, box_width, csv_path."
            )

        if kind == "bool":
            val: Any = _parse_bool(raw_value)
        elif kind == "int":
            val = int(raw_value)
        elif kind == "float":
            val = float(raw_value)
        elif kind == "path":
            val = str(Path(raw_value).expanduser())
        else:
            val = raw_value.strip().lower() if field in (
                "theme", "shape", "ascii_style", "style", "speed", "default_event"
            ) else raw_value.strip()

        # Validate enumerated keys strictly on explicit user edits
        if (sec, field) == ("appearance", "theme") and val not in THEMES:
            raise ValueError(f"Invalid theme '{val}'. Choose from: {', '.join(THEMES)}")
        if (sec, field) == ("appearance", "shape") and val not in SHAPES:
            raise ValueError(f"Invalid shape '{val}'. Choose from: {', '.join(SHAPES)}")
        if (sec, field) == ("appearance", "ascii_style") and val not in ASCII_BANNERS:
            raise ValueError(f"Invalid ascii_style '{val}'. Choose from: {', '.join(ASCII_BANNERS)}")
        if (sec, field) == ("animations", "style") and val not in VALID_ANIM_STYLES:
            raise ValueError(f"Invalid animation style '{val}'. Choose from: {', '.join(VALID_ANIM_STYLES)}")
        if (sec, field) == ("animations", "speed") and val not in VALID_ANIM_SPEEDS:
            raise ValueError(f"Invalid animation speed '{val}'. Choose from: {', '.join(VALID_ANIM_SPEEDS)}")
        if (sec, field) == ("timer", "default_event") and val not in VALID_EVENTS:
            raise ValueError(f"Invalid event '{val}'. Choose from: {', '.join(VALID_EVENTS)}")

        self.values[sec][field] = val
        self._validate()
        return sec, field, self.values[sec][field]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            *[f"# {ln}" for ln in ASCII_HEADER_LINES],
            "# S4suke_timer configuration file",
            f"# {COPYRIGHT_NOTE}",
            "# Edit directly or use: S4suke_timer --config-set key=value",
            "",
        ]
        comments = {
            ("appearance", "theme"): f"Available themes: {', '.join(THEMES.keys())}",
            ("appearance", "shape"): f"Available border shapes: {', '.join(SHAPES.keys())}",
            ("appearance", "ascii_style"): f"Available ASCII banners: {', '.join(ASCII_BANNERS.keys())}",
            ("animations", "style"): f"Available animation styles: {', '.join(VALID_ANIM_STYLES)}",
            ("animations", "speed"): f"Speed: {', '.join(VALID_ANIM_SPEEDS)}",
            ("timer", "default_event"): f"Default event: {', '.join(VALID_EVENTS)}",
            ("timer", "inspection_seconds"): "0 = disabled, 15 = WCA standard",
        }
        for sec, opts in self.values.items():
            lines.append(f"[{sec}]")
            for key, val in opts.items():
                if (sec, key) in comments:
                    lines.append(f"# {comments[(sec, key)]}")
                if isinstance(val, bool):
                    rendered = "true" if val else "false"
                else:
                    rendered = str(val)
                lines.append(f"{key} = {rendered}")
            lines.append("")
        self.path.write_text("\n".join(lines), encoding="utf-8")

    def reset(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(DEFAULT_CONF_TEXT, encoding="utf-8")
        self.values = {sec: dict(opts) for sec, opts in DEFAULTS.items()}
        self.warnings.clear()
