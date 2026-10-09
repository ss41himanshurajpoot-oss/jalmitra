from models import Farm, Pump
from carbon import hourly_ci
from water import decide
from scheduler import best_window

ci = hourly_ci()

farm = Farm(crop="wheat", area_m2=10000, kc=1.1, taw_mm=100, depletion_mm=45)
pump = Pump(id=1, kw=5, flow_lph=100000, feeder_id=1, farm=farm)

result = decide(pump, et0_mm=5, rain_mm=0, rain_forecast_mm=0)
print("Decision:", result)

if result["irrigate"]:
    start = best_window(ci, result["hours"], allowed_hours=range(24))
    print("Best start hour:", start)