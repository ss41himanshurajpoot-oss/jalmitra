"""Shared soil-water and irrigation-volume calculations."""

STAGE_TRIGGER_FACTORS = {
    "sowing / establishment": 0.85,
    "vegetative": 1.0,
    "flowering": 0.8,
    "grain / fruit development": 0.9,
    "maturity": 1.15,
}
RAIN_EFFECTIVENESS = 0.8


def stage_trigger_mm(raw_trigger_mm, growth_stage=None):
    """Adjust readily available water for crop-stage water sensitivity."""
    stage = (growth_stage or "").strip().lower()
    return raw_trigger_mm * STAGE_TRIGGER_FACTORS.get(stage, 1.0)


def effective_rain_mm(forecast_mm, confidence_percent, effectiveness=RAIN_EFFECTIVENESS):
    """Estimate useful rainfall without treating the full forecast as certain."""
    if forecast_mm < 0 or not 0 <= confidence_percent <= 100:
        raise ValueError("Rainfall must be non-negative and confidence must be 0–100%.")
    return forecast_mm * (confidence_percent / 100) * effectiveness


def gross_water_litres(area_m2, net_depth_mm, application_efficiency=1.0):
    """Convert net irrigation depth to gross pumped litres (1 mm·m² = 1 L)."""
    if area_m2 < 0 or net_depth_mm < 0 or not 0 < application_efficiency <= 1:
        raise ValueError("Area and depth must be non-negative and efficiency must be in (0, 1].")
    return area_m2 * net_depth_mm / application_efficiency


def decide(
    pump,
    et0_mm,
    rain_mm,
    rain_forecast_mm,
    p=0.5,
    *,
    rain_confidence_percent=70,
    application_efficiency=1.0,
    growth_stage=None,
):
    """Legacy single-pump decision helper using the shared water calculations."""
    farm = pump.farm
    depletion = max(
        0.0,
        farm.depletion_mm + et0_mm * farm.kc - RAIN_EFFECTIVENESS * rain_mm,
    )
    raw_trigger = p * farm.taw_mm
    trigger = stage_trigger_mm(raw_trigger, growth_stage)
    effective_rain = effective_rain_mm(rain_forecast_mm, rain_confidence_percent)
    depletion_after_rain = max(0.0, depletion - effective_rain)
    if depletion_after_rain < trigger:
        return {
            "irrigate": False,
            "hours": 0,
            "depletion": depletion,
            "effective_rain_mm": effective_rain,
            "reason": "soil_water_or_forecast_rain",
        }

    litres = gross_water_litres(
        farm.area_m2, depletion_after_rain, application_efficiency
    )
    return {
        "irrigate": True,
        "hours": litres / pump.flow_lph,
        "depletion": depletion_after_rain,
        "litres": litres,
        "effective_rain_mm": effective_rain,
        "reason": "crop_stage_trigger",
    }
