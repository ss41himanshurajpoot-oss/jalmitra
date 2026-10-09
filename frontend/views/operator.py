import logging

import plotly.graph_objects as go
import streamlit as st

import api
import mock_data
from i18n import error_text, language, tr
from ui import FOREST, SOIL, INK, GOLD, sidebar, page_header, inject_css, footer

logger = logging.getLogger(__name__)

st.set_page_config(page_title=f"JalMitra | {tr('page_operator')}", page_icon="⚡", layout="wide")
inject_css()
sidebar(tr("page_operator"))
page_header(tr("operator_title"), tr("operator_subtitle"))

st.markdown(f"### {tr('simulation_settings')}")
a, b, c, d = st.columns(4)
with a:
    pump_count = st.number_input(tr("pump_count"), min_value=2, max_value=200, value=20, key="operator_pumps")
with b:
    days = st.number_input(tr("simulation_days"), min_value=7, max_value=60, value=30, key="operator_days")
with c:
    feeder_cap_percent = st.slider(tr("capacity_limit"), 10, 100, 60, key="operator_capacity")
with d:
    baseline_hour = st.selectbox(
        tr("baseline_start"),
        list(range(24)),
        index=6,
        format_func=lambda hour: f"{hour:02d}:00",
        key="operator_baseline_hour",
    )

if st.button(tr("run_simulation"), type="primary", width="stretch"):
    try:
        with st.spinner(tr("simulating")):
            data = api.simulate(
                pumps=int(pump_count),
                days=int(days),
                baseline_start_hour=int(baseline_hour),
                feeder_cap_percent=int(feeder_cap_percent),
                language=language(),
            )
        st.session_state["feeder_result"] = data
        st.session_state["feeder_source"] = "backend"
        st.success(tr("simulation_received"))
    except api.BackendError as exc:
        logger.warning("Feeder simulation request failed: %s", exc)
        st.error(error_text(exc))

data = st.session_state.get("feeder_result")
is_demo = not isinstance(data, dict)
if is_demo:
    sim = mock_data.simulation()
    normal = sim["runs"]["normal"]
    jal = sim["runs"]["jalmitra"]
    profiles = {"normal": normal["load"], "jalmitra": jal["load"]}
    settings = {}
    st.warning(tr("demo_warning"))
    metrics = [
        (tr("baseline_peak"), normal["peak_kw"], "kW"),
        (tr("managed_peak"), jal["peak_kw"], "kW"),
        (tr("feeder_limit"), sim["cap_kw"], "kW"),
        (tr("demo_pumps"), len(sim["pumps"]), ""),
    ]
else:
    normal = data.get("normal", {})
    jal = data.get("jalmitra", {})
    settings = data.get("settings", {})
    profiles = data.get("hourly_profile_kw", {})
    metrics = []
    for label, record, field, unit in (
        (tr("baseline_emissions_metric"), normal, "co2_kg", "kg CO₂"),
        (tr("managed_emissions_metric"), jal, "co2_kg", "kg CO₂"),
        (tr("baseline_peak"), normal, "peak_kw", "kW"),
        (tr("managed_peak"), jal, "peak_kw", "kW"),
        (tr("energy_used"), jal, "energy_kwh", "kWh"),
    ):
        value = record.get(field) if isinstance(record, dict) else None
        if isinstance(value, (int, float)):
            metrics.append((label, value, unit))
    cap = settings.get("feeder_cap_kw")
    if isinstance(cap, (int, float)):
        metrics.append((tr("feeder_limit"), cap, "kW"))

if metrics:
    cols = st.columns(min(4, len(metrics)))
    for index, (label, value, unit) in enumerate(metrics):
        display_value = f"{value:,.1f} {unit}".strip() if isinstance(value, (int, float)) else str(value)
        cols[index % len(cols)].metric(label, display_value)

normal_profile = profiles.get("normal") if isinstance(profiles, dict) else None
managed_profile = profiles.get("jalmitra") if isinstance(profiles, dict) else None
if not is_demo and not isinstance(normal_profile, list) and isinstance(normal, dict):
    normal_profile = normal.get("_profile")
if not is_demo and not isinstance(managed_profile, list) and isinstance(jal, dict):
    managed_profile = jal.get("_profile")

fig = go.Figure()
if isinstance(normal_profile, (list, tuple)) and normal_profile:
    fig.add_trace(go.Scatter(
        x=[index / 4 if is_demo else index for index in range(len(normal_profile))],
        y=normal_profile,
        name=tr("baseline_line"),
        line=dict(color=SOIL, width=3, shape="hv"),
    ))
if isinstance(managed_profile, (list, tuple)) and managed_profile:
    fig.add_trace(go.Scatter(
        x=[index / 4 if is_demo else index for index in range(len(managed_profile))],
        y=managed_profile,
        name=tr("managed_line"),
        line=dict(color=FOREST, width=3, shape="hv"),
    ))
cap_value = settings.get("feeder_cap_kw") if isinstance(settings, dict) else None
if is_demo:
    cap_value = sim["cap_kw"]
if isinstance(cap_value, (int, float)):
    fig.add_hline(
        y=cap_value,
        line=dict(color=GOLD, width=2, dash="dash"),
        annotation_text=f"{tr('feeder_annotation')} · {cap_value:g} kW",
    )
fig.update_layout(
    height=370,
    margin=dict(l=10, r=10, t=15, b=10),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FFFFFF",
    font=dict(color=INK),
    legend=dict(orientation="h", y=1.1),
)
max_hours = len(normal_profile) if isinstance(normal_profile, (list, tuple)) else 24
fig.update_xaxes(
    title=tr("hour_of_day"),
    tickvals=list(range(0, max_hours + 1, max(1, max_hours // 8))),
    gridcolor="#E4E5DC",
)
fig.update_yaxes(title=tr("aggregate_load"), gridcolor="#E4E5DC")
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

st.markdown(f"### {tr('why_schedule')}")
x1, x2, x3 = st.columns(3)
x1.markdown(f'<div class="jm-card jm-card-soil"><b>{tr("water_first")}</b><p>{tr("water_first_text")}</p></div>', unsafe_allow_html=True)
x2.markdown(f'<div class="jm-card jm-card-green"><b>{tr("cleaner_hours")}</b><p>{tr("cleaner_hours_text")}</p></div>', unsafe_allow_html=True)
x3.markdown(f'<div class="jm-card jm-card-water"><b>{tr("staggered_starts")}</b><p>{tr("staggered_starts_text")}</p></div>', unsafe_allow_html=True)

if not is_demo:
    text = data.get("text", {})
    localized = text.get(language(), {}) if isinstance(text, dict) else {}
    if isinstance(localized, dict) and localized.get("summary"):
        st.markdown(f"### {tr('sim_summary')}")
        st.info(localized["summary"])
    change = data.get("change_percent")
    if isinstance(change, dict):
        change_cols = st.columns(2)
        for col, key, label in (
            (change_cols[0], "co2", tr("emissions_change")),
            (change_cols[1], "peak_kw", tr("peak_change")),
        ):
            value = change.get(key)
            if isinstance(value, (int, float)):
                col.metric(label, f"{value:+g}%")
    if isinstance(localized, dict) and localized.get("note"):
        st.caption(localized["note"])
    st.caption(tr("water_same"))

st.markdown(f'<div class="jm-section">{tr("settings_guardrail")}</div>', unsafe_allow_html=True)
st.markdown(f'<div class="jm-card"><p>{tr("guardrail_text")}</p></div>', unsafe_allow_html=True)
footer()
