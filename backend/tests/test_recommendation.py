from datetime import date, datetime, timedelta
import math

import pytest
from fastapi.testclient import TestClient

from backend import main
from backend.data import hours_between


client = TestClient(main.app)


def recommendation_payload(
    *,
    moisture=10,
    rain=0,
    rain_confidence=70,
    windows=None,
    max_delay=48,
    area=0.1,
    flow_lph=28_800,
    energy_source="Grid electricity",
    growth_stage="Vegetative",
    tariff=None,
):
    return {
        "farm": {
            "crop": "wheat",
            "sowing_date": (date.today() - timedelta(days=80)).isoformat(),
            "area": area,
            "area_unit": "acre",
            "soil": "loam",
            "method": "flood",
            "latitude": 23.25,
            "longitude": 77.41,
            "soil_moisture_percent": moisture,
            "rain_forecast_mm": rain,
            "rain_forecast_confidence_percent": rain_confidence,
            "growth_stage": growth_stage,
        },
        "pump": {
            "power_hp": 10,
            "flow_lph": flow_lph,
            "efficiency_percent": 65,
            "energy_source": energy_source,
            "feeder_id": "F1",
            "feeder_cap_kw": 100,
            "energy_rate_per_kwh": tariff,
        },
        "supply": {
            "windows": windows or [{"start_hour": 0, "end_hour": 0}],
            "max_delay_hours": max_delay,
        },
        "language": "en",
    }


@pytest.fixture(autouse=True)
def weather_data(monkeypatch):
    today = date.today()
    dates = [(today - timedelta(days=offset)).isoformat() for offset in (2, 1, 0)]
    monkeypatch.setattr(
        main, "get_weather",
        lambda *_args: (dates, [0.0] * 3, [0.0] * 3),
    )


def test_skip_when_soil_is_sufficient_has_no_schedule():
    result = client.post(
        "/recommend", json=recommendation_payload(moisture=90)
    ).json()

    assert result["decision"] == "SKIP"
    assert result["reason_code"] == "enough"
    assert result["schedule"] == []
    assert result["water_required_litres"] == 0
    assert "below" in result["explanation"]["en"]


def test_rain_aware_skip_requires_enough_confident_useful_rain():
    sufficient = client.post(
        "/recommend",
        json=recommendation_payload(
            moisture=40, rain=13, rain_confidence=70, tariff=7.5
        ),
    ).json()
    insufficient = client.post(
        "/recommend",
        json=recommendation_payload(moisture=40, rain=13, rain_confidence=50),
    ).json()

    assert sufficient["decision"] == "RAIN_SKIP"
    assert sufficient["schedule"] == []
    assert sufficient["effective_forecast_rain_mm"] >= (
        sufficient["soil_water_depletion_mm"] - sufficient["trigger_mm"]
    )
    assert sufficient["energy_savings_kwh"] == pytest.approx(
        sufficient["rain_water_savings_litres"]
        / sufficient["pump_flow_lph"]
        * sufficient["pump_power_kw"],
        abs=0.02,
    )
    assert sufficient["cost_savings"] == pytest.approx(
        sufficient["energy_savings_kwh"] * 7.5, abs=0.01
    )
    assert sufficient["carbon_savings_kg"] == pytest.approx(
        sufficient["energy_savings_kwh"]
        * sufficient["carbon_factor_g_per_kwh"]
        / 1000,
        abs=0.01,
    )
    assert insufficient["decision"] not in ("RAIN_SKIP", "SKIP")
    assert insufficient["schedule"]
    assert insufficient["effective_forecast_rain_mm"] < (
        insufficient["soil_water_depletion_mm"] - insufficient["trigger_mm"]
    )


def test_insufficient_rain_does_not_eliminate_irrigation():
    result = client.post(
        "/recommend",
        json=recommendation_payload(moisture=40, rain=4, rain_confidence=100),
    ).json()

    assert result["decision"] not in ("RAIN_SKIP", "SKIP")
    assert result["effective_forecast_rain_mm"] < (
        result["soil_water_depletion_mm"] - result["trigger_mm"]
    )
    assert result["schedule"]


def test_critical_dry_soil_irrigates_now_and_calculations_reconcile():
    result = client.post(
        "/recommend", json=recommendation_payload(moisture=10, tariff=7.5)
    ).json()

    assert result["decision"] == "IRRIGATE_NOW"
    assert result["schedule"]
    assert result["remaining_water_deficit_litres"] == 0
    assert result["estimated_cost"] == pytest.approx(
        result["energy_kwh"] * 7.5, abs=0.01
    )
    assert_schedule_math(result)


def test_irrigation_is_delayed_until_next_feasible_supply_window():
    local_now = datetime.fromisoformat(
        client.post("/recommend", json=recommendation_payload()).json()["planning_start_time"]
    )
    start = (local_now.hour + 2) % 24
    end = (start + 4) % 24
    result = client.post(
        "/recommend",
        json=recommendation_payload(
            moisture=10,
            windows=[{"start_hour": start, "end_hour": end}],
            max_delay=8,
        ),
    ).json()

    assert result["decision"] == "DELAY"
    assert result["schedule"]
    assert result["schedule"][0]["day_offset"] * 24 + result["schedule"][0]["start_hour"] > local_now.hour
    assert_schedule_math(result)


def test_moderate_urgency_waits_for_a_better_grid_window(monkeypatch):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 10, 10, 8, 0, tzinfo=tz)

    monkeypatch.setattr(main, "datetime", FixedDateTime)
    result = client.post(
        "/recommend",
        json=recommendation_payload(
            moisture=40,
            rain=0,
            windows=[
                {"start_hour": 8, "end_hour": 10},
                {"start_hour": 12, "end_hour": 16},
            ],
            max_delay=12,
        ),
    ).json()

    assert result["decision"] == "DELAY"
    assert result["reason_code"] == "better_supply_window"
    assert result["schedule"]
    assert result["schedule"][0]["start_hour"] >= 12
    assert result["schedule_carbon_savings_kg"] > 0
    assert_schedule_math(result)


def test_partial_irrigation_schedules_feasible_volume_and_reports_deficit():
    result = client.post(
        "/recommend",
        json=recommendation_payload(moisture=10, max_delay=1),
    ).json()

    assert result["decision"] == "PARTIAL"
    assert result["schedule"]
    assert result["remaining_water_deficit_litres"] > 0
    assert result["water_delivered_litres"] < result["water_required_litres"]
    assert result["available_hours"] < result["required_hours"]
    assert_schedule_math(result)


def test_multiple_supply_periods_produce_energy_aware_schedule():
    local_now = datetime.fromisoformat(
        client.post("/recommend", json=recommendation_payload()).json()["planning_start_time"]
    )
    start_now = (local_now.hour - 1) % 24
    end_first = (local_now.hour + 2) % 24
    start_second = (local_now.hour + 4) % 24
    end_second = (local_now.hour + 8) % 24
    result = client.post(
        "/recommend",
        json=recommendation_payload(
            moisture=10,
            windows=[
                {"start_hour": start_now, "end_hour": end_first},
                {"start_hour": start_second, "end_hour": end_second},
            ],
            max_delay=12,
        ),
    ).json()

    assert result["decision"] == "ENERGY_AWARE"
    assert result["available_supply_windows_count"] > 1
    assert len(result["schedule"]) > 1
    assert_schedule_math(result)


def test_small_changes_near_soil_and_rain_thresholds_change_decision_legitimately():
    at_soil_threshold = client.post(
        "/recommend", json=recommendation_payload(moisture=45, rain=0)
    ).json()
    just_wetter = client.post(
        "/recommend", json=recommendation_payload(moisture=46, rain=0)
    ).json()
    below_rain_threshold = client.post(
        "/recommend",
        json=recommendation_payload(moisture=40, rain=12, rain_confidence=70),
    ).json()
    above_rain_threshold = client.post(
        "/recommend",
        json=recommendation_payload(moisture=40, rain=13, rain_confidence=70),
    ).json()

    assert at_soil_threshold["decision"] != "SKIP"
    assert just_wetter["decision"] == "SKIP"
    assert below_rain_threshold["decision"] not in ("RAIN_SKIP", "SKIP")
    assert above_rain_threshold["decision"] == "RAIN_SKIP"


def test_crop_stage_changes_the_water_stress_trigger():
    vegetative = client.post(
        "/recommend",
        json=recommendation_payload(moisture=38, growth_stage="Vegetative", rain=0),
    ).json()
    maturity = client.post(
        "/recommend",
        json=recommendation_payload(moisture=38, growth_stage="Maturity", rain=0),
    ).json()

    assert vegetative["decision"] != "SKIP"
    assert maturity["decision"] == "SKIP"
    assert maturity["trigger_mm"] > vegetative["trigger_mm"]


def test_non_grid_impact_does_not_report_grid_carbon_estimates():
    result = client.post(
        "/impact",
        json=recommendation_payload(energy_source="Diesel"),
    ).json()

    assert result["decision"] == "IRRIGATE_NOW"
    assert result["impact"]["co2_saved_kg"] is None
    assert result["impact"]["normal_pumping"]["co2_kg"] is None
    assert result["impact"]["jalmitra"]["co2_kg"] is None
    assert result["impact"]["carbon_profile"] is None
    assert result["text"]["en"]["impact"]


def test_grid_impact_keeps_baseline_and_managed_pumping_comparable():
    result = client.post(
        "/impact",
        json=recommendation_payload(moisture=10, energy_source="Grid electricity"),
    ).json()
    impact = result["impact"]

    assert result["decision"] == "IRRIGATE_NOW"
    assert impact["water_delivered_litres_normal"] == impact["water_delivered_litres_jalmitra"]
    assert impact["normal_pumping"]["co2_kg"] is not None
    assert impact["jalmitra"]["co2_kg"] is not None
    assert impact["co2_saved_kg"] == result["schedule_carbon_savings_kg"]
    assert impact["normal_pumping"]["avg_carbon_intensity_g_per_kwh"] is not None
    assert impact["jalmitra"]["avg_carbon_intensity_g_per_kwh"] is not None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        (("farm", "area"), -1),
        (("farm", "soil_moisture_percent"), 101),
        (("farm", "rain_forecast_confidence_percent"), 101),
        (("farm", "crop"), "unknown crop"),
        (("pump", "flow_lph"), 0),
        (("pump", "energy_rate_per_kwh"), -1),
        (("farm", "growth_stage"), "unrecognized"),
    ],
)
def test_invalid_inputs_return_validation_errors(field, value):
    payload = recommendation_payload()
    payload[field[0]][field[1]] = value

    response = client.post("/recommend", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"]


def test_weather_failure_returns_a_readable_service_error(monkeypatch):
    def unavailable(*_args):
        raise RuntimeError("offline")

    monkeypatch.setattr(main, "get_weather", unavailable)
    payload = recommendation_payload(moisture=None, rain=0)
    payload["farm"]["soil_moisture_percent"] = None

    response = client.post("/recommend", json=payload)

    assert response.status_code == 502
    assert response.json()["detail"] == "Weather service unavailable, try again."


def assert_schedule_math(result):
    schedule = result["schedule"]
    assert schedule
    plan_start = datetime.fromisoformat(result["planning_start_time"])
    plan_date = date.fromisoformat(result["plan_date"])
    deadline = plan_start + timedelta(hours=result["max_delay_hours"])
    windows = result["supply_windows"]
    allowed_hours = set()
    for window in windows:
        allowed_hours |= hours_between(window["start_hour"], window["end_hour"])

    total_runtime = sum(run["duration_hours"] for run in schedule)
    total_water = sum(run["water_litres"] for run in schedule)
    total_energy = sum(run["energy_kwh"] for run in schedule)
    assert total_runtime == pytest.approx(result["scheduled_runtime_hours"], abs=1e-3)
    assert total_runtime <= result["available_hours"] + 1e-6
    assert result["water_required_litres"] == pytest.approx(
        result["area_m2"]
        * result["net_irrigation_depth_mm"]
        / (result["application_efficiency_percent"] / 100),
        abs=0.2,
    )
    assert result["required_hours"] == pytest.approx(
        result["water_required_litres"] / result["pump_flow_lph"],
        abs=1e-4,
    )
    assert total_water == pytest.approx(result["water_delivered_litres"], abs=0.2)
    assert total_water == pytest.approx(
        result["pump_flow_lph"] * total_runtime, abs=0.2
    )
    assert total_energy == pytest.approx(
        result["pump_power_kw"] * total_runtime, abs=0.002
    )
    assert result["energy_kwh"] == pytest.approx(
        result["pump_power_kw"] * total_runtime, abs=0.002
    )

    for run in schedule:
        start = datetime.fromisoformat(run["date"]).replace(
            hour=run["start_hour"],
            minute=run["start_minute"],
            tzinfo=plan_start.tzinfo,
        )
        end = datetime.fromisoformat(run["end_date"]).replace(
            hour=run["end_hour"],
            minute=run["end_minute"],
            tzinfo=plan_start.tzinfo,
        )
        assert plan_start <= start < end <= deadline
        assert run["duration_hours"] > 0
        start_offset = (
            (date.fromisoformat(run["date"]) - plan_date).days * 24
            + run["start_hour"]
            + run["start_minute"] / 60
        )
        end_offset = start_offset + run["duration_hours"]
        for minute in range(math.ceil(start_offset * 60), math.floor(end_offset * 60)):
            assert (minute // 60) % 24 in allowed_hours
        assert run["water_litres"] == pytest.approx(
            result["pump_flow_lph"] * run["duration_hours"], abs=0.2
        )
        assert run["energy_kwh"] == pytest.approx(
            result["pump_power_kw"] * run["duration_hours"], abs=0.002
        )
