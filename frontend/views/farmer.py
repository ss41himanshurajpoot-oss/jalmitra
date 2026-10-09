from datetime import date
import html
import logging
import plotly.graph_objects as go
import streamlit as st

import api
from ui import FOREST, FOREST_DARK, LEAF, SOIL, WATER, INK, MUTED, GOLD, sidebar, page_header, inject_css, footer
from i18n import choice_label, error_text, language, tr

logger = logging.getLogger(__name__)


def format_duration(hours: float) -> str:
    total_minutes = round(hours * 60)
    duration_hours, duration_minutes = divmod(total_minutes, 60)
    hour_label = tr("hour_singular") if duration_hours == 1 else tr("hours")
    minute_label = tr("minute_singular") if duration_minutes == 1 else tr("minutes")
    return f"{duration_hours} {hour_label} {duration_minutes} {minute_label}"


st.set_page_config(page_title=f"JalMitra | {tr('page_farmer')}", page_icon="🌾", layout="wide")
inject_css()
sidebar(tr("page_farmer"))
page_header(tr("farmer_title"), tr("farmer_subtitle"))

# Local defaults are clearly labelled as editable planning inputs, not field measurements.
with st.container(border=True):
    st.markdown(f"### {tr('inputs_field')}")
    a, b, c = st.columns(3)
    with a:
        crops = ["Wheat", "Rice", "Maize", "Mustard", "Gram", "Cotton", "Sugarcane", "Vegetables"]
        crop = st.selectbox(tr("crop"), crops, format_func=lambda value: choice_label("crop", value), key="farm_crop")
        soil_labels = {"Loam": "loam", "Clay": "clay", "Sandy": "sandy", "Black soil": "black"}
        soil_label = st.selectbox(tr("soil"), list(soil_labels), format_func=lambda value: choice_label("soil", value), key="farm_soil")
        soil = soil_labels[soil_label]
        sowing_date = st.date_input(tr("sowing"), value=date.today(), key="farm_sowing_date")
        area_units = {
            "Acres": ("acre", "unit_acre"),
            "Hectares": ("hectare", "unit_hectare"),
            "Square metres": ("sqm", "unit_sqm"),
        }
        area_unit_label = st.selectbox(
            tr("area_unit"), list(area_units),
            format_func=lambda value: tr(area_units[value][1]),
            key="farm_area_unit",
        )
        area = st.number_input(tr("area"), min_value=0.1, max_value=500.0, value=3.0, step=0.5, key="farm_area")
    with b:
        growth_stages = ["Sowing / establishment", "Vegetative", "Flowering", "Grain / fruit development", "Maturity"]
        growth_stage = st.selectbox(tr("growth"), growth_stages, format_func=lambda value: choice_label("stage", value), key="farm_growth_stage")
        soil_moisture = st.slider(tr("moisture"), 0, 100, 42, 1, help=tr("tooltip_soil"), key="farm_moisture")
        rain_mm = st.number_input(tr("rain"), min_value=0.0, max_value=200.0, value=4.0, step=1.0, key="farm_rain")
        rain_confidence = st.slider(
            tr("rain_confidence"), 0, 100, 70, 5, key="farm_rain_confidence"
        )
    with c:
        latitude = st.number_input(tr("latitude"), min_value=-90.0, max_value=90.0, value=23.25, step=0.01, format="%.4f", key="farm_latitude")
        longitude = st.number_input(tr("longitude"), min_value=-180.0, max_value=180.0, value=77.41, step=0.01, format="%.4f", key="farm_longitude")
        method_labels = {"Flood / furrow": "flood", "Drip": "drip", "Sprinkler": "sprinkler"}
        irrigation_method = st.selectbox(tr("method"), list(method_labels), format_func=lambda value: choice_label("method", value), key="farm_method")
        method = method_labels[irrigation_method]

    st.markdown(f"### {tr('pump_inputs')}")
    a, b, c = st.columns(3)
    with a:
        pump_power = st.number_input(tr("pump_power"), min_value=0.1, max_value=500.0, value=10.0, step=0.5, key="farm_pump_power")
        efficiency = st.slider(tr("efficiency"), 10, 95, 65, key="farm_efficiency")
    with b:
        flow_lps = st.number_input(tr("flow"), min_value=0.1, max_value=2000.0, value=8.0, step=0.5, key="farm_flow")
        energy_sources = ["Grid electricity", "Solar", "Diesel"]
        energy_source = st.selectbox(tr("energy_source"), energy_sources, format_func=lambda value: choice_label("energy", value), key="farm_energy_source")
        has_energy_rate = st.checkbox(tr("provide_energy_rate"), value=False, key="farm_has_energy_rate")
        energy_rate = (
            st.number_input(
                tr("energy_rate"), min_value=0.0, max_value=100.0, value=7.5,
                step=0.5, key="farm_energy_rate",
            )
            if has_energy_rate else None
        )
    with c:
        window_count = st.selectbox(tr("window_count"), [1, 2, 3], key="farm_window_count")
        window_defaults = [(6, 18), (18, 22), (0, 4)]
        supply_windows = []
        for window_index in range(window_count):
            window_start, window_end = st.columns(2)
            with window_start:
                start_hour = st.selectbox(
                    f"{tr('supply_start')} · {window_index + 1}",
                    options=list(range(24)),
                    index=window_defaults[window_index][0],
                    format_func=lambda hour: f"{hour:02d}:00",
                    key=f"farm_supply_start_{window_index}",
                )
            with window_end:
                end_hour = st.selectbox(
                    f"{tr('supply_end')} · {window_index + 1}",
                    options=list(range(24)),
                    index=window_defaults[window_index][1],
                    format_func=lambda hour: f"{hour:02d}:00",
                    key=f"farm_supply_end_{window_index}",
                )
            supply_windows.append((start_hour, end_hour))
        feeder_id = st.text_input(tr("feeder_id"), value="F1", key="farm_feeder_id")
        feeder_cap = st.number_input(tr("feeder_cap"), min_value=1.0, max_value=100000.0, value=100.0, step=5.0, key="farm_feeder_cap")
        max_wait_hours = st.number_input(tr("max_wait"), min_value=1, max_value=96, value=48, key="farm_max_wait")

    submitted = st.button(tr("calculate"), type="primary", width="stretch")

# Crop-responsive 3D illustration: geometry changes with crop choice.
def farm_scene(crop_name, field_area, moisture, pump_kw, rain):
    fig = go.Figure()
    # Rectangular field grid and furrows
    for y in [0, 2, 4, 6, 8, 10]:
        fig.add_trace(go.Scatter3d(x=[0, 12], y=[y, y], z=[0, 0], mode="lines",
            line=dict(color="#8B704D", width=2), showlegend=False, hoverinfo="skip"))
    for x in [0, 3, 6, 9, 12]:
        fig.add_trace(go.Scatter3d(x=[x, x], y=[0, 10], z=[0, 0], mode="lines",
            line=dict(color="#B19A76", width=1), showlegend=False, hoverinfo="skip"))
    # Plant type is reflected in height, leaf spread and marker.
    plant_cfg = {
        "Wheat": (1.25, .24, "#B79A43", choice_label("crop", "Wheat")),
        "Rice": (.85, .36, "#4D8A4E", choice_label("crop", "Rice")),
        "Maize": (1.9, .42, "#4F7F37", choice_label("crop", "Maize")),
        "Mustard": (1.1, .34, "#D5B642", choice_label("crop", "Mustard")),
        "Gram": (.65, .42, "#64884A", choice_label("crop", "Gram")),
        "Cotton": (1.3, .42, "#6D8C4B", choice_label("crop", "Cotton")),
        "Sugarcane": (2.0, .28, "#3D7140", choice_label("crop", "Sugarcane")),
        "Vegetables": (.75, .50, "#4C9148", choice_label("crop", "Vegetables")),
    }
    height, spread, plant_color, label = plant_cfg[crop_name]
    xs, ys, zs, sizes = [], [], [], []
    for row in range(5):
        for col in range(8):
            x, y = 0.8 + col * 1.48, 0.7 + row * 2.15
            xs.append(x); ys.append(y); zs.append(height)
            sizes.append(5 + spread * 8)
            # plant stem
            fig.add_trace(go.Scatter3d(x=[x,x], y=[y,y], z=[0,height], mode="lines",
                line=dict(color=plant_color, width=3), showlegend=False, hoverinfo="skip"))
            # leaf / canopy dots
            fig.add_trace(go.Scatter3d(x=[x-spread,x,x+spread], y=[y,y+.12,y], z=[height*.72,height,height*.72],
                mode="lines+markers", marker=dict(size=2, color=plant_color),
                line=dict(color=plant_color, width=4), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter3d(x=xs, y=ys, z=zs, mode="markers",
        marker=dict(size=2, color=plant_color), name=label,
        hovertemplate=f"{choice_label('crop', crop_name)}<extra></extra>"))
    # Water channel and pipe to pump
    fig.add_trace(go.Scatter3d(x=[0,12], y=[5.25,5.25], z=[.06,.06], mode="lines",
        line=dict(color=WATER, width=7), name=tr("channel"), hovertemplate=f"{tr('channel')}<extra></extra>"))
    fig.add_trace(go.Scatter3d(x=[-1.0,-1.0], y=[5.25,5.25], z=[0,1.0], mode="lines",
        line=dict(color="#343A32", width=9), name=tr("pump")))
    fig.add_trace(go.Scatter3d(x=[-1], y=[5.25], z=[1.0], mode="markers+text",
        marker=dict(size=8, color="#343A32", symbol="square"), text=[tr("pump")], textposition="top center",
        name=f"{pump_kw:g} kW {tr('pump')}", hovertemplate=f"{tr('pump')}: {pump_kw:g} kW<extra></extra>"))
    # Moisture cue at field edge
    water_color = WATER if moisture >= 35 else GOLD
    fig.add_trace(go.Scatter3d(x=[12.3,12.3], y=[1,9], z=[.05,.05], mode="lines",
        line=dict(color=water_color, width=8), name=f"{tr('soil_moisture_legend')} {moisture}%"))
    fig.update_layout(
        height=510, margin=dict(l=0,r=0,t=8,b=0), paper_bgcolor="rgba(0,0,0,0)",
        scene=dict(
            bgcolor="#F5F4EC", aspectmode="manual", aspectratio=dict(x=1.35,y=1,z=.45),
            xaxis=dict(visible=False, range=[-2,13]), yaxis=dict(visible=False, range=[-1,11]),
            zaxis=dict(visible=False, range=[0,2.7]),
            camera=dict(eye=dict(x=1.55,y=1.55,z=1.05))
        ),
        legend=dict(orientation="h", y=-.02, x=0, font=dict(size=10)),
        showlegend=True,
    )
    return fig

st.markdown(f'<div class="jm-section">{tr("field_model")}</div>', unsafe_allow_html=True)
st.caption(tr("field_caption"))
left, right = st.columns([1.65, 1])
with left:
    st.plotly_chart(farm_scene(crop, area, soil_moisture, pump_power * 0.7457, rain_mm), width="stretch", config={"displayModeBar": False})
with right:
    st.markdown(f"""
    <div class="jm-card jm-card-green">
      <div class="jm-label">{tr('selected_crop')}</div><div class="jm-value">{choice_label('crop', crop)}</div>
      <hr><div class="jm-label">{tr('field_area')}</div><div class="jm-value">{area:g} {tr(area_units[area_unit_label][1])}</div>
      <hr><div class="jm-label">{tr('soil_moisture')}</div><div class="jm-value">{soil_moisture}%</div>
      <hr><div class="jm-label">{tr('pump_rating')}</div><div class="jm-value">{pump_power:g} HP</div>
      <div class="jm-note">{tr('rain_forecast')}: {rain_mm:g} {tr('rain_unit')} · {choice_label('method', irrigation_method)}</div>
    </div>""", unsafe_allow_html=True)
    from pathlib import Path
    photo_path = Path(__file__).resolve().parents[1] / "assests" / "background.jpeg"
    if photo_path.exists():
        st.image(str(photo_path), caption=tr("landscape"), width="stretch")
    else:
        st.image("https://images.unsplash.com/photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=1000&q=80", caption=tr("landscape"), width="stretch")

# The backend expects pump power in HP and flow in litres/hour.
farm = {
    "crop": crop,
    "sowing_date": sowing_date.isoformat(),
    "area": float(area),
    "area_unit": area_units[area_unit_label][0],
    "soil": soil,
    "method": method,
    "latitude": float(latitude),
    "longitude": float(longitude),
    "soil_moisture_percent": float(soil_moisture),
    "rain_forecast_mm": float(rain_mm),
    "rain_forecast_confidence_percent": float(rain_confidence),
    "growth_stage": growth_stage,
}

pump = {
    "power_hp": float(pump_power),
    "flow_lph": float(flow_lps) * 3600.0,
    "feeder_id": feeder_id.strip(),
    "efficiency_percent": float(efficiency),
    "energy_source": energy_source,
    "feeder_cap_kw": float(feeder_cap),
    "energy_rate_per_kwh": float(energy_rate) if energy_rate is not None else None,
}
supply = {
    "windows": [
        {"start_hour": int(start), "end_hour": int(end)}
        for start, end in supply_windows
    ],
    "max_delay_hours": int(max_wait_hours),
}
current_inputs = {"farm": farm, "pump": pump, "supply": supply}

if submitted:
    st.session_state.pop("last_recommendation", None)
    try:
        with st.spinner(tr("sending")):
            result = api.recommend(farm, pump, supply, language=language())
        st.session_state["last_recommendation"] = result
        st.session_state["last_inputs"] = current_inputs
        st.success(tr("recommendation_received"))
    except api.BackendError as exc:
        logger.warning("Farm recommendation request failed: %s", exc)
        st.error(error_text(exc))

result = st.session_state.get("last_recommendation")
saved_inputs = st.session_state.get("last_inputs")
if isinstance(result, dict) and saved_inputs == current_inputs:
    st.markdown(f'<div class="jm-section">{tr("result_heading")}</div>', unsafe_allow_html=True)
    raw_decision = str(result.get("decision", "")).upper()
    backend_text = result.get("text")
    localized = backend_text.get(language(), {}) if isinstance(backend_text, dict) else {}
    if not isinstance(localized, dict):
        localized = {}
    localized_reason = result.get("reason")
    if isinstance(localized_reason, dict):
        localized_reason = localized_reason.get(language())
    reason = localized.get("reason") or localized_reason
    localized_action = result.get("next_action")
    if isinstance(localized_action, dict):
        localized_action = localized_action.get(language())
    if not isinstance(localized_action, str):
        localized_action = localized.get("next_action")
    if not isinstance(localized_action, str):
        localized_action = None
    schedule = result.get("schedule") if isinstance(result.get("schedule"), list) else []
    status = {
        "SKIP": (tr("skip_irrigation"), "jm-skip"),
        "RAIN_SKIP": (tr("rain_aware_skip"), "jm-skip"),
        "IRRIGATE_NOW": (tr("irrigate_now"), "jm-irrigate"),
        "IRRIGATE": (tr("irrigate_now"), "jm-irrigate"),
        "ENERGY_AWARE": (tr("energy_aware_schedule"), "jm-irrigate"),
        "PARTIAL": (tr("partial_irrigation"), "jm-delay"),
        "DELAY": (tr("delay_irrigation"), "jm-delay"),
    }
    selected_status = status.get(raw_decision)
    if selected_status:
        title, status_class = selected_status
        st.markdown(
            f'<div class="jm-card jm-recommendation {status_class}">'
            f'<div class="jm-result-title">{html.escape(title)}</div>'
            f'<div class="jm-label">{html.escape(tr("result_reason"))}</div>'
            f'<div class="jm-result-copy">{html.escape(reason if isinstance(reason, str) else tr("result_reason_missing"))}</div></div>',
            unsafe_allow_html=True,
        )
    else:
        st.info(tr("invalid_result"))
        selected_status = None

    if selected_status:
        for warning in result.get("warnings", []):
            st.warning(str(warning))

        supply_window_labels = []
        for window in result.get("supply_windows", []):
            start_hour = int(window.get("start_hour", 0))
            end_hour = int(window.get("end_hour", 0))
            end_label = "24:00" if end_hour == 0 else f"{end_hour:02d}:00"
            supply_window_labels.append(f"{start_hour:02d}:00–{end_label}")
        supply_window_text = ", ".join(supply_window_labels) or tr("no_supply_window")
        st.caption(
            f"{tr('available_supply')}: {supply_window_text} "
            f"({result.get('available_hours', 0):g} {tr('hours')} "
            f"within {result.get('max_delay_hours')} h); {tr('timezone_assumption')}: "
            f"{result.get('planning_timezone', '')} · "
            f"{result.get('planning_clock_assumption', '')}."
        )

        if schedule:
            total_water = result.get("water_required_litres")
            delivered = result.get("water_delivered_litres")
            deficit = result.get("remaining_water_deficit_litres")
            runtime = result.get("scheduled_runtime_hours")
            energy = result.get("energy_kwh")
            metrics = []
            for label, value, unit in (
                (tr("water_requirement"), total_water, tr("litres")),
                (tr("water_delivered"), delivered, tr("litres")),
                (tr("water_deficit"), deficit, tr("litres")),
                (tr("runtime"), runtime, tr("hours")),
                (tr("energy_estimate"), energy, "kWh"),
            ):
                if isinstance(value, (int, float)):
                    metrics.append((label, f"{value:,.1f} {unit}"))
            cost = result.get("estimated_cost")
            if isinstance(cost, (int, float)):
                metrics.append((tr("cost_estimate"), f"₹{cost:,.2f}"))
            if metrics:
                cols = st.columns(min(4, len(metrics)))
                for index, (label, value) in enumerate(metrics):
                    cols[index % len(cols)].metric(label, value)

            st.markdown(f"### {tr('schedule_section')}")
            rows = []
            for run in schedule:
                if not isinstance(run, dict):
                    continue
                start_hour = run.get("start_hour")
                end_hour = run.get("end_hour")
                duration = run.get("duration_hours")
                if not all(isinstance(value, (int, float)) for value in (start_hour, end_hour, duration)):
                    continue
                start = f"{int(start_hour):02d}:{int(run.get('start_minute', 0)):02d}"
                end = f"{int(end_hour):02d}:{int(run.get('end_minute', 0)):02d}"
                start_date = run.get("date")
                end_date = run.get("end_date", start_date)
                start_day = run.get("day_offset", 0)
                end_day = run.get("end_day_offset", start_day)
                rows.append({
                    tr("schedule_day"): start_date or f"{tr('day')} {start_day + 1}",
                    tr("schedule_start"): start,
                    tr("schedule_end"): f"{end_date + ' ' if end_day != start_day and isinstance(end_date, str) else ''}{end}",
                    tr("schedule_duration"): format_duration(duration),
                    tr("run_water"): f"{run.get('water_litres', 0):,.1f} L",
                    tr("run_energy"): f"{run.get('energy_kwh', 0):,.3f} kWh",
                })
            if rows:
                st.table(rows)
            else:
                st.warning(tr("no_schedule"))
            if isinstance(result.get("next_scheduled_session"), dict):
                next_run = result["next_scheduled_session"]
                st.info(
                    f"{tr('next_session')}: {next_run.get('date')} "
                    f"{int(next_run.get('start_hour', 0)):02d}:"
                    f"{int(next_run.get('start_minute', 0)):02d}"
                )
            if result.get("multiple_sessions_required"):
                st.caption(tr("multiple_sessions"))
            else:
                st.caption(tr("single_session"))
            feeder_limit = result.get("feeder_cap_kw")
            feeder_limit_text = (
                f"{feeder_limit:g} kW"
                if isinstance(feeder_limit, (int, float))
                else tr("not_configured")
            )
            st.caption(
                f"{tr('pump_assumptions')}: {result.get('pump_power_kw', 0):g} kW · "
                f"{result.get('pump_flow_lph', 0):,.0f} L/h · "
                f"{tr('energy_source')}: {result.get('energy_source')} · "
                f"{tr('feeder_limit_value')}: {feeder_limit_text} · "
                f"{tr('pump_capacity_assumption')}."
            )
        elif raw_decision in ("SKIP", "RAIN_SKIP"):
            st.info(tr("no_pumping_schedule"))

        st.markdown(f"### {tr('calculation_section')}")
        area_m2 = result.get("area_m2", 0)
        depth_mm = result.get("net_irrigation_depth_mm", 0)
        efficiency_pct = result.get("application_efficiency_percent", 0)
        water_litres = result.get("water_required_litres", 0)
        flow_lph = result.get("pump_flow_lph", 0)
        required_hours = result.get("required_hours", 0)
        actual_hours = result.get("scheduled_runtime_hours", 0)
        pump_kw = result.get("pump_power_kw", 0)
        actual_energy = result.get("energy_kwh", 0)
        moisture_percent = result.get("soil_moisture_percent")
        moisture_text = (
            f"{moisture_percent:g}%"
            if isinstance(moisture_percent, (int, float))
            else tr("estimated_from_weather")
        )
        st.caption(
            f"{tr('water_formula')}: {area_m2:,.2f} m² × {depth_mm:g} mm ÷ "
            f"{efficiency_pct:g}% application efficiency = {water_litres:,.1f} L."
        )
        st.caption(
            f"{tr('runtime_formula')}: {water_litres:,.1f} L ÷ {flow_lph:,.1f} L/h = "
            f"{required_hours:.3f} h required; {actual_hours:.3f} h scheduled."
        )
        st.caption(
            f"{tr('energy_formula')}: {pump_kw:.3f} kW × {actual_hours:.3f} h = "
            f"{actual_energy:.3f} kWh. "
            f"{tr('efficiency_used')}: "
            f"{result.get('efficiency_percent') or result.get('pump_efficiency_assumption_percent')}%."
        )
        rounding_excess = result.get("water_rounding_excess_litres", 0)
        if isinstance(rounding_excess, (int, float)) and rounding_excess > 0:
            st.caption(f"{tr('rounding_overage')}: {rounding_excess:,.1f} L.")
        st.caption(
            f"{tr('decision_inputs')}: {tr('soil_depletion')} "
            f"{result.get('depletion_after_effective_rain_mm', 0):g} mm; "
            f"{tr('irrigation_trigger')} {result.get('trigger_mm', 0):g} mm; "
            f"{tr('moisture')} {moisture_text}; "
            f"{tr('growth')} {choice_label('stage', result['growth_stage']) if result.get('growth_stage') else tr('stage_unknown')} "
            f"(×{result.get('stage_trigger_factor', 1):g}); "
            f"{tr('effective_rain')} {result.get('effective_forecast_rain_mm', 0):g} mm "
            f"({result.get('rain_forecast_confidence_percent', 0):g}% confidence); "
            f"{tr('application_efficiency_value')} {efficiency_pct:g}%; "
            f"{tr('input_source')}: {result.get('moisture_source', '')}; "
            f"{result.get('rain_forecast_source', '')}."
        )
        st.markdown(f"### {tr('expected_savings')}")
        water_savings = result.get("rain_water_savings_litres")
        energy_savings = result.get("energy_savings_kwh")
        cost_savings = result.get("cost_savings")
        carbon_savings = result.get("carbon_savings_kg")
        savings = st.columns(4)
        savings[0].metric(
            tr("water_savings"),
            f"{water_savings:,.1f} L" if isinstance(water_savings, (int, float)) else tr("not_calculated"),
        )
        savings[1].metric(
            tr("energy_savings"),
            f"{energy_savings:,.3f} kWh" if isinstance(energy_savings, (int, float)) else tr("not_calculated"),
        )
        savings[2].metric(
            tr("cost_savings"),
            f"₹{cost_savings:,.2f}" if isinstance(cost_savings, (int, float)) else tr("tariff_required"),
        )
        savings[3].metric(
            tr("carbon_savings"),
            f"{carbon_savings:,.3f} kg CO₂" if isinstance(carbon_savings, (int, float)) else tr("not_calculated"),
        )
        st.caption(
            f"{tr('savings_assumption')} "
            f"{tr('carbon_factor')}: {result.get('carbon_factor_g_per_kwh', 820):g} g CO₂/kWh "
            f"({result.get('carbon_factor_assumption', '')})"
        )

    if selected_status and raw_decision == "DELAY" and not schedule:
        available = result.get("available_hours")
        required = result.get("required_hours")
        metrics = []
        if isinstance(required, (int, float)):
            metrics.append((tr("result_required_hours"), f"{required:g} {tr('hours')}"))
        if isinstance(available, (int, float)):
            metrics.append((tr("result_available_hours"), f"{available:g} {tr('hours')}"))
        if metrics:
            cols = st.columns(min(2, len(metrics)))
            for index, (label, value) in enumerate(metrics):
                cols[index % len(cols)].metric(label, value)

        next_schedule = result.get("next_feasible_schedule")
        if isinstance(next_schedule, list) and next_schedule:
            future_rows = []
            for run in next_schedule:
                if not isinstance(run, dict):
                    continue
                start_hour = run.get("start_hour")
                end_hour = run.get("end_hour")
                duration = run.get("duration_hours")
                if not all(isinstance(value, (int, float)) for value in (start_hour, end_hour, duration)):
                    continue
                future_rows.append({
                    tr("schedule_day"): run.get("date", ""),
                    tr("schedule_start"): f"{int(start_hour):02d}:{int(run.get('start_minute', 0)):02d}",
                    tr("schedule_end"): f"{int(end_hour):02d}:{int(run.get('end_minute', 0)):02d}",
                    tr("schedule_duration"): format_duration(duration),
                })
            if future_rows:
                st.markdown(f"### {tr('schedule_section')}")
                st.table(future_rows)

    if selected_status:
        st.markdown(f"### {tr('next_action')}")
        st.info(localized_action or tr("result_action_missing"))
elif isinstance(result, dict):
    st.markdown(f'<div class="jm-section">{tr("result_heading")}</div>', unsafe_allow_html=True)
    st.info(tr("result_inputs_changed"))
elif result is not None:
    logger.warning("Ignoring recommendation response with unexpected type: %s", type(result).__name__)
    st.info(tr("invalid_result"))

if st.session_state.get("last_inputs"):
    st.caption(tr("saved_request"))

footer()
