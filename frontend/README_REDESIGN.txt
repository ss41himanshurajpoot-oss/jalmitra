# JalMitra Redesigned — Fixed Dashboard

Run:
    streamlit run app.py

## What was fixed
- `mock_data.py` now exposes a stable recommendation schema and safe reason keys.
- Added missing `INK` and related design-system constants.
- Fixed sidebar ownership: `st.navigation` handles page navigation; sidebar is only branding/controls.
- Background lookup now correctly supports the original `assests/background.jpeg` folder and common `assets/` variants.
- Blue is reserved for water/rain/energy, green for forest/nature/sustainability, and brown for crops/soil/baseline pumping.
- Expected-rainfall slider has readable spacing and a 0–25 mm range.
- Farm Advisor now uses the real mock scheduler instead of a disconnected hard-coded farm profile.
- Added PPT-aligned Water Requirement → Carbon-Aware Window → Load Coordination narrative.
- Added richer Farm Advisor, Feeder Coordination and Impact Dashboard cards/charts.
- Preserved the existing simulation and baseline-vs-JalMitra comparison functionality.
- Added a shared English/Hindi language setting across Farmer, Operator and Impact pages.
- Farmer recommendations and impact results show relevant backend fields in readable cards; raw payloads are not rendered.
- The backend returns distinct SKIP, RAIN_SKIP, IRRIGATE_NOW, DELAY, PARTIAL and ENERGY_AWARE outcomes for recommendation and impact requests.
- Pumping schedules stay within configured supply windows and the selected planning horizon, and show per-run water and energy plus any unserved water deficit.
- Soil-water thresholds are crop-stage aware; forecast rain is confidence-adjusted; water, runtime, energy and savings calculations state their assumptions.
- Planning uses Asia/Kolkata unless JALMITRA_TIMEZONE is set, and each response identifies the timezone assumption.
- Carbon-aware timing and calculated carbon savings are limited to grid-powered pumps; non-grid plans do not claim grid-emissions savings.
- Recommendation API tests cover all six outcomes, decision boundaries, weather errors, input validation, rainfall confidence and schedule/runtime/water/energy consistency. Run them with `venv/bin/python -m pytest -q backend/tests/test_recommendation.py`.

## Demo data
The project uses synthetic farm/pump data and an estimated hourly carbon-intensity profile.
Replace these assumptions with documented field/grid data before real-world deployment.
