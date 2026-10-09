JALMITRA FRONTEND — UPDATED AGRICULTURE THEME

Included:
- Solid field-inspired colors (deep leaf green, soil brown, water blue, warm off-white).
- Farm Planner with editable crop, soil, area, growth stage, estimated root-zone moisture, rainfall confidence, irrigation method, coordinates, pump rating, efficiency, flow, optional electricity tariff, energy source, multiple daily power windows, waiting period and feeder capacity.
- Interactive Plotly 3D field scene with crop-specific plant geometry that changes when the crop input changes.
- Farm Planner sends inputs to POST /recommend through frontend/api.py.
- Feeder page calls POST /simulate and labels the built-in synthetic scenario as demo data.
- Impact page calls POST /impact and reuses the last farm inputs where available.
- Farmer decisions distinguish SKIP, RAIN_SKIP, IRRIGATE_NOW, DELAY, PARTIAL and ENERGY_AWARE. Each result includes its rule-based rationale and calculation inputs.
- Schedules show local dates, run times, water and energy per session, total pump time and any remaining deficit; they respect configured supply windows and the planning horizon.
- Soil-water thresholds vary with crop stage. Forecast rainfall is reduced by its entered confidence and the modelled rainfall-effectiveness assumption.
- Grid-carbon scheduling uses an estimated hourly profile, not live feeder measurements. Pump-energy cost estimates require a farmer-entered tariff; solar and diesel plans do not claim grid-carbon savings.
- The default planning timezone is Asia/Kolkata. Set JALMITRA_TIMEZONE to an IANA timezone name to configure another local timezone; the API reports which assumption it used.
- English and Hindi are available across the Farmer, Operator and Impact pages.

IMPORTANT:
1. Copy the contents of the frontend folder into your project's frontend folder, replacing the old frontend files.
2. Keep your existing backend folder and virtual environment.
3. Start backend in Terminal 1:
   source venv/bin/activate
   python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
4. Start frontend in Terminal 2:
   source venv/bin/activate
   python -m streamlit run frontend/app.py
5. Open http://localhost:8501.
6. Run the backend regression tests from the project root with:
   venv/bin/python -m pytest -q backend/tests/test_recommendation.py

Carbon values should be described as estimates until the carbon-intensity profile, pump telemetry and field water requirements are validated with measured data. Soil moisture, rain forecasts, pump flow, electricity windows and tariffs are planning inputs, not automatically measured sensor, weather, or grid readings.


API schema alignment: Farm requests send sowing_date, area, area_unit, enum-safe soil/method values, pump power in HP, flow in L/h, and supply.windows as required by backend/models.py.
