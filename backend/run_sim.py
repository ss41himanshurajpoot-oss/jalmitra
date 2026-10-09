from simulator import simulate

r = simulate()
n, j, c = r["normal"], r["jalmitra"], r["change_percent"]

print("Weather data:", r["weather_source"], "| irrigation events:", r["irrigation_events"])
print(f"{'':26}{'Normal':>12}{'JalMitra':>12}{'Change':>10}")
print(f"{'Total CO2 (kg)':26}{n['co2_kg']:>12}{j['co2_kg']:>12}{c['co2']:>9}%")
print(f"{'Peak feeder load (kW)':26}{n['peak_kw']:>12}{j['peak_kw']:>12}{c['peak_kw']:>9}%")
print(f"{'Evening-peak energy (kWh)':26}{n['evening_peak_kwh']:>12}{j['evening_peak_kwh']:>12}{c['evening_kwh']:>9}%")
print(f"{'Water delivered (L)':26}{n['water_litres']:>12}{j['water_litres']:>12}{'same' if r['water_equal'] else 'DIFFERENT':>10}")