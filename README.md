# GreenZone AI – Phase 1 (API + existing UI)

This version preserves the existing Streamlit application structure, sidebar, GIS map, plant reference page and local demo login. It uses the OpenWeather Air Pollution API for provider-supplied current estimates. These are not direct sensor measurements.

## 1. Setup

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 2. Add the API key

1. Open the `.streamlit` folder.
2. Copy `secrets.toml.example` and rename the copy to `secrets.toml`.
3. Replace the placeholder with your own OpenWeather API key:

```toml
OPENWEATHER_API_KEY = "YOUR_API_KEY"
```

Do not share `secrets.toml` or upload it to GitHub.

## 3. Run

```powershell
python -m streamlit run app.py
```

## 4. Important notes

- The Refresh button clears the app's cached API response before requesting the latest provider observation.
- A refresh cannot force the provider to publish a new observation; timestamps and values can remain unchanged.
- OpenWeather AQI is on a 1–5 scale, not the Indian CPCB AQI 0–500 scale.
- Plant counts are preliminary spacing-based alternatives.
- Expected Pollution Capture is integrated into Assess a site. It calculates PM2.5/PM10 mass captured (kg/year) only when documented species-specific annual rates and source references are entered in data/plants.csv. Blank rates are intentional; no unsupported values or AQI reduction percentages are invented.
- Research basis: Gaglio et al. (2022), https://doi.org/10.1016/j.scitotenv.2022.157131; i-Tree Eco Dry Deposition Model Description: https://www.itreetools.org/documents/60/i-Tree_Eco_Dry_Deposition_Model_Descriptions_V1.5.pdf.
- The local SQLite login is for a classroom prototype only. Replace it with managed authentication and persistent hosted storage before public multi-user deployment.

## Updated site-assessment workflow

Air-quality monitoring is integrated into **Assess a site**; there is no separate monitoring page. Add `OPENWEATHER_API_KEY` to `.streamlit/secrets.toml` for local use. Do not commit secrets or the local SQLite database.
