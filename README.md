# ◈ BIM2PM // AI-Enabled BIM-to-Prefab Engine

![AI-Enabled](https://img.shields.io/badge/AI--Enabled-Google%20Gemini-0F172A?logo=googlegemini&logoColor=818CF8)
![openBIM](https://img.shields.io/badge/openBIM-IfcOpenShell-0F172A?logoColor=38BDF8)
![Streamlit](https://img.shields.io/badge/Interface-Streamlit-0F172A?logo=streamlit&logoColor=FF4B4B)
![Python](https://img.shields.io/badge/Python-3.10%2B-0F172A?logo=python&logoColor=38BDF8)

> **Raw BIM models were built for designers, not factories.**  
> **BIM2PM** is an **AI-enabled** intelligence layer that transforms complex openBIM (`.ifc`) models and fragmented project schedules into clean, human-readable, factory-ready release data for next-gen prefabrication.

## Live Prototype

* **Launch App:** `[https://bim2pm-release-gate.streamlit.app/]` (live & AI-connected; no API key or setup required)
* **One-Click Demo:** Hit **Use Sample Data** in the top bar to run the engine immediately on the bundled openBIM model in `sample_data/`.

*(Hosted on Streamlit Community Cloud; allow 10 to 15 seconds for cold-start wake-up if idle.)*

## Core Capabilities

* **AI-Enabled Data Translation:** Powered by Google Gemini (`google-genai`) and strict Pydantic schemas to autonomously classify incoming files, map messy spreadsheet headers, and synthesize executive Release Briefs.
* **Direct openBIM Decoding:** Parses native `.ifc` models via `IfcOpenShell`, extracting prefab elements, normalising units to metres, and recovering material layer thicknesses automatically.
* **Multi-Source Fusion:** Merges BIM geometry with CDE registers, council consent trackers, 5D cost schedules, 4D programmes, and RFI logs into one unified dataset keyed by `Element_ID`.
* **Automated NZ Release Gate:** Audits every unit against ISO 19650 naming rules, CDE status, crane/Hiab lift caps, lead times, and statutory NZTA VDAM transport limits.
* **Smart Batching & RFI Lock:** Clusters identical units into factory production batches, automatically freezes elements linked to open RFIs, and exports clean `.csv` schedules.

## Factory Envelopes & Statutory Transport Checks

| Prefab System | Max Length | Max Width | Max Height | Max Lift | Min Lead Time |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **2D Wall / SIP Panel** | 12.6 m | 2.55 m | 3.6 m | 5,000 kg | 14 days |
| **Floor / Roof Cassette** | 12.6 m | 3.10 m | 0.6 m | 5,000 kg | 14 days |
| **3D Volumetric Module** | 12.0 m | 3.10 m | 4.3 m | 18,000 kg | 28 days |
| **Prefab Pod (Wet / Service Core)** | 4.8 m | 2.80 m | 3.2 m | 3,500 kg | 21 days |
| **Roof Trusses & Framing** | 14.0 m | 2.55 m | 3.5 m | 2,500 kg | 10 days |
| **Structural Steel / Precast** | 12.6 m | 2.55 m | 4.3 m | 20,000 kg | 21 days |

**NZTA VDAM (2016) Automated Flags:**
* **Cat 1 Overdimension:** Width `> 2.55 m` or Length `> 12.60 m` (permit and hazard panels required).
* **Cat 2+ Pilot / Motorway Restriction:** Width `> 3.10 m` or Height `> 4.30 m` (pilot vehicle required; restricted on Auckland motorway and toll corridors without NZTA authority).

## How It Works

1. **Smart Intake:** Click **Use Sample Data** or drop `.ifc` and `.csv` files; the AI engine detects file roles and flags missing release fields upfront.
2. **Trim & Map:** Strips non-prefab noise (furniture, fixtures, lighting) and aligns custom columns in one click with Gemini AI.
3. **Factory Ready Gate:** Runs deterministic geometry, weight, ISO 19650, consent, and lead-time checks, then groups identical units into manufacturing batches.
4. **RFI Lock & AI Release Brief:** Holds units tied to active RFIs, records formal sign-off, exports factory CSVs, and generates an AI readiness brief.

## Local Setup (Optional)

```powershell
git clone [https://github.com/mattndrr/bim2pm-release-gate.git](https://github.com/mattndrr/bim2pm-release-gate.git)
cd bim2pm-release-gate
python -m pip install -r requirements.txt
$env:GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
python -m streamlit run App.py
```

## Tech Stack

Python · Streamlit · IfcOpenShell · Pandas · Google GenAI SDK (`google-genai`) · Pydantic

**Author:** Matt Naderi ([@mattndrr](https://github.com/mattndrr))
