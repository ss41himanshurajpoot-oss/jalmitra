import requests

def get_weather(lat, lon, past_days):
    r = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat, "longitude": lon,
            "daily": "et0_fao_evapotranspiration,precipitation_sum",
            "past_days": past_days, "forecast_days": 3, "timezone": "auto",
        },
        timeout=10,
    )
    r.raise_for_status()
    d = r.json()["daily"]
    return d["time"], d["et0_fao_evapotranspiration"], d["precipitation_sum"]
def get_history(lat, lon, start, end):
    """Past daily weather from the Open-Meteo archive."""
    r = requests.get(
        "https://archive-api.open-meteo.com/v1/archive",
        params={
            "latitude": lat, "longitude": lon,
            "start_date": start.isoformat(), "end_date": end.isoformat(),
            "daily": "et0_fao_evapotranspiration,precipitation_sum",
            "timezone": "auto",
        },
        timeout=15,
    )
    r.raise_for_status()
    d = r.json()["daily"]
    et0 = [x or 0 for x in d["et0_fao_evapotranspiration"]]
    rain = [x or 0 for x in d["precipitation_sum"]]
    return d["time"], et0, rain