from datetime import date
import html
import logging

import streamlit as st

import api
from i18n import choice_label, error_text, language, tr
from ui import sidebar, page_header, inject_css, footer

logger = logging.getLogger(__name__)

st.set_page_config(page_title=f"JalMitra | {tr('page_impact')}", page_icon="🌍", layout="wide")
inject_css()
sidebar(tr("page_impact"))
page_header(tr("impact_title"), tr("impact_subtitle"))

last = st.session_state.get("last_inputs")
if last:
    st.success(tr("reuse_inputs"))
    farm, pump, supply = last["farm"], last["pump"], last["supply"]
else:
    st.info(tr("impact_input_note"))
    a, b, c = st.columns(3)
    with a:
        crops = ["Wheat", "Rice", "Maize", "Mustard", "Gram", "Cotton"]
        crop = st.selectbox(tr("crop"), crops, format_func=lambda value: choice_label("crop", value), key="impact_crop")
        soil_labels = {"Loam": "loam", "Clay": "clay", "Sandy": "sandy", "Black soil": "black"}
        soil_label = st.selectbox(tr("soil"), list(soil_labels), format_func=lambda value: choice_label("soil", value), key="impact_soil")
        soil = soil_labels[soil_label]
        area = st.number_input(tr("area"), min_value=.1, max_value=500., value=3., key="impact_area")
        sowing_date = st.date_input(tr("sowing"), value=date.today(), key="impact_sowing_date")
    with b:
        rain = st.number_input(tr("rain"), min_value=0., max_value=200., value=4., key="impact_rain")
        moisture = st.slider(tr("moisture"), 0, 100, 42, help=tr("tooltip_soil"), key="impact_moisture")
        method_labels = {"Flood / furrow": "flood", "Drip": "drip", "Sprinkler": "sprinkler"}
        method_label = st.selectbox(tr("method"), list(method_labels), format_func=lambda value: choice_label("method", value), key="impact_method")
        method = method_labels[method_label]
    with c:
        power = st.number_input(tr("pump_power"), min_value=.1, max_value=500., value=7.5, key="impact_pump_power")
        efficiency = st.slider(tr("efficiency"), 10, 95, 65, key="impact_efficiency")
        flow = st.number_input(tr("flow"), min_value=.1, max_value=2000., value=8., key="impact_flow")
    farm = {
        "crop": crop,
        "sowing_date": sowing_date.isoformat(),
        "area": float(area),
        "area_unit": "acre",
        "soil": soil,
        "method": method,
        "latitude": 23.25,
        "longitude": 77.41,
    }
    pump = {
        "power_hp": float(power) / 0.745699872,
        "flow_lph": float(flow) * 3600.0,
        "feeder_id": "F1",
    }
    supply = {"windows": [{"start_hour": 6, "end_hour": 18}], "max_delay_hours": 48}

if st.button(tr("impact_calculate"), type="primary", width="stretch"):
    try:
        with st.spinner(tr("impact_calculating")):
            impact_data = api.impact(farm, pump, supply, language=language())
        st.session_state["impact_result"] = impact_data
        st.success(tr("impact_received"))
    except api.BackendError as exc:
        logger.warning("Impact calculation request failed: %s", exc)
        st.error(error_text(exc))

result = st.session_state.get("impact_result")
if isinstance(result, dict):
    st.markdown(f"### {tr('impact_results')}")
    localized_text = result.get("text")
    localized = localized_text.get(language(), {}) if isinstance(localized_text, dict) else {}
    if not isinstance(localized, dict):
        localized = {}
    impact = result.get("impact")
    if result.get("decision") in ("SKIP", "RAIN_SKIP"):
        st.info(localized.get("impact", tr("impact_result_skip")))
    elif isinstance(impact, dict):
        items = []
        normal = impact.get("normal_pumping")
        managed = impact.get("jalmitra")
        candidates = (
            (tr("co2_emissions"), normal, "co2_kg", "kg CO₂"),
            (tr("grid_emissions"), managed, "co2_kg", "kg CO₂"),
            (tr("energy_use"), impact, "energy_kwh", "kWh"),
            (tr("water_delivered"), impact, "water_delivered_litres_jalmitra", tr("litres")),
            (tr("co2_saved"), impact, "co2_saved_kg", "kg CO₂"),
            (tr("water_savings"), impact, "water_savings_litres", tr("litres")),
            (tr("energy_savings"), impact, "energy_savings_kwh", "kWh"),
            (tr("cost_savings"), impact, "cost_savings", "₹"),
            (tr("evening_hours_avoided"), impact, "evening_peak_hours_avoided", tr("hours")),
        )
        for label, source, key, unit in candidates:
            value = source.get(key) if isinstance(source, dict) else None
            if isinstance(value, (int, float)):
                display = f"{value:,.2f} {unit}" if isinstance(value, float) else f"{value:,} {unit}"
                items.append((label, display))
        if items:
            cols = st.columns(min(3, len(items)))
            for index, (label, value) in enumerate(items):
                cols[index % len(cols)].metric(label, value)
        else:
            st.info(tr("no_values"))
        if localized.get("impact"):
            st.markdown(f'<div class="jm-card jm-card-green"><p>{html.escape(str(localized["impact"]))}</p></div>', unsafe_allow_html=True)
        profile = impact.get("carbon_profile")
        if profile:
            st.caption(f"{tr('carbon_profile')}: {tr('assumed') if profile == 'assumed' else profile}")
    else:
        st.info(localized.get("impact", tr("impact_not_calculated")))
    if localized.get("assumption"):
        st.caption(localized["assumption"])
    elif result.get("decision") != "SKIP":
        st.caption(tr("impact_assumption"))
elif result is not None:
    logger.warning("Ignoring impact response with unexpected type: %s", type(result).__name__)
    st.info(tr("no_impact_values"))
else:
    st.markdown(f"### {tr('sim_summary')}")
    a, b, c = st.columns(3)
    a.markdown(f'<div class="jm-card jm-card-green"><div class="jm-label">{tr("outcome_1")}</div><h3>{tr("lower_emissions")}</h3><p>{tr("lower_emissions_text")}</p></div>', unsafe_allow_html=True)
    b.markdown(f'<div class="jm-card jm-card-water"><div class="jm-label">{tr("outcome_2")}</div><h3>{tr("energy_efficiency")}</h3><p>{tr("energy_efficiency_text")}</p></div>', unsafe_allow_html=True)
    c.markdown(f'<div class="jm-card jm-card-soil"><div class="jm-label">{tr("outcome_3")}</div><h3>{tr("water_target")}</h3><p>{tr("water_target_text")}</p></div>', unsafe_allow_html=True)
    st.caption(tr("no_impact_values"))

footer()
