"""Random scramble generator for S4suke_timer.

Generates valid non-redundant move sequences for 2x2, 3x3, 4x4, 5x5,
Pyraminx, and Skewb without external dependencies.

copyright (C) 2026 Neal Goko/ sasukeblack
"""

from __future__ import annotations

import random
from typing import Dict, List, Tuple

MODIFIERS = ("", "'", "2")

# Face -> axis mapping prevents redundant consecutive/same-axis sequences
NXN_AXES: Dict[str, int] = {
    "R": 0, "L": 0, "Rw": 0, "Lw": 0,
    "U": 1, "D": 1, "Uw": 1, "Dw": 1,
    "F": 2, "B": 2, "Fw": 2, "Bw": 2,
}


def _gen_nxn(faces: Tuple[str, ...], length: int, rng: random.Random) -> str:
    moves: List[str] = []
    prev_face = ""
    prev_axis = -1
    same_axis_count = 0

    for _ in range(length):
        while True:
            face = rng.choice(faces)
            axis = NXN_AXES[face]
            if face == prev_face:
                continue
            if axis == prev_axis and same_axis_count >= 2:
                continue
            if axis == prev_axis:
                # Allow opposite face once (e.g. R L), avoid R L R
                same_axis_count += 1
            else:
                same_axis_count = 1
            prev_face = face
            prev_axis = axis
            moves.append(face + rng.choice(MODIFIERS))
            break

    return " ".join(moves)


def _gen_pyraminx(rng: random.Random) -> str:
    faces = ("R", "L", "U", "B")
    mods = ("", "'")
    moves: List[str] = []
    prev = ""
    for _ in range(11):
        face = rng.choice([f for f in faces if f != prev])
        prev = face
        moves.append(face + rng.choice(mods))
    for tip in ("r", "l", "u", "b"):
        choice = rng.choice(("", "", "'"))
        if choice or rng.random() < 0.5:
            moves.append(tip + ("" if choice == "" else "'"))
    return " ".join(moves[:15])


def _gen_skewb(rng: random.Random) -> str:
    faces = ("R", "L", "U", "B")
    mods = ("", "'")
    moves: List[str] = []
    prev = ""
    for _ in range(11):
        face = rng.choice([f for f in faces if f != prev])
        prev = face
        moves.append(face + rng.choice(mods))
    return " ".join(moves)


def generate_scramble(event: str = "3x3", seed: int | None = None) -> str:
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    ev = event.lower().strip()
    if ev == "2x2":
        return _gen_nxn(("R", "U", "F"), 11, rng)
    if ev == "3x3":
        return _gen_nxn(("R", "L", "U", "D", "F", "B"), 20, rng)
    if ev == "4x4":
        return _gen_nxn(("R", "L", "U", "D", "F", "B", "Rw", "Uw", "Fw"), 40, rng)
    if ev == "5x5":
        return _gen_nxn(("R", "L", "U", "D", "F", "B", "Rw", "Lw", "Uw", "Dw", "Fw", "Bw"), 60, rng)
    if ev == "pyraminx":
        return _gen_pyraminx(rng)
    if ev == "skewb":
        return _gen_skewb(rng)
    return _gen_nxn(("R", "L", "U", "D", "F", "B"), 20, rng)
