"""Rule-based irrigation demand and supply-window planning."""
from datetime import datetime, timedelta
import math

from backend.carbon import ANNUAL_EF, hourly_ci
from backend.data import (
    AREA_TO_M2,
    CROPS,
    METHOD_EFFICIENCY,
    SOIL_TAW_MM_PER_M,
    kc_for,
    hours_between,
)
from backend.i18n import CROP_ALIASES
from backend.scheduler import available_intervals, integrate_hourly, schedule_fractional
from backend.water import (
    RAIN_EFFECTIVENESS,
    effective_rain_mm,
    gross_water_litres,
    stage_trigger_mm,
)

KW_PER_HP = 0.7457
DEFAULT_PUMP_EFFICIENCY_PERCENT = 65.0
ANNUAL_GRID_EMISSIONS_G_PER_KWH = ANNUAL_EF


def _earliest_schedule(hours_needed, intervals):
    remaining = hours_needed
    runs = []
    for start, end, _ in sorted(intervals):
        duration = min(end - start, remaining)
        if duration > 1e-9:
            runs.append((start, start + duration))
            remaining -= duration
        if remaining <= 1e-9:
            break
    return runs if remaining <= 1e-7 else None


def _period_count(intervals):
    count = 0
    previous_end = None
    for start, end, _ in sorted(intervals):
        if previous_end is None or start > previous_end + 1e-8:
            count += 1
        previous_end = max(previous_end or end, end)
    return count


def _runs_hours(runs):
    return sum(end - start for start, end in runs or [])


def _hours_in_clock_range(runs, start_hour, end_hour):
    total = 0.0
    for start, end in runs or []:
        cursor = start
        while cursor < end - 1e-9:
            hour = math.floor(cursor)
            boundary = min(end, hour + 1)
            if start_hour <= hour % 24 < end_hour:
                total += boundary - cursor
            cursor = boundary
    return total


def _local_clock(offset):
    minutes = int(round(offset * 60))
    day, minute_of_day = divmod(minutes, 24 * 60)
    return day, minute_of_day // 60, minute_of_day % 60


def _schedule_payload(runs, plan_date, water_litres, pump_kw):
    schedule = []
    for start, end in runs or []:
        start_day, start_hour, start_minute = _local_clock(start)
        end_day, end_hour, end_minute = _local_clock(end)
        duration = end - start
        schedule.append({
            "day_offset": start_day,
            "date": (plan_date + timedelta(days=start_day)).isoformat(),
            "start_hour": start_hour,
            "start_minute": start_minute,
            "end_day_offset": end_day,
            "end_date": (plan_date + timedelta(days=end_day)).isoformat(),
            "end_hour": end_hour,
            "end_minute": end_minute,
            "duration_hours": round(duration, 6),
            "water_litres": round(water_litres * duration / _runs_hours(runs), 1),
            "energy_kwh": round(pump_kw * duration, 3),
            "pump_power_kw": round(pump_kw, 3),
        })
    return schedule


def _clock_value(hour, minute):
    return f"{hour:02d}:{minute:02d}"


def analyze_irrigation(req, weather, now):
    farm, pump, supply = req.farm, req.pump, req.supply
    crop = farm.crop.strip().lower()
    days, et0, rain, forecast_rain_from_weather, weather_source = weather
    crop = CROP_ALIASES.get(crop, crop)
    if crop not in CROPS:
        raise ValueError(f"Unsupported crop. Choose from {list(CROPS)}")
    crop_data = CROPS[crop]
    root_depth_m = crop_data["root_m"]
    taw_mm = SOIL_TAW_MM_PER_M[farm.soil.value] * root_depth_m
    raw_mm = crop_data["p"] * taw_mm
    stage = (farm.growth_stage or "").strip().lower()
    trigger_mm = stage_trigger_mm(raw_mm, stage)
    stage_factor = trigger_mm / raw_mm

    if farm.soil_moisture_percent is not None:
        depletion_mm = taw_mm * (1 - farm.soil_moisture_percent / 100)
        moisture_source = "farmer estimate"
    else:
        depletion_mm = 0.0
        for day, et0_mm, rain_mm in zip(days, et0, rain):
            kc = kc_for(crop, (datetime.fromisoformat(day).date() - farm.sowing_date).days)
            depletion_mm = min(
                taw_mm,
                max(0.0, depletion_mm + et0_mm * kc - RAIN_EFFECTIVENESS * rain_mm),
            )
        moisture_source = weather_source

    if farm.rain_forecast_mm is None:
        forecast_rain_mm = forecast_rain_from_weather
        weather_rain_source = weather_source
    else:
        forecast_rain_mm = farm.rain_forecast_mm
        weather_rain_source = "farmer-entered forecast estimate"
    expected_effective_rain_mm = min(
        effective_rain_mm(forecast_rain_mm, farm.rain_forecast_confidence_percent),
        taw_mm,
    )
    adjusted_depletion_mm = max(0.0, depletion_mm - expected_effective_rain_mm)

    area_m2 = farm.area * AREA_TO_M2[farm.area_unit.value]
    application_efficiency = METHOD_EFFICIENCY[farm.method.value]
    required_depth_mm = min(adjusted_depletion_mm, taw_mm)
    gross_required_litres = gross_water_litres(
        area_m2, required_depth_mm, application_efficiency
    )
    no_rain_litres = gross_water_litres(
        area_m2, min(depletion_mm, taw_mm), application_efficiency
    )
    avoided_rain_water_litres = max(0.0, no_rain_litres - gross_required_litres)
    flow_lph = pump.flow_lph
    avoided_rain_energy_kwh = avoided_rain_water_litres / flow_lph * (
        pump.power_hp * KW_PER_HP / (
            (pump.efficiency_percent or DEFAULT_PUMP_EFFICIENCY_PERCENT) / 100
        )
    )
    required_runtime_hours = gross_required_litres / flow_lph
    efficiency_percent = pump.efficiency_percent or DEFAULT_PUMP_EFFICIENCY_PERCENT
    pump_power_kw = pump.power_hp * KW_PER_HP / (efficiency_percent / 100)

    local_midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    now_offset = (now - local_midnight).total_seconds() / 3600
    horizon = now_offset + supply.max_delay_hours
    allowed = set()
    for window in supply.windows:
        allowed |= hours_between(window.start_hour, window.end_hour)
    intervals = available_intervals(allowed, now_offset, horizon)
    available_hours = sum(end - start for start, end, _ in intervals)
    pump_over_feeder_limit = (
        pump.feeder_cap_kw is not None and pump_power_kw > pump.feeder_cap_kw
    )

    result = {
        "default_language": req.language,
        "decision": "SKIP",
        "reason_code": "enough",
        "explanation": {},
        "next_action": {},
        "warnings": [],
        "crop_model_assumption": (
            "Generic Vegetables is modelled using tomato crop coefficients."
            if farm.crop.strip().lower() == "vegetables" else None
        ),
        "weather_source": weather_source,
        "moisture_source": moisture_source,
        "rain_forecast_source": weather_rain_source,
        "rain_forecast_confidence_percent": farm.rain_forecast_confidence_percent,
        "planning_timezone": str(now.tzinfo),
        "planning_clock_assumption": "configured local timezone" if now.tzinfo else "server local time",
        "planning_start_time": now.isoformat(timespec="minutes"),
        "plan_date": local_midnight.date().isoformat(),
        "soil_moisture_percent": farm.soil_moisture_percent,
        "growth_stage": farm.growth_stage,
        "area_m2": round(area_m2, 4),
        "soil_available_water_capacity_mm": round(taw_mm, 2),
        "soil_water_depletion_mm": round(depletion_mm, 2),
        "depletion_after_effective_rain_mm": round(adjusted_depletion_mm, 2),
        "raw_trigger_mm": round(raw_mm, 2),
        "stage_trigger_factor": stage_factor,
        "trigger_mm": round(trigger_mm, 2),
        "rain_forecast_mm": round(forecast_rain_mm, 2),
        "effective_forecast_rain_mm": round(expected_effective_rain_mm, 2),
        "rain_effectiveness_assumption": RAIN_EFFECTIVENESS,
        "application_efficiency_percent": round(application_efficiency * 100),
        "net_irrigation_depth_mm": round(required_depth_mm, 4),
        "water_litres": round(gross_required_litres, 1),
        "water_required_litres": round(gross_required_litres, 2),
        "water_delivered_litres": 0.0,
        "remaining_water_deficit_litres": round(gross_required_litres, 1),
        "rain_water_savings_litres": round(avoided_rain_water_litres, 1),
        "pump_hours": round(required_runtime_hours, 4),
        "required_hours": round(required_runtime_hours, 4),
        "scheduled_runtime_hours": 0.0,
        "available_hours": round(available_hours, 2),
        "pump_power_kw": round(pump_power_kw, 3),
        "pump_flow_lph": round(flow_lph, 2),
        "efficiency_percent": pump.efficiency_percent,
        "pump_efficiency_assumption_percent": efficiency_percent if pump.efficiency_percent is None else None,
        "feeder_id": pump.feeder_id,
        "feeder_cap_kw": pump.feeder_cap_kw,
        "energy_source": pump.energy_source or "Grid electricity (assumed)",
        "energy_kwh": 0.0,
        "estimated_cost": None,
        "energy_rate_per_kwh": pump.energy_rate_per_kwh,
        "carbon_savings_kg": 0.0,
        "energy_savings_kwh": round(avoided_rain_energy_kwh, 3),
        "cost_savings": 0.0 if pump.energy_rate_per_kwh is not None else None,
        "carbon_factor_g_per_kwh": ANNUAL_GRID_EMISSIONS_G_PER_KWH,
        "rain_carbon_savings_kg": round(
            avoided_rain_energy_kwh * ANNUAL_GRID_EMISSIONS_G_PER_KWH / 1000, 3
        ) if pump.energy_source in (None, "Grid electricity") else None,
        "schedule_carbon_savings_kg": 0.0,
        "carbon_factor_assumption": "Annual average grid factor; illustrative, not live feeder data.",
        "schedule": [],
        "available_supply_hours": round(available_hours, 2),
        "supply_windows": [
            {"start_hour": window.start_hour, "end_hour": window.end_hour}
            for window in supply.windows
        ],
        "max_delay_hours": supply.max_delay_hours,
        "multiple_sessions_required": False,
        "next_scheduled_session": None,
    }
    if result["crop_model_assumption"]:
        result["warnings"].append(result["crop_model_assumption"])

    def finish(decision, code, reason_en, reason_hi, action_en, action_hi):
        result.update({
            "decision": decision,
            "reason_code": code,
            "explanation": {"en": reason_en, "hi": reason_hi},
            "reason": {"en": reason_en, "hi": reason_hi},
            "next_action": {"en": action_en, "hi": action_hi},
        })
        return result

    if adjusted_depletion_mm < trigger_mm:
        rain_helped = (
            depletion_mm >= trigger_mm
            and farm.rain_forecast_confidence_percent >= 50
            and expected_effective_rain_mm > 0
            and adjusted_depletion_mm < trigger_mm
        )
        if rain_helped:
            result["water_litres"] = 0.0
            result["water_required_litres"] = 0.0
            result["net_irrigation_depth_mm"] = 0.0
            result["pump_hours"] = 0.0
            result["required_hours"] = 0.0
            result["remaining_water_deficit_litres"] = 0.0
            result["rain_water_savings_litres"] = round(no_rain_litres, 1)
            expected_runtime_avoided = no_rain_litres / flow_lph
            result["energy_savings_kwh"] = round(expected_runtime_avoided * pump_power_kw, 3)
            result["rain_carbon_savings_kg"] = round(
                result["energy_savings_kwh"] * ANNUAL_GRID_EMISSIONS_G_PER_KWH / 1000, 3
            ) if pump.energy_source in (None, "Grid electricity") else None
            result["carbon_savings_kg"] = result["rain_carbon_savings_kg"]
            result["cost_savings"] = (
                round(result["energy_savings_kwh"] * pump.energy_rate_per_kwh, 2)
                if pump.energy_rate_per_kwh is not None else None
            )
            reason_en = (
                f"Expected useful rainfall is {expected_effective_rain_mm:.1f} mm "
                f"(forecast {forecast_rain_mm:.1f} mm at {farm.rain_forecast_confidence_percent:.0f}% "
                f"confidence), reducing estimated depletion from {depletion_mm:.1f} mm "
                f"to {adjusted_depletion_mm:.1f} mm, below the {trigger_mm:.1f} mm crop-stage trigger."
            )
            reason_hi = (
                f"अनुमानित उपयोगी वर्षा {expected_effective_rain_mm:.1f} मिमी है "
                f"({forecast_rain_mm:.1f} मिमी पूर्वानुमान, {farm.rain_forecast_confidence_percent:.0f}% विश्वास)। "
                f"इससे पानी की कमी {depletion_mm:.1f} से {adjusted_depletion_mm:.1f} मिमी होगी, "
                f"जो {trigger_mm:.1f} मिमी फसल-चरण सीमा से कम है।"
            )
            return finish(
                "RAIN_SKIP", "rain_adequate", reason_en, reason_hi,
                "Wait for the forecast rain, then recheck soil moisture and rainfall before pumping.",
                "पूर्वानुमानित बारिश के बाद मिट्टी की नमी जाँचें; उसके बाद ही पंप चलाने का निर्णय लें।",
            )

        result["water_litres"] = 0.0
        result["water_required_litres"] = 0.0
        result["net_irrigation_depth_mm"] = 0.0
        result["pump_hours"] = 0.0
        result["required_hours"] = 0.0
        result["remaining_water_deficit_litres"] = 0.0
        result["rain_water_savings_litres"] = 0.0
        reason_en = (
            f"Estimated root-zone depletion is {adjusted_depletion_mm:.1f} mm, below the "
            f"{trigger_mm:.1f} mm trigger for {farm.growth_stage or 'the current crop stage'}; "
            "no irrigation water is currently required."
        )
        reason_hi = (
            f"जड़ क्षेत्र में अनुमानित पानी की कमी {adjusted_depletion_mm:.1f} मिमी है, "
            f"जो {farm.growth_stage or 'वर्तमान फसल अवस्था'} की {trigger_mm:.1f} मिमी सीमा से कम है; "
            "अभी सिंचाई की आवश्यकता नहीं है।"
        )
        return finish(
            "SKIP", "enough", reason_en, reason_hi,
            "Do not pump now. Recheck soil moisture and rainfall before the next irrigation decision.",
            "अभी पंप न चलाएँ। अगली सिंचाई से पहले मिट्टी की नमी और बारिश फिर जाँचें।",
        )

    result["reason_code"] = "irrigation_required"
    result["remaining_water_deficit_litres"] = round(gross_required_litres, 1)
    result["urgency_ratio"] = round(adjusted_depletion_mm / trigger_mm, 3)
    if pump_over_feeder_limit:
        result["warnings"].append("Pump power exceeds the configured feeder limit; no run is scheduled.")
        reason_en = (
            f"Irrigation is required ({adjusted_depletion_mm:.1f} mm depletion versus "
            f"{trigger_mm:.1f} mm trigger), but pump demand {pump_power_kw:.2f} kW exceeds "
            f"the configured feeder limit of {pump.feeder_cap_kw:.2f} kW."
        )
        reason_hi = (
            f"सिंचाई आवश्यक है ({adjusted_depletion_mm:.1f} मिमी कमी, {trigger_mm:.1f} मिमी सीमा), "
            f"लेकिन पंप की {pump_power_kw:.2f} kW माँग फीडर सीमा {pump.feeder_cap_kw:.2f} kW से अधिक है।"
        )
        return finish(
            "DELAY", "capacity", reason_en, reason_hi,
            "Ask the feeder operator to confirm a safe power allocation before scheduling the pump.",
            "पंप चलाने से पहले फीडर ऑपरेटर से सुरक्षित बिजली आवंटन की पुष्टि करें।",
        )

    if gross_required_litres <= 0 or required_runtime_hours <= 0:
        return finish(
            "SKIP", "no_net_need",
            "No net irrigation depth remains after effective rainfall.",
            "प्रभावी वर्षा के बाद सिंचाई की शुद्ध गहराई शेष नहीं है।",
            "Recheck the crop and soil conditions before pumping.",
            "पंप चलाने से पहले फसल और मिट्टी की स्थिति फिर जाँचें।",
        )

    ci = hourly_ci()
    grid_power = pump.energy_source in (None, "Grid electricity")
    minute_runtime = math.ceil(required_runtime_hours * 60 - 1e-9) / 60
    planned_hours = min(minute_runtime, available_hours)
    if planned_hours <= 1e-9:
        result["warnings"].append("No supply-window time is available within the selected planning horizon.")
        reason_en = (
            f"Irrigation is required ({gross_required_litres:,.0f} L; "
            f"{required_runtime_hours:.2f} pump hours), but no configured power window "
            f"is available within {supply.max_delay_hours} hours."
        )
        reason_hi = (
            f"सिंचाई आवश्यक है ({gross_required_litres:,.0f} लीटर; {required_runtime_hours:.2f} पंप घंटे), "
            f"लेकिन {supply.max_delay_hours} घंटे की योजना अवधि में बिजली उपलब्ध नहीं है।"
        )
        return finish(
            "DELAY", "no_supply_window", reason_en, reason_hi,
            "Confirm the next supply window or extend the planning horizon, then request an updated schedule.",
            "अगली बिजली अवधि की पुष्टि करें या योजना अवधि बढ़ाएँ, फिर नया समय निर्धारित करें।",
        )

    urgency_ratio = adjusted_depletion_mm / trigger_mm
    scheduled_hours = min(required_runtime_hours, planned_hours)
    use_carbon_schedule = grid_power and urgency_ratio < 1.5
    if use_carbon_schedule:
        chosen = schedule_fractional(ci, scheduled_hours, intervals)
    else:
        chosen = _earliest_schedule(scheduled_hours, intervals)
    if chosen is None:
        chosen = _earliest_schedule(scheduled_hours, intervals)
    if not chosen:
        return finish(
            "DELAY", "no_feasible_schedule",
            "Irrigation is required, but no feasible supply-window schedule was found.",
            "सिंचाई आवश्यक है, लेकिन बिजली अवधि में कोई व्यवहार्य समय नहीं मिला।",
            "Confirm a feasible supply window before operating the pump.",
            "पंप चलाने से पहले उपयुक्त बिजली अवधि की पुष्टि करें।",
        )

    scheduled_hours = _runs_hours(chosen)
    delivered_litres = scheduled_hours * flow_lph
    result["schedule"] = _schedule_payload(
        chosen, local_midnight.date(), delivered_litres, pump_power_kw
    )
    result["water_delivered_litres"] = round(delivered_litres, 1)
    result["water_rounding_excess_litres"] = round(
        max(0.0, delivered_litres - gross_required_litres), 1
    )
    if result["water_rounding_excess_litres"] > 0:
        result["warnings"].append(
            "A full session is rounded up to minute-level scheduling precision; the resulting extra delivery is shown."
        )
    result["remaining_water_deficit_litres"] = round(
        max(0.0, gross_required_litres - delivered_litres), 1
    )
    result["scheduled_runtime_hours"] = round(scheduled_hours, 4)
    result["energy_kwh"] = round(pump_power_kw * scheduled_hours, 3)
    result["estimated_cost"] = (
        round(result["energy_kwh"] * pump.energy_rate_per_kwh, 2)
        if pump.energy_rate_per_kwh is not None else None
    )
    result["multiple_sessions_required"] = len(result["schedule"]) > 1
    result["next_scheduled_session"] = result["schedule"][0] if result["schedule"] else None
    result["available_supply_windows_count"] = _period_count(intervals)

    if grid_power:
        earliest = _earliest_schedule(scheduled_hours, intervals)
        if earliest:
            baseline_intensity = integrate_hourly(ci, earliest) / scheduled_hours
            chosen_intensity = integrate_hourly(ci, chosen) / scheduled_hours
            result["baseline_carbon_kg"] = round(
                pump_power_kw * scheduled_hours * baseline_intensity / 1000, 3
            )
            result["scheduled_carbon_kg"] = round(
                pump_power_kw * scheduled_hours * chosen_intensity / 1000, 3
            )
            result["baseline_carbon_intensity_g_per_kwh"] = round(baseline_intensity, 1)
            result["scheduled_carbon_intensity_g_per_kwh"] = round(chosen_intensity, 1)
            result["baseline_evening_peak_hours"] = round(
                _hours_in_clock_range(earliest, 18, 23), 2
            )
            result["scheduled_evening_peak_hours"] = round(
                _hours_in_clock_range(chosen, 18, 23), 2
            )
            result["schedule_carbon_savings_kg"] = round(
                max(0.0, pump_power_kw * scheduled_hours * (baseline_intensity - chosen_intensity) / 1000),
                3,
            )
            result["carbon_savings_kg"] = round(
                result["rain_carbon_savings_kg"] + result["schedule_carbon_savings_kg"], 3
            )
            result["carbon_schedule_assumption"] = "Estimated hourly grid-carbon profile; not live feeder measurements."
    else:
        result["carbon_savings_kg"] = None
    result["cost_savings"] = (
        round(result["energy_savings_kwh"] * pump.energy_rate_per_kwh, 2)
        if pump.energy_rate_per_kwh is not None else None
    )

    first_start = chosen[0][0]

    first_slot_is_later = first_start > now_offset + 1e-7
    water_is_partial = delivered_litres + 1e-6 < gross_required_litres
    if water_is_partial:
        result["warnings"].append(
            f"Supply capacity leaves {result['remaining_water_deficit_litres']:,.0f} L unmet."
        )
        reason_en = (
            f"Urgent irrigation is needed ({adjusted_depletion_mm:.1f} mm depletion; "
            f"trigger {trigger_mm:.1f} mm). The selected supply windows allow "
            f"{scheduled_hours:.2f} of {required_runtime_hours:.2f} required pump hours, "
            f"delivering {delivered_litres:,.0f} L and leaving "
            f"{result['remaining_water_deficit_litres']:,.0f} L unmet."
        )
        reason_hi = (
            f"तत्काल सिंचाई आवश्यक है ({adjusted_depletion_mm:.1f} मिमी कमी; सीमा {trigger_mm:.1f} मिमी)। "
            f"चुनी बिजली अवधि में {required_runtime_hours:.2f} में से {scheduled_hours:.2f} पंप घंटे संभव हैं; "
            f"{delivered_litres:,.0f} लीटर मिलेगा और {result['remaining_water_deficit_litres']:,.0f} लीटर शेष रहेगा।"
        )
        return finish(
            "PARTIAL", "supply_limited", reason_en, reason_hi,
            "Run only the scheduled portion; recheck soil moisture and arrange a follow-up supply window for the remaining deficit.",
            "केवल तय हिस्से की सिंचाई करें; नमी जाँचें और शेष कमी के लिए अगली बिजली अवधि तय करें।",
        )

    better_window_waiting = False
    if grid_power and urgency_ratio < 1.5:
        earliest = _earliest_schedule(scheduled_hours, intervals)
        if earliest and first_start > earliest[0][0] + 1e-7:
            baseline_intensity = integrate_hourly(ci, earliest) / scheduled_hours
            chosen_intensity = integrate_hourly(ci, chosen) / scheduled_hours
            better_window_waiting = (
                baseline_intensity > 0
                and (baseline_intensity - chosen_intensity) / baseline_intensity >= 0.1
            )

    if better_window_waiting:
        reason_en = (
            f"Irrigation is needed ({gross_required_litres:,.0f} L), but soil depletion "
            f"is {urgency_ratio:.2f} times the crop-stage trigger, so waiting is feasible. "
            "A lower-carbon supply window is approaching within the planning horizon."
        )
        reason_hi = (
            f"सिंचाई आवश्यक है ({gross_required_litres:,.0f} लीटर), लेकिन पानी की कमी फसल सीमा से "
            f"{urgency_ratio:.2f} गुना है, इसलिए थोड़ी प्रतीक्षा संभव है। योजना अवधि में कम-कार्बन "
            "बिजली अवधि आने वाली है।"
        )
        return finish(
            "DELAY", "better_supply_window", reason_en, reason_hi,
            "Wait for the scheduled lower-carbon window, then follow the pumping schedule.",
            "तय कम-कार्बन बिजली अवधि की प्रतीक्षा करें और उसी समय-सारिणी का पालन करें।",
        )

    if first_slot_is_later:
        reason_en = (
            f"Irrigation is required ({gross_required_litres:,.0f} L; "
            f"{required_runtime_hours:.2f} hours). The next feasible supply starts at "
            f"{result['schedule'][0]['date']} {_clock_value(result['schedule'][0]['start_hour'], result['schedule'][0]['start_minute'])}; "
            "no earlier configured window is available."
        )
        reason_hi = (
            f"सिंचाई आवश्यक है ({gross_required_litres:,.0f} लीटर; {required_runtime_hours:.2f} घंटे)। "
            f"अगली बिजली अवधि {result['schedule'][0]['date']} "
            f"{_clock_value(result['schedule'][0]['start_hour'], result['schedule'][0]['start_minute'])} पर शुरू होगी; "
            "इससे पहले बिजली उपलब्ध नहीं है।"
        )
        return finish(
            "DELAY", "next_supply_window", reason_en, reason_hi,
            "Wait for the listed supply window and run the pump for the scheduled duration.",
            "सूचीबद्ध बिजली अवधि की प्रतीक्षा करें और तय समय तक पंप चलाएँ।",
        )

    if grid_power and _period_count(intervals) > 1:
        if urgency_ratio >= 1.5:
            reason_en = (
                f"Irrigation is required ({gross_required_litres:,.0f} L; "
                f"{required_runtime_hours:.2f} hours). Multiple feasible supply periods exist; "
                "the earliest feasible period was selected because crop-water urgency outweighs "
                "waiting for a lower-carbon period."
            )
            reason_hi = (
                f"सिंचाई आवश्यक है ({gross_required_litres:,.0f} लीटर; {required_runtime_hours:.2f} घंटे)। "
                "कई बिजली अवधियाँ उपलब्ध हैं; पानी की तात्कालिक ज़रूरत के कारण कम-कार्बन अवधि की प्रतीक्षा "
                "करने के बजाय पहली संभव अवधि चुनी गई है।"
            )
        else:
            reason_en = (
                f"Irrigation is required ({gross_required_litres:,.0f} L; "
                f"{required_runtime_hours:.2f} hours). Multiple feasible supply periods were "
                "compared using the assumed hourly grid-carbon profile; the listed window was selected."
            )
            reason_hi = (
                f"सिंचाई आवश्यक है ({gross_required_litres:,.0f} लीटर; {required_runtime_hours:.2f} घंटे)। "
                "अनुमानित प्रति-घंटा ग्रिड कार्बन के आधार पर कई बिजली अवधियों की तुलना की गई; "
                "सूचीबद्ध अवधि चुनी गई है।"
            )
        return finish(
            "ENERGY_AWARE", "energy_aware", reason_en, reason_hi,
            "Use the selected supply window; recheck field moisture after the scheduled session.",
            "चुनी गई बिजली अवधि का उपयोग करें; सिंचाई के बाद मिट्टी की नमी जाँचें।",
        )

    reason_en = (
        f"Soil depletion is {adjusted_depletion_mm:.1f} mm against a "
        f"{trigger_mm:.1f} mm crop-stage trigger. Irrigation requires "
        f"{gross_required_litres:,.0f} L ({required_runtime_hours:.2f} pump hours), "
        "and a feasible supply window is available."
    )
    reason_hi = (
        f"मिट्टी में पानी की कमी {adjusted_depletion_mm:.1f} मिमी है और फसल-चरण सीमा "
        f"{trigger_mm:.1f} मिमी है। सिंचाई के लिए {gross_required_litres:,.0f} लीटर "
        f"({required_runtime_hours:.2f} पंप घंटे) चाहिए और बिजली उपलब्ध है।"
    )
    return finish(
        "IRRIGATE_NOW", "trigger_exceeded", reason_en, reason_hi,
        "Follow the schedule shown and recheck field moisture after irrigation.",
        "दिखाई गई समय-सारिणी का पालन करें और सिंचाई के बाद मिट्टी की नमी जाँचें।",
    )
