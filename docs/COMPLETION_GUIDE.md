# Completion and demonstration guide

## What you still need to do

| Order | Task | Completion proof |
|---|---|---|
| 1 | Ask supervisor to approve no-field/no-GIS simulation scope. | Written approval or meeting note. |
| 2 | Install dependencies and run Streamlit locally using README. | Six pages open; screenshot and `pip freeze`. |
| 3 | Download official hourly rainfall; map CSV columns and station; confirm units/timezone/terms. | Raw source manifest + quality chart. |
| 4 | Run importer and train with observed rainfall. | New metrics, model and test plots; do not retain synthetic scores as final scores. |
| 5 | Create Wokwi project, copy three firmware files, compile and verify sensors/relay. | Saved Wokwi link and circuit screenshot. |
| 6 | Match unique MQTT topic in `.env` and firmware; start collector. | Genuine accepted message from Wokwi and ML output after three packets. |
| 7 | Record fault handling, replay and intervention tests. | Screenshots and test logs; run `python -m pytest -q`. |
| 8 | Upload code to GitHub; deploy offline replay using Streamlit Community Cloud. | Public URLs checked in a fresh browser. |
| 9 | Write final academic report and presentation with actual evidence. | Submitted report, slides and demo video. |

## Wiring map (simulator)

| Component | ESP32 pin | Notes |
|---|---|---|
| HC-SR04 | D5 TRIG, D18 ECHO | 102 cm reference, resistor divider for real design note; simulated 5V supply |
| Rainfall potentiometer | D34 ADC1 | 0–120 mm/h; 3.3V and GND |
| Flow potentiometer | D35 ADC1 | 0–100 m³/h; 3.3V and GND |
| Outlet switch | D19 | internal pullup, LOW closed |
| SSD1306 OLED | D21 SDA, D22 SCL | I2C address 0x3c |
| Green / red LED | D25 / D26 | each through 220Ω |
| Buzzer | D27 | warning/fault |
| Relay module | D23 | virtual blue LED via NO contact; default active-low simulation |

## Wokwi manual acceptance protocol (not yet executed)

1. Start without MQTT configuration; serial still prints JSON every ~5 seconds. At 90 cm ultrasonic distance, depth ≈12 cm. Green LED and pump OFF initially; at 80 cm, depth ≈22 cm, red LED, buzzer, pump ON if outlet open. At 94 cm, depth ≈8 cm, pump OFF. With outlet closed it must be OFF even if depth high.
2. Set pots to min/max, verify 0–120 mm/h and 0–100 m³/h respectively. At ~half travel expect ~60 and ~50. Verify OLED matches serial.
3. Set ultrasonic distance >102 cm, verify `sensor_ok:false`, `depth_cm:null`, pump OFF and fault warning; restore valid distance. A timeout also invalidates the reading. Boundary tolerance in firmware handles rounding (1.9–102.1 cm). Verify with actual simulator.
4. Change a pot over three consecutive virtual hours; observe `seq`/`virtual_hour` increasing and MQTT accepted in Python. Verify displayed prediction, stop the simulator and refresh after >20 seconds: stale warning. Restart; verify different session ID. A public broker may be unavailable; capture serial JSONL as offline evidence instead.
5. Run comparison with site outlet=0, 40% blockage and synthetic rain: cleaning alone should not improve peak, restoring outlet should. Repeat using actual rainfall input after import.

## Suggested 8-minute demo

0–1 min: Explain waterlogging, blockage/crossing/outlet limitations, simulation-only scope. No field measurements or actual drain geometry.
1–2.5 min: Open Wokwi, demonstrate ultrasonic distance, ADC knobs, OLED, alert and relay indicator. Point out 102 cm reference and virtual-hour acceleration. Show collector receiving a genuine packet.
2.5–4 min: Open Live IoT in Streamlit. Show three-sample warmup, risk, next-hour predicted depth. Explain model uses past/current inputs and cannot know future rainfall. Trigger invalid depth and stale handling.
4–5.5 min: Replay an observed rainfall window (after import). Close outlet in virtual site and compare cleaning with restoration. Explain identical rainfall and initial state ensure fair comparisons.
5.5–7 min: Present measured held-out metrics, baselines, failure cases, and CSV/PDF export. Distinguish observed rainfall from synthetic depth. If baseline wins, say so.
7–8 min: Show GitHub and public replay links, limitations and next step: actual measurement/field validation only with supervisor approval.

## Final report structure

1. Abstract and problem definition; original field scope and approved adaptation.
2. Literature/source review and data provenance (provider, station, coverage, units, missingness and terms).
3. Architecture and methodology (water balance, inputs, sensor mappings, MQTT, storage, ML split and evaluation).
4. Results: actual Wokwi screenshots, true MQTT or offline evidence, observed rainfall EDA, model comparison, intervention table with peak/duration/recovery, test results.
5. Limitations and future work: no field validation, virtual hardware, simplified drainage and proxy station if used.
6. Conclusion, references, GitHub/Wokwi/deployed site, appendix with commands, manifest, wiring and test log.

## Important distinction for viva

- Rainfall observation: online station record, only after you import the actual CSV.
- Depth label: computed by water-balance simulation; not a measured flood depth.
- Virtual sensor: interactive Wokwi readings, simulated electronic behaviour.
- ML output: estimated next-hour simulated depth; advisory only.
- Recommendation: counterfactual from assumed site capacities, not field diagnosis or engineering design.
