from dataclasses import dataclass, field
import math
import random


def pick_room_size(rng: random.Random, minw: int, maxw: int, minh: int, maxh: int,
                   max_aspect: float | None = None) -> tuple[int, int]:
    """Random room (width, height) within the given bounds.

    max_aspect: if set, the longer side is at most max_aspect times the shorter one.
    If the width and height ranges are too far apart to satisfy it, it is ignored for that room.
    """
    if max_aspect is None:
        w = rng.randint(minw, maxw)
        return w, rng.randint(minh, maxh)
    # only widths that some allowed height can pair with; then a valid height always exists
    wlo = max(minw, math.ceil(minh / max_aspect))
    whi = min(maxw, math.floor(maxh * max_aspect))
    if wlo > whi:
        return rng.randint(minw, maxw), rng.randint(minh, maxh)
    w = rng.randint(wlo, whi)
    lo = max(minh, math.ceil(w / max_aspect))
    hi = min(maxh, math.floor(w * max_aspect))
    if lo > hi:
        return w, rng.randint(minh, maxh)
    return w, rng.randint(lo, hi)

@dataclass
class Room:
    id: int
    x: int
    y: int
    width: int
    height: int

    @property
    def centre(self) -> tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)

@dataclass
class Map:
    m: int = 80
    n: int = 80
    minw: int = 6
    maxw: int = 15
    minh: int = 6
    maxh: int = 15

    rooms: list[Room] = field(default_factory=list)
    grid: list[list[int]] = field(init=False)

    def __post_init__(self):
        self.grid = [[0 for _ in range(self.n)] for _ in range(self.m)]