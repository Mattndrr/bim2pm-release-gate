import html
import io
import json
import os
from pathlib import Path
import re
import tempfile
from datetime import datetime, timedelta
from fractions import Fraction
from typing import Literal

from google import genai
from google.genai import types
import pandas as pd
from pydantic import BaseModel, Field
import streamlit as st

try:
    import ifcopenshell
    import ifcopenshell.util.element as ifc_element
    import ifcopenshell.util.unit as ifc_unit

    HAS_IFCOPENSHELL = True
except ImportError:
    HAS_IFCOPENSHELL = False

st.set_page_config(
    page_title="BIM2PM • Release Gate",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- Futuristic Startup-Minimal Theme CSS ---
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        .stApp {
            background:
                radial-gradient(circle at 12% 0%, rgba(14, 165, 233, 0.06), transparent 36%),
                radial-gradient(circle at 88% 4%, rgba(99, 102, 241, 0.05), transparent 34%),
                #F8FAFC;
        }

        /* Generous top padding so Streamlit's fixed top bar never clips the header */
        .block-container {
            padding-top: 3.35rem !important;
            padding-bottom: 3.5rem;
            max-width: 1320px;
        }

        .hero-header {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 1.25rem;
            padding: 1.2rem 1.5rem;
            background: rgba(255, 255, 255, 0.92);
            backdrop-filter: blur(12px);
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            margin-top: 0.25rem;
            margin-bottom: 0.85rem;
            box-shadow:
                0 1px 2px rgba(15, 23, 42, 0.04),
                0 10px 28px -12px rgba(15, 23, 42, 0.08);
        }

        .hero-kicker {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.7rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #0284C7;
            margin-bottom: 0.2rem;
        }

        .hero-title-row {
            display: flex;
            align-items: center;
            gap: 0.65rem;
        }

        .hero-mark {
            width: 30px;
            height: 30px;
            border-radius: 9px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            background: linear-gradient(135deg, #0284C7 0%, #4F46E5 100%);
            color: #FFFFFF;
            font-weight: 700;
            font-size: 0.95rem;
            box-shadow: 0 4px 12px rgba(2, 132, 199, 0.25);
            flex-shrink: 0;
        }

        .brand-title {
            font-size: 1.45rem;
            font-weight: 700;
            letter-spacing: -0.03em;
            margin: 0;
            color: #0F172A;
            line-height: 1.15;
        }

        .brand-sub {
            font-size: 0.86rem;
            color: #475569;
            margin: 0.22rem 0 0 0;
            font-weight: 500;
        }

        .brand-desc {
            font-size: 0.79rem;
            color: #64748B;
            margin: 0.45rem 0 0 0;
            line-height: 1.55;
            max-width: 780px;
            font-weight: 400;
        }

        .brand-desc strong {
            color: #334155;
            font-weight: 600;
        }

        .brand-desc code {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            background: #F1F5F9;
            color: #0369A1;
            padding: 0.08rem 0.35rem;
            border-radius: 5px;
        }

        .pill-row {
            display: flex;
            gap: 0.5rem;
            align-items: center;
            flex-wrap: wrap;
            flex-shrink: 0;
            padding-top: 0.1rem;
        }

        .status-pill {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.74rem;
            font-weight: 600;
            padding: 0.38rem 0.8rem;
            border-radius: 999px;
            white-space: nowrap;
            letter-spacing: -0.01em;
        }

        .pill-ok {
            background: #ECFDF5;
            color: #047857;
            border: 1px solid #A7F3D0;
        }

        .pill-info {
            background: #F0F9FF;
            color: #0369A1;
            border: 1px solid #BAE6FD;
        }

        .pill-warn {
            background: #FFFBEB;
            color: #B45309;
            border: 1px solid #FDE68A;
        }

        .sec-title {
            font-size: 1.05rem;
            font-weight: 700;
            color: #0F172A;
            margin: 1.35rem 0 0.65rem 0;
            letter-spacing: -0.02em;
            display: flex;
            align-items: center;
            gap: 0.45rem;
        }

        .sec-title::before {
            content: "";
            width: 8px;
            height: 8px;
            border-radius: 2px;
            background: linear-gradient(135deg, #0284C7, #4F46E5);
            display: inline-block;
        }

        div[data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 0.95rem 1.15rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
            transition: border-color 0.15s ease, transform 0.15s ease;
        }

        div[data-testid="stMetric"]:hover {
            border-color: #CBD5E1;
        }

        div[data-testid="stMetricLabel"] {
            font-size: 0.78rem;
            color: #64748B;
            font-weight: 600;
            letter-spacing: 0.01em;
        }

        div[data-testid="stMetricValue"] {
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.5rem;
            font-weight: 700;
            color: #0F172A;
            letter-spacing: -0.03em;
        }

        div[data-testid="stVerticalBlockBorderWrapper"] {
            border-radius: 14px !important;
            border-color: #E2E8F0 !important;
            background: #FFFFFF;
        }

        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
            color: #FFFFFF;
            border: 1px solid #0F172A;
            border-radius: 10px;
            font-weight: 600;
            letter-spacing: -0.01em;
            padding: 0.5rem 1rem;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.12);
        }

        .stButton > button[kind="primary"]:hover {
            background: linear-gradient(135deg, #0284C7 0%, #2563EB 100%);
            border-color: #0284C7;
            color: #FFFFFF;
        }

        .intake-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #10B981;
            border-radius: 14px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.65rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
        }

        .intake-partial { border-left-color: #F59E0B; }
        .intake-bad { border-left-color: #EF4444; }

        .intake-header {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.45rem;
            margin-bottom: 0.55rem;
        }

        .intake-fname {
            font-weight: 700;
            font-size: 0.96rem;
            color: #0F172A;
            letter-spacing: -0.01em;
        }

        .meta-chip {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 600;
            padding: 0.16rem 0.55rem;
            border-radius: 999px;
            background: #F1F5F9;
            color: #475569;
        }

        .ifc-chip {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 600;
            padding: 0.16rem 0.55rem;
            border-radius: 999px;
            background: #F0F9FF;
            color: #0369A1;
            border: 1px solid #BAE6FD;
        }

        .supp-chip {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 600;
            padding: 0.16rem 0.55rem;
            border-radius: 999px;
            background: #EEF2FF;
            color: #3730A3;
            border: 1px solid #C7D2FE;
        }

        .badge-full { background: #DCFCE7; color: #166534; }
        .badge-partial { background: #FEF3C7; color: #92400E; }
        .badge-bad { background: #FEE2E2; color: #991B1B; }

        .tag-group {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.35rem;
            margin: 0.35rem 0;
        }

        .tag-label {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.68rem;
            font-weight: 700;
            color: #64748B;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-right: 0.15rem;
        }

        .data-tag {
            font-size: 0.74rem;
            padding: 0.14rem 0.52rem;
            border-radius: 6px;
            background: #F0F9FF;
            color: #0369A1;
            border: 1px solid #BAE6FD;
            font-weight: 600;
        }

        .missing-tag {
            font-size: 0.74rem;
            padding: 0.14rem 0.52rem;
            border-radius: 6px;
            background: #FFF7ED;
            color: #C2410C;
            border: 1px solid #FDBA74;
            font-weight: 600;
        }

        .verdict-text {
            font-size: 0.87rem;
            color: #334155;
            margin: 0.45rem 0 0 0;
            line-height: 1.45;
        }

        .locked-routes {
            margin-top: 0.45rem;
            font-size: 0.76rem;
            color: #94A3B8;
            line-height: 1.5;
        }

        .locked-pill {
            display: inline-block;
            background: #F8FAFC;
            border: 1px dashed #CBD5E1;
            color: #94A3B8;
            border-radius: 6px;
            padding: 0.12rem 0.45rem;
            margin: 0.15rem 0.25rem 0 0;
            font-size: 0.72rem;
        }

        .missing-box {
            background: #FFFBEB;
            border: 1px solid #FDE68A;
            border-left: 4px solid #F59E0B;
            border-radius: 14px;
            padding: 0.95rem 1.2rem;
            margin: 0.75rem 0 1rem 0;
            color: #78350F;
            font-size: 0.88rem;
        }

        .missing-box h4 {
            margin: 0 0 0.35rem 0;
            font-size: 0.95rem;
            font-weight: 700;
            color: #92400E;
        }

        button[data-baseweb="tab"] {
            font-weight: 600;
            font-size: 0.92rem;
            letter-spacing: -0.01em;
        }

        @media (max-width: 768px) {
            .hero-header {
                flex-direction: column;
                align-items: flex-start;
            }
        }
    </style>
    """,
    unsafe_allow_html=True,
)

MODEL_ID = "gemini-3.5-flash-lite"
SAMPLE_DATA_DIR = Path(__file__).resolve().parent / "sample_data"
SAMPLE_IFC_PATH = SAMPLE_DATA_DIR / "LND-ARC-ZZ-01-M3-A-0001.ifc"

ISO_PATTERN = re.compile(
    r"^[A-Z0-9]+-[A-Z0-9]+-[A-Z0-9]+-[A-Z0-9]+-[A-Z0-9]+-[A-Z0-9]+-[0-9]{4}\.[a-z0-9]+$"
)

PREFAB_COLUMNS = [
    "Element_ID",
    "Category",
    "Type",
    "Level",
    "Material",
    "Length_m",
    "Width_m",
    "Height_m",
    "Weight_kg",
    "File_Name",
    "CDE_Status",
    "Consent_Docs",
    "Unit_Cost_NZD",
    "Planned_Install_Date",
]

CRITICAL_PREFAB_FIELDS = {
    "Weight_kg": "Weight / Structural Schedule (crane & transport checks)",
    "File_Name": "CDE Document Register (ISO 19650 naming validation)",
    "CDE_Status": "CDE Approval Export (Published / Design Freeze status)",
    "Consent_Docs": "Council Consent Tracker (legal release sign-off)",
    "Unit_Cost_NZD": "5D Cost Schedule (budget at risk)",
    "Planned_Install_Date": "4D Programme Export (factory sequencing & lead-time check)",
}

NON_PREFAB_KEYWORDS = [
    "furniture",
    "plumbing",
    "lighting",
    "planting",
    "entourage",
    "specialty equipment",
    "casework",
    "electrical fixtures",
    "communication",
    "fire alarm",
    "nurse call",
    "security",
    "telephone",
    "data devices",
]

FACTORY_ENVELOPE_PRESETS = {
    "2D Wall / SIP Panel": {
        "max_length_m": 12.6,
        "max_width_m": 2.55,
        "max_height_m": 3.6,
        "max_weight_kg": 5000.0,
        "min_lead_days": 14,
        "note": "Flat timber/SIP/steel panels aligned with standard deck width and crane/Hiab lifting.",
    },
    "Floor / Roof Cassette": {
        "max_length_m": 12.6,
        "max_width_m": 3.1,
        "max_height_m": 0.6,
        "max_weight_kg": 5000.0,
        "min_lead_days": 14,
        "note": "Floor and roof cassettes or joist panels with shallow depth and crane pick limits.",
    },
    "3D Volumetric Module": {
        "max_length_m": 12.0,
        "max_width_m": 3.1,
        "max_height_m": 4.3,
        "max_weight_kg": 18000.0,
        "min_lead_days": 28,
        "note": "Full volumetric room/building modules constrained by road height, width, and heavy haul.",
    },
    "Prefab Pod (Wet / Service Core)": {
        "max_length_m": 4.8,
        "max_width_m": 2.8,
        "max_height_m": 3.2,
        "max_weight_kg": 3500.0,
        "min_lead_days": 21,
        "note": "Pre-finished bathroom, laundry, or kitchen pods with higher service/finish weight.",
    },
    "Roof Trusses & Framing": {
        "max_length_m": 14.0,
        "max_width_m": 2.55,
        "max_height_m": 3.5,
        "max_weight_kg": 2500.0,
        "min_lead_days": 10,
        "note": "Long-span roof trusses and framing assemblies with light-to-medium lift limits.",
    },
    "Structural Steel / Precast": {
        "max_length_m": 12.6,
        "max_width_m": 2.55,
        "max_height_m": 4.3,
        "max_weight_kg": 20000.0,
        "min_lead_days": 21,
        "note": "Heavy structural steel or precast elements tested against transport and heavy crane limits.",
    },
}

IFC_PREFAB_CLASSES = [
    "IfcWall",
    "IfcSlab",
    "IfcBeam",
    "IfcColumn",
    "IfcDoor",
    "IfcWindow",
    "IfcCurtainWall",
    "IfcMember",
    "IfcPlate",
    "IfcRoof",
    "IfcStair",
    "IfcElementAssembly",
]

ALL_ROUTES = [
    "Primary BIM Schedule",
    "Merge as Supplement",
    "RFI / Clash Holds",
    "Ignore File",
]


class FileAssessment(BaseModel):
    detected_type: Literal[
        "BIM Takeoff / Element Schedule",
        "CDE / Consent / Programme Supplement",
        "RFI / Clash / Variation Log",
        "Unsupported Data",
    ]
    compatibility: Literal["Full Match", "Partial Match", "Not Compatible"]
    confidence: Literal["High", "Medium", "Low"]
    key_data_tags: list[str] = Field(
        description="3 to 5 short 1-3 word tags of key data found."
    )
    short_verdict: str = Field(
        description="One crisp sentence (max 20 words) summarizing what the file is and how it fits BIM2PM."
    )
    recommended_route: Literal[
        "Primary BIM Schedule",
        "Merge as Supplement",
        "RFI / Clash Holds",
        "Ignore File",
    ]


def get_api_key() -> str:
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    try:
        sec_key = st.secrets.get("GEMINI_API_KEY", "")
        return str(sec_key).strip()
    except Exception:
        return ""


def has_api_key() -> bool:
    return bool(get_api_key())


def get_gemini_client() -> genai.Client:
    api_key = get_api_key()
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set in environment variables or Streamlit secrets.")
    return genai.Client(api_key=api_key)


# --- Minimal Futuristic Header ---
ai_status_html = (
    '<span class="status-pill pill-ok">● Gemini AI Connected</span>'
    if has_api_key()
    else '<span class="status-pill pill-warn">● API Key Missing</span>'
)
ifc_status_html = (
    '<span class="status-pill pill-info">● openBIM (.ifc) Ready</span>'
    if HAS_IFCOPENSHELL
    else '<span class="status-pill pill-warn">● IFC Parser Not Installed</span>'
)
st.markdown(
    f'<div class="hero-header">'
    f'<div>'
    f'<div class="hero-kicker">NZ Prefab • ISO 19650 • VDAM Gate</div>'
    f'<div class="hero-title-row">'
    f'<span class="hero-mark">◈</span>'
    f'<h1 class="brand-title">BIM2PM</h1>'
    f'</div>'
    f'<p class="brand-sub">Smart Prefab Intake &amp; Release Gate</p>'
    f'<p class="brand-desc">'
    f'Turns raw openBIM (<code>.ifc</code>) models and messy project spreadsheets (CSV) into clear, '
    f'production-ready prefab batches. Gemini AI sorts mixed uploads, maps inconsistent headers, '
    f'and writes a plain-English Release Brief; every <strong>Ready, Warning, On Hold, or Blocked</strong> '
    f'result is calculated by deterministic rules against ISO 19650, NZTA VDAM transport limits, '
    f'NZ consent checks, and your factory limits.'
    f'</p>'
    f'</div>'
    f'<div class="pill-row">{ifc_status_html}{ai_status_html}</div>'
    f'</div>',
    unsafe_allow_html=True,
)

with st.expander("Standards & rules checked for the final result", expanded=False):
    st.markdown(
        """
| Data Checked | Standard / Reference | What BIM2PM Checks | Impact on Final Result |
| :--- | :--- | :--- | :--- |
| **openBIM Geometry & Units** | **buildingSMART IFC (ISO 16739)** | Extracts prefab classes (`IfcWall`, `IfcSlab`, `IfcBeam`, `IfcColumn`, etc.) via `IfcOpenShell`, converts units to metres/kg, and checks for zero or negative sizes | Zero or negative dimensions trigger **Blocked** |
| **Element Traceability (`Element_ID`)** | **Prefab Release Control** | Confirms every prefab unit has a non-empty, unique `Element_ID` | Missing or duplicate ID triggers **Blocked** |
| **Document Naming (`File_Name`)** | **ISO 19650-2** | Validates 7-field naming (`A-B-C-D-E-F-0001.ext`) and rejects spaces or `"FINAL"` / `"REV"` tags | Non-compliant file name triggers **Blocked** |
| **Design Freeze (`CDE_Status`)** | **ISO 19650 CDE Workflow** | Requires model status to be `Submitted` or `Published` before factory release | WIP or unapproved status triggers **Blocked** |
| **Road Transport Envelope (`L / W / H`)** | **NZTA VDAM Rule 2016** | Cat 1 Overdimension (`W > 2.55 m` or `L > 12.60 m`, permit/panels); Cat 2+ Pilot & Auckland motorway limit (`W > 3.10 m` or `H > 4.30 m`) | Exceeding road limits triggers **Warning** |
| **Factory Envelope & Lifting (`L / W / H / Weight_kg`)** | **Configurable Factory & Crane Presets** | Checks unit dimensions and weight against your chosen prefab preset (e.g., 2D Panel, Cassette, Volumetric Module) and max site crane/Hiab lift | Zero/negative weight triggers **Blocked**; exceeding envelope or crane limit triggers **Warning** |
| **Building Consent (`Consent_Docs`)** | **NZ Building Consent Sign-Off** | Confirms council consent documentation is marked `Complete` prior to release | Incomplete consent docs trigger **Blocked** |
| **Sequencing & Lead Time (`Planned_Install_Date`)** | **4D Factory Programme Window** | Flags past install dates or dates inside the minimum factory lead-time window (10 to 28 days by preset) | Past date or tight lead time triggers **Warning** |
| **Open Queries & Clashes (RFIs)** | **Design Freeze / RFI Linkage** | Scans uploaded RFI/clash logs or pasted notes for matching `Element_ID`s and high-risk flags (structural, clash, fire, consent, overdue) | Linked open RFI sets unit to **On Hold (RFI Link)** |
"""
    )
    st.caption(
        "AI vs. Rules: Gemini AI (with Pydantic schemas) only handles file intake, spreadsheet column mapping, "
        "and drafting the Release Brief. Final release statuses are never guessed by AI; if a column is missing "
        "from your upload, that check is explicitly marked Skipped rather than assumed to pass."
    )


# --- Direct openBIM (.ifc) Parsing Engine ---
def _safe_float(val):
    if val is None or isinstance(val, bool):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _get_ifc_mass_scale(model) -> float:
    try:
        mass_unit = ifc_unit.get_project_unit(model, "MASSUNIT")
        if mass_unit is None:
            return 1.0
        name = str(getattr(mass_unit, "Name", "") or "").upper()
        prefix = str(getattr(mass_unit, "Prefix", "") or "").upper()
        if name == "GRAM":
            if prefix == "KILO":
                return 1.0
            if prefix == "MILLI":
                return 1e-6
            if prefix == "":
                return 0.001
        if "POUND" in name or "LB" in name:
            return 0.45359237
        if "TONNE" in name or "MEGAGRAM" in name:
            return 1000.0
    except Exception:
        pass
    return 1.0


def _extract_ifc_material_and_thickness(el, length_scale: float) -> tuple[str | None, float | None]:
    try:
        mat = ifc_element.get_material(el)
    except Exception:
        return None, None

    if mat is None:
        return None, None

    mat_type = mat.is_a()
    names: list[str] = []
    total_thickness_m: float | None = None

    if mat_type == "IfcMaterial":
        if getattr(mat, "Name", None):
            names.append(str(mat.Name).strip())

    elif mat_type in ("IfcMaterialLayerSetUsage", "IfcMaterialLayerSet"):
        layer_set = mat.ForLayerSet if mat_type == "IfcMaterialLayerSetUsage" else mat
        if layer_set and getattr(layer_set, "MaterialLayers", None):
            thickness_sum = 0.0
            has_thick = False
            for layer in layer_set.MaterialLayers:
                if getattr(layer, "Material", None) and getattr(layer.Material, "Name", None):
                    mname = str(layer.Material.Name).strip()
                    if mname and mname not in names:
                        names.append(mname)
                lt = _safe_float(getattr(layer, "LayerThickness", None))
                if lt is not None and lt > 0:
                    thickness_sum += lt
                    has_thick = True
            if has_thick:
                total_thickness_m = round(thickness_sum * length_scale, 3)

    elif mat_type in ("IfcMaterialProfileSetUsage", "IfcMaterialProfileSet"):
        prof_set = mat.ForProfileSet if mat_type == "IfcMaterialProfileSetUsage" else mat
        if prof_set and getattr(prof_set, "MaterialProfiles", None):
            for prof in prof_set.MaterialProfiles:
                if getattr(prof, "Material", None) and getattr(prof.Material, "Name", None):
                    mname = str(prof.Material.Name).strip()
                    if mname and mname not in names:
                        names.append(mname)

    elif mat_type == "IfcMaterialConstituentSet":
        for cons in getattr(mat, "MaterialConstituents", None) or []:
            if getattr(cons, "Material", None) and getattr(cons.Material, "Name", None):
                mname = str(cons.Material.Name).strip()
                if mname and mname not in names:
                    names.append(mname)

    elif mat_type == "IfcMaterialList":
        for m in getattr(mat, "Materials", None) or []:
            if getattr(m, "Name", None):
                mname = str(m.Name).strip()
                if mname and mname not in names:
                    names.append(mname)

    else:
        if getattr(mat, "Name", None):
            names.append(str(mat.Name).strip())

    mat_str = " / ".join(names[:3]) if names else None
    return mat_str, total_thickness_m


def _extract_ifc_level(el) -> str | None:
    try:
        container = ifc_element.get_container(el)
        if container is None:
            agg = ifc_element.get_aggregate(el)
            if agg is not None:
                container = ifc_element.get_container(agg)
        if container is not None and getattr(container, "Name", None):
            return str(container.Name).strip()
    except Exception:
        pass
    return None


def _pick_ifc_element_id(el) -> str:
    tag = getattr(el, "Tag", None)
    if tag is not None and str(tag).strip():
        return str(tag).strip()
    name = getattr(el, "Name", None)
    if name is not None:
        name_str = str(name).strip()
        if name_str and ":" not in name_str and len(name_str) <= 40:
            return name_str
    return str(getattr(el, "GlobalId", "") or f"IFC-{el.id()}")


def _first_matching_num(flat_props: dict[str, object], candidate_keys: tuple[str, ...]) -> float | None:
    for key in candidate_keys:
        if key in flat_props:
            num = _safe_float(flat_props[key])
            if num is not None:
                return num
    return None


def _first_matching_str(flat_props: dict[str, object], candidate_keys: tuple[str, ...]) -> str | None:
    for key in candidate_keys:
        if key in flat_props and flat_props[key] is not None:
            val = str(flat_props[key]).strip()
            if val:
                return val
    return None


@st.cache_data(show_spinner=False)
def parse_ifc_bytes_to_df(file_bytes: bytes, filename: str) -> tuple[pd.DataFrame, dict]:
    if not HAS_IFCOPENSHELL:
        raise ImportError("ifcopenshell is not installed. Run: python -m pip install ifcopenshell")

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".ifc") as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name

        model = ifcopenshell.open(tmp_path)
        schema = str(getattr(model, "schema", "IFC"))

        try:
            length_scale = float(ifc_unit.calculate_unit_scale(model))
        except Exception:
            length_scale = 1.0

        mass_scale = _get_ifc_mass_scale(model)

        unit_label = "m"
        if abs(length_scale - 0.001) < 1e-6:
            unit_label = "mm -> m"
        elif abs(length_scale - 0.3048) < 1e-4:
            unit_label = "ft -> m"
        elif abs(length_scale - 0.0254) < 1e-4:
            unit_label = "in -> m"

        seen_ids: set[int] = set()
        elements = []
        for cls_name in IFC_PREFAB_CLASSES:
            try:
                found = model.by_type(cls_name)
            except Exception:
                found = []
            for el in found:
                if el.id() not in seen_ids:
                    seen_ids.add(el.id())
                    elements.append(el)

        if not elements:
            try:
                for el in model.by_type("IfcBuildingElement"):
                    if el.id() not in seen_ids:
                        seen_ids.add(el.id())
                        elements.append(el)
            except Exception:
                pass

        rows = []
        layer_thickness_recovered = 0
        opening_dims_recovered = 0

        for el in elements:
            ifc_class = el.is_a()
            clean_cat = ifc_class.replace("Ifc", "").replace("StandardCase", "")

            el_type = None
            try:
                t_obj = ifc_element.get_type(el)
                if t_obj is not None and getattr(t_obj, "Name", None):
                    el_type = str(t_obj.Name).strip()
            except Exception:
                pass
            if not el_type:
                el_type = (
                    str(getattr(el, "ObjectType", "") or "").strip()
                    or str(getattr(el, "Name", "") or "").strip()
                    or clean_cat
                )

            level = _extract_ifc_level(el)
            material, layer_thick_m = _extract_ifc_material_and_thickness(el, length_scale)

            qto_flat: dict[str, object] = {}
            pset_flat: dict[str, object] = {}
            try:
                qtos = ifc_element.get_psets(el, qtos_only=True)
                for qprops in qtos.values():
                    for k, v in qprops.items():
                        if k != "id":
                            norm_k = k.lower().replace(" ", "").replace("_", "")
                            qto_flat.setdefault(norm_k, v)
            except Exception:
                pass

            try:
                psets = ifc_element.get_psets(el, psets_only=True)
                for pprops in psets.values():
                    for k, v in pprops.items():
                        if k != "id":
                            norm_k = k.lower().replace(" ", "").replace("_", "")
                            pset_flat.setdefault(norm_k, v)
            except Exception:
                pass

            combined_props = {**pset_flat, **qto_flat}

            raw_len = _first_matching_num(
                combined_props, ("length", "nominallength", "span", "grosslength", "netlength")
            )
            raw_wid = _first_matching_num(
                combined_props, ("width", "nominalwidth", "thickness", "depth", "crosssectionwidth")
            )
            raw_hgt = _first_matching_num(
                combined_props, ("height", "nominalheight", "grossheight", "netheight", "unconnectedheight")
            )
            raw_wt = _first_matching_num(
                combined_props, ("grossweight", "netweight", "weight", "mass", "elementweight")
            )

            length_m = round(raw_len * length_scale, 3) if raw_len is not None else pd.NA
            width_m = round(raw_wid * length_scale, 3) if raw_wid is not None else pd.NA
            height_m = round(raw_hgt * length_scale, 3) if raw_hgt is not None else pd.NA
            weight_kg = round(raw_wt * mass_scale, 2) if raw_wt is not None else pd.NA

            if pd.isna(width_m) and layer_thick_m is not None:
                width_m = layer_thick_m
                layer_thickness_recovered += 1

            if clean_cat in ("Door", "Window"):
                ov_w = _safe_float(getattr(el, "OverallWidth", None))
                ov_h = _safe_float(getattr(el, "OverallHeight", None))
                if pd.isna(width_m) and ov_w is not None and ov_w > 0:
                    width_m = round(ov_w * length_scale, 3)
                    opening_dims_recovered += 1
                if pd.isna(height_m) and ov_h is not None and ov_h > 0:
                    height_m = round(ov_h * length_scale, 3)
                    opening_dims_recovered += 1

            cde_status = _first_matching_str(
                pset_flat, ("cdestatus", "suitability", "iso19650status", "designfreeze")
            )
            consent_docs = _first_matching_str(
                pset_flat, ("consentdocs", "consentstatus", "buildingconsent")
            )
            unit_cost = _first_matching_num(
                pset_flat, ("unitcostnzd", "unitcost", "estimatedcost")
            )
            install_date = _first_matching_str(
                pset_flat, ("plannedinstalldate", "installdate", "installationdate")
            )

            rows.append(
                {
                    "Element_ID": _pick_ifc_element_id(el),
                    "Category": clean_cat,
                    "Type": el_type,
                    "Level": level if level else pd.NA,
                    "Material": material if material else pd.NA,
                    "Length_m": length_m,
                    "Width_m": width_m,
                    "Height_m": height_m,
                    "Weight_kg": weight_kg,
                    "File_Name": filename,
                    "CDE_Status": cde_status if cde_status else pd.NA,
                    "Consent_Docs": consent_docs if consent_docs else pd.NA,
                    "Unit_Cost_NZD": round(unit_cost, 2) if unit_cost is not None else pd.NA,
                    "Planned_Install_Date": install_date if install_date else pd.NA,
                    "IFC_GlobalId": str(getattr(el, "GlobalId", "") or ""),
                    "IFC_Name": str(getattr(el, "Name", "") or ""),
                }
            )

        out_df = pd.DataFrame(rows)
        meta = {
            "schema": schema,
            "unit_conversion": unit_label,
            "extracted_elements": len(out_df),
            "layer_thickness_recovered": layer_thickness_recovered,
            "opening_dims_recovered": opening_dims_recovered,
        }
        return out_df, meta
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def parse_dimension_to_metres(val):
    if pd.isna(val):
        return pd.NA
    s = str(val).strip()
    if not s:
        return pd.NA

    s_norm = (
        s.replace("’", "'")
        .replace("‘", "'")
        .replace("′", "'")
        .replace("”", '"')
        .replace("“", '"')
        .replace("″", '"')
    )

    if "'" in s_norm or '"' in s_norm:
        try:
            neg = -1.0 if s_norm.startswith("-") else 1.0
            s_clean = s_norm.lstrip("+-").strip()
            feet = 0.0
            inches = 0.0

            if "'" in s_clean:
                ft_part, rest = s_clean.split("'", 1)
                ft_part = ft_part.strip()
                if ft_part:
                    feet = float(ft_part)
            else:
                rest = s_clean

            rest = rest.replace('"', "").strip()
            rest = re.sub(r"^-\s*", "", rest).strip()

            if rest:
                for token in rest.split():
                    if "/" in token:
                        inches += float(Fraction(token))
                    else:
                        inches += float(token)

            return round(neg * (feet * 0.3048 + inches * 0.0254), 3)
        except (ValueError, ZeroDivisionError):
            return pd.NA

    if re.search(r"\bmm\b", s_norm, re.IGNORECASE):
        num = re.sub(r"[^0-9.\-]", "", s_norm)
        if num and num not in ("-", ".", "-."):
            try:
                return round(float(num) / 1000.0, 3)
            except ValueError:
                return pd.NA
        return pd.NA

    num = re.sub(r"[^0-9.\-]", "", s_norm)
    if num and num not in ("-", ".", "-."):
        try:
            return round(float(num), 3)
        except ValueError:
            return pd.NA
    return pd.NA


def extract_wall_height_from_snapshot(snapshot_val):
    if pd.isna(snapshot_val):
        return pd.NA
    m = re.search(r"Unconnected Height=([^|]+)", str(snapshot_val))
    return m.group(1).strip() if m else pd.NA


def inspect_combined_field_coverage(dfs: list[pd.DataFrame], route: str) -> tuple[list[str], list[str]]:
    def has_populated_col(keywords: list[str]) -> bool:
        for raw_df in dfs:
            for col in raw_df.columns:
                norm = col.lower().replace("_", " ").strip()
                if any(k == norm or k in norm for k in keywords):
                    if raw_df[col].notna().any():
                        if raw_df[col].dropna().astype(str).str.strip().ne("").any():
                            return True
        return False

    if route == "RFI / Clash Holds":
        checks = [
            ("Ref / ID", ["ref", "id", "form id", "rfi"]),
            ("Status", ["status", "state"]),
            ("Open Actions", ["open action", "action"]),
            ("Overdue Flag", ["overdue", "due date"]),
            ("Location", ["location", "level", "zone"]),
            ("Owner / Assignee", ["owner", "assigned", "created by", "company"]),
        ]
    else:
        checks = [
            ("Element ID", ["elementid", "element id", "mark", "unit id"]),
            ("Category & Type", ["category", "family", "type"]),
            ("Level", ["level", "floor", "storey"]),
            ("Dimensions", ["length", "width", "height", "depth"]),
            ("Material", ["material"]),
            ("Weight", ["weight", "mass"]),
            ("File Name (ISO)", ["file name", "filename", "document"]),
            ("CDE Status", ["cde status", "cde", "suitability"]),
            ("Consent Docs", ["consent"]),
            ("Unit Cost", ["unit cost", "cost", "price", "budget"]),
            ("Install Date", ["install date", "planned install", "start date", "schedule"]),
        ]

    present, missing = [], []
    for label, keywords in checks:
        if has_populated_col(keywords):
            present.append(label)
        else:
            missing.append(label)
    return present, missing


def classify_file_signals(raw_df: pd.DataFrame) -> dict[str, bool]:
    cols_lower = [c.lower() for c in raw_df.columns]
    col_blob = " ".join(cols_lower)

    has_geom = any(
        k in col_blob for k in ["category", "family", "length", "width", "height", "volume", "area", "material"]
    )
    has_supp = any(
        k in col_blob
        for k in [
            "cde_status",
            "file_name",
            "consent",
            "unit_cost",
            "planned_install",
            "weight_kg",
            "planned_cost",
            "start_date",
        ]
    )
    has_rfi_log = any(
        k in col_blob
        for k in ["open action", "overdue", "rfi", "clash", "snag", "defect", "variation", "form", "reported"]
    ) or ("status" in cols_lower and "ref" in cols_lower)

    return {
        "has_geom": has_geom,
        "has_supp": has_supp,
        "has_rfi_log": has_rfi_log,
        "is_pure_supplement": has_supp and not has_geom and not has_rfi_log,
    }


def get_eligible_routes(
    raw_df: pd.DataFrame, assessment: FileAssessment | None, is_ifc: bool = False
) -> tuple[list[str], str]:
    if is_ifc:
        return ["Primary BIM Schedule", "Ignore File"], "Primary BIM Schedule"

    sig = classify_file_signals(raw_df)
    eligible: list[str] = []

    if sig["has_geom"]:
        eligible.append("Primary BIM Schedule")
    if sig["has_supp"]:
        eligible.append("Merge as Supplement")
    if sig["has_rfi_log"]:
        eligible.append("RFI / Clash Holds")

    if assessment is not None and assessment.compatibility != "Not Compatible":
        rec = assessment.recommended_route
        if rec != "Ignore File" and rec not in eligible:
            if not (rec == "Primary BIM Schedule" and sig["is_pure_supplement"]):
                eligible.append(rec)

    if "Ignore File" not in eligible:
        eligible.append("Ignore File")

    if sig["is_pure_supplement"] and "Merge as Supplement" in eligible:
        default_route = "Merge as Supplement"
    elif sig["has_rfi_log"] and not sig["has_geom"] and "RFI / Clash Holds" in eligible:
        default_route = "RFI / Clash Holds"
    elif assessment is not None and assessment.recommended_route in eligible:
        default_route = assessment.recommended_route
    else:
        default_route = eligible[0]

    return eligible, default_route


def detect_file_type_with_gemini(sample_df: pd.DataFrame, filename: str) -> FileAssessment:
    client = get_gemini_client()
    preview_csv = sample_df.head(5).to_csv(index=False)

    prompt = (
        "You are an intake classifier for BIM2PM, a New Zealand prefab BIM Release Gate.\n"
        "Classify the uploaded file into one of four types:\n"
        "1. BIM Takeoff / Element Schedule (has geometry: Category, Type, Length/Width/Height, Material) -> recommended_route: 'Primary BIM Schedule'\n"
        "2. CDE / Consent / Programme Supplement (complementary table with ElementId + File_Name, CDE_Status, Consent_Docs, Weight, Cost, or Install Date, WITHOUT geometry columns) -> recommended_route: 'Merge as Supplement'\n"
        "3. RFI / Clash / Variation Log (RFIs, clashes, variations, open actions, overdue holds) -> recommended_route: 'RFI / Clash Holds'\n"
        "4. Unsupported Data -> recommended_route: 'Ignore File'\n\n"
        "IMPORTANT: Only label compatibility as 'Full Match' for a BIM Schedule if it includes BOTH geometry AND governance/PM release fields. "
        "If it only has BIM geometry/takeoff fields, label it 'Partial Match'.\n\n"
        f"File name: {filename}\n"
        f"Columns ({len(sample_df.columns)}): {list(sample_df.columns)}\n"
        f"Total rows: {len(sample_df)}\n"
        f"Sample rows:\n{preview_csv}\n\n"
        "Keep short_verdict to ONE crisp sentence (max 20 words)."
    )

    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=FileAssessment,
            temperature=0.1,
        ),
    )

    if response.parsed is not None:
        return response.parsed
    return FileAssessment.model_validate_json(response.text)


def suggest_column_mapping_with_gemini(sample_df: pd.DataFrame) -> dict[str, str | None]:
    client = get_gemini_client()
    preview_csv = sample_df.head(5).to_csv(index=False)

    prompt = (
        "Map the uploaded spreadsheet columns to BIM2PM's lean Prefab Release columns.\n"
        f"Target columns: {PREFAB_COLUMNS}\n"
        f"Uploaded columns: {list(sample_df.columns)}\n"
        f"Sample rows:\n{preview_csv}\n"
        "Return a JSON object mapping each target column to the exact matching uploaded column name, "
        "or null if no column genuinely corresponds. Ignore coordinates, bounding boxes, and room columns."
    )

    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1,
        ),
    )

    parsed = json.loads(response.text)
    cleaned_map: dict[str, str | None] = {}
    valid_cols = set(sample_df.columns.astype(str))
    for target in PREFAB_COLUMNS:
        chosen = parsed.get(target)
        cleaned_map[target] = chosen if chosen in valid_cols else None
    return cleaned_map


def generate_executive_summary_with_gemini(context_payload: dict) -> str:
    client = get_gemini_client()

    prompt = (
        "You are a senior BIM and Prefab Project Management advisor writing a concise Release Brief "
        "for a Project Manager and PhD supervisor.\n"
        "Base your brief strictly on the deterministic results below; do not invent numbers "
        "or claim checks passed if they were skipped.\n\n"
        f"Analysis Results (JSON):\n{json.dumps(context_payload, indent=2)}\n\n"
        "Format with 4 tight sections:\n"
        "1. **Release Readiness** (batches and units cleared vs. warnings, holds, or blocked)\n"
        "2. **Top Risk Drivers** (NZTA overdimension/pilot loads, factory envelope variances, heavy crane lifts, ISO/CDE/consent gaps, lead-time risks, or linked RFIs)\n"
        "3. **Missing Data & Next Uploads** (bold any remaining missing fields, or note that release data is complete)\n"
        "4. **Immediate Next Steps** (2 to 3 concrete bullet actions)"
    )

    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.2),
    )
    return response.text.strip()


def is_prefab_category(cat_val) -> bool:
    if pd.isna(cat_val):
        return True
    s = str(cat_val).strip().lower()
    if not s:
        return True
    return not any(k in s for k in NON_PREFAB_KEYWORDS)


def trim_and_clean_prefab_schedule(
    raw_df: pd.DataFrame,
    mapping: dict[str, str | None],
    filter_non_prefab: bool = True,
) -> tuple[pd.DataFrame, dict]:
    out = pd.DataFrame(index=raw_df.index)
    stats = {
        "raw_rows": len(raw_df),
        "raw_cols": len(raw_df.columns),
        "imperial_detected": False,
        "wall_heights_extracted": 0,
        "non_prefab_removed": 0,
        "envelope_trimmed": 0,
        "id_was_mapped": bool(mapping.get("Element_ID")),
    }

    for col in PREFAB_COLUMNS:
        src = mapping.get(col)
        if src and src in raw_df.columns:
            out[col] = raw_df[src]
        elif col == "Element_ID":
            out[col] = [f"ITEM-{i+1:03d}" for i in range(len(raw_df))]
        else:
            out[col] = pd.NA

    if "Parameter Snapshot" in raw_df.columns:
        missing_h = out["Height_m"].isna()
        if missing_h.any():
            extracted = raw_df.loc[missing_h, "Parameter Snapshot"].apply(
                extract_wall_height_from_snapshot
            )
            recovered = extracted.notna().sum()
            if recovered > 0:
                out.loc[missing_h, "Height_m"] = extracted
                stats["wall_heights_extracted"] = int(recovered)

    if filter_non_prefab and out["Category"].notna().any():
        keep_mask = out["Category"].apply(is_prefab_category)
        stats["non_prefab_removed"] = int((~keep_mask).sum())
        out = out.loc[keep_mask].reset_index(drop=True)
    else:
        out = out.reset_index(drop=True)

    for dim_col in ["Length_m", "Width_m", "Height_m"]:
        non_null = out[dim_col].dropna().astype(str)
        if non_null.str.contains(r"['\"’”′″]", regex=True).any():
            stats["imperial_detected"] = True
        out[dim_col] = pd.to_numeric(
            out[dim_col].apply(parse_dimension_to_metres), errors="coerce"
        )

    for num_col in ["Weight_kg", "Unit_Cost_NZD"]:
        non_null = out[num_col].notna()
        cleaned = pd.Series(pd.NA, index=out.index, dtype="object")
        if non_null.any():
            cleaned.loc[non_null] = (
                out.loc[non_null, num_col]
                .astype(str)
                .str.replace(r"[^0-9.\-]", "", regex=True)
            )
        out[num_col] = pd.to_numeric(cleaned, errors="coerce")

    text_cols = [
        "Element_ID",
        "Category",
        "Type",
        "Level",
        "Material",
        "File_Name",
        "CDE_Status",
        "Consent_Docs",
        "Planned_Install_Date",
    ]
    for tcol in text_cols:
        out[tcol] = out[tcol].apply(
            lambda x: str(x).strip() if pd.notna(x) and str(x).strip() != "" else pd.NA
        )

    stats["trimmed_rows"] = len(out)
    stats["trimmed_cols"] = len(out.columns)
    return out, stats


def trim_outside_factory_envelope(
    df: pd.DataFrame,
    max_len_m: float,
    max_wid_m: float,
    max_hgt_m: float,
    max_wt_kg: float,
) -> tuple[pd.DataFrame, int]:
    exceeds = pd.Series(False, index=df.index)

    for col, limit in [
        ("Length_m", max_len_m),
        ("Width_m", max_wid_m),
        ("Height_m", max_hgt_m),
        ("Weight_kg", max_wt_kg),
    ]:
        if col in df.columns:
            exceeds = exceeds | (df[col].notna() & (df[col] > limit))

    removed = int(exceeds.sum())
    if removed == 0:
        return df, 0
    return df.loc[~exceeds].reset_index(drop=True), removed


def merge_supplement_file(base_df: pd.DataFrame, supp_raw: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    id_candidates = [
        c
        for c in supp_raw.columns
        if c.lower().replace("_", "").replace(" ", "") in ("elementid", "id", "mark", "unitid", "ifcglobalid", "globalid")
    ]
    if not id_candidates:
        return base_df, 0

    id_col = id_candidates[0]
    supp = supp_raw.copy()
    supp["_join_id"] = supp[id_col].astype(str).str.strip()

    merged = base_df.copy()
    merged["_join_id"] = merged["Element_ID"].astype(str).str.strip()

    norm_targets = {c.lower().replace("_", ""): c for c in PREFAB_COLUMNS if c != "Element_ID"}
    rename_map = {}
    for col in supp.columns:
        norm = col.lower().replace("_", "").replace(" ", "")
        if norm in norm_targets:
            rename_map[col] = norm_targets[norm]

    if not rename_map:
        return base_df, 0

    supp_trimmed = supp[["_join_id"] + list(rename_map.keys())].rename(columns=rename_map)
    supp_trimmed = supp_trimmed.drop_duplicates(subset=["_join_id"])

    joined = merged.merge(supp_trimmed, on="_join_id", how="left", suffixes=("", "_supp"))
    matched_rows = 0
    for target_col in set(rename_map.values()):
        supp_col = f"{target_col}_supp"
        if supp_col in joined.columns:
            fill_mask = joined[target_col].isna() & joined[supp_col].notna()
            matched_rows = max(matched_rows, int(fill_mask.sum()))
            joined.loc[fill_mask, target_col] = joined.loc[fill_mask, supp_col]
            joined.drop(columns=[supp_col], inplace=True)

    for num_col in ["Weight_kg", "Unit_Cost_NZD"]:
        joined[num_col] = pd.to_numeric(joined[num_col], errors="coerce")

    joined.drop(columns=["_join_id"], inplace=True)
    return joined, matched_rows


def triage_rfi_csv_rows(raw_df: pd.DataFrame) -> pd.DataFrame:
    triage = raw_df.copy()

    def assess_row(row):
        reasons = []
        risk = "Low"

        status_text = " ".join(
            str(row[c]) for c in raw_df.columns if "status" in c.lower() and pd.notna(row[c])
        ).upper()

        if any(word in status_text for word in ["REJECT", "ACTION REQUIRED", "FAIL", "HOLD"]):
            reasons.append("Rejected or action required")
            risk = "High"
        elif any(word in status_text for word in ["OPEN", "ONGOING", "IN PROGRESS"]):
            reasons.append("Still open / ongoing")
            if risk != "High":
                risk = "Medium"

        for col in raw_df.columns:
            if "open action" in col.lower() and pd.notna(row[col]):
                try:
                    val = float(row[col])
                    if val > 0:
                        reasons.append(f"{int(val)} open action(s)")
                        risk = "High"
                except ValueError:
                    pass
            if "overdue" in col.lower() and str(row[col]).strip().lower() in ["true", "yes", "1"]:
                reasons.append("Overdue item")
                risk = "High"

        return pd.Series([risk, " | ".join(reasons) if reasons else "Closed / No open flags"])

    triage[["Triage_Risk", "Triage_Notes"]] = triage.apply(assess_row, axis=1)
    return triage


def extract_real_rfis_from_uploads(
    primary_raw: pd.DataFrame | None,
    rfi_logs_list: list[tuple[str, pd.DataFrame]],
) -> tuple[str, str]:
    lines: list[str] = []

    if rfi_logs_list:
        for fname, forms_df in rfi_logs_list:
            triaged = triage_rfi_csv_rows(forms_df)
            flagged = triaged[triaged["Triage_Risk"].isin(["High", "Medium"])].head(15)
            ref_col = next((c for c in forms_df.columns if c.lower() in ("ref", "id", "form id", "rfi_id")), None)
            owner_col = next(
                (c for c in forms_df.columns if any(k in c.lower() for k in ("owner", "company", "created by", "assigned"))),
                None,
            )
            desc_col = next(
                (c for c in forms_df.columns if any(k in c.lower() for k in ("summary", "description", "name", "title", "type"))),
                None,
            )
            loc_col = next((c for c in forms_df.columns if "location" in c.lower()), None)

            for idx, row in flagged.iterrows():
                ref = str(row[ref_col]).strip() if ref_col and pd.notna(row[ref_col]) else f"LOG-{idx+1}"
                owner = str(row[owner_col]).strip() if owner_col and pd.notna(row[owner_col]) else "Site Team"
                desc = str(row[desc_col]).strip() if desc_col and pd.notna(row[desc_col]) else "Open site item"
                loc = f" ({row[loc_col]})" if loc_col and pd.notna(row[loc_col]) else ""
                lines.append(f"{ref} | {owner} | {desc}{loc} [{row['Triage_Notes']}]")
        if lines:
            return "\n".join(lines), "Loaded automatically from your uploaded RFI / Clash Holds file."

    if primary_raw is not None:
        rfi_cols = [
            c
            for c in primary_raw.columns
            if any(k in c.lower() for k in ("rfi", "issue", "clash", "variation", "comment"))
            and "type comments" not in c.lower()
        ]
        id_col = next((c for c in primary_raw.columns if c.lower().replace("_", "") in ("elementid", "id", "mark")), None)
        for col in rfi_cols:
            non_empty = primary_raw[primary_raw[col].notna()]
            for idx, row in non_empty.head(15).iterrows():
                val = str(row[col]).strip()
                if val and val != "-":
                    eid = str(row[id_col]).strip() if id_col and pd.notna(row[id_col]) else f"ROW-{idx+1}"
                    lines.append(f"NOTE-{idx+1} | BIM Model | {eid}: {val}")
        if lines:
            return "\n".join(lines), "Extracted from populated RFI / Comments columns in your uploaded file."

    return "", "No RFI, Clash, or Variation data found in your uploaded file(s)."


def check_release_gate_rules(
    row,
    duplicate_ids: set[str],
    preset_name: str,
    env_max_len: float,
    env_max_wid: float,
    env_max_hgt: float,
    max_lift_kg: float,
    min_lead_days: int,
):
    flags = []
    skipped = []
    status = "Ready"
    checks_run = 0

    checks_run += 1
    eid_str = str(row["Element_ID"]).strip() if pd.notna(row["Element_ID"]) else ""
    if not eid_str:
        flags.append("Traceability Block: Missing Element_ID")
        status = "Blocked"
    elif eid_str in duplicate_ids:
        flags.append(f"Traceability Block: Duplicate Element_ID '{eid_str}'")
        status = "Blocked"

    if pd.notna(row["File_Name"]):
        checks_run += 1
        fname = str(row["File_Name"])
        if (
            not ISO_PATTERN.match(fname)
            or "FINAL" in fname.upper()
            or "REV" in fname.upper()
            or " " in fname
        ):
            flags.append("ISO 19650 Naming: Invalid format or forbidden text")
            status = "Blocked"
    else:
        skipped.append("ISO Naming")

    if pd.notna(row["CDE_Status"]):
        checks_run += 1
        if str(row["CDE_Status"]) not in ["Submitted", "Published"]:
            flags.append(f"CDE Gate: Still in '{row['CDE_Status']}' (needs Submitted/Published)")
            status = "Blocked"
    else:
        skipped.append("CDE Gate")

    dim_vals = [row[c] for c in ["Width_m", "Height_m", "Length_m"] if pd.notna(row[c])]
    if dim_vals:
        checks_run += 1
        if any(v <= 0 for v in dim_vals):
            flags.append("Geometry Block: Zero or negative dimension detected")
            status = "Blocked"
        else:
            w = float(row["Width_m"]) if pd.notna(row["Width_m"]) else 0.0
            h = float(row["Height_m"]) if pd.notna(row["Height_m"]) else 0.0
            l = float(row["Length_m"]) if pd.notna(row["Length_m"]) else 0.0

            if w > 3.10 or h > 4.30:
                flags.append(
                    f"NZTA Cat 2+ Pilot / Motorway Restriction: {w}m W x {h}m H x {l}m L "
                    "(pilot vehicle required; no Auckland motorway/toll travel without NZTA authority)"
                )
                if status != "Blocked":
                    status = "Warning"
            elif w > 2.55 or l > 12.60:
                flags.append(
                    f"NZTA Overdimension (Cat 1): {w}m W x {h}m H x {l}m L (overdimension permit/panels required)"
                )
                if status != "Blocked":
                    status = "Warning"

            env_breaches = []
            if l > env_max_len:
                env_breaches.append(f"L {l}m > {env_max_len}m")
            if w > env_max_wid:
                env_breaches.append(f"W {w}m > {env_max_wid}m")
            if h > env_max_hgt:
                env_breaches.append(f"H {h}m > {env_max_hgt}m")

            if env_breaches:
                flags.append(
                    f"Factory Envelope ({preset_name}): exceeds {', '.join(env_breaches)}"
                )
                if status != "Blocked":
                    status = "Warning"
    else:
        skipped.append("NZTA & Envelope Dimensions")

    if pd.notna(row["Weight_kg"]):
        checks_run += 1
        wt = float(row["Weight_kg"])
        if wt <= 0:
            flags.append("Weight Block: Zero or negative weight")
            status = "Blocked"
        elif wt > max_lift_kg:
            flags.append(
                f"Heavy Lift Warning: {wt:,.1f} kg exceeds {max_lift_kg:,.0f} kg crane/Hiab limit"
            )
            if status != "Blocked":
                status = "Warning"
    else:
        skipped.append("Crane Lift Weight")

    if pd.notna(row["Consent_Docs"]):
        checks_run += 1
        if str(row["Consent_Docs"]) != "Complete":
            flags.append(f"NZ Consent Gap: {row['Consent_Docs']}")
            status = "Blocked"
    else:
        skipped.append("Consent Check")

    if pd.notna(row["Planned_Install_Date"]):
        parsed_dt = pd.to_datetime(row["Planned_Install_Date"], errors="coerce")
        if pd.notna(parsed_dt):
            checks_run += 1
            cutoff_dt = datetime.now() + timedelta(days=min_lead_days)
            if parsed_dt.to_pydatetime() < datetime.now():
                flags.append(f"Programme Risk: Planned install date ({parsed_dt.strftime('%Y-%m-%d')}) is in the past")
                if status != "Blocked":
                    status = "Warning"
            elif parsed_dt.to_pydatetime() < cutoff_dt:
                flags.append(
                    f"Lead-Time Warning: Install date ({parsed_dt.strftime('%Y-%m-%d')}) is inside {min_lead_days}-day factory window"
                )
                if status != "Blocked":
                    status = "Warning"
        else:
            skipped.append("Lead-Time Date")
    else:
        skipped.append("Lead-Time Date")

    if checks_run <= 1 and len(skipped) >= 5:
        status = "Needs Data (Skipped)"
        note = "Most Release Gate checks skipped (missing required columns)"
    else:
        parts = []
        if flags:
            parts.append(" | ".join(flags))
        else:
            parts.append(f"Passed {checks_run} active Release Gate check(s)")
        if skipped:
            parts.append("Skipped: " + ", ".join(skipped))
        note = " || ".join(parts)

    return pd.Series([status, note])


def build_prefab_batches(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()
    for col in ["Category", "Type", "Material"]:
        work[col] = work[col].fillna("Unspecified").astype(str)
    for col in ["Length_m", "Width_m", "Height_m"]:
        work[f"{col}_grp"] = work[col].apply(lambda x: f"{x:.3f}" if pd.notna(x) else "-")

    group_cols = [
        "Category",
        "Type",
        "Material",
        "Length_m_grp",
        "Width_m_grp",
        "Height_m_grp",
        "Release_Status",
    ]

    def summarize_ids(series):
        ids = [str(x) for x in series.tolist()]
        if len(ids) <= 5:
            return ", ".join(ids)
        return ", ".join(ids[:5]) + f" (+{len(ids) - 5} more)"

    grouped = (
        work.groupby(group_cols, dropna=False)
        .agg(
            Qty=("Element_ID", "count"),
            Levels=("Level", lambda s: ", ".join(sorted(set(s.dropna().astype(str)))) or "-"),
            Element_IDs=("Element_ID", summarize_ids),
            Max_Weight_kg=("Weight_kg", lambda s: s.max(skipna=True) if s.notna().any() else pd.NA),
            Total_Cost_NZD=("Unit_Cost_NZD", lambda s: s.sum(skipna=True) if s.notna().any() else pd.NA),
            Issues=("Issues", "first"),
        )
        .reset_index()
        .rename(
            columns={
                "Length_m_grp": "Length_m",
                "Width_m_grp": "Width_m",
                "Height_m_grp": "Height_m",
            }
        )
        .sort_values(by=["Qty", "Category"], ascending=[False, True])
        .reset_index(drop=True)
    )
    grouped.insert(0, "Batch_ID", [f"BATCH-{i+1:03d}" for i in range(len(grouped))])
    return grouped


def triage_rfi_text(raw_text, valid_ids):
    rows = []
    linked_ids = set()

    for idx, line in enumerate(raw_text.strip().splitlines(), start=1):
        clean_line = line.strip()
        if not clean_line:
            continue

        parts = [p.strip() for p in clean_line.split("|", 2)]
        ref_id = parts[0] if len(parts) > 0 and parts[0] else f"ITEM-{idx:02d}"
        owner = parts[1] if len(parts) > 1 and parts[1] else "Project Manager"
        summary = parts[2] if len(parts) > 2 else clean_line

        matched = [eid for eid in valid_ids if re.search(rf"\b{re.escape(eid)}\b", clean_line.upper())]
        linked_ids.update(matched)

        upper_text = clean_line.upper()
        high_risk_words = [
            "STRUCTURAL",
            "CLASH",
            "CONSENT",
            "FIRE",
            "LOAD",
            "HOLD",
            "REWORK",
            "HIGH",
            "ACTION REQUIRED",
            "OVERDUE",
        ]
        if any(word in upper_text for word in high_risk_words) or matched:
            risk = "High"
            freeze_impact = "Breaks Design Freeze" if matched else "Review Freeze"
        else:
            risk = "Medium"
            freeze_impact = "Monitor"

        rows.append(
            {
                "Ref_ID": ref_id,
                "Owner": owner,
                "Linked_Elements": ", ".join(matched) if matched else "None detected",
                "Rework_Risk": risk,
                "Freeze_Impact": freeze_impact,
                "Summary": summary,
            }
        )

    return pd.DataFrame(rows), linked_ids


def render_intake_card(
    filename: str,
    dfs_to_check: list[pd.DataFrame],
    assessment: FileAssessment | None,
    active_route: str,
    merged_supplement_names: list[str] | None = None,
    ifc_meta: dict | None = None,
):
    safe_fname = html.escape(filename)
    primary_df = dfs_to_check[0]
    rows, cols = len(primary_df), len(primary_df.columns)
    merged_supplement_names = merged_supplement_names or []

    present_tags, missing_tags = inspect_combined_field_coverage(dfs_to_check, active_route)

    if active_route == "Ignore File":
        effective_match = "Not Compatible"
        detected_type = assessment.detected_type if assessment else "Unsupported Data"
        verdict = assessment.short_verdict if assessment else "File ignored."
    else:
        detected_type = (
            f"openBIM Model ({ifc_meta['schema']})"
            if ifc_meta
            else (assessment.detected_type if assessment else active_route)
        )
        if not missing_tags and present_tags:
            effective_match = "Full Match"
        elif present_tags:
            effective_match = "Partial Match"
        else:
            effective_match = "Not Compatible"

        if merged_supplement_names and not missing_tags:
            verdict = "Primary BIM geometry enriched with complementary release data; all Release Gate fields are ready."
        elif merged_supplement_names and missing_tags:
            verdict = "Primary BIM schedule enriched with supplement data; a few release fields are still missing."
        elif ifc_meta is not None:
            verdict = (
                f"Extracted {ifc_meta['extracted_elements']:,} prefab elements directly from {ifc_meta['schema']} "
                f"(units: {ifc_meta['unit_conversion']})."
            )
        elif assessment is not None:
            verdict = assessment.short_verdict
        else:
            verdict = "Manual routing active."

    card_cls = "intake-card"
    badge_cls = "badge-full"
    if effective_match == "Partial Match":
        card_cls += " intake-partial"
        badge_cls = "badge-partial"
    elif effective_match == "Not Compatible":
        card_cls += " intake-bad"
        badge_cls = "badge-bad"

    ifc_chip_html = (
        f'<span class="ifc-chip">openBIM • {html.escape(ifc_meta["schema"])}</span>'
        if ifc_meta
        else ""
    )

    supp_chips_html = "".join(
        f'<span class="supp-chip">+ {html.escape(sname)}</span>' for sname in merged_supplement_names
    )

    present_html = "".join(f'<span class="data-tag">{html.escape(t)}</span>' for t in present_tags)
    missing_html = "".join(f'<span class="missing-tag">{html.escape(t)}</span>' for t in missing_tags)

    tags_block = ""
    if active_route != "Ignore File":
        if present_html:
            tags_block += f'<div class="tag-group"><span class="tag-label">Included</span>{present_html}</div>'
        if missing_html:
            tags_block += f'<div class="tag-group"><span class="tag-label">Missing</span>{missing_html}</div>'

    card_html = (
        f'<div class="{card_cls}">'
        f'<div class="intake-header">'
        f'<span class="intake-fname">{safe_fname}</span>'
        f'{ifc_chip_html}'
        f'{supp_chips_html}'
        f'<span class="meta-chip">{rows:,} rows × {cols} cols</span>'
        f'<span class="meta-chip {badge_cls}">{html.escape(effective_match)}</span>'
        f'<span class="meta-chip">{html.escape(detected_type)}</span>'
        f'</div>'
        f'{tags_block}'
        f'<p class="verdict-text">{html.escape(verdict)}</p>'
        f'</div>'
    )
    st.markdown(card_html, unsafe_allow_html=True)


def load_sample_sources() -> list[tuple[str, bytes, bool]]:
    sources: list[tuple[str, bytes, bool]] = []
    if SAMPLE_DATA_DIR.exists():
        for ifc_path in sorted(SAMPLE_DATA_DIR.glob("*.ifc")):
            sources.append((ifc_path.name, ifc_path.read_bytes(), True))
    return sources


# --- Multi-File Upload Bar + Sample Data Button ---
if "use_sample_data" not in st.session_state:
    st.session_state["use_sample_data"] = False

with st.container(border=True):
    u_col, b_col = st.columns([3.4, 1], vertical_alignment="center")
    with u_col:
        uploaded_files = st.file_uploader(
            "Upload openBIM models (.ifc) or project CSVs (Revit takeoff, CDE / Consent supplement, or RFI logs)",
            type=["csv", "ifc"],
            accept_multiple_files=True,
        )
    with b_col:
        if st.button("Use Sample Data", type="primary", use_container_width=True):
            st.session_state["use_sample_data"] = True
            st.rerun()
        if st.session_state["use_sample_data"] and not uploaded_files:
            if st.button("Clear Sample", use_container_width=True):
                st.session_state["use_sample_data"] = False
                st.rerun()

if uploaded_files:
    st.session_state["use_sample_data"] = False

active_sources: list[tuple[str, bytes, bool]] = []
using_sample = False

if uploaded_files:
    for f in uploaded_files:
        active_sources.append((f.name, f.getvalue(), f.name.lower().endswith(".ifc")))
elif st.session_state["use_sample_data"]:
    using_sample = True
    active_sources = load_sample_sources()
    if not active_sources:
        st.error(f"Sample file not found at `{SAMPLE_IFC_PATH}`. Confirm it is committed in `sample_data/`.")
        st.session_state["use_sample_data"] = False

df = None
trim_stats = None
active_file_label = ""
assessment_summaries = []
rfi_logs_dfs = []
supplement_dfs = []
primary_bim_file = None
primary_ifc_meta = None
trim_out_of_envelope = False
merge_notes = []

if active_sources:
    if using_sample:
        st.caption(f"Loaded sample dataset from `sample_data/{SAMPLE_IFC_PATH.name}` for quick review.")

    st.markdown('<div class="sec-title">1. Smart Intake</div>', unsafe_allow_html=True)

    parsed_uploads = []
    for fname, fbytes, is_ifc in active_sources:
        ifc_meta = None

        if is_ifc:
            if not HAS_IFCOPENSHELL:
                st.error(
                    f"Cannot read `{fname}` because `ifcopenshell` is not installed. "
                    "Run `python -m pip install ifcopenshell` in your terminal and restart Streamlit."
                )
                continue
            try:
                with st.spinner(f"Parsing openBIM model {fname} via IfcOpenShell..."):
                    raw_df, ifc_meta = parse_ifc_bytes_to_df(fbytes, fname)
                if raw_df.empty:
                    st.warning(f"No prefab building elements were found inside `{fname}`.")
                    continue
            except Exception as exc:
                st.error(f"Failed to parse IFC file `{fname}`: {exc}")
                continue
        else:
            try:
                raw_df = pd.read_csv(io.BytesIO(fbytes))
            except Exception as exc:
                st.error(f"Failed to read CSV `{fname}`: {exc}")
                continue

        fkey = f"{fname}_{len(fbytes)}"
        assess_key = f"assess_v6_{fkey}"

        if assess_key not in st.session_state:
            if is_ifc:
                st.session_state[assess_key] = FileAssessment(
                    detected_type="BIM Takeoff / Element Schedule",
                    compatibility="Partial Match",
                    confidence="High",
                    key_data_tags=["openBIM IFC", ifc_meta["schema"], "Prefab Geometry", "Materials"],
                    short_verdict=f"Direct {ifc_meta['schema']} model parsed via IfcOpenShell into prefab release elements.",
                    recommended_route="Primary BIM Schedule",
                )
            elif has_api_key():
                try:
                    with st.spinner(f"Scanning {fname} with Gemini AI..."):
                        st.session_state[assess_key] = detect_file_type_with_gemini(raw_df, fname)
                except Exception as exc:
                    st.error(f"AI intake failed for {fname}: {exc}")
                    st.session_state[assess_key] = None
            else:
                st.session_state[assess_key] = None

        assessment: FileAssessment | None = st.session_state.get(assess_key)
        eligible_routes, default_route = get_eligible_routes(raw_df, assessment, is_ifc=is_ifc)
        route_key = f"route_v6_{fkey}"
        if route_key not in st.session_state or st.session_state[route_key] not in eligible_routes:
            st.session_state[route_key] = default_route

        chosen_route = st.session_state[route_key]
        if assessment is not None:
            assessment_summaries.append({"file": fname, **assessment.model_dump()})

        parsed_uploads.append(
            {
                "name": fname,
                "fkey": fkey,
                "route_key": route_key,
                "raw_df": raw_df,
                "assessment": assessment,
                "eligible_routes": eligible_routes,
                "chosen_route": chosen_route,
                "ifc_meta": ifc_meta,
            }
        )

    primary_entry = next((u for u in parsed_uploads if u["chosen_route"] == "Primary BIM Schedule"), None)
    supplement_entries = [u for u in parsed_uploads if u["chosen_route"] == "Merge as Supplement"]
    other_entries = [u for u in parsed_uploads if u is not primary_entry and u not in supplement_entries]

    if primary_entry is not None:
        combined_dfs = [primary_entry["raw_df"]] + [s["raw_df"] for s in supplement_entries]
        supp_names = [s["name"] for s in supplement_entries]
        locked_routes = [r for r in ALL_ROUTES if r not in primary_entry["eligible_routes"]]

        c_card, c_route = st.columns([2.2, 1], vertical_alignment="top")
        with c_card:
            render_intake_card(
                primary_entry["name"],
                combined_dfs,
                primary_entry["assessment"],
                "Primary BIM Schedule",
                merged_supplement_names=supp_names,
                ifc_meta=primary_entry["ifc_meta"],
            )
        with c_route:
            new_route = st.selectbox(
                "Active Route",
                options=primary_entry["eligible_routes"],
                key=primary_entry["route_key"],
            )
            primary_entry["chosen_route"] = new_route
            if locked_routes:
                pills = "".join(
                    f'<span class="locked-pill">{html.escape(r)} (not enough data)</span>'
                    for r in locked_routes
                )
                st.markdown(
                    f'<div class="locked-routes">Unavailable:<br>{pills}</div>',
                    unsafe_allow_html=True,
                )
            if supp_names:
                st.caption("Merged gap-fill data: " + ", ".join(supp_names))

        if primary_entry["chosen_route"] == "Primary BIM Schedule":
            primary_bim_file = (primary_entry["name"], primary_entry["fkey"], primary_entry["raw_df"])
            primary_ifc_meta = primary_entry["ifc_meta"]
            supplement_dfs = [(s["name"], s["raw_df"]) for s in supplement_entries]
    else:
        for s in supplement_entries:
            other_entries.append(s)

    for entry in other_entries:
        locked_routes = [r for r in ALL_ROUTES if r not in entry["eligible_routes"]]
        c_card, c_route = st.columns([2.2, 1], vertical_alignment="top")
        with c_card:
            render_intake_card(
                entry["name"],
                [entry["raw_df"]],
                entry["assessment"],
                entry["chosen_route"],
                ifc_meta=entry["ifc_meta"],
            )
        with c_route:
            new_route = st.selectbox(
                "Active Route",
                options=entry["eligible_routes"],
                key=entry["route_key"],
            )
            entry["chosen_route"] = new_route
            if locked_routes:
                pills = "".join(
                    f'<span class="locked-pill">{html.escape(r)} (not enough data)</span>'
                    for r in locked_routes
                )
                st.markdown(
                    f'<div class="locked-routes">Unavailable:<br>{pills}</div>',
                    unsafe_allow_html=True,
                )

        if entry["chosen_route"] == "RFI / Clash Holds":
            rfi_logs_dfs.append((entry["name"], entry["raw_df"]))

    if primary_bim_file is None:
        st.info(
            "Upload a Primary BIM Schedule (an `.ifc` model or Revit CSV takeoff) above to run the Release Gate; "
            "any uploaded supplements or RFI / Clash logs will link automatically."
        )
        st.stop()

    # --- Step 2: Trim & Map ---
    active_file_label, upload_key, raw_uploaded = primary_bim_file
    st.markdown('<div class="sec-title">2. Trim &amp; Map</div>', unsafe_allow_html=True)

    options = ["<Skip / Not in file>"] + list(raw_uploaded.columns)
    norm_raw = {c.lower().replace("_", "").replace(" ", ""): c for c in raw_uploaded.columns}
    for target_col in PREFAB_COLUMNS:
        sel_key = f"sel_{upload_key}_{target_col}"
        if sel_key not in st.session_state:
            if target_col in raw_uploaded.columns:
                st.session_state[sel_key] = target_col
            else:
                simple_key = target_col.lower().replace("_m", "").replace("_kg", "").replace("_", "")
                st.session_state[sel_key] = norm_raw.get(simple_key, "<Skip / Not in file>")

    c_map_btn, c_f1, c_f2 = st.columns([1.1, 1.3, 1.3], vertical_alignment="center")
    with c_map_btn:
        if st.button("Map Data with AI", type="primary", use_container_width=True):
            try:
                with st.spinner("Mapping prefab fields with Gemini AI..."):
                    new_map = suggest_column_mapping_with_gemini(raw_uploaded)
                    st.session_state[f"map_{upload_key}"] = new_map
                    for target_col in PREFAB_COLUMNS:
                        chosen = new_map.get(target_col)
                        st.session_state[f"sel_{upload_key}_{target_col}"] = (
                            chosen if chosen in raw_uploaded.columns else "<Skip / Not in file>"
                        )
                st.rerun()
            except Exception as exc:
                st.error(f"AI mapping failed: {exc}")

    with c_f1:
        filter_non_prefab = st.checkbox(
            "Trim non-prefab categories",
            value=True,
            help="Removes Furniture, Plumbing, Lighting, Planting, Casework, etc.",
        )

    with c_f2:
        trim_out_of_envelope = st.checkbox(
            "Trim outside Factory Envelope",
            value=False,
            help="Excludes units larger or heavier than your selected Factory Envelope preset limits.",
        )

    mapped_count = sum(
        1
        for c in PREFAB_COLUMNS
        if st.session_state.get(f"sel_{upload_key}_{c}", "<Skip / Not in file>") != "<Skip / Not in file>"
    )

    edited_mapping: dict[str, str | None] = {}
    with st.expander(
        f"Field Mapping (Filters) • {mapped_count}/{len(PREFAB_COLUMNS)} fields mapped from primary file",
        expanded=False,
    ):
        map_cols = st.columns(3)
        for idx, target_col in enumerate(PREFAB_COLUMNS):
            selected = map_cols[idx % 3].selectbox(
                f"{target_col}",
                options=options,
                key=f"sel_{upload_key}_{target_col}",
            )
            edited_mapping[target_col] = None if selected == "<Skip / Not in file>" else selected

    df, trim_stats = trim_and_clean_prefab_schedule(
        raw_uploaded, edited_mapping, filter_non_prefab=filter_non_prefab
    )

    for supp_name, supp_df in supplement_dfs:
        df, filled = merge_supplement_file(df, supp_df)
        merge_notes.append(f"Enriched with **{supp_name}** ({filled} units matched by Element_ID)")

else:
    st.info("Click **Use Sample Data** or upload an `.ifc` openBIM model or project CSVs above to start the Release Gate.")
    st.stop()

# --- Configurable NZ Gate & Factory Envelope Thresholds ---
preset_names = list(FACTORY_ENVELOPE_PRESETS.keys())
if "envelope_preset_name" not in st.session_state:
    st.session_state["envelope_preset_name"] = "2D Wall / SIP Panel"
    st.session_state["env_max_len"] = FACTORY_ENVELOPE_PRESETS["2D Wall / SIP Panel"]["max_length_m"]
    st.session_state["env_max_wid"] = FACTORY_ENVELOPE_PRESETS["2D Wall / SIP Panel"]["max_width_m"]
    st.session_state["env_max_hgt"] = FACTORY_ENVELOPE_PRESETS["2D Wall / SIP Panel"]["max_height_m"]
    st.session_state["env_max_wt"] = FACTORY_ENVELOPE_PRESETS["2D Wall / SIP Panel"]["max_weight_kg"]
    st.session_state["env_min_lead"] = FACTORY_ENVELOPE_PRESETS["2D Wall / SIP Panel"]["min_lead_days"]


def _apply_envelope_preset():
    chosen = st.session_state["envelope_preset_name"]
    cfg = FACTORY_ENVELOPE_PRESETS[chosen]
    st.session_state["env_max_len"] = float(cfg["max_length_m"])
    st.session_state["env_max_wid"] = float(cfg["max_width_m"])
    st.session_state["env_max_hgt"] = float(cfg["max_height_m"])
    st.session_state["env_max_wt"] = float(cfg["max_weight_kg"])
    st.session_state["env_min_lead"] = int(cfg["min_lead_days"])


with st.expander("NZ Release Gate & Factory Envelope Thresholds", expanded=False):
    p_col, n_col = st.columns([1.4, 2.6], vertical_alignment="center")
    with p_col:
        st.selectbox(
            "Prefab Component Preset",
            options=preset_names,
            key="envelope_preset_name",
            on_change=_apply_envelope_preset,
        )
    with n_col:
        st.caption(FACTORY_ENVELOPE_PRESETS[st.session_state["envelope_preset_name"]]["note"])

    d1, d2, d3 = st.columns(3)
    with d1:
        env_max_len = st.number_input(
            "Envelope Max Length (m)",
            min_value=1.0,
            max_value=30.0,
            step=0.5,
            key="env_max_len",
        )
    with d2:
        env_max_wid = st.number_input(
            "Envelope Max Width (m)",
            min_value=0.2,
            max_value=10.0,
            step=0.05,
            key="env_max_wid",
        )
    with d3:
        env_max_hgt = st.number_input(
            "Envelope Max Height (m)",
            min_value=0.2,
            max_value=8.0,
            step=0.1,
            key="env_max_hgt",
        )

    g1, g2, g3 = st.columns(3)
    with g1:
        max_lift_kg = st.number_input(
            "Max Site Crane / Hiab Lift (kg)",
            min_value=500.0,
            max_value=50000.0,
            step=500.0,
            key="env_max_wt",
            help="Units heavier than this trigger a Heavy Lift Warning (e.g., 2,500 kg for Hiab, 5,000 kg for standard site crane).",
        )
    with g2:
        min_lead_days = st.number_input(
            "Min Factory Lead Time (days)",
            min_value=0,
            max_value=180,
            step=7,
            key="env_min_lead",
            help="Flags units whose Planned Install Date falls inside this fabrication window.",
        )
    with g3:
        st.caption(
            "**Statutory NZTA VDAM Limits (2016):**\n"
            "• Cat 1 Overdimension: W > 2.55 m or L > 12.60 m\n"
            "• Cat 2+ Pilot / Akld Motorway: W > 3.10 m or H > 4.30 m"
        )

active_preset = st.session_state["envelope_preset_name"]

if trim_out_of_envelope:
    df, env_removed = trim_outside_factory_envelope(
        df, float(env_max_len), float(env_max_wid), float(env_max_hgt), float(max_lift_kg)
    )
    trim_stats["envelope_trimmed"] = env_removed
    if env_removed > 0:
        merge_notes.append(f"Trimmed {env_removed:,} units outside **{active_preset}** envelope")

if trim_stats is not None:
    trim_parts = [
        f"Trimmed **{trim_stats['raw_rows']:,} rows × {trim_stats['raw_cols']} cols** → "
        f"**{len(df):,} prefab units × {trim_stats['trimmed_cols']} cols**"
    ]
    if primary_ifc_meta:
        trim_parts.append(
            f"direct openBIM parse ({primary_ifc_meta['schema']}, {primary_ifc_meta['unit_conversion']})"
        )
        if primary_ifc_meta["layer_thickness_recovered"] > 0:
            trim_parts.append(
                f"recovered {primary_ifc_meta['layer_thickness_recovered']:,} widths from material layers"
            )
    if trim_stats["non_prefab_removed"] > 0:
        trim_parts.append(f"removed {trim_stats['non_prefab_removed']:,} non-prefab items")
    if trim_stats["imperial_detected"]:
        trim_parts.append("converted ft/in to metres")
    if trim_stats["wall_heights_extracted"] > 0:
        trim_parts.append(f"recovered {trim_stats['wall_heights_extracted']:,} wall heights")
    if merge_notes:
        trim_parts.extend(merge_notes)
    st.caption("  •  ".join(trim_parts))

# --- Upfront Bold Missing-Data Callout ---
missing_critical = [col for col in CRITICAL_PREFAB_FIELDS if df[col].isna().all()]
if missing_critical:
    bold_fields = ", ".join(f"<strong>{col}</strong>" for col in missing_critical)
    bullet_items = "".join(
        f"<li><strong>{col}</strong>: upload a {CRITICAL_PREFAB_FIELDS[col]}</li>"
        for col in missing_critical
    )
    st.markdown(
        f'<div class="missing-box">'
        f'<h4>Missing Release Gate Data</h4>'
        f'<p style="margin:0 0 0.45rem 0;">Still needed for factory clearance: {bold_fields}.</p>'
        f'<ul style="margin:0; padding-left:1.2rem;">{bullet_items}</ul>'
        f'</div>',
        unsafe_allow_html=True,
    )

# --- Deterministic Release Gate Checks ---
id_counts = df["Element_ID"].dropna().astype(str).str.strip().value_counts()
duplicate_ids = set(id_counts[id_counts > 1].index)

df[["Release_Status", "Issues"]] = df.apply(
    lambda row: check_release_gate_rules(
        row,
        duplicate_ids,
        active_preset,
        float(env_max_len),
        float(env_max_wid),
        float(env_max_hgt),
        float(max_lift_kg),
        int(min_lead_days),
    ),
    axis=1,
)

# --- Main Workspace Tabs ---
tab1, tab2 = st.tabs(["Factory Ready", "RFI & Sign-Off"])

with tab2:
    st.markdown('<div class="sec-title">Active RFIs, Clashes &amp; Variations</div>', unsafe_allow_html=True)

    rfi_session_key = f"rfi_box_{active_file_label}_{len(rfi_logs_dfs)}"
    default_rfi_text, rfi_source_note = extract_real_rfis_from_uploads(
        primary_bim_file[2] if primary_bim_file else None,
        rfi_logs_dfs,
    )

    sample_eid = str(df["Element_ID"].iloc[0]) if len(df) > 0 else "1768244"
    if default_rfi_text:
        st.caption(rfi_source_note)
    else:
        st.info(
            f"**No RFI, Clash, or Variation data found in `{active_file_label}`.** "
            f"Upload an RFI / Clash CSV in **1. Smart Intake** above, or paste real project RFIs below "
            f"(mention an Element ID like `{sample_eid}` to link and hold that unit)."
        )

    rfi_input = st.text_area(
        "Format: Ref_ID | Owner | Note",
        value=default_rfi_text,
        placeholder=(
            f"No RFIs in this file yet. Paste real RFIs here, e.g.:\n"
            f"RFI-01 | Structural Engineer | Hold {sample_eid} pending slab edge detail confirmation"
        ),
        height=130,
        key=rfi_session_key,
    )

    triage_df, linked_ids = triage_rfi_text(rfi_input, df["Element_ID"].astype(str).tolist())

    if not triage_df.empty:
        st.dataframe(triage_df, use_container_width=True, hide_index=True)

    if linked_ids:
        mask = df["Element_ID"].astype(str).isin(linked_ids)
        df.loc[mask, "Release_Status"] = "On Hold (RFI Link)"
        df.loc[mask, "Issues"] = df.loc[mask, "Issues"].apply(
            lambda x: f"{x} || Linked to open RFI/Variation"
        )
        st.warning(f"Linked units placed on hold: {', '.join(sorted(linked_ids))}")

    st.markdown('<div class="sec-title">Release Sign-Off &amp; Export</div>', unsafe_allow_html=True)
    s1, s2 = st.columns(2)
    with s1:
        approver = st.text_input("Reviewer / Project Manager", value="")
    with s2:
        decision = st.selectbox("Release Decision", ["Hold Pending Action", "Approve Ready Units Only", "Approve All"])
    notes = st.text_input("Sign-Off Note", value="Hold linked RFI units until design freeze is closed.")

    if st.button("Record Sign-Off", type="primary"):
        if not approver.strip():
            st.error("Enter a reviewer name before recording sign-off.")
        else:
            st.session_state["signoff"] = {
                "Reviewer": approver.strip(),
                "Decision": decision,
                "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "Notes": notes.strip(),
            }
            st.success(f"Sign-off recorded by {approver.strip()} ({decision}).")

    if "signoff" in st.session_state:
        st.json(st.session_state["signoff"])

batches_df = build_prefab_batches(df)

with tab2:
    c_dl1, c_dl2 = st.columns(2)
    with c_dl1:
        buf_batches = io.StringIO()
        batches_df.to_csv(buf_batches, index=False)
        st.download_button(
            label="Download Prefab Batches (CSV)",
            data=buf_batches.getvalue(),
            file_name="bim2pm_prefab_batches.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with c_dl2:
        buf_elem = io.StringIO()
        df.to_csv(buf_elem, index=False)
        st.download_button(
            label="Download Trimmed Elements (CSV)",
            data=buf_elem.getvalue(),
            file_name="bim2pm_trimmed_elements.csv",
            mime="text/csv",
            use_container_width=True,
        )

with tab1:
    ready_cnt = int((df["Release_Status"] == "Ready").sum())
    warn_cnt = int((df["Release_Status"] == "Warning").sum())
    hold_cnt = int((df["Release_Status"] == "On Hold (RFI Link)").sum())
    block_cnt = int((df["Release_Status"] == "Blocked").sum())
    skip_cnt = int((df["Release_Status"] == "Needs Data (Skipped)").sum())
    cost_at_risk = float(df.loc[df["Release_Status"] != "Ready", "Unit_Cost_NZD"].sum(skipna=True))

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Prefab Units", f"{len(df):,}")
    k2.metric("Factory Batches", f"{len(batches_df):,}")
    k3.metric("Passed Checks", f"{ready_cnt:,}")
    k4.metric("Transport / Lift Warnings", f"{warn_cnt:,}")
    k5.metric("Blocked / Hold", f"{block_cnt + hold_cnt:,}")

    ch1, ch2 = st.columns(2)
    with ch1:
        with st.container(border=True):
            st.markdown("**Units by Category**")
            if df["Category"].notna().any():
                st.bar_chart(df["Category"].fillna("Unspecified").value_counts(), height=260)
            else:
                st.caption("No Category column mapped in this file.")
    with ch2:
        with st.container(border=True):
            st.markdown("**Release Gate Status**")
            status_counts = df["Release_Status"].value_counts().reindex(
                ["Ready", "Warning", "On Hold (RFI Link)", "Blocked", "Needs Data (Skipped)"],
                fill_value=0,
            )
            st.bar_chart(status_counts, height=260)

    c_v1, c_v2 = st.columns([2, 1], vertical_alignment="center")
    with c_v1:
        view_mode = st.radio(
            "Table View",
            options=["Grouped Batches (Identical Units)", "Element-Level Audit"],
            horizontal=True,
            label_visibility="collapsed",
        )
    with c_v2:
        show_only_issues = st.checkbox("Show only non-Ready items", value=False)

    if view_mode.startswith("Grouped"):
        disp_b = batches_df[batches_df["Release_Status"] != "Ready"] if show_only_issues else batches_df
        st.dataframe(disp_b, use_container_width=True, hide_index=True)
    else:
        disp_e = df[df["Release_Status"] != "Ready"] if show_only_issues else df
        st.dataframe(disp_e, use_container_width=True, hide_index=True)

    st.markdown('<div class="sec-title">Release Brief</div>', unsafe_allow_html=True)
    summary_key = (
        f"summary_rg_{active_file_label}_{len(df)}_{len(batches_df)}_{len(linked_ids)}_"
        f"{active_preset}_{env_max_len}_{env_max_wid}_{env_max_hgt}_{max_lift_kg}_{min_lead_days}_{trim_out_of_envelope}"
    )
    if st.button("Generate Release Brief", type="primary"):
        try:
            payload = {
                "file_name": active_file_label,
                "ifc_metadata": primary_ifc_meta,
                "trim_summary": trim_stats,
                "active_factory_envelope": {
                    "preset": active_preset,
                    "max_length_m": env_max_len,
                    "max_width_m": env_max_wid,
                    "max_height_m": env_max_hgt,
                    "max_lift_weight_kg": max_lift_kg,
                    "min_factory_lead_days": min_lead_days,
                    "trimmed_outside_envelope": trim_out_of_envelope,
                    "nzta_cat1_limits": "W > 2.55m or L > 12.60m",
                    "nzta_cat2_pilot_motorway_limits": "W > 3.10m or H > 4.30m",
                },
                "ai_file_assessments": assessment_summaries,
                "metrics": {
                    "total_prefab_units": len(df),
                    "unique_factory_batches": len(batches_df),
                    "passed_active_checks": ready_cnt,
                    "warnings_transport_lift_envelope_leadtime": warn_cnt,
                    "blocked": block_cnt,
                    "on_hold_rfi_link": hold_cnt,
                    "needs_data_skipped": skip_cnt,
                    "budget_at_risk_nzd": round(cost_at_risk, 2) if df["Unit_Cost_NZD"].notna().any() else "Not provided",
                },
                "missing_critical_prefab_fields": missing_critical,
                "linked_rfi_elements": sorted(linked_ids),
                "top_prefab_batches": batches_df.head(5)[
                    ["Batch_ID", "Category", "Type", "Qty", "Length_m", "Width_m", "Height_m", "Max_Weight_kg", "Release_Status"]
                ].to_dict(orient="records"),
                "top_audit_findings": df["Issues"].value_counts().head(5).to_dict(),
            }
            with st.spinner("Writing Release Brief..."):
                st.session_state[summary_key] = generate_executive_summary_with_gemini(payload)
        except Exception as exc:
            st.error(f"Brief generation failed: {exc}")

    if summary_key in st.session_state:
        with st.container(border=True):
            st.markdown(st.session_state[summary_key])
