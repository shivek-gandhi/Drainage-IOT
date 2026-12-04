# DrainSmart — simulation-only ECE / IoT / ML project

## 2025 rainfall update — read first

The uploaded Open-Meteo CSV contains 2025 only, 8,760 hourly values. The exact weather model is not stored in its metadata; verify the download settings before claiming ERA5. The raw and processed data and retrained model are included. The legacy `observed_*` filenames are retained for compatibility, but contain historical gridded rainfall estimates, not rain-gauge observations. Water-depth labels are synthetic. The original notebooks and example scenario report are synthetic demonstration outputs, not updated 2025 results; use current `models/metrics.json` and dashboard for updated results.

To repeat import/training from the project root:

```powershell
.\.venv\Scripts\python.exe -m src.import_open_meteo
.\.venv\Scripts\python.exe -m src.train --storms data/processed/observed_storms.csv
.\.venv\Scripts\python.exe -m pytest -q
```

The chronological test partition contains zero true high-risk samples (>=15 cm); high-risk detection is not validated. Retain the original synthetic project separately for stress experiments. Avoid reporting the old synthetic metrics as results from this rainfall source. For robust evaluation, extend to 2021–2025, group multi-day storms, and evaluate separately labeled severe stress scenarios. Wokwi and MQTT remain unverified.


A virtual drainage monitoring and early-warning prototype aligned with the supplied roadmap. No site visit, hardware purchase, geography, maps or GIS. Rainfall drives a lumped water balance, synthetic depth labels train a model, and virtual ESP32 telemetry feeds the same causal feature pipeline.

## 1. Run immediately (Windows / VS Code)

Install Python 3.11–3.13 (3.13.5 was used to train the included model), unzip, open the **DrainSmart** folder in VS Code, and open Terminal > New Terminal. Use PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

If Python 3.13 is not installed, use `py -3.11` instead. Using the explicit virtualenv executable avoids PowerShell activation policy problems. macOS/Linux: `python3 -m venv .venv`, then `.venv/bin/python -m pip install -r requirements.txt` and `.venv/bin/python -m streamlit run app.py`.

Open the printed localhost URL (normally http://localhost:8501). All pages can run without MQTT or an observed CSV. Choose **Live IoT → Bundled example (offline)** for an immediate ML prediction. It is example telemetry, not a captured device trace. The app uses a manual Refresh readings button in live mode. On Streamlit Cloud use offline examples only. The included model is trusted project-generated joblib; never load an untrusted joblib.

## 2. Project layout

- `app.py`: six Streamlit pages, site controls, plots, alerts and export.
- `src/physics.py`: one-hour mass balance, interventions, rankings and recovery.
- `src/data.py`: raw CSV audit, quality flags, wet-day event extraction.
- `src/features.py`: shared 12-feature schema and physics baseline.
- `src/train.py`: reproducible seeded scenario generation; persistence, physics, Ridge, RF; chronological splits; artifacts.
- `src/schemas.py`, `src/collector.py`, `src/inference.py`: strict telemetry validation, MQTT/SQLite, offline ingestion, warm-up, prediction.
- `src/reporting.py`: scenario PDF generator.
- `firmware/`: Wokwi sketch, circuit, libraries and pin table in docs.
- `data/`: provenance and generated examples; observed data not bundled.
- `models/`: saved model, metadata, measured metrics and held-out predictions.
- `notebooks/`: runnable analysis notebooks (outputs included; run from project root or notebooks directory).
- `tests/`: automated Python checks; `docs/`: results and step-by-step completion guide.

## 3. Data: replace synthetic rainfall with real observations

Official portal: https://nwdp.nwic.gov.in/en/dataset/rainfall-bihar-telemetry-hourlydata

1. Open the portal. Under **Rainfall Bihar Bihar (2021–2025) Telemetry Hourly CSV**, click Download. Direct URL: https://nwdp.nwic.gov.in/dataset/b6ee5954-2c41-482d-9ff5-0db02708e259/resource/3caa008a-af7a-4d2f-aad9-1a4e83e736c7/download/rainfall_tel_hr_bihar_br_2021_2025.csv
2. Save in `data/raw/`. Read the data dictionary/terms. Check if Khagaria is included; otherwise choose a Bihar station proxy and document the station. No mapping is required. Do not merge different stations. If unavailable, the manual hourly alternative is https://nwdp.nwic.gov.in/en/dataset/rainfall-bihar-manual-hourly or CWC https://nwdp.nwic.gov.in/dataset/rainfall-cwc-telemetry-hourly .
3. Inspect actual column names and values (substitute your file path):

```powershell
.\.venv\Scripts\python.exe -c "import pandas as pd; d=pd.read_csv('data/raw/rainfall.csv',nrows=10); print(d.columns.tolist()); print(d.to_string(index=False))"
```

4. After confirming source timezone, millimetres and hourly incremental totals, run this template **replacing all placeholder names** (example names not verified against the actual CSV). For cumulative measurements convert according to documented reset semantics first; the importer refuses cumulative input. If units differ convert to mm and record the conversion in provenance.

```powershell
.\.venv\Scripts\python.exe -m src.data --raw data/raw/rainfall.csv --timestamp TIMESTAMP_COLUMN --station STATION_COLUMN --rain RAIN_COLUMN --station-value STATION_ID --timezone Asia/Kolkata --units mm --kind incremental --terms "REPLACE WITH VERIFIED SOURCE TERMS"
.\.venv\Scripts\python.exe -m src.train --storms data/processed/observed_storms.csv
.\.venv\Scripts\python.exe -m pytest -q
```

The timezone above is an example; confirm it from metadata. Conflicting duplicate readings and missing/negative rainfall are marked missing, never silently zero. Non-overlapping complete 24-hour UTC wet-day windows (>=10 mm) are selected as a reproducible proxy for storm events. This differs from hydrologically delineated multi-day storms; for a rigorous final study, group adjacent wet days and keep each entire storm within one split. If fewer than 20 windows pass, use a documented alternative station or extend the time span. Review EDA and manifest, then retrain. The observed rainfall and synthetic depth label distinction still applies. Never call this a validated real-world model.

## 4. Wokwi hardware and live telemetry

1. Create ESP32 Arduino project at https://wokwi.com/projects/new/esp32 . Copy `firmware/sketch.ino`, `diagram.json`, `libraries.txt` into matching Wokwi tabs (create files if necessary). Install libraries through Wokwi Library Manager if required. Save the project under your own account. Do not publish broker credentials.
2. In `sketch.ino`, change `YOUR_UNIQUE_DEMO_ID` to a long random string (example: `student-ds-8d59f8eab34c` but generate your own). The default public broker and 1883 are for disposable, non-sensitive telemetry only. The Wokwi public gateway is monitored and cannot reach localhost. For secure deployment choose an authenticated TLS broker, change host/port/USE_TLS, add its trusted CA and private credentials to a private firmware project; ensure ESP32 clock is synchronized before TLS validation (not implemented in default demo). Do not use `setInsecure()`.
3. Start simulation. Set ultrasonic distance to 90 cm, then 80 cm. Expected depth ≈12 and 22 cm. Adjust pots and outlet switch; see `docs/COMPLETION_GUIDE.md` for test cases. Verify relay indicator polarity and actual sensor readings. The divider is included for physical-design documentation; if Wokwi cannot propagate ECHO through the resistor network, use direct simulated ECHO-to-D18 in Wokwi only, document this simulator limitation, and retain the real-world level-shifting note. No physical electrical safety is certified.
4. Copy `.env.example` to `.env` (`Copy-Item .env.example .env`), change `MQTT_TOPIC` to `drainsmart/<your-id>/telemetry` matching firmware. Start a second terminal:

```powershell
.\.venv\Scripts\python.exe -m src.collector
```

5. Start/continue Wokwi; collector should print `Subscribed` then `accepted` JSON. Open Streamlit, Live IoT → MQTT collector (live), refresh. Select device/session. After 3 consecutive packets, view the model output. Five wall seconds represent a virtual hour. Record the actual exchange and save Wokwi project URL. Neither was possible in the build environment.
6. Broker unavailable? Copy actual Serial Monitor JSON lines into `examples/my_wokwi_capture.jsonl`, then run:

```powershell
.\.venv\Scripts\python.exe -m src.collector --replay examples/my_wokwi_capture.jsonl
```

Choose SQLite serial replay (offline). This is real simulator-origin serial data, not live MQTT. Bundled example replay is separately available:

```powershell
.\.venv\Scripts\python.exe -m src.collector --replay examples/sample_telemetry.jsonl
```

Repeat imports of same session/sequence are correctly rejected. To reset local demo history, stop app and collector and delete `data/telemetry.sqlite` (and its WAL/SHM if present), only if you no longer need captured data.

## 5. Reproduce ML and test

```powershell
.\.venv\Scripts\python.exe -m src.train
.\.venv\Scripts\python.exe -m pytest -q
```

`src.train` without flags resets artifacts to the synthetic demonstration training run. Use `--storms data/processed/observed_storms.csv` for the observed rainfall version. Run `python -m pytest -q` after retraining. `docs/training_run.txt` and `docs/test_run.txt` are execution records from this build, not from the eventual real-data run.

## 6. Publish and submit

Create a GitHub repository, upload this project (exclude `.env`, raw files without redistribution permission, SQLite DB, caches). Ensure trusted model.joblib and example data are committed. On https://share.streamlit.io/ choose New/Create app, select repo/branch and `app.py`, choose a compatible Python version, deploy. Test public offline replay in a fresh browser. For actual live MQTT use laptop collector; public live service would need separately hosted always-on authenticated ingestion and persistent storage. See https://docs.streamlit.io/deploy/streamlit-community-cloud .

Get supervisor approval for remote-only adaptation because the original brief requests measurements and field verification. Record actual Wokwi evidence, real-data manifest, retrained metrics, report and presentation. See `docs/COMPLETION_GUIDE.md`.

## Known limitations and verification status

- **Executed:** Python simulation, model training, test prediction, 18 automated tests, six bundled offline messages, PDF export. These are simulation results only.
- **Not executed:** Wokwi compilation/relay checks, actual MQTT transport, Streamlit rendering and cloud deployment (Streamlit/Paho not installed here; network unavailable), actual observed dataset import. Requirements for the tested core match installed versions; web/MQTT dependency pins are proposed, not verified together. Install locally and record `pip freeze` after success.
- Synthetic example wet-day windows and labels are generated, not actual rainfall or water-depth observations. No field claims. Missing observed dataset must be replaced before final real-rainfall demo. The main ML forecast uses only current/past measurements; no rainfall forecast is implied. 15 cm is illustrative.
- Virtual pump in firmware requires outlet-open switch; counterfactual pump uses a separate discharge path, which is a different explicitly configured scenario. Relay is an LED demonstration only. No remote actuator control.
- Training uses noisy virtual observations. Risk outside training range is flagged. The model is not calibrated for real drains, multi-site hydraulics, field construction or emergency decisions.
