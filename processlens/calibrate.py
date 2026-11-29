"""Turn a ticket's raw confidence (its weakest step's Wilson bound) into the probability it is handled exactly
right, using isotonic regression fit on a held-out slice of history. Wilson bounds are deliberately cautious
and the weakest-step rule compounds that, so raw scores understate accuracy; calibration fixes the scale
without changing the order, so automate/escalate decisions mean what they say ("0.95" means 95%)."""
from __future__ import annotations

import numpy as np
from sklearn.isotonic import IsotonicRegression


class Calibrator:
    def __init__(self):
        self.iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
        self.fitted = False

    def fit(self, raw: list[float], correct: list[bool]) -> "Calibrator":
        self.iso.fit(np.array(raw), np.array(correct, dtype=float))
        self.fitted = True
        return self

    def __call__(self, raw: float) -> float:
        return float(self.iso.predict([raw])[0]) if self.fitted else raw
