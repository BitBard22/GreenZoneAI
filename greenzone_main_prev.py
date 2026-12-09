from pathlib import Path
from datetime import datetime
import hashlib
import hmac
import secrets
import sqlite3
import requests
import html
import json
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
GEOJSON_PATH = BASE / "GIS" / "export.geojson"
FEATURES = ["site_type", "usable_area_m2", "temperature_c", "aqi", "water_availability"]
AUTH_DB = BASE / "greenzone_users.db"
AIR_URL = "https://api.openweathermap.org/data/2.5/air_pollution"
SITE_TYPES = ["Roadside", "Median", "Park", "Small spaces", "Industrial zone", "Rooftop"]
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
    [data-testid="stSidebar"] [data-testid="stRadio"] label { margin: 3px 0; }
    [data-testid="stSidebar"] div.stButton > button { background: #e8f2eb !important; color: #123d2b !important; border: 1px solid #c8ddcf !important; }
    [data-testid="stSidebar"] div.stButton > button:hover { background: #ffffff !important; color: #123d2b !important; }
    .sidebar-user { background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.14); padding: 12px; border-radius: 12px; margin-top: 18px; }
    .subtle { color: #6d7e73; font-size: .88rem; }
    /* Main page text: keep foreground clearly readable on the pale background */
    .stApp, .stApp p, .stApp span, .stApp label,
    .stApp [data-testid="stMarkdownContainer"],
    .stApp [data-testid="stMarkdownContainer"] p,
    .stApp [data-testid="stMarkdownContainer"] li,
    .stApp [data-testid="stWidgetLabel"],
    .stApp [data-testid="stWidgetLabel"] p,
    .stApp [data-testid="stCaptionContainer"] {
        color: #263b30 !important;
    }

    /* Fix the Expected Pollution Capture information notice.
       Streamlit's default dark alert background was conflicting with
       the dark text inherited from the main-page typography rules. */
    .stApp [data-testid="stAlert"] {
        background: #e8f5e9 !important;
        border: 1px solid #b7d8bd !important;
        border-left: 5px solid #268553 !important;
        border-radius: 10px !important;
    }
    .stApp [data-testid="stAlert"] *,
    .stApp [data-testid="stAlert"] p,
    .stApp [data-testid="stAlert"] span,
    .stApp [data-testid="stAlert"] div {
        color: #173c2c !important;
    }
    .stApp [data-testid="stAlert"] [data-testid="stMarkdownContainer"] *,
    .stApp [data-testid="stAlert"] [data-testid="stMarkdownContainer"] p {
        color: #173c2c !important;
        -webkit-text-fill-color: #173c2c !important;
    }

    /* Keep sidebar navigation readable despite the global main-page text rule */
    .stApp [data-testid="stSidebar"],
    .stApp [data-testid="stSidebar"] *,
    .stApp [data-testid="stSidebar"] p,
    .stApp [data-testid="stSidebar"] span,
    .stApp [data-testid="stSidebar"] label,
    .stApp [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] * {
        color: #f1f8f2 !important;
    }
    .stApp [data-testid="stSidebar"] [data-testid="stRadio"] label {
        color: #f1f8f2 !important;
    }
    .stApp [data-testid="stSidebar"] [data-testid="stRadio"] label p,
    .stApp [data-testid="stSidebar"] [data-testid="stRadio"] label span {
        color: #f1f8f2 !important;
    }
    h1, h2, h3, h4 {
        font-family: 'Manrope', sans-serif !important;
        color: #173c2c !important;
    }
    h1 { letter-spacing: -1.2px; }
    /* Keep text inside dark input controls light and readable */
    .stApp input, .stApp textarea,
    .stApp [data-baseweb="select"] *,
    .stApp [data-baseweb="input"] input,
    .stApp [data-testid="stNumberInput"] input {
        color: #f7f7f2 !important;
    }
    .stApp input::placeholder, .stApp textarea::placeholder {
        color: #c9c9c2 !important;
        opacity: 1;
    }
    /* Streamlit slider values and labels */
    .stApp [data-testid="stSlider"] *,
    .stApp [data-testid="stSelectSlider"] * {
        color: #263b30 !important;
    }
    [data-testid="stMetric"] { background: white; border: 1px solid #e0e9df; padding: 17px 18px; border-radius: 15px; box-shadow: 0 3px 12px rgba(18,61,43,0.04); }
    [data-testid="stMetricLabel"] { color: #62766a !important; }
    [data-testid="stMetricValue"] { color: #173c2c !important; }
    div.stButton > button, div.stDownloadButton > button {
        border-radius: 10px !important;
        font-weight: 700 !important;
        min-height: 42px;
        background: #16734a !important;
        border: 1px solid #16734a !important;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
    }
    div.stButton > button *,
    div.stDownloadButton > button * {
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
    }
    div.stButton > button:hover, div.stDownloadButton > button:hover {
        background: #105b39 !important;
        border-color: #105b39 !important;
        color: #ffffff !important;
    }
    /* Keep all main-page notices readable against pale backgrounds. */
    .stApp [data-testid="stAlert"] {
        background: #eef5ff !important;
        border: 1px solid #c6d9f2 !important;
        border-left: 5px solid #3978b8 !important;
        border-radius: 10px !important;
    }
    .stApp [data-testid="stAlert"] *,
    .stApp [data-testid="stAlert"] p,
    .stApp [data-testid="stAlert"] span,
    .stApp [data-testid="stAlert"] div {
        color: #18324d !important;
        -webkit-text-fill-color: #18324d !important;
    }
    .login-wrap { max-width: 520px; margin: 5vh auto; background: white; border: 1px solid #e0e9df; border-radius: 20px; padding: 28px; box-shadow: 0 10px 30px rgba(18,61,43,.08); }
    .brand-mark { font-size: 2.2rem; }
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

    /* Final override: Streamlit radio navigation labels in the dark sidebar */
    section[data-testid="stSidebar"] [data-testid="stRadio"] label,
    section[data-testid="stSidebar"] [data-testid="stRadio"] label *,
    section[data-testid="stSidebar"] [data-testid="stRadio"] label p,
    section[data-testid="stSidebar"] [data-testid="stRadio"] label span {
        color: #f7fff8 !important;
        -webkit-text-fill-color: #f7fff8 !important;
        opacity: 1 !important;
    }

    /* Dedicated selected-place banner, independent of Streamlit alert theme */
    .location-verified-banner {
        display: block;
        width: 100%;
        box-sizing: border-box;
        background: #e8f5e9 !important;
        color: #173c2c !important;
        border: 1px solid #b7d8bd;
        border-left: 5px solid #268553;
        border-radius: 10px;
        padding: 16px 18px;
        font-weight: 600;
        line-height: 1.5;
        overflow-wrap: anywhere;
    }
    .location-verified-banner * {
        color: #173c2c !important;
        -webkit-text-fill-color: #173c2c !important;
    }
    .result-banner { background: #e9f5ec; border-left: 5px solid #268553; border-radius: 10px; padding: 14px 17px; color: #173c2c; }
    .warning-banner { background: #fff6dc; border-left: 5px solid #d6a22b; border-radius: 10px; padding: 13px 16px; color: #674d0b; }
    hr { border-color: #dfe8df; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ------------------------ Authentication & API ----------------------
def db_connect():
    con = sqlite3.connect(AUTH_DB)
    con.execute("CREATE TABLE IF NOT EXISTS users (email TEXT PRIMARY KEY, salt TEXT NOT NULL, password_hash TEXT NOT NULL, created_at TEXT NOT NULL)")
    con.commit()
    return con


def password_digest(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000).hex()


def register_user(email: str, password: str) -> tuple[bool, str]:
    email = email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        return False, "Enter a valid email address."
    if len(password) < 8:
        return False, "Password must contain at least 8 characters."
    salt = secrets.token_bytes(16)
    con = db_connect()
    try:
        con.execute("INSERT INTO users VALUES (?, ?, ?, ?)", (email, salt.hex(), password_digest(password, salt), datetime.now().isoformat(timespec="seconds")))
        con.commit()
        return True, "Account created. You can now sign in."
    except sqlite3.IntegrityError:
        return False, "An account with this email already exists. Please sign in."
    finally:
        con.close()


def verify_user(email: str, password: str) -> bool:
    con = db_connect()
    try:
        row = con.execute("SELECT salt, password_hash FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
    finally:
        con.close()
    if not row:
        return False
    return hmac.compare_digest(password_digest(password, bytes.fromhex(row[0])), row[1])


@st.cache_data(ttl=300, show_spinner=False)
def get_air_quality(lat: float, lon: float, api_key: str) -> dict:
    response = requests.get(AIR_URL, params={"lat": lat, "lon": lon, "appid": api_key}, timeout=20)
    response.raise_for_status()
    payload = response.json()
    if not payload.get("list"):
        raise ValueError("The API returned no air-quality records for these coordinates.")
    return payload["list"][0]


def get_api_key():
    try:
        return st.secrets["OPENWEATHER_API_KEY"]
    except Exception:
        return None


@st.cache_data(ttl=3600, show_spinner=False)
def search_verified_places(query: str) -> list[dict]:
    """Search the OpenStreetMap Nominatim index for named places and addresses."""
    query = query.strip()
    if len(query) < 3:
        return []
    response = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={
            "q": query,
            "format": "jsonv2",
            "limit": 8,
            "addressdetails": 1,
            "countrycodes": "in",
            # Vijayawada viewbox is a relevance bias, not a hard boundary.
            "viewbox": "80.48,16.60,80.78,16.40",
            "bounded": 0,
        },
        headers={"User-Agent": "GreenZoneAI-StudentPrototype/1.0 (location search)"},
        timeout=15,
    )
    response.raise_for_status()
    results = []
    for item in response.json():
        try:
            results.append({
                "name": item.get("name") or item.get("display_name", "Unnamed place"),
                "display_name": item.get("display_name", ""),
                "latitude": float(item["lat"]),
                "longitude": float(item["lon"]),
                "category": item.get("type") or item.get("class") or "Place",
            })
        except (KeyError, TypeError, ValueError):
            continue
    return results


def show_air_quality(lat: float, lon: float, key_suffix: str = "site"):
    st.markdown("### 🌫️ Live Air Quality & Pollution Insights")
    st.caption("OpenWeather Air Pollution API · Provider-supplied current estimates for the selected coordinates; not direct sensor readings.")
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Latitude", f"{lat:.6f}")
    with col2:
        st.metric("Longitude", f"{lon:.6f}")
    refresh_clicked = st.button(
        "↻ Fetch latest available air-quality data",
        key=f"refresh_air_{key_suffix}",
        type="primary",
        use_container_width=True,
    )
    if refresh_clicked:
        get_air_quality.clear()
        st.session_state[f"air_refresh_{key_suffix}"] = datetime.now().isoformat(timespec="seconds")
    api_key = get_api_key()
    if not api_key:
        st.warning("API key not found. Add OPENWEATHER_API_KEY to .streamlit/secrets.toml and restart Streamlit.")
        return None
    try:
        with st.spinner("Fetching current air-quality estimates..."):
            record = get_air_quality(float(lat), float(lon), api_key)
        components = record.get("components", {})
        aqi = record.get("main", {}).get("aqi")
        labels = {1: "Good", 2: "Fair", 3: "Moderate", 4: "Poor", 5: "Very poor"}
        st.markdown("#### Current pollution indicators")
        if aqi is not None:
            st.metric("OpenWeather Air Quality Index", f"{aqi}/5", labels.get(aqi, "Provider scale"))
        names = [("PM2.5", "pm2_5"), ("PM10", "pm10"), ("Carbon monoxide (CO)", "co"), ("Nitrogen dioxide (NO₂)", "no2"), ("Sulphur dioxide (SO₂)", "so2"), ("Ozone (O₃)", "o3"), ("Nitric oxide (NO)", "no"), ("Ammonia (NH₃)", "nh3")]
        cards = st.columns(4)
        for i, (label, field) in enumerate(names):
            value = components.get(field)
            cards[i % 4].metric(label, f"{value:.2f} µg/m³" if isinstance(value, (int, float)) else "N/A")
        observed = datetime.fromtimestamp(record.get("dt", datetime.now().timestamp())).astimezone().strftime("%d %b %Y, %I:%M %p %Z")
        st.caption(f"Provider observation time: {observed} · Source: OpenWeather Air Pollution API")
        refreshed = st.session_state.get(f"air_refresh_{key_suffix}")
        if refreshed:
            st.caption(f"Last refresh requested: {refreshed}")
        st.caption("These are provider-supplied current estimates, not second-by-second sensor readings. OpenWeather AQI is 1–5, not India's CPCB AQI (0–500).")
        return {"aqi_openweather": aqi, "components": components, "observed_at": observed}
    except requests.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else "unknown"
        st.error(f"Air-quality request failed (HTTP {code}). Check that the API key is active and valid.")
    except requests.RequestException as exc:
        st.error(f"Could not reach the air-quality API: {exc}")
    except (ValueError, KeyError, TypeError) as exc:
        st.error(f"Could not read the API response: {exc}")
    return None


# ------------------------------- Login --------------------------------
if "authenticated_user" not in st.session_state:
    st.session_state["authenticated_user"] = None

if not st.session_state["authenticated_user"]:
    st.markdown("<div class='login-wrap'><div class='brand-mark'>🌿</div><h1>GreenZone AI</h1><p class='section-note'>Urban Greening & Environmental Planning</p></div>", unsafe_allow_html=True)
    left, center, right = st.columns([1, 2, 1])
    with center:
        mode = st.radio("Account", ["Sign in", "Create account"], horizontal=True, key="auth_mode")
        with st.form("auth_form", clear_on_submit=False):
            email = st.text_input("Email address", placeholder="you@example.com")
            password = st.text_input("Password", type="password", placeholder="At least 8 characters")
            if mode == "Create account":
                confirm = st.text_input("Confirm password", type="password")
                submitted_auth = st.form_submit_button("Create account", type="primary", use_container_width=True)
            else:
                confirm = ""
                submitted_auth = st.form_submit_button("Sign in", type="primary", use_container_width=True)
        if submitted_auth:
            if mode == "Create account":
                if password != confirm:
                    st.error("Passwords do not match.")
                else:
                    ok, message = register_user(email, password)
                    (st.success if ok else st.error)(message)
            elif verify_user(email, password):
                st.session_state["authenticated_user"] = email.strip().lower()
                st.rerun()
            else:
                st.error("Email or password is incorrect. If you are new, create an account first.")
        st.caption("Prototype note: accounts are stored locally in greenzone_users.db on this computer. This is suitable for a classroom demo, not production deployment or multi-user hosting.")
    st.stop()

# ------------------------------- Data --------------------------------
@st.cache_data

def load_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)

@st.cache_data
def load_green_spaces(path_text: str) -> dict | None:
    """Load the locally supplied GeoJSON green-space layer, if present."""
    path = Path(path_text)
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if data.get("type") != "FeatureCollection" or not isinstance(data.get("features"), list):
            return None
        return data
    except (OSError, json.JSONDecodeError, AttributeError):
        return None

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


def _site_matches(site_types_value, selected_site: str) -> bool:
    tokens = [part.strip().lower() for part in str(site_types_value or "").split(";")]
    selected = selected_site.strip().lower()
    if selected == "small spaces":
        return any(token in {"small spaces", "balcony/containers", "large containers"} for token in tokens)
    if selected == "median":
        return any(token.startswith("median") or token in {"traffic island", "traffic island (restricted)"} for token in tokens)
    if selected == "roadside":
        return any(token.startswith("roadside") or token == "bioswale" for token in tokens)
    if selected == "park":
        return any(token in {"park", "large parks", "community garden", "large open spaces"} for token in tokens)
    return selected in tokens

def _water_rank(value) -> int:
    value = str(value or "").strip().lower()
    ranks = {
        "very low": 1, "low": 2, "low after establishment": 2,
        "low-medium": 3, "low medium": 3, "medium": 4,
        "medium-high": 5, "medium high": 5, "high": 6
    }
    return ranks.get(value, 99)

def candidate_plants(site_type: str, water_level: str) -> pd.DataFrame:
    choices = plants.copy()
    if "site_types" in choices.columns:
        choices = choices[choices["site_types"].apply(lambda value: _site_matches(value, site_type))]
    if "water_need" in choices.columns:
        available_rank = {"Low": 2, "Medium": 4, "High": 6}.get(water_level, 4)
        choices = choices[choices["water_need"].apply(_water_rank) <= available_rank]
    return choices


def navigate_to(target: str) -> None:
    st.session_state["page_choice"] = target


def estimate_pollution_capture(recommendations: list[dict]) -> dict:
    """Calculate PM capture only where documented species-specific rates exist.

    Expected data columns in data/plants.csv:
      pm25_removal_g_tree_year, pm10_removal_g_tree_year, removal_rate_source
    Rates must be sourced from studies applicable to the species and stated conditions.
    """
    rows = []
    for item in recommendations:
        match = plants[plants["plant_name"].astype(str) == str(item.get("Plant", ""))]
        if match.empty:
            continue
        record = match.iloc[0]
        row = {"Plant": item.get("Plant"), "Estimated plants": item.get("Estimated quantity")}
        has_any_rate = False
        for pollutant, col in [("PM2.5", "pm25_removal_g_tree_year"), ("PM10", "pm10_removal_g_tree_year")]:
            rate = safe_float(record.get(col), 0.0) if col in plants.columns else 0.0
            if rate > 0:
                row[f"{pollutant} capture (kg/year)"] = item.get("Estimated quantity", 0) * rate / 1000.0
                has_any_rate = True
            else:
                row[f"{pollutant} capture (kg/year)"] = None
        source = str(record.get("removal_rate_source", "")).strip() if "removal_rate_source" in plants.columns else ""
        row["Rate reference"] = source if source else "No documented species-specific rate"
        if has_any_rate and source:
            rows.append(row)
    return {"rows": rows, "pm25_total": sum(r.get("PM2.5 capture (kg/year)") or 0 for r in rows),
            "pm10_total": sum(r.get("PM10 capture (kg/year)") or 0 for r in rows)}


def report_text(result: dict) -> str:
    components = result.get("air_components", {}) or {}
    pollutant_lines = []
    for label, field in [("PM2.5", "pm2_5"), ("PM10", "pm10"), ("CO", "co"),
                         ("NO2", "no2"), ("SO2", "so2"), ("O3", "o3"),
                         ("NO", "no"), ("NH3", "nh3")]:
        value = components.get(field)
        pollutant_lines.append(f"{label}: {value} µg/m³" if isinstance(value, (int, float)) else f"{label}: Not available")
    recommendation_lines = []
    for item in result.get("recommendations", []):
        recommendation_lines.append(
            f"- {item.get('Plant')}: {item.get('Estimated quantity')} plants; "
            f"spacing {item.get('Spacing (m)')} m; water need {item.get('Water need')}"
        )
    if not recommendation_lines:
        recommendation_lines = ["No matching plant reference entries were available."]
    return f"""GREENZONE AI — SITE ASSESSMENT REPORT
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}

SITE DETAILS
Site name: {result['site_name']}
Site type: {result['site_type']}
Total usable area: {result['usable_area_m2']:.1f} m²
Effective planting area: {result.get('effective_area_m2', 0):.1f} m²
Planting-area allocation: {result.get('layout_efficiency', 0)}%
Water availability: {result['water_availability']}
Coordinates: {result['latitude']:.6f}, {result['longitude']:.6f}

AIR-QUALITY DATA
Source: OpenWeather Air Pollution API
API status: {result.get('air_quality_status', 'Not fetched')}
Provider observation time: {result.get('air_observed_at', 'Not available')}
OpenWeather AQI (scale 1–5): {result.get('air_aqi', 'Not available')}
{chr(10).join(pollutant_lines)}

AUTOMATIC PLANTING PLAN
{chr(10).join(recommendation_lines)}

ESTIMATION METHOD
Plant quantity is a preliminary square-grid capacity estimate:
N = floor(effective planting area / spacing²).
Each plant row is an alternative layout scenario; do not add alternative quantities together.

EXPECTED POLLUTION CAPTURE
{result.get('pollution_capture_note', 'No verified rate data available.')}
{chr(10).join([str(row) for row in result.get('pollution_capture', {}).get('rows', [])])}
PM2.5 captured (kg/year): {result.get('pollution_capture', {}).get('pm25_total', 0):.3f}
PM10 captured (kg/year): {result.get('pollution_capture', {}).get('pm10_total', 0):.3f}

IMPORTANT LIMITATIONS
This is a student research prototype. API values are provider-supplied estimates, not direct sensor readings.
Plant counts are preliminary spacing-based estimates, not a professional landscape design. A plant count or
AQI value alone cannot establish a reduction in ambient AQI. Use documented species-specific removal rates,
validate the site and consult local horticulture/environmental experts before implementation.
Rooftop planting requires structural-load, waterproofing, drainage and safety checks.
"""

# ------------------------------ Sidebar ------------------------------
valid_pages = ["Overview", "Assess a site", "Suitability map", "Plant intelligence", "About the project"]
if st.session_state.get("page_choice") not in valid_pages:
    st.session_state["page_choice"] = "Overview"

with st.sidebar:
    st.markdown("<div style='font-size:2.2rem;margin:8px 0 0 6px'>🌿</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:1.35rem;font-weight:800;margin-left:6px'>GreenZone AI</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:.82rem;color:#c5dfce;margin:3px 0 22px 6px'>Urban greening planner · Vijayawada pilot</div>", unsafe_allow_html=True)
    st.markdown("<div style='height:1px;background:rgba(255,255,255,.2);margin:0 4px 18px'></div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:.72rem;letter-spacing:1.3px;font-weight:800;color:#b5d9c0;margin:0 0 9px 8px'>NAVIGATION</div>", unsafe_allow_html=True)
    page = st.radio(
        "Main menu",
        ["Overview", "Assess a site", "Suitability map", "Plant intelligence", "About the project"],
        key="page_choice",
        label_visibility="collapsed",
    )
    st.markdown("<div style='height:1px;background:rgba(255,255,255,.2);margin:18px 4px'></div>", unsafe_allow_html=True)
    st.markdown(
        f"<div class='sidebar-user'><div style='font-size:.68rem;letter-spacing:1px;color:#b5d9c0'>SIGNED IN</div><div style='font-weight:700;overflow-wrap:anywhere'>{html.escape(st.session_state['authenticated_user'])}</div><div style='font-size:.76rem;color:#c5dfce;margin-top:4px'>Local prototype workspace</div></div>",
        unsafe_allow_html=True,
    )
    if st.button("Sign out", key="sign_out", use_container_width=True):
        st.session_state["authenticated_user"] = None
        st.session_state["latest_assessment"] = None
        st.rerun()

model_available = MODEL_PATH.exists()

# ------------------------------ Overview -----------------------------
if page == "Overview":
    st.markdown(
        "<div class='hero'><div class='eyebrow'>SMARTER CITIES · GREENER STREETS</div><h1>From cleaner air to greener spaces.</h1><p>Monitor air pollution, identify suitable plants and estimate a site-based planting plan.</p></div>",
        unsafe_allow_html=True,
    )
    m1, m2 = st.columns(2)
    m1.metric("Plant reference entries", len(plants))
    m2.metric("Monitoring pilot", "Vijayawada")

    st.markdown("## Start here")
    st.markdown("<p class='section-note'>Choose a task to begin. Each section is designed to guide you through one step.</p>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("<div class='info-card'><div style='font-size:1.8rem'>🧭</div><h3>1. Assess a site</h3><p>Search and select a named place, then view air-quality estimates and a planting-quantity estimate.</p></div>", unsafe_allow_html=True)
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
    st.markdown("# Site Assessment & Green Planning")
    st.markdown(
        "<p class='section-note'>Search for a named place or address. Select a matching result to populate its coordinates before generating a green plan.</p>",
        unsafe_allow_html=True,
    )

    st.markdown("### 1 · Find and verify the location")
    search_col, button_col = st.columns([4, 1])
    with search_col:
        location_query = st.text_input(
            "Search place or address",
            placeholder="Example: Benz Circle, Vijayawada",
            key="location_query",
            help="Enter at least 3 characters. Matching places in India are listed after you press Search; Vijayawada results are prioritised.",
        )
    with button_col:
        st.write("")
        st.write("")
        search_clicked = st.button("Search", type="secondary", use_container_width=True)

    if search_clicked:
        if len(location_query.strip()) < 3:
            st.session_state["location_search_results"] = []
            st.warning("Enter at least 3 characters to search.")
        else:
            try:
                with st.spinner("Searching the OpenStreetMap place index..."):
                    st.session_state["location_search_results"] = search_verified_places(location_query)
                if not st.session_state["location_search_results"]:
                    st.warning("No matching place was found. Try a more specific address or nearby landmark.")
            except requests.RequestException as exc:
                st.session_state["location_search_results"] = []
                st.error(f"Location search could not be completed: {exc}")

    st.caption("Suggestions appear below after you press Search. Results are matched from OpenStreetMap; they do not confirm land availability or planting permission.")
    search_results = st.session_state.get("location_search_results", [])
    if search_results:
        result_labels = [
            f"{item['display_name']} · {item['latitude']:.6f}, {item['longitude']:.6f}"
            for item in search_results
        ]
        selected_index = st.selectbox(
            "Matching locations · choose the closest result",
            options=list(range(len(search_results))),
            format_func=lambda index: result_labels[index],
            key="location_result_index",
        )
        if st.button("Use this location", type="primary", key="confirm_location"):
            st.session_state["selected_verified_location"] = search_results[selected_index]
            st.session_state["latest_assessment"] = None
            st.success("Location selected. Its coordinates are now linked to this assessment.")

    selected_location = st.session_state.get("selected_verified_location")
    if not selected_location:
        st.info("Search for a location and select a matching result before continuing.")
        st.stop()

    st.markdown("#### Selected location")
    st.markdown(
        f"<div class='location-verified-banner'>Place found in OpenStreetMap: {html.escape(selected_location['display_name'])}</div>",
        unsafe_allow_html=True,
    )
    coord1, coord2 = st.columns(2)
    coord1.metric("Latitude", f"{selected_location['latitude']:.6f}")
    coord2.metric("Longitude", f"{selected_location['longitude']:.6f}")
    st.caption(
        "These coordinates belong to the selected mapped feature or address. For a large park, "
        "road, or property, they may not identify the exact planting spot. Confirm the precise "
        "site on the ground before using the estimate."
    )
    preview = folium.Map(
        location=[selected_location["latitude"], selected_location["longitude"]],
        zoom_start=16,
        control_scale=True,
    )
    folium.Marker(
        [selected_location["latitude"], selected_location["longitude"]],
        tooltip=selected_location["name"],
        popup=html.escape(selected_location["display_name"]),
    ).add_to(preview)
    st_folium(preview, use_container_width=True, height=300, key="selected_location_preview")

    st.markdown("### 2 · Site information")
    with st.form("site_assessment_form", border=True):
        st.caption("The site name is taken from the selected place result, not arbitrary free text.")
        st.text_input(
            "Verified place name",
            value=selected_location["display_name"],
            disabled=True,
        )
        a, b = st.columns(2)
        with a:
            site_type = st.selectbox("Site type", SITE_TYPES)
            area = st.number_input(
                "Usable site area (m²)",
                min_value=1.0,
                max_value=10000000.0,
                value=500.0,
                step=10.0,
            )
        with b:
            water = st.select_slider("Water availability", options=WATER_LEVELS, value="Medium")
            efficiency = st.slider(
                "Area available for planting (%)",
                50, 95, 80, 5,
                help="The system allows for paths, boundaries and non-planting space.",
            )
        st.markdown("### 3 · Site coordinates")
        st.caption("Automatically populated from the selected place.")
        lat_col, lon_col = st.columns(2)
        lat_col.text_input("Latitude", value=f"{selected_location['latitude']:.6f}", disabled=True)
        lon_col.text_input("Longitude", value=f"{selected_location['longitude']:.6f}", disabled=True)
        submitted = st.form_submit_button(
            "Generate green plan",
            type="primary",
            use_container_width=True,
        )

    latitude = selected_location["latitude"]
    longitude = selected_location["longitude"]
    st.markdown("### 4 · Live Air Quality & Pollution Insights")
    air_result = show_air_quality(latitude, longitude, "assessment")

    if submitted:
        effective_area = area * efficiency / 100.0
        matches = candidate_plants(site_type, water)
        recommendations = []
        if not matches.empty and "spacing_m" in matches.columns and "plant_name" in matches.columns:
            for _, plant in matches.iterrows():
                spacing = safe_float(plant.get("spacing_m"), 0)
                if spacing > 0:
                    count = max(0, math.floor(effective_area / (spacing * spacing)))
                    if count > 0:
                        recommendations.append({
                            "Plant": str(plant.get("plant_name", "Candidate")),
                            "Estimated quantity": count,
                            "Spacing (m)": spacing,
                            "Water need": str(plant.get("water_need", "Not specified")),
                            "Sunlight": str(plant.get("sunlight", "Not specified")),
                            "After-establishment watering": str(plant.get("watering_after_establishment", "Not specified")),
                            "Spacing basis": str(plant.get("spacing_or_container", "Reference spacing")),
                            "Calculation": "Effective area ÷ spacing² (preliminary)"
                        })
        rec_df = pd.DataFrame(recommendations)
        if not rec_df.empty:
            rec_df = rec_df.sort_values("Estimated quantity", ascending=False).head(5)
        capture = estimate_pollution_capture(recommendations)
        result = {
            "site_name": selected_location["display_name"],
            "site_type": site_type,
            "usable_area_m2": area,
            "effective_area_m2": effective_area,
            "layout_efficiency": efficiency,
            "water_availability": water,
            "temperature_c": 0.0,
            "air_quality_status": "Fetched from OpenWeather" if air_result else "Not fetched / unavailable",
            "latitude": latitude,
            "longitude": longitude,
            "location_source": "OpenStreetMap Nominatim",
            "prediction": "Rule-based first-pass planting recommendation; not a validated ML prediction",
            "plant_names": ", ".join(rec_df["Plant"].tolist()) if not rec_df.empty else "No matching plant reference data",
            "recommendations": recommendations[:5],
            "air_components": air_result.get("components", {}) if air_result else {},
            "air_aqi": air_result.get("aqi_openweather") if air_result else None,
            "air_observed_at": air_result.get("observed_at", "Not available") if air_result else "Not available",
            "pollution_capture": capture,
            "pollution_capture_note": ("Calculated from documented species-specific annual removal rates in data/plants.csv. This is pollutant mass captured, not an ambient AQI reduction prediction." if capture["rows"] else "Not numerically estimated: no documented species-specific annual PM2.5/PM10 removal rates with traceable references are currently available for the recommended plants. No AQI reduction percentage is claimed."),
        }
        st.session_state["latest_assessment"] = result

    result = st.session_state.get("latest_assessment")
    if result:
        st.markdown("---")
        st.markdown("## Green planning recommendations")
        st.markdown("<div class='result-banner'><b>Your site-based planting plan is ready.</b> Plant options and quantities are generated automatically from site type, water availability, usable area and spacing values in the plant reference file.</div>", unsafe_allow_html=True)
        q1, q2, q3 = st.columns(3)
        q1.metric("Effective planting area", f"{result['effective_area_m2']:,.1f} m²")
        q2.metric("Plant types recommended", len(result.get("recommendations", [])))
        top_capacity = max((x["Estimated quantity"] for x in result.get("recommendations", [])), default=0)
        q3.metric("Top candidate capacity", f"{top_capacity:,}")
        st.markdown("### Recommended plant types and quantities")
        if result.get("recommendations"):
            st.dataframe(pd.DataFrame(result["recommendations"]), use_container_width=True, hide_index=True)
            st.caption("Each row is an alternative layout scenario. Do not add the quantities together: select a final mixed planting design after checking mature canopy/root spread, setbacks, soil, utilities and local horticulture advice.")
        else:
            st.warning("No matching plant records with valid spacing were found. Check data/plants.csv and add verified species and spacing references.")
        st.markdown("### How does GreenZone AI calculate plant quantity?")
        st.latex(r"N = \left\lfloor \frac{A \times E}{S^2} \right\rfloor")
        st.caption("A = entered site area (m²), E = planting-area fraction, S = reference spacing (m). This is a simple square-grid capacity estimate, not a final landscape design.")
        st.markdown("### Expected Pollution Capture")
        st.caption("GreenZone AI calculates annual pollutant mass captured only when the selected plant has a documented species-specific rate and source reference. This is not the same as predicting a percentage decrease in ambient AQI.")
        capture = result.get("pollution_capture", {})
        if capture.get("rows"):
            capture_df = pd.DataFrame(capture["rows"])
            st.dataframe(capture_df, use_container_width=True, hide_index=True)
            c1, c2 = st.columns(2)
            c1.metric("Estimated PM2.5 captured", f"{capture.get('pm25_total', 0):.3f} kg/year")
            c2.metric("Estimated PM10 captured", f"{capture.get('pm10_total', 0):.3f} kg/year")
            st.caption("Scenario estimate based on the cited rates entered in data/plants.csv. Actual capture varies with tree age, canopy/leaf area, weather, pollution concentration, resuspension and maintenance.")
        else:
            st.info("Expected Pollution Capture module is enabled, but a defensible numeric value is not yet available for these recommended plants. Add verified PM2.5/PM10 annual removal rates and publication references to data/plants.csv; the app will then calculate plant-wise and total kg/year automatically.")
            st.markdown("**Required dataset fields:** `pm25_removal_g_tree_year`, `pm10_removal_g_tree_year`, `removal_rate_source`. Leave unknown rates blank; do not enter assumed values.")
            st.markdown("**Research basis:** i-Tree Eco-style dry-deposition estimates use pollutant concentration, deposition velocity, canopy/leaf area and meteorological conditions. Species-specific leaf traits and resuspension affect net PM removal.")
            st.markdown("Research reference: [Gaglio et al. (2022), Science of the Total Environment](https://doi.org/10.1016/j.scitotenv.2022.157131) · [i-Tree Eco Dry Deposition Model Description](https://www.itreetools.org/documents/60/i-Tree_Eco_Dry_Deposition_Model_Descriptions_V1.5.pdf)")
        st.markdown("### Site location preview")
        mini_map = folium.Map(location=[result["latitude"], result["longitude"]], zoom_start=15, control_scale=True)
        folium.Marker([result["latitude"], result["longitude"]], tooltip=result["site_name"], popup=html.escape(result["site_type"])).add_to(mini_map)
        st_folium(mini_map, use_container_width=True, height=300, key="assessment_map")
        report = report_text(result)
        st.markdown("### Final report")
        st.download_button(
            "Download complete green planning report",
            data=report,
            file_name="greenzone_green_plan.txt",
            mime="text/plain",
            use_container_width=True,
            type="primary",
        )
        with st.expander("View planning limitations"):
            st.write("Air-quality data are provider-supplied estimates, not direct site sensor measurements. Place search confirms a matching OpenStreetMap feature only; it does not establish land ownership, public access, exact planting boundaries or permission. Plant quantities are preliminary spacing-based alternatives. Confirm soil, drainage, underground utilities, mature plant size, water needs and maintenance. Rooftop planting requires structural and waterproofing checks.")

# ------------------------------ Map ----------------------------------
elif page == "Suitability map":
    st.markdown("# 🗺️ Vijayawada green-space map")
    st.markdown("<p class='section-note'>This map overlays the supplied OpenStreetMap GeoJSON polygons with the starter site records. Polygon presence does not confirm public access, ownership, planting permission or planting suitability.</p>", unsafe_allow_html=True)
    green_spaces = load_green_spaces(str(GEOJSON_PATH))
    if green_spaces is None:
        st.warning("GIS/export.geojson was not found or could not be read. Place the GeoJSON file inside the project's GIS folder.")
    else:
        features = green_spaces.get("features", [])
        st.metric("Green-space polygon features in supplied layer", len(features))
        if not features:
            st.warning("The GeoJSON file contains no polygon features.")

    map_sites = sites.copy()
    if "site_type" in map_sites.columns:
        selected_types = st.multiselect("Filter sample site pins by type", sorted(map_sites["site_type"].dropna().unique().tolist()), default=sorted(map_sites["site_type"].dropna().unique().tolist()))
        map_sites = map_sites[map_sites["site_type"].isin(selected_types)]

    # Centre the map on the Vijayawada pilot area. The GeoJSON is expected
    # to use standard WGS84 longitude/latitude coordinates.
    m = folium.Map(location=[16.5062, 80.6480], zoom_start=12, control_scale=True, tiles="OpenStreetMap")
    if green_spaces is not None and green_spaces.get("features"):
        def green_style(_feature):
            return {"fillColor": "#35a853", "color": "#176b37", "weight": 1, "fillOpacity": 0.32}

        folium.GeoJson(
            green_spaces,
            name="Mapped green-space polygons (GeoJSON)",
            style_function=green_style,
            show=True,
        ).add_to(m)

    if not map_sites.empty and {"latitude", "longitude"}.issubset(map_sites.columns):
        for _, row in map_sites.iterrows():
            name = str(row.get("site_name", "Sample site"))
            typ = str(row.get("site_type", "Unknown"))
            status = str(row.get("data_status", "Status not specified"))
            popup_html = f"<b>{html.escape(name)}</b><br>Type: {html.escape(typ)}<br>Status: {html.escape(status)}"
            folium.Marker(
                [float(row["latitude"]), float(row["longitude"])],
                tooltip=name,
                popup=folium.Popup(popup_html, max_width=260),
                icon=folium.Icon(color="blue", icon="info-sign"),
            ).add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)
    st_folium(m, use_container_width=True, height=560, key="main_sites_map_geojson")
    if not map_sites.empty:
        st.markdown("### Sample site records (demo data; verify before use)")
        cols = [c for c in ["site_name", "site_type", "latitude", "longitude", "data_status"] if c in map_sites.columns]
        st.dataframe(map_sites[cols], use_container_width=True, hide_index=True)
    st.markdown("<div class='warning-banner'><b>GIS data limitations:</b> The GeoJSON layer is a mapped green-space inventory, not a verified vacant-land inventory. Large parks, woodland or other polygons may not be available for new planting. Confirm boundaries, ownership, land use, access, permissions, utilities and field conditions before recommending a site.</div>", unsafe_allow_html=True)

# --------------------------- Plant intelligence ----------------------
elif page == "Plant intelligence":
    st.markdown("# 🌱 Plant intelligence")
    st.markdown("<p class='section-note'>Browse candidate trees and greening interventions. This page uses reference data and filters, not an AI plant-selection model.</p>", unsafe_allow_html=True)
    f1, f2 = st.columns(2)
    with f1:
        filter_type = st.selectbox("Site type", ["All site types"] + SITE_TYPES, key="plant_site_filter")
    with f2:
        filter_water = st.selectbox("Water need", ["Any water need", "Very low", "Low", "Low-medium", "Medium", "Medium-high", "High"], key="plant_water_filter")
    view = plants.copy()
    if filter_type != "All site types" and "site_types" in view.columns:
        view = view[view["site_types"].apply(lambda value: _site_matches(value, filter_type))]
    if filter_water != "Any water need" and "water_need" in view.columns:
        view = view[view["water_need"].apply(_water_rank) == _water_rank(filter_water)]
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
        ["Record site type and conditions.", "Calculate an initial layout estimate using plant spacing.", "Filter plant/intervention references.", "Save a text summary for review."],
    ):
        with col:
            st.markdown(f"<div class='info-card'><div class='pill'>STEP {number}</div><h3 style='margin-top:12px'>{title}</h3><p>{desc}</p></div>", unsafe_allow_html=True)
    st.markdown("## Scope and limitations")
    st.markdown(
        """
        - The included training labels are demonstration data and do **not** establish reliable real-world predictions.
        - Plant quantities are preliminary spacing-based estimates, not professional planting designs.
        - Plant suggestions come from CSV reference data and simple filters; they are **not** generated by machine learning.
        - The map displays supplied coordinates; it does not perform satellite image analysis or advanced GIS suitability modelling.
        - OpenWeather AQI uses a 1–5 scale and is not the CPCB India AQI scale (0–500). Do not mix these scales.
        - API values are provider-supplied current estimates, not direct measurements from a sensor installed at the site.
        - The current assessment workflow does not use the old Random Forest output because its input schema is not validated against the live API data.
        - Rooftop planting requires structural-load, drainage, waterproofing and safety assessment.
        - Replace demo data with verified, documented local data and evaluate the model before making public claims.
        """
    )
    st.markdown("## Account and data handling")
    st.write("The local demonstration login uses SQLite and salted password hashes. Before public deployment, move authentication to a managed identity provider and use a hosted database with access controls.")
    st.write("Air-quality readings are fetched from the OpenWeather Air Pollution API for the entered coordinates. Refresh clears the cached API response before requesting updated data.")
    st.markdown("## Useful data references")
    st.markdown("- [CPCB National AQI](https://airquality.cpcb.gov.in/AQI_India/)\n- [OpenStreetMap](https://www.openstreetmap.org/)\n- [India Open Government Data](https://www.data.gov.in/)")

st.markdown("---")
st.markdown("<div style='text-align:center;color:#7a8c80;font-size:.8rem;padding:2px 0 12px'>Student research prototype · Validate local data before real-world use</div>", unsafe_allow_html=True)
