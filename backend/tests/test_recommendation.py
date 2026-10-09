from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from backend import main


client = TestClient(main.app)


def recommendation_payload(
    *,
    moisture=10,
    rain=0,
    windows=None,
    max_delay=48,
    area=0.1,
    flow_lph=28_800,
    energy_source="Grid electricity",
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
            "growth_stage": "Vegetative",
        },
        "pump": {
            "power_hp": 10,
            "flow_lph": flow_lph,
            "efficiency_percent": 65,
            "energy_source": energy_source,
            "feeder_id": "F1",
            "feeder_cap_kw": 100,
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
    monkeypatch.setattr(main, "get_weather", lambda *_args: (dates, [0.0] * 3, [0.0] * 3))


def test_wet_soil_skips_irrigation():
    response = client.post("/recommend", json=recommendation_payload(moisture=90))
    impact = client.post("/impact", json=recommendation_payload(moisture=90))

    assert response.status_code == 200
    assert impact.status_code == 200
    result = response.json()
    assert result["decision"] == "SKIP"
    assert result["reason_code"] == "enough"
    assert result["schedule"] == []
    assert result["text"]["hi"]["decision_text"] == "सिंचाई न करें"
    assert impact.json()["decision"] == result["decision"]
    assert impact.json()["impact"] is None


def test_forecast_rain_skips_irrigation():
    response = client.post("/recommend", json=recommendation_payload(moisture=40, rain=15))

    assert response.status_code == 200
    result = response.json()
    assert result["decision"] == "SKIP"
    assert result["reason_code"] == "rain"
    assert result["schedule"] == []


def test_dry_soil_has_a_fractional_feasible_schedule():
    response = client.post("/recommend", json=recommendation_payload())

    assert response.status_code == 200
    result = response.json()
    assert result["decision"] == "IRRIGATE"
    assert result["schedule"]

    total_duration = sum(run["duration_hours"] for run in result["schedule"])
    assert total_duration + 1e-7 >= result["required_hours"]
    assert result["required_hours"] - result["pump_hours"] < 1 / 60 + 1e-6
    assert any(
        run["start_minute"] or run["end_minute"]
        for run in result["schedule"]
    )

    plan_start = datetime.fromisoformat(result["planning_start_time"])
    deadline = plan_start + timedelta(hours=result["max_delay_hours"])
    for run in result["schedule"]:
        run_start = datetime.fromisoformat(run["date"]).replace(
            hour=run["start_hour"], minute=run["start_minute"]
        )
        run_end = datetime.fromisoformat(run["end_date"]).replace(
            hour=run["end_hour"], minute=run["end_minute"]
        )
        assert plan_start <= run_start <= run_end <= deadline
        assert run["duration_hours"] > 0


def test_schedule_respects_multiple_supply_windows():
    response = client.post(
        "/recommend",
        json=recommendation_payload(
            windows=[
                {"start_hour": 8, "end_hour": 10},
                {"start_hour": 14, "end_hour": 16},
            ]
        ),
    )

    assert response.status_code == 200
    result = response.json()
    assert result["decision"] == "IRRIGATE"
    assert len(result["schedule"]) > 1
    start_date = date.fromisoformat(result["plan_date"])
    plan_start = datetime.fromisoformat(result["planning_start_time"])
    deadline = plan_start + timedelta(hours=result["max_delay_hours"])
    for run in result["schedule"]:
        day = date.fromisoformat(run["date"])
        start_offset = (day - start_date).days * 24 + run["start_hour"] + run["start_minute"] / 60
        end_date = date.fromisoformat(run["end_date"])
        end_offset = (end_date - start_date).days * 24 + run["end_hour"] + run["end_minute"] / 60
        start_clock = run["start_hour"] + run["start_minute"] / 60
        end_clock = run["end_hour"] + run["end_minute"] / 60
        if end_date > day:
            end_clock += 24
        assert (8 <= start_clock and end_clock <= 10) or (14 <= start_clock and end_clock <= 16)
        assert end_offset - start_offset == pytest.approx(run["duration_hours"], abs=1 / 60)
        run_end = datetime.fromisoformat(run["end_date"]).replace(
            hour=run["end_hour"], minute=run["end_minute"]
        )
        assert plan_start <= run_end <= deadline


def test_dry_soil_with_short_wait_is_delayed_and_impact_matches():
    payload = recommendation_payload(max_delay=1)
    recommendation = client.post("/recommend", json=payload)
    impact = client.post("/impact", json=payload)

    assert recommendation.status_code == 200
    assert impact.status_code == 200
    recommendation_data = recommendation.json()
    impact_data = impact.json()
    assert recommendation_data["decision"] == "DELAY"
    assert impact_data["decision"] == recommendation_data["decision"]
    assert recommendation_data["available_hours"] < recommendation_data["required_hours"]
    assert recommendation_data["schedule"] == []
    assert impact_data["impact"] is None
    assert impact_data["text"]["hi"]["impact"]


def test_non_grid_impact_does_not_report_grid_carbon_estimates():
    response = client.post(
        "/impact",
        json=recommendation_payload(energy_source="Diesel"),
    )

    assert response.status_code == 200
    result = response.json()
    assert result["decision"] == "IRRIGATE"
    assert result["impact"]["co2_saved_kg"] is None
    assert result["impact"]["normal_pumping"]["co2_kg"] is None
    assert result["impact"]["jalmitra"]["co2_kg"] is None
    assert result["impact"]["carbon_profile"] is None
    assert "not calculated" in result["text"]["en"]["impact"].lower()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        (("farm", "area"), -1),
        (("farm", "soil_moisture_percent"), 101),
        (("pump", "flow_lph"), 0),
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
