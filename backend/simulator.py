from datetime import date, timedelta
import numpy as np

from backend.data import CROPS, SOIL_TAW_MM_PER_M, METHOD_EFFICIENCY, kc_for, hours_between 
from backend.carbon import hourly_ci
from backend.weather import get_history

KW_PER_HP = 0.7457
EVENING_PEAK = set(range(18, 23))          # assumed evening peak 18:00 to 23:00
DEFAULT_WINDOWS = [(10, 16), (18, 0)]      # feeder supply: 10-16 and 18-24 (12 hours/day)


def generate_farms(n, seed, start_day):
    """Synthetic farms and pumps."""
    rng = np.random.default_rng(seed)
    crops, soils = list(CROPS), list(SOIL_TAW_MM_PER_M)
    farms = []
    for i in range(n):
        crop = crops[int(rng.integers(len(crops)))]
        age = int(rng.integers(0, max(2, int(sum(CROPS[crop]["stages"]) * 0.6))))
        hp = float(rng.choice([3, 5, 7.5, 10]))
        farms.append({
            "id": i + 1,
            "crop": crop,
            "soil": soils[int(rng.integers(len(soils)))],
            "method": str(rng.choice(["flood", "flood", "sprinkler", "drip"])),
            "area_acre": round(float(rng.uniform(0.5, 2.5)), 1),
            "hp": hp,
            "flow_lph": int(hp * rng.uniform(7000, 9000)),
            "sowing_date": start_day - timedelta(days=age),
            "init_frac": float(rng.uniform(0.2, 0.9)),   # how dry the soil is on day 1
        })
    return farms


def build_events(farms, dates, et0, rain, max_hours):
    """For each day: which pumps must run and for how many hours (same for both runs)."""
    events = [[] for _ in dates]
    for f in farms:
        c = CROPS[f["crop"]]
        taw = SOIL_TAW_MM_PER_M[f["soil"]] * c["root_m"]
        raw = c["p"] * taw
        eff = METHOD_EFFICIENCY[f["method"]]
        area_m2 = f["area_acre"] * 4046.86
        dep = f["init_frac"] * raw
        for d, day in enumerate(dates):
            kc = kc_for(f["crop"], (day - f["sowing_date"]).days)
            dep = min(max(dep + et0[d] * kc - 0.8 * rain[d], 0.0), taw)
            if dep >= raw and rain[d] < 5:
                hours = min(dep / eff * area_m2 / f["flow_lph"], max_hours)
                dep = max(0.0, dep - hours * f["flow_lph"] * eff / area_m2)
                events[d].append((f["id"] - 1, hours))
    return events


def schedule_day(events, kws, allowed, ci, mode, baseline_start, cap, alpha):
    """Returns plan [(pump, [hours], fraction)], hourly load, cap overflow count."""
    load = [0.0] * 24
    plan, over = [], 0
    allowed_list = sorted(allowed)

    if mode == "normal":
        # everyone starts together at the fixed hour (or the next hour with power)
        order = sorted(allowed_list, key=lambda h: (h - baseline_start) % 24)
        for idx, hrs in events:
            n = int(np.ceil(hrs - 1e-9))
            chosen = order[:n]
            for h in chosen:
                load[h] += kws[idx]
            plan.append((idx, chosen, hrs / n))
    else:
        # JalMitra: cleanest hours, but spread out so the feeder cap is not exceeded
        for idx, hrs in sorted(events, key=lambda e: -e[1]):
            n = int(np.ceil(hrs - 1e-9))
            chosen = []
            for _ in range(n):
                options = [h for h in allowed_list if h not in chosen and load[h] + kws[idx] <= cap]
                if options:
                    h = min(options, key=lambda x: ci[x] * (1 + alpha * load[x] / cap))
                else:   # no room under the cap: use the least loaded hour and count it
                    rest = [h for h in allowed_list if h not in chosen]
                    h = min(rest, key=lambda x: load[x])
                    over += 1
                chosen.append(h)
                load[h] += kws[idx]
            plan.append((idx, chosen, hrs / n))
    return plan, load, over


def simulate(n_pumps=20, days=30, lat=23.0, lon=76.7, windows=None,
             baseline_start=18, cap_percent=60, alpha=0.3, seed=42):
    windows = windows or DEFAULT_WINDOWS
    allowed = set()
    for s, e in windows:
        allowed |= hours_between(s, e)

    # weather: real history, or synthetic if the API is unreachable
    end = date.today() - timedelta(days=7)
    start = end - timedelta(days=days - 1)
    try:
        times, et0, rain = get_history(lat, lon, start, end)
        dates = [date.fromisoformat(t) for t in times]
        source = "open-meteo"
    except Exception:
        rng = np.random.default_rng(seed)
        dates = [start + timedelta(days=i) for i in range(days)]
        et0 = [float(x) for x in rng.uniform(2.5, 5.0, days)]
        rain = [float(x) if rng.random() < 0.1 else 0.0 for x in rng.uniform(5, 25, days)]
        source = "synthetic"
    days = len(dates)

    farms = generate_farms(n_pumps, seed, dates[0])
    kws = [f["hp"] * KW_PER_HP for f in farms]
    cap = cap_percent / 100 * sum(kws)
    ci = hourly_ci()
    events = build_events(farms, dates, et0, rain, len(allowed))

    results = {}
    for mode in ("normal", "jalmitra"):
        co2 = kwh = evening = litres = peak = 0.0
        over = 0
        profile = np.zeros(24)
        for ev in events:
            if not ev:
                continue
            plan, load, o = schedule_day(ev, kws, allowed, ci, mode, baseline_start, cap, alpha)
            over += o
            peak = max(peak, max(load))
            profile += load
            for idx, chosen, frac in plan:
                litres += frac * len(chosen) * farms[idx]["flow_lph"]
                for h in chosen:
                    e = kws[idx] * frac
                    kwh += e
                    co2 += e * ci[h] / 1000
                    if h in EVENING_PEAK:
                        evening += e
        results[mode] = {
            "co2_kg": round(float(co2), 1), "peak_kw": round(float(peak), 1),
            "water_litres": round(float(litres)), "energy_kwh": round(float(kwh), 1),
            "evening_peak_kwh": round(float(evening), 1), "cap_overflow_hours": over,
            "_profile": [round(float(x) / days, 2) for x in profile],
        }

    n, j = results["normal"], results["jalmitra"]

    def pct(a, b):
        return round(100 * (b - a) / a, 1) if a > 0 else 0.0

    return {
        "settings": {"pumps": n_pumps, "days": days, "feeder_cap_kw": round(cap, 1),
                     "total_connected_kw": round(sum(kws), 1), "baseline_start_hour": baseline_start},
        "weather_source": source,
        "irrigation_events": sum(len(e) for e in events),
        "normal": {k: v for k, v in n.items() if k != "_profile"},
        "jalmitra": {k: v for k, v in j.items() if k != "_profile"},
        "change_percent": {"co2": pct(n["co2_kg"], j["co2_kg"]),
                           "peak_kw": pct(n["peak_kw"], j["peak_kw"]),
                           "evening_kwh": pct(n["evening_peak_kwh"], j["evening_peak_kwh"])},
        "water_equal": abs(n["water_litres"] - j["water_litres"]) <= 1,
        "hourly_profile_kw": {"normal": n["_profile"], "jalmitra": j["_profile"]},
        "farms": [{"id": f["id"], "crop": f["crop"], "soil": f["soil"], "method": f["method"],
                   "area_acre": f["area_acre"], "pump_hp": f["hp"], "flow_lph": f["flow_lph"]}
                  for f in farms],
    }