from functools import lru_cache

import numpy as np
import pandas as pd

# Demo assumptions. Replace with documented CEA/grid data for deployment.
CI = [
    600, 580, 570, 560, 550, 540,
    520, 480, 440, 420, 400, 350,
    300, 280, 290, 320, 400, 600,
    750, 800, 780, 720, 670, 630,
]
CAP_KW = 100
SLOT = 0.25
CI_SLOT = np.repeat(np.asarray(CI, dtype=float), 4)
NORMAL_START_H = 6.0


def _pumps():
    rng = np.random.default_rng(7)
    n = 20
    df = pd.DataFrame({
        "pump_id": [f"P{i + 1:02d}" for i in range(n)],
        "crop": rng.choice(["Wheat", "Gram", "Mustard", "Peas"], n),
        "soil": rng.choice(["Loamy", "Clay", "Sandy"], n),
        "area_acres": rng.integers(2, 7, n),
        "kw": rng.choice([5.0, 7.5, 10.0], n),
        "hours": rng.choice([1.5, 1.75, 2.0, 2.25, 2.5, 3.0], n),
        "need_mm": rng.integers(10, 17, n),
    })
    df["litres"] = df["area_acres"] * 4046.86 * df["need_mm"]
    df["flow_lps"] = df["litres"] / (df["hours"] * 3600)
    return df


def _load(pumps, starts):
    load = np.zeros(96)
    for _, p in pumps.iterrows():
        s = int(starts[p.pump_id])
        n = int(round(float(p.hours) / SLOT))
        load[s:s + n] += float(p.kw)
    return load


def _place(pumps, cap):
    """Greedy scheduler: feasible first, then lowest carbon window."""
    load = np.zeros(96)
    starts = {}
    for _, p in pumps.sort_values("kw", ascending=False).iterrows():
        n = int(round(float(p.hours) / SLOT))
        options = range(32, 96 - n + 1)  # 08:00 onward
        feasible = [
            s for s in options
            if (load[s:s + n] + float(p.kw)).max() <= cap
        ]
        if feasible:
            s = min(feasible, key=lambda s: CI_SLOT[s:s + n].mean())
        else:
            s = min(options, key=lambda s: (load[s:s + n] + float(p.kw)).max())
        load[s:s + n] += float(p.kw)
        starts[p.pump_id] = int(s)
    return starts


def _mean_ci(start_h, hours):
    a = max(0, min(int(start_h / SLOT), len(CI_SLOT) - 1))
    b = max(a + 1, min(int((start_h + hours) / SLOT), len(CI_SLOT)))
    return float(CI_SLOT[a:b].mean())


@lru_cache(maxsize=1)
def simulation():
    pumps = _pumps()
    scenarios = {
        "normal": {pid: int(NORMAL_START_H / SLOT) for pid in pumps.pump_id},
        "jalmitra": _place(pumps, CAP_KW),
    }
    runs = {}
    for name, starts in scenarios.items():
        load = _load(pumps, starts)
        sched = pumps[["pump_id", "crop", "soil", "kw", "hours"]].copy()
        sched["start_h"] = [starts[p] * SLOT for p in sched.pump_id]
        sched["end_h"] = sched["start_h"] + sched["hours"]
        runs[name] = {
            "load": load,
            "schedule": sched,
            "co2_kg": float((load * SLOT * CI_SLOT).sum() / 1000),
            "peak_kw": float(load.max()),
            "energy_kwh": float((load * SLOT).sum()),
        }
    return {
        "pumps": pumps,
        "cap_kw": CAP_KW,
        "runs": runs,
        "water_litres": float(pumps.litres.sum()),
    }


def recommend(pump_id: str, rain_mm: float = 0.0):
    """Return a stable recommendation schema used by Farm Advisor."""
    sim = simulation()
    if pump_id not in set(sim["pumps"]["pump_id"]):
        raise ValueError(f"Unknown pump_id: {pump_id}")

    p = sim["pumps"].set_index("pump_id").loc[pump_id]
    jal = sim["runs"]["jalmitra"]
    schedule = jal["schedule"].set_index("pump_id")
    start_h = float(schedule.loc[pump_id, "start_h"])

    rain_mm = max(0.0, float(rain_mm))
    effective_rain = 0.8 * rain_mm
    net_mm = max(float(p.need_mm) - effective_rain, 0.0)
    irrigate = net_mm > 0
    scale = (net_mm / float(p.need_mm)) if float(p.need_mm) > 0 else 0.0
    hours = float(p.hours) * scale

    hourly_load = jal["load"].reshape(24, 4).mean(axis=1)
    hourly = pd.DataFrame({
        "hour": range(24),
        "carbon_intensity": CI,
        "feeder_load_kw": hourly_load,
        "rain_mm": [rain_mm if h == 21 else 0.0 for h in range(24)],
    })

    out = {
        "pump_id": pump_id,
        "crop": str(p.crop),
        "soil": str(p.soil),
        "area_acres": int(p.area_acres),
        "pump_kw": float(p.kw),
        "decision": "IRRIGATE" if irrigate else "SKIP",
        "need_mm": float(p.need_mm),
        "net_need_mm": float(net_mm),
        "rain_mm": rain_mm,
        "normal_start_h": NORMAL_START_H,
        "hourly": hourly,
        "cap_kw": sim["cap_kw"],
        "start_h": start_h,
        "duration_h": hours,
        "water_litres": float(p.litres * scale),
        "ci_at_start": float(CI[min(int(start_h), 23)]),
        "co2_normal_kg": 0.0,
        "co2_jalmitra_kg": 0.0,
        "reasons": [],
    }

    # Stable reason keys: UI can never crash because a key is absent.
    out["reasons"] = [
        {"key": "need", "ok": bool(irrigate)},
        {"key": "rain", "ok": bool(rain_mm < 5)},
        {"key": "carbon", "ok": bool(out["ci_at_start"] < float(np.mean(CI)))},
        {"key": "feeder", "ok": bool(jal["load"][min(int(start_h / SLOT), 95)] <= sim["cap_kw"])},
    ]

    if irrigate:
        out["co2_normal_kg"] = float(
            p.kw * hours * _mean_ci(NORMAL_START_H, hours) / 1000
        )
        out["co2_jalmitra_kg"] = float(
            p.kw * hours * _mean_ci(start_h, hours) / 1000
        )

    return out
