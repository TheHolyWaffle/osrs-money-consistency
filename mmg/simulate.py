import numpy as np

HORIZONS = (1, 10, 50)
SAMPLES = 50_000


def analyse(method: dict, rng: np.random.Generator) -> dict:
    """Model outputs received at least once per action as guaranteed, rarer ones as Poisson per unit.

    Pages without per-action amounts fall back to "at least once per hour".
    """
    inputs = sum(x["value_hr"] for x in method["input"])
    outputs = [x for x in method["output"] if x["qty_hr"] > 0]
    gross = sum(x["value_hr"] for x in outputs)
    ev = gross - inputs

    drops = []
    for x in outputs:
        guaranteed = x["per_action"] >= 1 if x["per_action"] is not None else x["qty_hr"] >= 1
        rare = x["qty_hr"] < 1
        drops.append({**x, "unit": x["value_hr"] / x["qty_hr"], "random": not guaranteed, "rare": rare})

    fixed = sum(d["value_hr"] for d in drops if not d["random"])
    random = [d for d in drops if d["random"]]
    lam = np.array([d["qty_hr"] for d in random])
    unit = np.array([d["unit"] for d in random])

    sd_1h = float(np.sqrt((lam * unit**2).sum())) if random else 0.0
    result = {
        "ev": ev,
        "gross": gross,
        "inputs": inputs,
        "fixed": fixed,
        "floor": sum(d["value_hr"] for d in drops if not d["rare"]) - inputs,
        "luck_share": sum(d["value_hr"] for d in drops if d["rare"]) / gross if gross else 0.0,
        "turnover": gross / ev if ev > 0 else None,
        "hours_to_10pct": (sd_1h / (0.1 * ev)) ** 2 if ev > 0 else None,
        "drops": sorted(
            ({k: d[k] for k in ("name", "qty_hr", "unit", "value_hr", "rare", "random")} for d in drops),
            key=lambda d: -d["value_hr"],
        ),
    }
    for hours in HORIZONS:
        total = np.full(SAMPLES, float(fixed * hours))
        for l, u in zip(lam, unit):
            total += rng.poisson(l * hours, SAMPLES) * u
        per_hour = total / hours - inputs
        p10, p50 = np.percentile(per_hour, [10, 50])
        result[f"p10_{hours}h"] = float(p10)
        result[f"p50_{hours}h"] = float(p50)
    return result
