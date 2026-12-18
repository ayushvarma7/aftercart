"""Creative and layout optimization: a second-stage bandit that picks how an offer is presented.

After the engine picks WHICH offer to show, this picks HOW: one of a few creative treatments
crossed with a few layouts, with Thompson sampling over Beta posteriors per device. The system
does not know which treatment works for whom; it learns from accept/decline feedback.
"""

from __future__ import annotations

import threading

import numpy as np

CREATIVES = ("plain", "urgency", "social")
LAYOUTS = ("card", "compact", "banner")
ARMS: tuple[tuple[str, str], ...] = tuple((c, lay) for c in CREATIVES for lay in LAYOUTS)
DEFAULT_ARM = ("plain", "card")
DEVICES = ("mobile", "desktop", "tablet")


class CreativeBandit:
    def __init__(self, seed: int = 0) -> None:
        self._mu = threading.Lock()
        # own stream: draws here must not shift the engine's rng, which keeps runs comparable
        self._rng = np.random.default_rng([seed, 7919])
        self.a = {d: np.ones(len(ARMS)) for d in DEVICES}
        self.b = {d: np.ones(len(ARMS)) for d in DEVICES}
        self.n = {d: np.zeros(len(ARMS), dtype=int) for d in DEVICES}

    def choose(self, device: str) -> tuple[str, str]:
        d = device if device in self.a else "desktop"
        with self._mu:
            draw = self._rng.beta(self.a[d], self.b[d])
        return ARMS[int(np.argmax(draw))]

    def update(self, device: str, arm: tuple[str, str], accepted: bool) -> None:
        d = device if device in self.a else "desktop"
        i = ARMS.index(arm)
        with self._mu:
            if accepted:
                self.a[d][i] += 1
            else:
                self.b[d][i] += 1
            self.n[d][i] += 1

    def summary(self) -> dict[str, list[dict[str, float | str | int]]]:
        with self._mu:
            return {
                d: [
                    {
                        "creative": c,
                        "layout": lay,
                        "shown": int(self.n[d][i]),
                        "rate": float(self.a[d][i] / (self.a[d][i] + self.b[d][i])),
                    }
                    for i, (c, lay) in enumerate(ARMS)
                ]
                for d in DEVICES
            }
