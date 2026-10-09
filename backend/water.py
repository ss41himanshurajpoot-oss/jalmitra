def decide(pump, et0_mm, rain_mm, rain_forecast_mm, p=0.5):
    f = pump.farm
    etc = et0_mm * f.kc
    depletion = max(0, f.depletion_mm + etc - rain_mm)
    raw = p * f.taw_mm                       # readily available water
    if depletion < raw or rain_forecast_mm >= 5:
        return {"irrigate": False, "hours": 0, "depletion": depletion}
    litres = depletion * f.area_m2           # 1 mm over 1 m² = 1 L
    return {"irrigate": True, "hours": litres / pump.flow_lph, "depletion": depletion}