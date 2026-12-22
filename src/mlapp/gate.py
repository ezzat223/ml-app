"""Decide whether a model is good enough, alone and against the one in prod."""

import math
from dataclasses import dataclass, field
from typing import Any

FLOORS = {"f1": 0.95, "roc_auc": 0.98}
TOLERANCE = 0.01
EPSILON = 1e-9  # keeps a drop of exactly TOLERANCE from failing on float rounding


@dataclass(frozen=True)
class GateResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _metric(metrics: dict[str, Any], name: str) -> float:
    value = metrics.get(name)
    return float(value) if isinstance(value, int | float) else math.nan


def check(candidate: dict[str, Any], champion: dict[str, Any] | None) -> GateResult:
    reasons, warnings = [], []
    for name, floor in FLOORS.items():
        value = _metric(candidate, name)
        if not value >= floor:  # written this way so NaN fails
            reasons.append(f"{name}={value:.4f} is below the floor {floor}")

    if champion is not None:
        if candidate.get("holdout_id") != champion.get("holdout_id"):
            warnings.append("holdout data changed: the comparison with prod was skipped")
        else:
            for name in FLOORS:
                value, best = _metric(candidate, name), _metric(champion, name)
                if not value >= best - TOLERANCE - EPSILON:
                    reasons.append(f"{name}={value:.4f} is worse than prod ({best:.4f})")
    return GateResult(not reasons, reasons, warnings)
