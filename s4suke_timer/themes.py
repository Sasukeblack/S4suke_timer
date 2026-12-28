"""Themes, box/border shapes, and ASCII greeting art for S4suke_timer.

copyright (C) 2026 Neal Goko/ sasukeblack
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
ITALIC = "\033[3m"


@dataclass(frozen=True)
class Theme:
    name: str
    description: str
    primary: str      # main banner / borders
    secondary: str    # accents / section titles
    highlight: str    # timer digits / PB / important values
    success: str      # ok / saved / good
    warning: str      # +2 / overwritten / caution
    danger: str       # DNF / error / delete
    muted: str        # subtle hints / timestamps
    text: str         # standard foreground text


THEMES: Dict[str, Theme] = {
    "cyberpunk": Theme(
        name="cyberpunk",
        description="Neon magenta, cyan, and electric yellow",
        primary="\033[38;5;201m",
        secondary="\033[38;5;51m",
        highlight="\033[38;5;226m",
        success="\033[38;5;48m",
        warning="\033[38;5;214m",
        danger="\033[38;5;196m",
        muted="\033[38;5;244m",
        text="\033[38;5;255m",
    ),
    "matrix": Theme(
        name="matrix",
        description="Classic phosphor greens on black",
        primary="\033[38;5;46m",
        secondary="\033[38;5;34m",
        highlight="\033[38;5;118m",
        success="\033[38;5;82m",
        warning="\033[38;5;154m",
        danger="\033[38;5;196m",
        muted="\033[38;5;28m",
        text="\033[38;5;120m",
    ),
    "nord": Theme(
        name="nord",
        description="Calm arctic blues and soft frost",
        primary="\033[38;5;110m",
        secondary="\033[38;5;117m",
        highlight="\033[38;5;152m",
        success="\033[38;5;150m",
        warning="\033[38;5;222m",
        danger="\033[38;5;174m",
        muted="\033[38;5;245m",
        text="\033[38;5;253m",
    ),
    "solarized": Theme(
        name="solarized",
        description="Warm amber, teal, and cobalt accents",
        primary="\033[38;5;37m",
        secondary="\033[38;5;33m",
        highlight="\033[38;5;136m",
        success="\033[38;5;64m",
        warning="\033[38;5;166m",
        danger="\033[38;5;160m",
        muted="\033[38;5;243m",
        text="\033[38;5;252m",
    ),
    "ocean": Theme(
        name="ocean",
        description="Deep sea sapphire and turquoise foam",
        primary="\033[38;5;39m",
        secondary="\033[38;5;45m",
        highlight="\033[38;5;123m",
        success="\033[38;5;49m",
        warning="\033[38;5;221m",
        danger="\033[38;5;203m",
        muted="\033[38;5;67m",
        text="\033[38;5;195m",
    ),
    "sakura": Theme(
        name="sakura",
        description="Cherry blossom pinks and warm cream",
        primary="\033[38;5;211m",
        secondary="\033[38;5;218m",
        highlight="\033[38;5;224m",
        success="\033[38;5;151m",
        warning="\033[38;5;215m",
        danger="\033[38;5;204m",
        muted="\033[38;5;139m",
        text="\033[38;5;255m",
    ),
    "retro": Theme(
        name="retro",
        description="Vintage CRT amber and warm orange",
        primary="\033[38;5;214m",
        secondary="\033[38;5;208m",
        highlight="\033[38;5;220m",
        success="\033[38;5;148m",
        warning="\033[38;5;202m",
        danger="\033[38;5;196m",
        muted="\033[38;5;130m",
        text="\033[38;5;223m",
    ),
    "fire": Theme(
        name="fire",
        description="Blazing crimson, orange, and gold",
        primary="\033[38;5;196m",
        secondary="\033[38;5;208m",
        highlight="\033[38;5;226m",
        success="\033[38;5;114m",
        warning="\033[38;5;214m",
        danger="\033[38;5;160m",
        muted="\033[38;5;242m",
        text="\033[38;5;255m",
    ),
    "lavender": Theme(
        name="lavender",
        description="Soft violet, lilac, and misty slate",
        primary="\033[38;5;141m",
        secondary="\033[38;5;183m",
        highlight="\033[38;5;219m",
        success="\033[38;5;115m",
        warning="\033[38;5;222m",
        danger="\033[38;5;210m",
        muted="\033[38;5;103m",
        text="\033[38;5;254m",
    ),
    "mono": Theme(
        name="mono",
        description="Clean monochrome white and gray",
        primary="\033[38;5;255m",
        secondary="\033[38;5;250m",
        highlight="\033[38;5;255m",
        success="\033[38;5;250m",
        warning="\033[38;5;246m",
        danger="\033[38;5;255m",
        muted="\033[38;5;240m",
        text="\033[38;5;252m",
    ),
}


@dataclass(frozen=True)
class Shape:
    name: str
    description: str
    tl: str  # top-left
    tr: str  # top-right
    bl: str  # bottom-left
    br: str  # bottom-right
    h: str   # horizontal
    v: str   # vertical
    ml: str  # middle-left tee
    mr: str  # middle-right tee
    bullet: str


SHAPES: Dict[str, Shape] = {
    "rounded": Shape(
        name="rounded",
        description="Smooth rounded box corners",
        tl="╭", tr="╮", bl="╰", br="╯", h="─", v="│", ml="├", mr="┤", bullet="◈",
    ),
    "sharp": Shape(
        name="sharp",
        description="Crisp square corners",
        tl="┌", tr="┐", bl="└", br="┘", h="─", v="│", ml="├", mr="┤", bullet="▪",
    ),
    "double": Shape(
        name="double",
        description="Bold double-line frame",
        tl="╔", tr="╗", bl="╚", br="╝", h="═", v="║", ml="╠", mr="╣", bullet="◆",
    ),
    "heavy": Shape(
        name="heavy",
        description="Thick heavyweight borders",
        tl="┏", tr="┓", bl="┗", br="┛", h="━", v="┃", ml="┣", mr="┫", bullet="■",
    ),
    "ascii": Shape(
        name="ascii",
        description="Pure ASCII compatible borders",
        tl="+", tr="+", bl="+", br="+", h="-", v="|", ml="+", mr="+", bullet="*",
    ),
    "dots": Shape(
        name="dots",
        description="Playful dotted frame",
        tl="·", tr="·", bl="·", br="·", h="·", v=":", ml=":", mr=":", bullet="●",
    ),
    "blocks": Shape(
        name="blocks",
        description="Chunky retro block border",
        tl="▛", tr="▜", bl="▙", br="▟", h="▀", v="▌", ml="▌", mr="▐", bullet="▣",
    ),
    "minimal": Shape(
        name="minimal",
        description="Ultra-clean underline dividers",
        tl=" ", tr=" ", bl=" ", br=" ", h="─", v=" ", ml=" ", mr=" ", bullet="›",
    ),
}


ASCII_BANNERS: Dict[str, List[str]] = {
    "cube": [
        r"      .-------.      ____  _  _              _          ",
        r"     /   /   /|     / ___|| || |  ___ _   _ | | _____   ",
        r"    /___/___/ |     \___ \| || |_/ __| | | || |/ / _ \  ",
        r"   | R | W |  |      ___) |__   _\__ \ |_| ||   <  __/  ",
        r"   |___|___| /      |____/   |_| |___/\__,_||_|\_\___|  ",
        r"   | G | B |/             ~ T I M E R ~                 ",
        r"   '-------'                                            ",
    ],
    "block": [
        r" ██████╗ ██╗  ██╗███████╗██╗   ██╗██╗  ██╗███████╗",
        r" ██╔════╝██║  ██║██╔════╝██║   ██║██║ ██╔╝██╔════╝",
        r" ███████╗███████║███████╗██║   ██║█████╔╝ █████╗  ",
        r" ╚════██║╚════██║╚════██║██║   ██║██╔═██╗ ██╔══╝  ",
        r" ███████║     ██║███████║╚██████╔╝██║  ██╗███████╗",
        r" ╚══════╝     ╚═╝╚══════╝ ╚═════╝ ╚═╝  ╚═╝╚══════╝",
        r"                [  T  I  M  E  R  ]               ",
    ],
    "slant": [
        r"   _____ __ __           __        __  _               ",
        r"  / ___// // / ___ __ __/ /_____  / /_(_)___ ___  ___  ",
        r"  \__ \/ // /_/ __// // / //_/ _\/ __/ / __ `__ \/ _ \ ",
        r" ___/ /__  __/\_ \/ // / ,< /  __/ /_/ / / / / / /  __/",
        r"/____/  /_/ /___/ \_,_/_/|_|\___/\__/_/_/ /_/ /_/\___/ ",
    ],
    "compact": [
        r"  [■][■][■]  S4suke_timer",
        r"  [■][■][■]  CLI Speedcubing Timer",
        r"  [■][■][■]  Ready. Set. Solve.",
    ],
}


def get_theme(name: str) -> Theme:
    return THEMES.get(name.lower(), THEMES["cyberpunk"])


def get_shape(name: str) -> Shape:
    return SHAPES.get(name.lower(), SHAPES["rounded"])


def get_banner(style: str) -> List[str]:
    return ASCII_BANNERS.get(style.lower(), ASCII_BANNERS["cube"])


def render_banner(style: str, styler: "Styler") -> List[str]:
    """Render banner lines using the active theme."""
    return [styler.c(ln, "primary", bold=True) for ln in get_banner(style)]


class Styler:
    """Applies active theme colors and shape borders consistently."""

    def __init__(self, theme_name: str, shape_name: str, color_enabled: bool = True, width: int = 68):
        self.theme = get_theme(theme_name)
        self.shape = get_shape(shape_name)
        self.color_enabled = color_enabled
        self.width = max(44, min(width, 110))

    def c(self, text: str, role: str = "text", bold: bool = False, dim: bool = False) -> str:
        if not self.color_enabled:
            return text
        color = getattr(self.theme, role, self.theme.text)
        prefix = ""
        if bold:
            prefix += BOLD
        if dim:
            prefix += DIM
        return f"{prefix}{color}{text}{RESET}"

    def strip_ansi(self, text: str) -> str:
        import re
        return re.sub(r"\x1b\[[0-9;]*m", "", text)

    def pad_visible(self, text: str, target_width: int) -> str:
        vis = len(self.strip_ansi(text))
        if vis >= target_width:
            return text
        return text + (" " * (target_width - vis))

    def top(self, title: str = "") -> str:
        s = self.shape
        inner = self.width - 2
        if title:
            label = f" {title} "
            fill = max(0, inner - len(label))
            left = fill // 2
            right = fill - left
            line = f"{s.tl}{s.h * left}{label}{s.h * right}{s.tr}"
        else:
            line = f"{s.tl}{s.h * inner}{s.tr}"
        return self.c(line, "primary", bold=True)

    def divider(self, label: str = "") -> str:
        s = self.shape
        inner = self.width - 2
        if label:
            tag = f" {label} "
            fill = max(0, inner - len(tag))
            line = f"{s.ml}{s.h * 2}{tag}{s.h * max(0, fill - 2)}{s.mr}"
        else:
            line = f"{s.ml}{s.h * inner}{s.mr}"
        return self.c(line, "primary")

    def bottom(self) -> str:
        s = self.shape
        inner = self.width - 2
        return self.c(f"{s.bl}{s.h * inner}{s.br}", "primary", bold=True)

    def row(self, content: str) -> str:
        s = self.shape
        inner = self.width - 4
        padded = self.pad_visible(content, inner)
        bar = self.c(s.v, "primary")
        return f"{bar} {padded} {bar}"

    def box(self, lines: List[str], title: str = "") -> str:
        out = [self.top(title)]
        for ln in lines:
            out.append(self.row(ln))
        out.append(self.bottom())
        return "\n".join(out)

    def bullet(self) -> str:
        return self.c(self.shape.bullet, "secondary", bold=True)
