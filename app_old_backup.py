from pathlib import Path
from datetime import datetime
import html
import math

import folium
import joblib
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

# --------------------------- Configuration ---------------------------
BASE = Path(__file__).parent
DATA = BASE / "data"
MODEL_PATH = BASE / "model.joblib"
FEATURES = ["site_type", "usable_area_m2", "temperature_c", "aqi", "water_availability"]
SITE_TYPES = ["Roadside", "Park", "Industrial zone", "Rooftop"]
WATER_LEVELS = ["Low", "Medium", "High"]

st.set_page_config(
    page_title="GreenZone AI | Urban Greening Planner",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ------------------------------ Styling ------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
    .stApp { background: #f5f8f4; }
    [data-testid="stHeader"] { background: rgba(245,248,244,0.92); }
    [data-testid="stSidebar"] { background: linear-gradient(180deg, #123d2b 0%, #0d3022 100%); }
    [data-testid="stSidebar"] * { color: #f1f8f2 !important; }
    [data-testid="stSidebar"] [data-testid="stRadio"] label { padding: 7px 10px; border-radius: 9px; }
    [data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background: rgba(255,255,255,0.09); }
    h1, h2, h3 { font-family: 'Manrope', sans-serif !important; color: #173c2c; }
    h1 { letter-spacing: -1.2px; }
    [data-testid="stMetric"] { background: white; border: 1px solid #e0e9df; padding: 17px 18px; border-radius: 15px; box-shadow: 0 3px 12px rgba(18,61,43,0.04); }
    [data-testid="stMetricLabel"] { color: #62766a !important; }
    [data-testid="stMetricValue"] { color: #173c2c !important; }
    div.stButton > button, div.stDownloadButton > button, button[kind="primary"] { border-radius: 10px; font-weight: 700; min-height: 42px; }
    div.stButton > button[kind="primary"], button[kind="primary"] { background: #16734a; border-color: #16734a; }
    div.stButton > button:hover, div.stDownloadButton > button:hover { border-color: #16734a; color: #16734a; }
    .hero { background: linear-gradient(120deg, #123d2b 0%, #1c7048 70%, #4d9564 100%); border-radius: 22px; padding: 30px 32px; color: white; margin-bottom: 20px; }
    .hero h1 { color: white !important; font-size: 2.35rem; margin: 0 0 8px 0; }
    .hero p { color: #e2f3e7; font-size: 1.03rem; margin: 0; }
    .eyebrow { color: #b8e6c7; font-size: .76rem; font-weight: 800; letter-spacing: 1.7px; text-transform: uppercase; margin-bottom: 9px; }
    .section-note { color: #64776b; margin-top: -8px; margin-bottom: 20px; }
    .info-card { background: white; border: 1px solid #e0e9df; border-radius: 15px; padding: 18px; height: 100%; }
    .info-card h3 { font-size: 1.04rem; margin: 0 0 8px 0; }
    .info-card p { color: #5d7165; font-size: .92rem; margin: 0; }
    .pill { display: inline-block; background: #e6f4e9; color: #17633d; padding: 4px 9px; border-radius: 20px; font-size: .76rem; font-weight: 700; }
    .small-muted { color: #718176; font-size: .84rem; }
    .result-banner { background: #e9f5ec; border-left: 5px solid #268553; border-radius: 10px; padding: 14px 17px; color: #173c2c; }
    .warning-banner { background: #fff6dc; border-left: 5px solid #d6a22b; border-radius: 10px; padding: 13px 16px; color: #674d0b; }
    hr { border-color: #dfe8df; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ------------------------------- Data --------------------------------
@st.cache_data

def load_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)

plants = load_csv(DATA / "plants.csv")
sites = load_csv(DATA / "sites.csv")

if plants.empty:
    st.error("Could not find data/plants.csv. Make sure the data folder is beside app.py.")
    st.stop()
if sites.empty:
    st.error("Could not find data/sites.csv. Make sure the data folder is beside app.py.")
    st.stop()

# ----------------------------- Utilities -----------------------------
def safe_float(value, fallback=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def candidate_plants(site_type: str, water_level: str) -> pd.DataFrame:
    choices = plants.copy()
    if "site_types" in choices.columns:
        choices = choices[choices["site_types"].fillna("").str.contains(site_type, case=False, regex=False)]
    if water_level == "Low" and "water_need" in choices.columns:
        choices = choices[choices["water_need"].fillna("").str.lower().isin(["low", "low-medium", "low medium"])]
    return choices


def plant_capacity_table(candidates: pd.DataFrame, usable_area_m2: float) -> pd.DataFrame:
    """Rough layout capacity only; assumes the full entered area is usable in a square grid."""
    if candidates.empty or "spacing_m" not in candidates.columns:
        return pd.DataFrame()
    capacity = candidates.copy()
    spacing = pd.to_numeric(capacity["spacing_m"], errors="coerce")
    capacity["theoretical_units"] = [
        max(0, math.floor(usable_area_m2 / (value ** 2))) if pd.notna(value) and value > 0 else None
        for value in spacing
    ]
    capacity["estimate_basis"] = "Area ÷ spacing²; ideal square grid"
    return capacity


def navigate_to(target: str) -> None:
    st.session_state["page_choice"] = target


def report_text(result: dict) -> str:
    return f"""GREENZONE AI — SITE ASSESSMENT REPORT
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}

SITE DETAILS
Site name: {result['site_name']}
Site type: {result['site_type']}
Usable area: {result['usable_area_m2']:.1f} m²
Temperature entered: {result['temperature_c']:.1f} °C
AQI entered: {result['aqi']}
Water availability: {result['water_availability']}
Coordinates entered: {result['latitude']:.6f}, {result['longitude']:.6f}

PROTOTYPE MODEL RESULT
{result.get('prediction', 'Model not available')}

CANDIDATE PLANTS / INTERVENTIONS
{result.get('plant_names', 'No matching candidate listed')}

ROUGH LAYOUT CAPACITY (NOT A FINAL PLANTING DESIGN)
{result.get('capacity_text', 'Not calculated')}
Assumption: theoretical units = floor(entered usable area / spacing²), using an ideal square grid.
This does not account for paths, setbacks, utilities, irregular boundaries, mature canopy, or species-specific site constraints.
It is not an estimate of pollution reduction.

IMPORTANT LIMITATIONS
This is an educational prototype. Included site records and training labels may be demonstration data.
The model output is not a professional environmental assessment. Verify location, boundaries, environmental
measurements, plant suitability, underground utilities, mature plant size, water needs and maintenance.
Rooftop planting requires structural, waterproofing, drainage and safety checks. AQI alone does not determine
tree count or prove pollution reduction.
"""

# ------------------------------ Sidebar ------------------------------
# The radio widget MUST use the same session-state key that the dashboard
# shortcut buttons update. Without this key, button clicks update an unused
# value and the visible page stays unchanged.
if "page_choice" not in st.session_state:
    st.session_state["page_choice"] = "Overview"

with st.sidebar:
    st.markdown("<div style='font-size:2.5rem;margin:10px 0 2px 6px'>🌿</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:1.35rem;font-weight:800;letter-spacing:-.5px;margin-left:6px'>GreenZone AI</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:.82rem;color:#c5dfce;margin:2px 0 20px 6px'>Urban greening planner · Vijayawada pilot</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:.72rem;letter-spacing:1.4px;font-weight:800;color:#b5d9c0;margin:10px 0 8px 8px'>WORKSPACE</div>", unsafe_allow_html=True)
    page = st.radio(
        "Navigate",
        ["Overview", "Assess a site", "Suitability map", "Plant intelligence", "About the project"],
        key="page_choice",
        label_visibility="collapsed",
    )
    st.markdown("<hr style='border-color:#315c46;margin-top:22px'>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:.78rem;color:#c5dfce;line-height:1.6'>Prototype status<br><b>● Local demo running</b><br>Data: CSV files<br>Model: Random Forest (if trained)</div>", unsafe_allow_html=True)

model_available = MODEL_PATH.exists()

# ------------------------------ Overview -----------------------------
if page == "Overview":
    st.markdown(
        "<div class='hero'><div class='eyebrow'>SMARTER CITIES · GREENER STREETS</div><h1>Plan greener spaces with clarity.</h1><p>Explore potential planting sites, review candidate interventions, and record an initial site assessment.</p></div>",
        unsafe_allow_html=True,
    )
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Sample locations", len(sites))
    m2.metric("Plant references", len(plants))
    m3.metric("ML model", "Ready" if model_available else "Not trained")
    demo_count = int(sites["data_status"].astype(str).str.contains("demo", case=False).sum()) if "data_status" in sites.columns else len(sites)
    m4.metric("Demo records", demo_count)

    st.markdown("## Start here")
    st.markdown("<p class='section-note'>Choose a task to begin. Each section is designed to guide you through one step.</p>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("<div class='info-card'><div style='font-size:1.8rem'>🧭</div><h3>1. Assess a site</h3><p>Enter the site type, area, temperature, AQI and water availability to get an initial prototype result.</p></div>", unsafe_allow_html=True)
        if st.button("Open site assessment", key="go_assess", use_container_width=True, type="primary", on_click=navigate_to, args=("Assess a site",)):
            pass
    with c2:
        st.markdown("<div class='info-card'><div style='font-size:1.8rem'>🗺️</div><h3>2. Explore the map</h3><p>View sample locations and inspect their labels. Coordinates are demonstration values and must be verified.</p></div>", unsafe_allow_html=True)
        if st.button("Explore map", key="go_map", use_container_width=True, on_click=navigate_to, args=("Suitability map",)):
            pass
    with c3:
        st.markdown("<div class='info-card'><div style='font-size:1.8rem'>🌱</div><h3>3. Review plants</h3><p>Filter candidate trees and interventions by site type and water needs before local verification.</p></div>", unsafe_allow_html=True)
        if st.button("Browse plant options", key="go_plants", use_container_width=True, on_click=navigate_to, args=("Plant intelligence",)):
            pass

    st.markdown("## Sample locations")
    display_cols = [c for c in ["site_name", "site_type", "data_status"] if c in sites.columns]
    st.dataframe(sites[display_cols], use_container_width=True, hide_index=True)
    st.markdown("<div class='warning-banner'><b>Data quality note:</b> Some included records are demonstration data. Confirm actual locations, readings, suitability labels and plant guidance before making real-world claims.</div>", unsafe_allow_html=True)

# --------------------------- Site assessment -------------------------
elif page == "Assess a site":
    st.markdown("# 🧭 Assess a potential site")
    st.markdown("<p class='section-note'>Complete the form below. Use measured or sourced values where possible; sample defaults are only for testing.</p>", unsafe_allow_html=True)
    with st.form("site_assessment_form", border=True):
        st.markdown("### 1 · Site information")
        a, b = st.columns(2)
        with a:
            site_name = st.text_input("Site name", value="My proposed green site", help="Choose a short name you will recognise in the report.")
            site_type = st.selectbox("Site type", SITE_TYPES, help="Select the type that best describes the proposed location.")
            area = st.number_input("Usable planting area (m²)", min_value=0.0, max_value=10000000.0, value=100.0, step=10.0)
        with b:
            water = st.select_slider("Water availability", options=WATER_LEVELS, value="Medium", help="Use Low if water supply is limited or unreliable.")
            temp = st.number_input("Temperature (°C)", min_value=-10.0, max_value=60.0, value=36.0, step=0.5)
            aqi = st.number_input("Air Quality Index (AQI)", min_value=0, max_value=500, value=120, step=5, help="Enter a value from a trusted source and record its date separately.")
        st.markdown("### 2 · Location coordinates")
        st.caption("Defaults point to a demo coordinate in Vijayawada. Replace these with verified coordinates when available.")
        d, e = st.columns(2)
        with d:
            latitude = st.number_input("Latitude", min_value=-90.0, max_value=90.0, value=16.5062, format="%.6f")
        with e:
            longitude = st.number_input("Longitude", min_value=-180.0, max_value=180.0, value=80.6480, format="%.6f")
        submitted = st.form_submit_button("🌿 Assess this site", type="primary", use_container_width=True)

    if submitted:
        prediction = "Model not available — train the model first"
        if model_available:
            try:
                model = joblib.load(MODEL_PATH)
                x_input = pd.DataFrame([{
                    "site_type": site_type,
                    "usable_area_m2": area,
                    "temperature_c": temp,
                    "aqi": aqi,
                    "water_availability": water,
                }], columns=FEATURES)
                prediction = str(model.predict(x_input)[0])
            except Exception as exc:
                prediction = f"Prediction unavailable ({type(exc).__name__})"
        candidates = candidate_plants(site_type, water)
        result = {
            "site_name": site_name.strip() or "Unnamed site",
            "site_type": site_type,
            "usable_area_m2": area,
            "water_availability": water,
            "temperature_c": temp,
            "aqi": int(aqi),
            "latitude": latitude,
            "longitude": longitude,
            "prediction": prediction,
            "plant_names": ", ".join(candidates["plant_name"].astype(str).tolist()) if not candidates.empty and "plant_name" in candidates else "No matching candidate listed",
            "capacity_text": "\n".join(
                f"{row['plant_name']}: {row['theoretical_units']} theoretical units (spacing {row['spacing_m']} m)"
                for _, row in plant_capacity_table(candidates, area).iterrows()
            ) or "No spacing-based estimate available",
        }
        st.session_state["latest_assessment"] = result

    result = st.session_state.get("latest_assessment")
    if result:
        st.markdown("---")
        st.markdown("## Assessment summary")
        st.markdown("<div class='result-banner'><b>Initial screening complete.</b> Use the information below as a starting point for a site visit, not as final approval for planting.</div>", unsafe_allow_html=True)
        r1, r2, r3 = st.columns(3)
        r1.metric("Prototype suitability class", result["prediction"])
        r2.metric("Usable area", f"{result['usable_area_m2']:,.1f} m²")
        r3.metric("Candidate options", len(candidate_plants(result["site_type"], result["water_availability"])))
        st.markdown("### Candidate plants and interventions")
        matched = candidate_plants(result["site_type"], result["water_availability"])
        if matched.empty:
            st.info("No matching candidate appears in the current CSV. Review the plant reference data or consult local guidance.")
        else:
            capacity = plant_capacity_table(matched, result["usable_area_m2"])
            st.dataframe(capacity, use_container_width=True, hide_index=True)
            st.caption("Theoretical layout units only: assumes the entire entered usable area can be arranged in a square grid at the listed spacing. Actual counts will usually be lower after site constraints and expert design.")
        st.markdown("### Location preview")
        mini_map = folium.Map(location=[result["latitude"], result["longitude"]], zoom_start=15, control_scale=True)
        folium.Marker([result["latitude"], result["longitude"]], tooltip=result["site_name"], popup=f"{html.escape(result['site_type'])} · entered coordinate").add_to(mini_map)
        st_folium(mini_map, use_container_width=True, height=330, key="assessment_map")
        st.markdown("### Download or review your report")
        report = report_text(result)
        st.download_button("⬇️ Download assessment report (.txt)", data=report, file_name="greenzone_site_assessment.txt", mime="text/plain", use_container_width=True)
        with st.expander("View full report before downloading"):
            st.text(report)
        st.markdown("<div class='warning-banner'><b>Before acting:</b> validate site boundaries, utilities, soil, drainage, access, plant maturity/roots and maintenance. Rooftops need structural and waterproofing checks. The model uses demonstration training labels and has not been established as a reliable real-world predictor.</div>", unsafe_allow_html=True)

# ------------------------------ Map ----------------------------------
elif page == "Suitability map":
    st.markdown("# 🗺️ Candidate site map")
    st.markdown("<p class='section-note'>Explore the sample records. The map pins show entered coordinates, not confirmed suitability or verified site boundaries.</p>", unsafe_allow_html=True)
    map_sites = sites.copy()
    if "site_type" in map_sites.columns:
        selected_types = st.multiselect("Filter by site type", sorted(map_sites["site_type"].dropna().unique().tolist()), default=sorted(map_sites["site_type"].dropna().unique().tolist()))
        map_sites = map_sites[map_sites["site_type"].isin(selected_types)]
    if map_sites.empty:
        st.info("No sites match the current filter. Select at least one site type.")
    elif {"latitude", "longitude"}.issubset(map_sites.columns):
        center = [safe_float(map_sites["latitude"].mean(), 16.5062), safe_float(map_sites["longitude"].mean(), 80.6480)]
        m = folium.Map(location=center, zoom_start=12, control_scale=True, tiles="OpenStreetMap")
        for _, row in map_sites.iterrows():
            name = str(row.get("site_name", "Sample site"))
            typ = str(row.get("site_type", "Unknown"))
            status = str(row.get("data_status", "Status not specified"))
            popup_html = f"<b>{html.escape(name)}</b><br>Type: {html.escape(typ)}<br>Status: {html.escape(status)}"
            folium.Marker(
                [float(row["latitude"]), float(row["longitude"])],
                tooltip=name,
                popup=folium.Popup(popup_html, max_width=260),
                icon=folium.Icon(color="green", icon="leaf", prefix="fa"),
            ).add_to(m)
        st_folium(m, use_container_width=True, height=540, key="main_sites_map")
        st.markdown("### Locations in current view")
        cols = [c for c in ["site_name", "site_type", "latitude", "longitude", "data_status"] if c in map_sites.columns]
        st.dataframe(map_sites[cols], use_container_width=True, hide_index=True)
    else:
        st.error("The sites.csv file needs latitude and longitude columns to display the map.")
    st.markdown("<div class='warning-banner'><b>Reminder:</b> Coordinates in the starter dataset are labelled as demo values. Verify them before using this map in a report or presentation.</div>", unsafe_allow_html=True)

# --------------------------- Plant intelligence ----------------------
elif page == "Plant intelligence":
    st.markdown("# 🌱 Plant intelligence")
    st.markdown("<p class='section-note'>Browse candidate trees and greening interventions. This page uses reference data and filters, not an AI plant-selection model.</p>", unsafe_allow_html=True)
    f1, f2 = st.columns(2)
    with f1:
        filter_type = st.selectbox("Site type", ["All site types"] + SITE_TYPES, key="plant_site_filter")
    with f2:
        filter_water = st.selectbox("Water need", ["Any water need", "Low", "Low-medium", "Medium", "High"], key="plant_water_filter")
    view = plants.copy()
    if filter_type != "All site types" and "site_types" in view.columns:
        view = view[view["site_types"].fillna("").str.contains(filter_type, case=False, regex=False)]
    if filter_water != "Any water need" and "water_need" in view.columns:
        view = view[view["water_need"].fillna("").str.lower() == filter_water.lower()]
    st.caption(f"Showing {len(view)} of {len(plants)} reference entries")
    if view.empty:
        st.info("No entries match those filters. Try a different site type or water need.")
    else:
        st.dataframe(view, use_container_width=True, hide_index=True)
        csv_data = view.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Download filtered plant list (.csv)", data=csv_data, file_name="greenzone_plant_options.csv", mime="text/csv")
    st.markdown("## What to verify for each candidate")
    v1, v2, v3 = st.columns(3)
    with v1:
        st.markdown("<div class='info-card'><h3>🌳 Site fit</h3><p>Confirm local climate, soil, sunlight, available root space, utilities and mature canopy.</p></div>", unsafe_allow_html=True)
    with v2:
        st.markdown("<div class='info-card'><h3>💧 Water & care</h3><p>Check establishment watering, seasonal supply, maintenance capacity and long-term costs.</p></div>", unsafe_allow_html=True)
    with v3:
        st.markdown("<div class='info-card'><h3>🏗️ Built environments</h3><p>Rooftop and vertical systems need professional checks for load, waterproofing, drainage and safe access.</p></div>", unsafe_allow_html=True)
    st.markdown("<div class='warning-banner'><b>Important:</b> Entries are illustrative starter references. Consult qualified local horticulture or urban forestry experts before selecting species or planting.</div>", unsafe_allow_html=True)

# ------------------------------- About --------------------------------
else:
    st.markdown("# ℹ️ About GreenZone AI")
    st.markdown("<p class='section-note'>A student prototype for exploring how data and maps might support urban greening decisions.</p>", unsafe_allow_html=True)
    st.markdown("## Project workflow")
    steps = st.columns(4)
    for col, number, title, desc in zip(
        steps,
        ["01", "02", "03", "04"],
        ["Enter site data", "Screen suitability", "Review options", "Export report"],
        ["Record site type and conditions.", "View an experimental model output.", "Filter plant/intervention references.", "Save a text summary for review."],
    ):
        with col:
            st.markdown(f"<div class='info-card'><div class='pill'>STEP {number}</div><h3 style='margin-top:12px'>{title}</h3><p>{desc}</p></div>", unsafe_allow_html=True)
    st.markdown("## Technical stack")
    st.write("Python · Streamlit · Pandas · Scikit-learn Random Forest · Joblib · Folium · CSV datasets")
    st.markdown("## Scope and limitations")
    st.markdown(
        """
        - The included training labels are demonstration data and do **not** establish reliable real-world predictions.
        - The displayed prediction is an experimental machine-learning output, not a professional environmental assessment.
        - Plant suggestions come from CSV reference data and simple filters; they are **not** generated by machine learning.
        - The map displays supplied coordinates; it does not perform satellite image analysis or advanced GIS suitability modelling.
        - AQI alone cannot determine a safe or appropriate tree count and does not prove that a proposed planting will reduce pollution.
        - Rooftop planting requires structural-load, drainage, waterproofing and safety assessment.
        - Replace demo data with verified, documented local data and evaluate the model before making public claims.
        """
    )
    st.markdown("## Useful data references")
    st.markdown("- [CPCB National AQI](https://airquality.cpcb.gov.in/AQI_India/)\n- [OpenStreetMap](https://www.openstreetmap.org/)\n- [India Open Government Data](https://www.data.gov.in/)")

st.markdown("---")
st.markdown("<div style='text-align:center;color:#7a8c80;font-size:.8rem;padding:2px 0 12px'>🌿 GreenZone AI · Student prototype · Validate data before real-world use</div>", unsafe_allow_html=True)
