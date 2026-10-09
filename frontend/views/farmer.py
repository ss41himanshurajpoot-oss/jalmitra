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
    "growth_stage": growth_stage,
}

pump = {
    "power_hp": float(pump_power),
    "flow_lph": float(flow_lps) * 3600.0,
    "feeder_id": feeder_id.strip(),
    "efficiency_percent": float(efficiency),
    "energy_source": energy_source,
    "feeder_cap_kw": float(feeder_cap),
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
        "IRRIGATE": (tr("irrigate_now"), "jm-irrigate"),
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

    if selected_status and raw_decision == "IRRIGATE":
        water = result.get("water_litres")
        runtime = result.get("pump_hours")
        metrics = []
        if isinstance(water, (int, float)):
            metrics.append((tr("water_requirement"), f"{water:,.0f} {tr('litres')}"))
        if isinstance(runtime, (int, float)):
            metrics.append((tr("runtime"), format_duration(runtime)))
        energy = result.get("energy_kwh")
        if isinstance(energy, (int, float)):
            metrics.append((tr("energy_estimate"), f"{energy:g} kWh"))
        cost = result.get("estimated_cost")
        if isinstance(cost, (int, float)):
            metrics.append((tr("cost_estimate"), f"{cost:,.2f}"))
        if metrics:
            cols = st.columns(min(4, len(metrics)))
            for index, (label, value) in enumerate(metrics):
                cols[index % len(cols)].metric(label, value)

        if schedule:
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
                })
            if rows:
                st.table(rows)
            else:
                st.warning(tr("no_schedule"))
        else:
            st.warning(tr("no_schedule"))

    if selected_status and raw_decision == "DELAY":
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
