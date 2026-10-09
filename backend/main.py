import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.i18n import FIELDS, LABELS, tr
from backend.irrigation import analyze_irrigation
from backend.models import RecommendRequest, SimulateRequest
from backend.simulator import simulate
from backend.weather import get_weather

LANGS = ("en", "hi")
DEFAULT_TIMEZONE = "Asia/Kolkata"
logger = logging.getLogger(__name__)

app = FastAPI(title="JalMitra API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/options")
def options():
    out = {
        key: [{"code": code, "en": value[0], "hi": value[1]} for code, value in values.items()]
        for key, values in LABELS.items()
    }
    out["fields"] = {key: {"en": value[0], "hi": value[1]} for key, value in FIELDS.items()}
    return out


def _planning_timezone():
    timezone_name = os.environ.get("JALMITRA_TIMEZONE", DEFAULT_TIMEZONE)
    try:
        return ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        logger.exception("Invalid JalMitra planning timezone: %s", timezone_name)
        raise HTTPException(
            status_code=500,
            detail=f"Invalid JALMITRA_TIMEZONE setting: {timezone_name}",
        ) from exc


def analyze(req: RecommendRequest):
    farm = req.farm
    now = datetime.now(_planning_timezone()).replace(second=0, microsecond=0)
    weather_source = "farmer-entered planning inputs"
    history_days, history_et0, history_rain = [], [], []
    forecast_rain_mm = 0.0
    if farm.soil_moisture_percent is None or farm.rain_forecast_mm is None:
        try:
            days, et0, rain = get_weather(
                farm.latitude, farm.longitude,
                min(max((now.date() - (farm.last_irrigation_date or farm.sowing_date)).days, 0), 30),
            )
        except Exception as exc:
            logger.exception("Weather service failed during irrigation analysis")
            raise HTTPException(
                status_code=502,
                detail="Weather service unavailable, try again.",
            ) from exc
        if len(days) < 3 or len(et0) != len(days) or len(rain) != len(days):
            logger.error("Weather service returned incomplete data for irrigation analysis")
            raise HTTPException(status_code=502, detail="Weather data is incomplete, try again.")
        today_index = len(days) - 3
        history_days = days[:today_index + 1]
        history_et0 = [float(value or 0) for value in et0[:today_index + 1]]
        history_rain = [float(value or 0) for value in rain[:today_index + 1]]
        forecast_rain_mm = sum(float(value or 0) for value in rain[today_index + 1:])
        weather_source = "Open-Meteo historical and forecast estimates"

    weather = (
        history_days,
        history_et0,
        history_rain,
        forecast_rain_mm,
        weather_source,
    )
    try:
        result = analyze_irrigation(req, weather, now)
        if os.environ.get("JALMITRA_TIMEZONE"):
            result["planning_clock_assumption"] = "Configured using JALMITRA_TIMEZONE."
        else:
            result["planning_clock_assumption"] = (
                f"Default timezone assumption ({DEFAULT_TIMEZONE}); set JALMITRA_TIMEZONE to change it."
            )
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


DECISION_LABELS = {
    "SKIP": {"en": "Skip irrigation", "hi": "सिंचाई न करें"},
    "RAIN_SKIP": {"en": "Rain-aware skip", "hi": "बारिश के कारण सिंचाई न करें"},
    "IRRIGATE_NOW": {"en": "Irrigate now", "hi": "अभी सिंचाई करें"},
    "DELAY": {"en": "Delay irrigation", "hi": "सिंचाई कुछ समय बाद करें"},
    "PARTIAL": {"en": "Partial irrigation", "hi": "आंशिक सिंचाई"},
    "ENERGY_AWARE": {"en": "Energy-aware schedule", "hi": "ऊर्जा-अनुकूल समय-सारिणी"},
}


def _recommendation_text(result):
    return {
        lang: {
            "decision_text": DECISION_LABELS[result["decision"]][lang],
            "reason": result["explanation"][lang],
            "message": result["explanation"][lang],
            "next_action": result["next_action"][lang],
        }
        for lang in LANGS
    }


@app.post("/recommend")
def recommend(req: RecommendRequest):
    result = analyze(req)
    result["text"] = _recommendation_text(result)
    return result


def _impact_text(lang, kg, pct, peak):
    if kg is None:
        return tr("m_impact_non_grid", lang)
    if kg <= 0:
        return tr("m_impact_none", lang)
    text = tr("m_impact_co2", lang, pct=pct, kg=kg)
    if peak > 0:
        text += " " + tr("m_impact_peak", lang, peak=peak)
    return text + " " + tr("m_impact_same", lang)


@app.post("/impact")
def impact(req: RecommendRequest):
    result = analyze(req)
    result["text"] = _recommendation_text(result)
    if not result["schedule"]:
        return {
            **result,
            "impact": None,
            "text": {
                lang: {
                    "impact": result["explanation"][lang],
                    "assumption": tr("m_assumption", lang),
                }
                for lang in LANGS
            },
        }

    is_grid = req.pump.energy_source in (None, "Grid electricity")
    baseline_co2 = result.get("baseline_carbon_kg") if is_grid else None
    scheduled_co2 = result.get("scheduled_carbon_kg") if is_grid else None
    saved = result.get("schedule_carbon_savings_kg") if is_grid else None
    pct = (
        round(100 * saved / baseline_co2, 1)
        if saved is not None and baseline_co2 and baseline_co2 > 0 else None
    )
    schedule = result["schedule"]
    baseline_evening = result.get("baseline_evening_peak_hours") if is_grid else None
    scheduled_evening = result.get("scheduled_evening_peak_hours") if is_grid else None
    evening_avoided = (
        round(baseline_evening - scheduled_evening, 2)
        if baseline_evening is not None and scheduled_evening is not None else None
    )
    result["impact"] = {
        "problem_statement": "05.1 When the Grid Trembles: Carbon-Aware Infrastructure",
        "energy_kwh": result["energy_kwh"],
        "water_delivered_litres_normal": result["water_delivered_litres"],
        "water_delivered_litres_jalmitra": result["water_delivered_litres"],
        "normal_pumping": {
            "co2_kg": baseline_co2,
            "avg_carbon_intensity_g_per_kwh": result.get("baseline_carbon_intensity_g_per_kwh"),
            "evening_peak_hours": baseline_evening,
        },
        "jalmitra": {
            "co2_kg": scheduled_co2,
            "avg_carbon_intensity_g_per_kwh": result.get("scheduled_carbon_intensity_g_per_kwh"),
            "evening_peak_hours": scheduled_evening,
        },
        "co2_saved_kg": saved,
        "co2_reduction_percent": pct,
        "evening_peak_hours_avoided": evening_avoided,
        "carbon_profile": "assumed" if is_grid else None,
        "energy_savings_kwh": result["energy_savings_kwh"],
        "water_savings_litres": result["rain_water_savings_litres"],
        "cost_savings": result["cost_savings"],
    }
    result["text"] = {
        lang: {
            "impact": _impact_text(lang, saved, pct, evening_avoided or 0),
            "assumption": tr("m_assumption", lang),
        }
        for lang in LANGS
    }
    return result


@app.post("/simulate")
def run_simulation(req: SimulateRequest):
    windows = [(window.start_hour, window.end_hour) for window in req.windows]
    result = simulate(
        n_pumps=req.pumps,
        days=req.days,
        lat=req.latitude,
        lon=req.longitude,
        windows=windows,
        baseline_start=req.baseline_start_hour,
        cap_percent=req.feeder_cap_percent,
    )
    changes = result["change_percent"]
    result["text"] = {
        lang: {
            "summary": tr(
                "m_sim",
                lang,
                days=result["settings"]["days"],
                pumps=req.pumps,
                co2=f"{changes['co2']:+.1f}%",
                peak=f"{changes['peak_kw']:+.1f}%",
                evening=f"{changes['evening_kwh']:+.1f}%",
            ),
            "note": tr("m_sim_note", lang, hour=req.baseline_start_hour),
        }
        for lang in LANGS
    }
    result["default_language"] = req.language
    result["problem_statement"] = "05.1 When the Grid Trembles: Carbon-Aware Infrastructure"
    return result
