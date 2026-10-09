import logging
import math
from datetime import date, datetime, timedelta
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.models import RecommendRequest, SimulateRequest
from backend.data import CROPS, SOIL_TAW_MM_PER_M, METHOD_EFFICIENCY, AREA_TO_M2, kc_for, hours_between
from backend.weather import get_weather
from backend.carbon import hourly_ci
from backend.scheduler import available_intervals, integrate_hourly, schedule_fractional
from backend.i18n import LABELS, FIELDS, CROP_ALIASES, tr
from backend.simulator import simulate

LANGS = ("en", "hi")
PEAK = set(range(18, 23))   # assumed evening peak: 18:00 to 23:00
logger = logging.getLogger(__name__)

app = FastAPI(title="JalMitra API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/options")
def options():
    out = {k: [{"code": c, "en": v[0], "hi": v[1]} for c, v in d.items()] for k, d in LABELS.items()}
    out["fields"] = {k: {"en": v[0], "hi": v[1]} for k, v in FIELDS.items()}
    return out

# ---------- text helpers ----------
def day_label(h, lang):
    d = h // 24
    if d == 0:
        return tr("today", lang)
    if d == 1:
        return tr("tomorrow", lang)
    return tr("inndays", lang, n=d)

def _clock_label(offset):
    minutes = int(round(offset * 60))
    hour, minute = divmod(minutes, 60)
    return f"{(hour % 24):02d}:{minute:02d}"

def fmt_runs(runs, lang):
    formatted = []
    for start, end in runs or []:
        formatted.append(
            f"{day_label(start, lang)} {_clock_label(start)}–"
            f"{day_label(end - 1e-9, lang)} {_clock_label(end)}"
        )
    return ", ".join(formatted)

def build_text(decision, reason_key=None, reason_kw=None, runs=None, hours=None):
    out = {}
    for lang in LANGS:
        decision_key = {"SKIP": "d_skip", "DELAY": "d_delay", "IRRIGATE": "d_irrigate"}[decision]
        t = {"decision_text": tr(decision_key, lang)}
        if reason_key:
            reason = tr(reason_key, lang, **(reason_kw or {}))
            t["reason"] = reason
            if decision == "SKIP":
                t["message"] = tr("m_skip", lang, reason=reason)
                t["next_action"] = tr("m_skip_next", lang)
            elif decision == "DELAY":
                t["message"] = tr("m_delay", lang, reason=reason)
                t["next_action"] = tr("m_delay_next", lang)
        else:
            plan = fmt_runs(runs, lang)
            t["reason"] = tr("m_irrigate_reason", lang)
            t["plan"] = plan
            t["message"] = tr("m_plan", lang, plan=plan, hours=round(hours, 1))
            t["next_action"] = tr("m_irrigate_next", lang)
        out[lang] = t
    return out

def impact_text(lang, kg, pct, peak):
    if kg <= 0:
        return tr("m_impact_none", lang)
    text = tr("m_impact_co2", lang, pct=pct, kg=kg)
    if peak > 0:
        text += " " + tr("m_impact_peak", lang, peak=peak)
    return text + " " + tr("m_impact_same", lang)

# ---------- shared calculation ----------

def analyze(req: RecommendRequest):
    f, p, s = req.farm, req.pump, req.supply

    crop = CROP_ALIASES.get(f.crop.strip().lower(), f.crop.strip().lower())
    if crop not in CROPS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported crop. Choose from {list(CROPS)}"
        )

    # Get weather data for evapotranspiration and the default rain forecast.
    ref = f.last_irrigation_date or f.sowing_date
    past = min(max((date.today() - ref).days, 0), 30)

    if f.soil_moisture_percent is None or f.rain_forecast_mm is None:
        try:
            days, et0, rain = get_weather(f.latitude, f.longitude, past)
        except Exception as exc:
            logger.exception("Weather service failed during irrigation analysis")
            raise HTTPException(
                status_code=502,
                detail="Weather service unavailable, try again."
            ) from exc
        if len(days) < 3 or len(et0) < 3 or len(rain) < 3:
            logger.error("Weather service returned insufficient data for irrigation analysis")
            raise HTTPException(status_code=502, detail="Weather data is incomplete, try again.")
        today_i = len(days) - 3
    else:
        days, et0, rain = [], [], []
        today_i = -1

    # Estimate the soil's available water capacity.
    taw = SOIL_TAW_MM_PER_M[f.soil.value] * CROPS[crop]["root_m"]
    raw = CROPS[crop]["p"] * taw

    # Estimate soil-water depletion.
    # If the user provides soil moisture, use it as a percentage-based
    # estimate. Otherwise, calculate depletion from the weather data.
    if f.soil_moisture_percent is not None:
        moisture = f.soil_moisture_percent / 100.0
        depletion = taw * (1.0 - moisture)
    else:
        depletion = 0.0

        for i in range(today_i + 1):
            d = date.fromisoformat(days[i])
            kc = kc_for(crop, (d - f.sowing_date).days)

            depletion += (
                (et0[i] or 0) * kc
                - 0.8 * (rain[i] or 0)
            )
            depletion = min(max(depletion, 0.0), taw)

    # Adjust the estimated demand for the crop's growth stage.
    stage = (f.growth_stage or "").strip().lower()

    stage_factors = {
        "sowing / establishment": 0.75,
        "vegetative": 1.0,
        "flowering": 1.15,
        "grain / fruit development": 1.10,
        "maturity": 0.70,
    }

    stage_factor = stage_factors.get(stage, 1.0)
    depletion = min(max(depletion * stage_factor, 0.0), taw)

    # Use the farmer's rain forecast when provided; otherwise use
    # the weather service's forecast for the next two days.
    if f.rain_forecast_mm is not None:
        rain_next = f.rain_forecast_mm
    else:
        rain_next = sum(
            (r or 0) for r in rain[today_i + 1:]
        )

    now = datetime.now().replace(second=0, microsecond=0)
    midnight = now.replace(hour=0, minute=0)
    now_offset = (now - midnight).total_seconds() / 3600
    horizon = now_offset + s.max_delay_hours
    allowed = set()
    for window in s.windows:
        allowed |= hours_between(window.start_hour, window.end_hour)
    intervals = available_intervals(allowed, now_offset, horizon)
    available = sum(end - start for start, end, _ in intervals)
    shaft_kw = p.power_hp * 0.7457
    kw = shaft_kw / (p.efficiency_percent / 100.0) if p.efficiency_percent else shaft_kw
    base = {
        "default_language": req.language,
        "depletion_mm": round(depletion, 1),
        "trigger_mm": round(raw, 1),
        "rain_next_2_days_mm": round(rain_next, 1),
        "soil_moisture_percent": f.soil_moisture_percent,
        "growth_stage": f.growth_stage,
        "energy_source": p.energy_source,
        "water_litres": None,
        "pump_hours": None,
        "available_hours": round(available, 2),
        "required_hours": None,
        "pump_power_kw": round(kw, 3),
        "pump_flow_lph": round(p.flow_lph, 2),
        "efficiency_percent": p.efficiency_percent,
        "feeder_id": p.feeder_id,
        "feeder_cap_kw": p.feeder_cap_kw,
        "energy_kwh": None,
        "estimated_cost": None,
        "schedule": [],
        "next_feasible_schedule": None,
        "additional_wait_hours": None,
        "reassessment_time": None,
        "plan_date": midnight.date().isoformat(),
        "planning_start_time": now.isoformat(timespec="minutes"),
        "reason_code": None,
        "supply_windows": [
            {"start_hour": window.start_hour, "end_hour": window.end_hour}
            for window in s.windows
        ],
        "max_delay_hours": s.max_delay_hours,
    }

    # Avoid irrigation if sufficient rain is expected.
    if rain_next >= 5:
        base["reason_code"] = "rain"
        return {
            "status": "SKIP",
            "reason_key": "rain",
            "base": base,
            "plan_date": midnight.date(),
        }

    # Skip irrigation when estimated depletion is below the crop threshold.
    if depletion < raw:
        base["reason_code"] = "enough"
        return {
            "status": "SKIP",
            "reason_key": "enough",
            "base": base,
            "plan_date": midnight.date(),
        }

    # Calculate the irrigation water requirement.
    area_m2 = f.area * AREA_TO_M2[f.area_unit.value]

    litres = (
        depletion
        / METHOD_EFFICIENCY[f.method.value]
        * area_m2
    )

    hours = litres / p.flow_lph
    scheduled_hours = math.ceil(hours * 60 - 1e-9) / 60

    ci = hourly_ci()

    base.update({
        "water_litres": round(litres),
        "pump_hours": round(hours, 4),
        "available_hours": round(available, 2),
        "required_hours": round(scheduled_hours, 4),
        "pump_power_kw": round(kw, 3),
        "pump_flow_lph": round(p.flow_lph, 2),
        "efficiency_percent": p.efficiency_percent,
        "feeder_id": p.feeder_id,
        "feeder_cap_kw": p.feeder_cap_kw,
        "energy_kwh": round(kw * hours, 3),
        "estimated_cost": None,
        "schedule": [],
        "next_feasible_schedule": None,
        "additional_wait_hours": None,
    })

    if p.feeder_cap_kw is not None and kw > p.feeder_cap_kw:
        base["reason_code"] = "capacity"
        return {
            "status": "NOT_ENOUGH",
            "base": base,
            "hours": hours,
            "scheduled_hours": scheduled_hours,
            "have": available,
            "need": scheduled_hours,
            "reason_key": "capacity",
            "reason_kw": {"power": round(kw, 2), "limit": round(p.feeder_cap_kw, 2)},
            "plan_date": midnight.date(),
        }

    grid_power = p.energy_source in (None, "Grid electricity")
    chosen = (
        schedule_fractional(ci, scheduled_hours, intervals)
        if grid_power else _earliest_schedule(scheduled_hours, intervals)
    )
    if chosen is None:
        base["reason_code"] = "notenough"
        return {
            "status": "NOT_ENOUGH",
            "base": base,
            "hours": hours,
            "scheduled_hours": scheduled_hours,
            "have": available,
            "need": scheduled_hours,
            "reason_key": "notenough",
            "reason_kw": {"have": round(available, 2), "need": round(scheduled_hours, 2)},
            "plan_date": midnight.date(),
        }

    baseline = _earliest_schedule(scheduled_hours, intervals) if grid_power else chosen

    return {
        "status": "IRRIGATE",
        "base": base,
        "hours": hours,
        "scheduled_hours": scheduled_hours,
        "litres": litres,
        "kw": kw,
        "ci": ci,
        "chosen": chosen,
        "baseline": baseline,
        "plan_date": midnight.date(),
    }


def _localized_field(text, field):
    return {lang: text[lang][field] for lang in LANGS if field in text[lang]}


def _schedule_payload(runs, plan_date, water_litres, pump_kw, total_duration):
    schedule = []
    plan_start = date.fromisoformat(plan_date) if isinstance(plan_date, str) else plan_date
    for start, end in runs:
        start_minute = int(round(start * 60))
        end_minute = int(round(end * 60))
        start_day, start_of_day = divmod(start_minute, 24 * 60)
        end_day, end_of_day = divmod(end_minute, 24 * 60)
        duration = end - start
        schedule.append({
            "day_offset": start_day,
            "date": (plan_start + timedelta(days=start_day)).isoformat(),
            "start_hour": (start_of_day // 60),
            "start_minute": start_of_day % 60,
            "end_day_offset": end_day,
            "end_date": (plan_start + timedelta(days=end_day)).isoformat(),
            "end_hour": end_of_day // 60,
            "end_minute": end_of_day % 60,
            "duration_hours": round(duration, 4),
            "water_litres": round(water_litres * duration / total_duration, 1),
            "energy_kwh": round(pump_kw * duration, 3),
        })
    return schedule


def _earliest_schedule(hours_needed, intervals):
    remaining = hours_needed
    runs = []
    for start, end, _ in sorted(intervals):
        duration = min(end - start, remaining)
        if duration > 0:
            runs.append((start, start + duration))
            remaining -= duration
        if remaining <= 1e-9:
            break
    return runs if remaining <= 1e-7 else None


# ---------- endpoint 1: the result ----------
@app.post("/recommend")
def recommend(req: RecommendRequest):
    a = analyze(req)
    base = a["base"]

    if a["status"] == "SKIP":
        text = build_text("SKIP", reason_key=a["reason_key"])
        return {
            "decision": "SKIP",
            "reason_code": a["reason_key"],
            "reason": _localized_field(text, "reason"),
            "next_action": _localized_field(text, "next_action"),
            "text": text,
            **base,
        }

    if a["status"] == "NOT_ENOUGH":
        text = build_text(
            "DELAY",
            reason_key=a["reason_key"],
            reason_kw=a["reason_kw"],
        )
        return {
            "decision": "DELAY",
            "reason_code": a["reason_key"],
            "reason": _localized_field(text, "reason"),
            "next_action": _localized_field(text, "next_action"),
            "pump_hours": round(a["hours"], 4),
            "available_hours": round(a["have"], 2),
            "required_hours": round(a["need"], 4),
            "text": text,
            **base,
        }

    schedule = _schedule_payload(
        a["chosen"], a["plan_date"], a["litres"], a["kw"], a["scheduled_hours"]
    )
    text = build_text(
        "IRRIGATE", runs=a["chosen"], hours=a["scheduled_hours"]
    )
    base["reason_code"] = "trigger_exceeded"
    base["schedule"] = schedule
    base["water_litres"] = round(a["litres"])
    base["pump_hours"] = round(a["hours"], 4)
    base["required_hours"] = round(a["scheduled_hours"], 4)
    base["energy_kwh"] = round(a["kw"] * a["scheduled_hours"], 3)
    return {
        "decision": "IRRIGATE",
        "reason_code": "trigger_exceeded",
        "reason": _localized_field(text, "reason"),
        "next_action": _localized_field(text, "next_action"),
        "text": text,
        **base,
    }

# ---------- endpoint 2: the impact (separate card) ----------
@app.post("/impact")
def impact(req: RecommendRequest):
    a = analyze(req)
    base = a["base"]
    problem = "05.1 When the Grid Trembles: Carbon-Aware Infrastructure"

    if a["status"] in ("SKIP", "NOT_ENOUGH"):
        decision = "SKIP" if a["status"] == "SKIP" else "DELAY"
        reason_key = a.get("reason_key")
        reason_kw = a.get("reason_kw")
        decision_text = build_text(decision, reason_key=reason_key, reason_kw=reason_kw)
        impact_message = {
            lang: (
                tr("m_skip_impact", lang) if decision == "SKIP"
                else decision_text[lang]["message"]
            )
            for lang in LANGS
        }
        impact_texts = {
            lang: {
                "impact": impact_message[lang],
                "assumption": tr("m_assumption", lang),
            }
            for lang in LANGS
        }
        return {
            "decision": decision,
            "reason_code": reason_key,
            "reason": _localized_field(decision_text, "reason"),
            "next_action": _localized_field(decision_text, "next_action"),
            "text": impact_texts,
            "default_language": base["default_language"],
            "impact": None,
            **base,
        }

    ci, kw, hours = a["ci"], a["kw"], a["scheduled_hours"]
    baseline, optimized = a["baseline"], a["chosen"]
    grid_power = req.pump.energy_source in (None, "Grid electricity")
    schedule = _schedule_payload(
        optimized, a["plan_date"], a["litres"], kw, hours
    )
    base.update({
        "schedule": schedule,
        "water_litres": round(a["litres"]),
        "pump_hours": round(a["hours"], 4),
        "required_hours": round(hours, 4),
        "energy_kwh": round(kw * hours, 3),
        "reason_code": "trigger_exceeded",
    })

    def stats(runs):
        energy_intensity = integrate_hourly(ci, runs)
        evening_duration = 0.0
        for start, end in runs:
            cursor = start
            while cursor < end - 1e-9:
                hour = math.floor(cursor)
                boundary = min(end, hour + 1)
                if hour % 24 in PEAK:
                    evening_duration += boundary - cursor
                cursor = boundary
        return {
            "co2_kg": round(kw * energy_intensity / 1000, 2) if grid_power else None,
            "avg_carbon_intensity_g_per_kwh": round(energy_intensity / hours) if grid_power else None,
            "evening_peak_hours": round(evening_duration, 2),
        }

    normal, jal = stats(baseline), stats(optimized)
    saved = round(normal["co2_kg"] - jal["co2_kg"], 2) if grid_power else None
    pct = (
        round(100 * saved / normal["co2_kg"], 1)
        if saved is not None and normal["co2_kg"] > 0 else None
    )
    peak_avoided = round(normal["evening_peak_hours"] - jal["evening_peak_hours"], 2)
    text = {
        lang: {
            "impact": impact_text(lang, saved, pct, peak_avoided)
            if saved is not None else tr("m_impact_non_grid", lang),
            "assumption": tr("m_assumption", lang),
        }
        for lang in LANGS
    }
    return {
        "decision": "IRRIGATE",
        "reason_code": "trigger_exceeded",
        "reason": {
            lang: tr("m_irrigate_reason", lang) for lang in LANGS
        },
        "next_action": {lang: tr("m_irrigate_next", lang) for lang in LANGS},
        "text": text,
        "default_language": base["default_language"],
        "impact": {
            "problem_statement": problem,
            "energy_kwh": round(kw * hours, 3),
            "water_delivered_litres_normal": round(a["litres"]),
            "water_delivered_litres_jalmitra": round(a["litres"]),
            "normal_pumping": normal,
            "jalmitra": jal,
            "co2_saved_kg": saved,
            "co2_reduction_percent": pct,
            "evening_peak_hours_avoided": peak_avoided,
            "carbon_profile": "assumed" if grid_power else None,
        },
        **base,
    }
@app.post("/simulate")
def run_simulation(req: SimulateRequest):
    windows = [(w.start_hour, w.end_hour) for w in req.windows]
    r = simulate(n_pumps=req.pumps, days=req.days, lat=req.latitude, lon=req.longitude,
                 windows=windows, baseline_start=req.baseline_start_hour,
                 cap_percent=req.feeder_cap_percent)
    ch = r["change_percent"]
    r["text"] = {
        l: {
            "summary": tr("m_sim", l, days=r["settings"]["days"], pumps=req.pumps,
                          co2=f"{ch['co2']:+.1f}%", peak=f"{ch['peak_kw']:+.1f}%",
                          evening=f"{ch['evening_kwh']:+.1f}%"),
            "note": tr("m_sim_note", l, hour=req.baseline_start_hour),
        } for l in LANGS
    }
    r["default_language"] = req.language
    r["problem_statement"] = "05.1 When the Grid Trembles: Carbon-Aware Infrastructure"
    return r
