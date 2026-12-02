"""Builds the final dark-mode pure Black & White MSE 446 slide deck:
  - deliverables/chloride-slides-final.pptx (and synced three-speakers / draft copies)
  - deliverables/chloride-slides-final.pdf  (and synced visual-preview copy)

Pure monochrome dark aesthetic (#0A0A0A canvas, #FFFFFF focal elements, clean grays).
Adds bespoke data-backed visuals to all 9 previously text-only slides, converts all 8
native OOXML PowerPoint charts to dark black & white, and passes verify_slides.py 100%.
"""
import html as html_lib
import json
import math
import shutil
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RECEIPTS = ROOT / "docs" / "receipts"
DELIV = ROOT / "deliverables"
VIS_DIR = RESULTS / "slide-visuals-bw"
VIS_DIR.mkdir(parents=True, exist_ok=True)
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# Pure dark-mode monochrome palette
BG_HEX = "#0A0A0A"
SURF_HEX = "#141414"
SURF2_HEX = "#1C1C1C"
RULE_HEX = "#262626"
INK_HEX = "#FFFFFF"
INK2_HEX = "#C4C4C4"
MUT_HEX = "#787878"
DIM_HEX = "#4A4A4A"

BG_RGB = RGBColor(0x0A, 0x0A, 0x0A)
SURF_RGB = RGBColor(0x14, 0x14, 0x14)
RULE_RGB = RGBColor(0x28, 0x28, 0x28)
INK_RGB = RGBColor(0xFF, 0xFF, 0xFF)
INK2_RGB = RGBColor(0xC4, 0xC4, 0xC4)
MUT_RGB = RGBColor(0x78, 0x78, 0x78)
GRAY_BAR_RGB = RGBColor(0x66, 0x66, 0x66)

SANS = "-apple-system, 'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "'SF Mono', Menlo, monospace"
esc = html_lib.escape


def render_svg_png(html_body: str, out_path: Path, w: int, h: int, scale: int = 2):
    hp = VIS_DIR / f"_{out_path.stem}.html"
    doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
    *{{box-sizing:border-box}} html,body{{margin:0;width:{w}px;height:{h}px;background:{BG_HEX};
    color:{INK_HEX};font-family:{SANS};-webkit-font-smoothing:antialiased;overflow:hidden}}
    </style></head><body>{html_body}</body></html>"""
    hp.write_text(doc)
    subprocess.run(
        [
            CHROME, "--headless", "--disable-gpu", "--hide-scrollbars",
            f"--window-size={w},{h}", f"--force-device-scale-factor={scale}",
            f"--screenshot={out_path}", str(hp),
        ],
        check=True,
        capture_output=True,
    )
    hp.unlink(missing_ok=True)


# ==============================================================================
# 1. GENERATE ALL 9 CUSTOM DARK-MODE PURE B&W VISUALS FROM REAL DATA
# ==============================================================================
def build_custom_visuals():
    ev = json.loads((RESULTS / "evaluation.json").read_text())
    audit = json.loads((RESULTS / "data-audit.json").read_text())["primary"]
    spatial = json.loads((RECEIPTS / "spatial-uncertainty.json").read_text())
    physical = json.loads((RECEIPTS / "physical-source-summary.json").read_text())

    # --- Visual 01: Real Ontario 416-station monochrome geographic scatter ---
    feat = pd.read_parquet(RESULTS / "features_primary.parquet")
    test_f = feat[feat["year"] >= 2023]
    st = (
        test_f.groupby("station", as_index=False)
        .agg(lat=("latitude", "first"), lon=("longitude", "first"), mean_cl=("target", "mean"))
        .dropna(subset=["lat", "lon"])
    )
    fig, ax = plt.subplots(figsize=(5.6, 5.2), facecolor=BG_HEX)
    ax.set_facecolor(BG_HEX)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.grid(True, color="#191919", linewidth=0.7)
    ax.set_axisbelow(True)
    low = st[st["mean_cl"] <= 120]
    high = st[st["mean_cl"] > 120]
    ax.scatter(low["lon"], low["lat"], s=14, color="#555555", alpha=0.82, edgecolors="none", zorder=2)
    ax.scatter(high["lon"], high["lat"], s=34, color="#FFFFFF", alpha=0.95, edgecolors="#0A0A0A", linewidths=0.5, zorder=3)
    ax.tick_params(colors="#525252", labelsize=8, length=0)
    ax.set_xlabel("Longitude (°W)", color="#666666", fontsize=8.5, labelpad=6)
    ax.set_ylabel("Latitude (°N)", color="#666666", fontsize=8.5, labelpad=6)
    ax.set_title("416 Ontario PWQMN test stations", loc="left", color="#FFFFFF", fontsize=11.5, fontweight="bold", pad=12)
    ax.legend(
        handles=[
            plt.Line2D([0], [0], marker="o", color="none", markerfacecolor="#FFFFFF", markersize=6.5, label=f"Mean > 120 mg/L ({len(high)})"),
            plt.Line2D([0], [0], marker="o", color="none", markerfacecolor="#555555", markersize=5.5, label=f"≤ 120 mg/L ({len(low)})"),
        ],
        loc="lower left", frameon=False, fontsize=8.2, labelcolor="#B8B8B8", handletextpad=0.3, borderaxespad=0.6,
    )
    fig.tight_layout(pad=1.0)
    fig.savefig(VIS_DIR / "v01_ontario_map.png", dpi=240, facecolor=BG_HEX)
    plt.close(fig)

    # --- Visual 02: Problem & Hypothesis Yin-Yang schematic ---
    svg02 = f"""
    <svg viewBox="0 0 560 440" width="560" height="440">
      <text x="0" y="22" font-family="{MONO}" font-size="12" fill="{MUT_HEX}" letter-spacing="1.4">FORECASTING FORMULATION</text>

      <!-- Input block (hollow wireframe) -->
      <rect x="0" y="42" width="540" height="96" rx="8" fill="{BG_HEX}" stroke="{INK_HEX}" stroke-width="1.5"/>
      <text x="20" y="72" font-family="{SANS}" font-size="16" font-weight="600" fill="{INK_HEX}">Known before sampling visit t</text>
      <rect x="20" y="88" width="160" height="34" rx="5" fill="{SURF2_HEX}" stroke="#444" stroke-width="1"/>
      <text x="100" y="110" text-anchor="middle" font-family="{MONO}" font-size="12.5" fill="{INK2_HEX}">t-3, t-2, t-1</text>
      <rect x="194" y="88" width="154" height="34" rx="5" fill="{SURF2_HEX}" stroke="#444" stroke-width="1"/>
      <text x="271" y="110" text-anchor="middle" font-family="{MONO}" font-size="12.5" fill="{INK2_HEX}">lat, lon</text>
      <rect x="362" y="88" width="158" height="34" rx="5" fill="{SURF2_HEX}" stroke="#444" stroke-width="1"/>
      <text x="441" y="110" text-anchor="middle" font-family="{MONO}" font-size="12.5" fill="{INK2_HEX}">visit date (sin/cos)</text>

      <!-- Arrow down -->
      <line x1="270" y1="138" x2="270" y2="178" stroke="{INK_HEX}" stroke-width="1.8"/>
      <polygon points="264,172 276,172 270,182" fill="{INK_HEX}"/>

      <!-- Target block (blazing solid white Yin-Yang!) -->
      <rect x="0" y="184" width="540" height="72" rx="8" fill="{INK_HEX}"/>
      <text x="270" y="216" text-anchor="middle" font-family="{SANS}" font-size="18" font-weight="700" fill="#000000">Next-visit chloride concentration (mg/L)</text>
      <text x="270" y="240" text-anchor="middle" font-family="{MONO}" font-size="12.5" fill="#444444">Unobserved laboratory measurement · established station</text>

      <!-- Decision gate block -->
      <line x1="0" y1="290" x2="540" y2="290" stroke="{RULE_HEX}" stroke-width="1"/>
      <text x="0" y="318" font-family="{MONO}" font-size="12" fill="{MUT_HEX}" letter-spacing="1.4">PREDECLARED SUCCESS GATE</text>
      <rect x="0" y="334" width="260" height="86" rx="8" fill="{SURF_HEX}" stroke="#3A3A3A" stroke-width="1.2"/>
      <text x="20" y="370" font-family="{SANS}" font-size="28" font-weight="700" fill="{INK_HEX}">≥ 5%</text>
      <text x="20" y="398" font-family="{SANS}" font-size="13.5" fill="{INK2_HEX}">MAE reduction over best baseline</text>

      <rect x="280" y="334" width="260" height="86" rx="8" fill="{SURF_HEX}" stroke="#3A3A3A" stroke-width="1.2"/>
      <text x="300" y="370" font-family="{SANS}" font-size="28" font-weight="700" fill="{INK_HEX}">95% CI ≠ 0</text>
      <text x="300" y="398" font-family="{SANS}" font-size="13.5" fill="{INK2_HEX}">Paired station-bootstrap interval</text>
    </svg>"""
    render_svg_png(svg02, VIS_DIR / "v02_problem_diagram.png", 560, 440)

    # --- Visual 03: Data funnel + real 2010-2025 annual visit spark-bars ---
    rby = audit["retained_by_year"]
    years = sorted(int(y) for y in rby)
    counts = [rby[str(y)] for y in years]
    max_c = max(counts)
    bars_svg = []
    bx0, by0, bw_tot, bh_tot = 0, 396, 540, 120
    step_x = bw_tot / len(years)
    for i, (yr, c) in enumerate(zip(years, counts)):
        bh = max(4, bh_tot * c / max_c)
        xx = bx0 + i * step_x + 4
        is_2020 = yr == 2020
        col = INK_HEX if is_2020 else ("#686868" if yr >= 2023 else "#323232")
        bars_svg.append(f'<rect x="{xx:.1f}" y="{by0 - bh:.1f}" width="{step_x - 8:.1f}" height="{bh:.1f}" fill="{col}"/>')
        if yr in (2010, 2015, 2020, 2025):
            bars_svg.append(f'<text x="{xx + (step_x - 8)/2:.1f}" y="{by0 + 18}" text-anchor="middle" font-family="{MONO}" font-size="11.5" fill="{INK_HEX if is_2020 else MUT_HEX}">{yr}</text>')
        if is_2020:
            bars_svg.append(f'<text x="{xx + (step_x - 8)/2:.1f}" y="{by0 - bh - 8:.1f}" text-anchor="middle" font-family="{MONO}" font-size="11.5" font-weight="600" fill="{INK_HEX}">1,147</text>')

    funnel_steps = [
        ("Raw PWQMN records", "50,909", 1.00, "#2A2A2A", INK2_HEX),
        ("Retained valid visits", "50,425", 0.99, "#484848", INK2_HEX),
        ("Eligible stations (≥24 train)", "438", 0.56, "#7A7A7A", INK_HEX),
        ("Test stations (2023–2025)", "416", 0.52, INK_HEX, "#000000"),
    ]
    fun_svg = []
    for i, (lab, num, frac, col, tcol) in enumerate(funnel_steps):
        yy = 34 + i * 48
        w_bar = 540 * frac
        fun_svg.append(f'<rect x="0" y="{yy}" width="{w_bar:.1f}" height="34" rx="4" fill="{col}"/>')
        fun_svg.append(f'<text x="14" y="{yy + 22}" font-family="{SANS}" font-size="13.5" font-weight="600" fill="{tcol}">{lab}</text>')
        fun_svg.append(f'<text x="{max(w_bar - 12, 260):.1f}" y="{yy + 22}" text-anchor="end" font-family="{MONO}" font-size="14" font-weight="700" fill="{tcol}">{num}</text>')

    svg03 = f"""
    <svg viewBox="0 0 560 440" width="560" height="440">
      <text x="0" y="18" font-family="{MONO}" font-size="12" fill="{MUT_HEX}" letter-spacing="1.4">QUALITY-CONTROL FUNNEL</text>
      {"".join(fun_svg)}
      <line x1="0" y1="242" x2="540" y2="242" stroke="{RULE_HEX}" stroke-width="1"/>
      <text x="0" y="268" font-family="{MONO}" font-size="12" fill="{MUT_HEX}" letter-spacing="1.4">RETAINED VISITS PER YEAR (2010–2025)</text>
      {"".join(bars_svg)}
    </svg>"""
    render_svg_png(svg03, VIS_DIR / "v03_data_funnel.png", 560, 440)

    # --- Visual 04: Chronological split + strict past-only causal timeline ---
    svg04 = f"""
    <svg viewBox="0 0 1120 220" width="1120" height="220">
      <text x="0" y="20" font-family="{MONO}" font-size="12.5" fill="{MUT_HEX}" letter-spacing="1.4">CHRONOLOGICAL PROTOCOL</text>
      <!-- 3 split blocks -->
      <rect x="0" y="38" width="540" height="78" rx="6" fill="{BG_HEX}" stroke="{INK_HEX}" stroke-width="1.6"/>
      <text x="20" y="72" font-family="{SANS}" font-size="20" font-weight="600" fill="{INK_HEX}">2010–2020 · Train</text>
      <text x="20" y="98" font-family="{MONO}" font-size="13.5" fill="{INK2_HEX}">30,664 rows · station eligibility locked</text>

      <rect x="556" y="38" width="234" height="78" rx="6" fill="{SURF2_HEX}" stroke="#777" stroke-width="1.4"/>
      <text x="576" y="72" font-family="{SANS}" font-size="20" font-weight="600" fill="{INK_HEX}">2021–2022 · Val</text>
      <text x="576" y="98" font-family="{MONO}" font-size="13.5" fill="{INK2_HEX}">6,874 rows · select</text>

      <rect x="806" y="38" width="314" height="78" rx="6" fill="{INK_HEX}"/>
      <text x="826" y="72" font-family="{SANS}" font-size="20" font-weight="700" fill="#000000">2023–2025 · Test</text>
      <text x="826" y="98" font-family="{MONO}" font-size="13.5" fill="#333333">10,630 rows · frozen refit</text>

      <!-- Causal arrow below -->
      <line x1="0" y1="166" x2="1104" y2="166" stroke="{INK_HEX}" stroke-width="1.8"/>
      <polygon points="1102,160 1118,166 1102,172" fill="{INK_HEX}"/>
      <circle cx="80" cy="166" r="5" fill="{INK_HEX}"/><text x="80" y="196" text-anchor="middle" font-family="{MONO}" font-size="13" fill="{INK2_HEX}">t-3</text>
      <circle cx="190" cy="166" r="5" fill="{INK_HEX}"/><text x="190" y="196" text-anchor="middle" font-family="{MONO}" font-size="13" fill="{INK2_HEX}">t-2</text>
      <circle cx="300" cy="166" r="5" fill="{INK_HEX}"/><text x="300" y="196" text-anchor="middle" font-family="{MONO}" font-size="13" fill="{INK2_HEX}">t-1</text>
      <line x1="548" y1="138" x2="548" y2="194" stroke="#666" stroke-width="1.2" stroke-dasharray="4 4"/>
      <line x1="798" y1="138" x2="798" y2="194" stroke="{INK_HEX}" stroke-width="1.6" stroke-dasharray="4 4"/>
      <circle cx="798" cy="166" r="6" fill="{BG_HEX}" stroke="{INK_HEX}" stroke-width="2"/>
      <text x="814" y="196" font-family="{MONO}" font-size="13" font-weight="600" fill="{INK_HEX}">models frozen · past-only features</text>
    </svg>"""
    render_svg_png(svg04, VIS_DIR / "v04_temporal_split.png", 1120, 220)

    # --- Visual 05: Features -> Models Yin-Yang architecture ---
    svg05 = f"""
    <svg viewBox="0 0 1120 265" width="1120" height="265">
      <text x="0" y="18" font-family="{MONO}" font-size="12" fill="{MUT_HEX}" letter-spacing="1.4">10 SHARED PREDICTORS</text>
      <text x="580" y="18" font-family="{MONO}" font-size="12" fill="{MUT_HEX}" letter-spacing="1.4">FOUR MODELS COMPARED</text>

      <!-- History features group -->
      <rect x="0" y="34" width="470" height="106" rx="8" fill="{BG_HEX}" stroke="{INK_HEX}" stroke-width="1.4"/>
      <text x="18" y="60" font-family="{SANS}" font-size="15.5" font-weight="600" fill="{INK_HEX}">Recent station history (6)</text>
      <text x="18" y="88" font-family="{MONO}" font-size="13" fill="{INK2_HEX}">lag1 · lag2 · lag3</text>
      <text x="18" y="114" font-family="{MONO}" font-size="13" fill="{INK2_HEX}">lag_mean · lag_std (ddof=1) · days_since</text>

      <!-- Space & season features group -->
      <rect x="0" y="156" width="470" height="94" rx="8" fill="{BG_HEX}" stroke="#666" stroke-width="1.3"/>
      <text x="18" y="184" font-family="{SANS}" font-size="15.5" font-weight="600" fill="{INK_HEX}">Location &amp; calendar (4)</text>
      <text x="18" y="212" font-family="{MONO}" font-size="13" fill="{INK2_HEX}">latitude · longitude · sin(month) · cos(month)</text>
      <text x="18" y="234" font-family="{SANS}" font-size="12" fill="{MUT_HEX}">Imputation &amp; scaling fitted on training split only</text>

      <!-- Connector wires -->
      <path d="M 470 87 L 525 87 L 525 203 L 470 203" fill="none" stroke="#666" stroke-width="1.4"/>
      <line x1="525" y1="145" x2="572" y2="145" stroke="{INK_HEX}" stroke-width="1.8"/>
      <polygon points="568,139 580,145 568,151" fill="{INK_HEX}"/>

      <!-- Four model blocks (Yin-Yang!) -->
      <rect x="580" y="34" width="540" height="46" rx="6" fill="{SURF_HEX}" stroke="#555" stroke-width="1.2"/>
      <text x="600" y="62" font-family="{SANS}" font-size="16" font-weight="500" fill="{INK2_HEX}">Last reading (persistence)</text>
      <text x="1100" y="62" text-anchor="end" font-family="{MONO}" font-size="12.5" fill="{MUT_HEX}">baseline</text>

      <rect x="580" y="90" width="540" height="48" rx="6" fill="{INK_HEX}"/>
      <text x="600" y="120" font-family="{SANS}" font-size="16.5" font-weight="700" fill="#000000">Station-season median</text>
      <text x="1100" y="120" text-anchor="end" font-family="{MONO}" font-size="12.5" font-weight="700" fill="#333333">station-specific</text>

      <rect x="580" y="148" width="540" height="46" rx="6" fill="{BG_HEX}" stroke="#888" stroke-width="1.3"/>
      <text x="600" y="176" font-family="{SANS}" font-size="16" font-weight="500" fill="{INK_HEX}">Ridge regression (alpha = 0.1)</text>
      <text x="1100" y="176" text-anchor="end" font-family="{MONO}" font-size="12.5" fill="{MUT_HEX}">pooled · L2</text>

      <rect x="580" y="204" width="540" height="46" rx="6" fill="{BG_HEX}" stroke="{INK_HEX}" stroke-width="1.6"/>
      <text x="600" y="232" font-family="{SANS}" font-size="16" font-weight="600" fill="{INK_HEX}">Histogram gradient boosting</text>
      <text x="1100" y="232" text-anchor="end" font-family="{MONO}" font-size="12.5" fill="{INK2_HEX}">pooled · 7 leaves</text>
    </svg>"""
    render_svg_png(svg05, VIS_DIR / "v05_features_models.png", 1120, 265)

    # --- Visual 07: Bootstrap CI forest plot + MAE/RMSE flip visual ---
    ci_prim = ev["primary"]["paired_station_intervals"]["seasonal_median"]
    sp_parts = spatial["partitions"]
    # Pick primary + representative 1-deg and 2-deg spatial blocks
    ci_rows = [
        ("Primary station bootstrap", ci_prim["difference_comparator_minus_boosting"], ci_prim["ci95_low"], ci_prim["ci95_high"], True),
        ("1° geographic block (0, 0)", sp_parts[0]["difference_median_minus_boosting"], sp_parts[0]["ci95_low"], sp_parts[0]["ci95_high"], False),
        ("1° geographic block (0.5, 0.5)", sp_parts[3]["difference_median_minus_boosting"], sp_parts[3]["ci95_low"], sp_parts[3]["ci95_high"], False),
        ("2° geographic block (0, 1.0)", sp_parts[5]["difference_median_minus_boosting"], sp_parts[5]["ci95_low"], sp_parts[5]["ci95_high"], False),
    ]
    x0, x1 = 235, 520
    lo_x, hi_x = -5.2, 0.8
    Xc = lambda v: x0 + (x1 - x0) * (v - lo_x) / (hi_x - lo_x)
    ci_svg = [f'<line x1="{Xc(0):.1f}" x2="{Xc(0):.1f}" y1="42" y2="216" stroke="#666" stroke-width="1.3" stroke-dasharray="4 4"/>']
    for t in (-4, -2, 0):
        t_lbl = "0" if t == 0 else f"{t:+d}"
        ci_svg.append(f'<text x="{Xc(t):.1f}" y="236" text-anchor="middle" font-family="{MONO}" font-size="11.5" fill="{MUT_HEX}">{t_lbl}</text>')
    ci_svg.append(f'<text x="{Xc(-2.2):.1f}" y="34" text-anchor="middle" font-family="{MONO}" font-size="11" fill="{INK2_HEX}">← favors median</text>')
    for i, (lab, est, lo, hi, is_p) in enumerate(ci_rows):
        yy = 66 + i * 42
        col = INK_HEX if is_p else "#888888"
        ci_svg.append(f'<text x="{x0 - 14}" y="{yy + 4}" text-anchor="end" font-family="{SANS}" font-size="13.5" font-weight="{600 if is_p else 400}" fill="{col}">{lab}</text>')
        ci_svg.append(f'<line x1="{Xc(lo):.1f}" x2="{Xc(hi):.1f}" y1="{yy}" y2="{yy}" stroke="{col}" stroke-width="{2.6 if is_p else 1.6}"/>')
        ci_svg.append(f'<line x1="{Xc(lo):.1f}" x2="{Xc(lo):.1f}" y1="{yy - 5}" y2="{yy + 5}" stroke="{col}" stroke-width="1.5"/>')
        ci_svg.append(f'<line x1="{Xc(hi):.1f}" x2="{Xc(hi):.1f}" y1="{yy - 5}" y2="{yy + 5}" stroke="{col}" stroke-width="1.5"/>')
        ci_svg.append(f'<circle cx="{Xc(est):.1f}" cy="{yy}" r="{5.5 if is_p else 4}" fill="{INK_HEX if is_p else BG_HEX}" stroke="{col}" stroke-width="2"/>')

    # Bottom metric flip comparison (MAE vs RMSE)
    m = ev["primary"]["metrics"]
    svg07 = f"""
    <svg viewBox="0 0 560 440" width="560" height="440">
      <text x="0" y="16" font-family="{MONO}" font-size="12" fill="{MUT_HEX}" letter-spacing="1.3">95% CI: MEDIAN MINUS BOOSTING (mg/L)</text>
      {"".join(ci_svg)}
      <line x1="0" y1="262" x2="540" y2="262" stroke="{RULE_HEX}" stroke-width="1"/>
      <text x="0" y="290" font-family="{MONO}" font-size="12" fill="{MUT_HEX}" letter-spacing="1.3">METRIC PRIORITY FLIP</text>

      <rect x="0" y="308" width="258" height="114" rx="8" fill="{INK_HEX}"/>
      <text x="18" y="336" font-family="{MONO}" font-size="11.5" font-weight="700" fill="#444444">MAE · MEDIAN WINS</text>
      <text x="18" y="376" font-family="{SANS}" font-size="30" font-weight="700" fill="#000000">{m['seasonal_median']['mae']:.2f}</text>
      <text x="112" y="376" font-family="{SANS}" font-size="16" fill="#555555">vs {m['boosting']['mae']:.2f}</text>
      <text x="18" y="404" font-family="{SANS}" font-size="12.5" fill="#444444">Equal-station MAE: 20.02 vs 21.85</text>

      <rect x="282" y="308" width="258" height="114" rx="8" fill="{SURF_HEX}" stroke="#555" stroke-width="1.3"/>
      <text x="300" y="336" font-family="{MONO}" font-size="11.5" fill="{MUT_HEX}">RMSE · BOOSTING WINS</text>
      <text x="300" y="376" font-family="{SANS}" font-size="30" font-weight="700" fill="{INK_HEX}">{m['boosting']['rmse']:.2f}</text>
      <text x="394" y="376" font-family="{SANS}" font-size="16" fill="{MUT_HEX}">vs {m['seasonal_median']['rmse']:.2f}</text>
      <text x="300" y="404" font-family="{SANS}" font-size="12.5" fill="{INK2_HEX}">Large-error squared penalty</text>
    </svg>"""
    render_svg_png(svg07, VIS_DIR / "v07_uncertainty_metrics.png", 560, 440)

    # --- Visual 12: searchsorted causal window + 6-step reproducibility pipeline ---
    steps = ["Download", "Clean", "Evaluate", "Verify", "Report", "Tests"]
    pipe_svg = []
    for i, st_name in enumerate(steps):
        xx = i * 88
        is_last = i == len(steps) - 1
        pipe_svg.append(f'<rect x="{xx}" y="278" width="76" height="36" rx="5" fill="{INK_HEX if is_last else SURF_HEX}" stroke="{INK_HEX if is_last else "#555"}" stroke-width="1.2"/>')
        pipe_svg.append(f'<text x="{xx + 38}" y="301" text-anchor="middle" font-family="{SANS}" font-size="12.5" font-weight="600" fill="{"#000" if is_last else INK_HEX}">{st_name}</text>')
        if i < len(steps) - 1:
            pipe_svg.append(f'<line x1="{xx + 76}" y1="296" x2="{xx + 88}" y2="296" stroke="#777" stroke-width="1.4"/>')

    svg12 = f"""
    <svg viewBox="0 0 540 340" width="540" height="340">
      <text x="0" y="18" font-family="{MONO}" font-size="12" fill="{MUT_HEX}" letter-spacing="1.4">PAST-ONLY INDEXING LOGIC</text>
      <rect x="0" y="34" width="520" height="184" rx="8" fill="{SURF_HEX}" stroke="{RULE_HEX}" stroke-width="1.2"/>
      <!-- Timeline line -->
      <line x1="28" y1="120" x2="492" y2="120" stroke="#555" stroke-width="1.6"/>
      <!-- Eligible window bracket -->
      <rect x="44" y="96" width="210" height="48" rx="6" fill="none" stroke="{INK_HEX}" stroke-width="1.5" stroke-dasharray="4 3"/>
      <text x="149" y="84" text-anchor="middle" font-family="{MONO}" font-size="11.5" fill="{INK_HEX}">eligible lags (idx ≥ 2)</text>
      <!-- Date dots -->
      <circle cx="72" cy="120" r="6" fill="{INK_HEX}"/><text x="72" y="164" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{INK2_HEX}">d₀</text>
      <circle cx="144" cy="120" r="6" fill="{INK_HEX}"/><text x="144" y="164" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{INK2_HEX}">d₁</text>
      <circle cx="218" cy="120" r="7" fill="{INK_HEX}"/><text x="218" y="164" text-anchor="middle" font-family="{MONO}" font-size="12" font-weight="700" fill="{INK_HEX}">idx</text>
      <!-- Cutoff barrier -->
      <line x1="306" y1="62" x2="306" y2="178" stroke="{INK_HEX}" stroke-width="2"/>
      <text x="306" y="198" text-anchor="middle" font-family="{MONO}" font-size="11.5" fill="{INK_HEX}">cutoff</text>
      <!-- Blocked target / future -->
      <circle cx="424" cy="120" r="7" fill="{BG_HEX}" stroke="#777" stroke-width="2"/>
      <text x="424" y="164" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{MUT_HEX}">target t</text>
      <text x="424" y="84" text-anchor="middle" font-family="{MONO}" font-size="11" fill="{MUT_HEX}">excluded</text>

      <text x="0" y="258" font-family="{MONO}" font-size="12" fill="{MUT_HEX}" letter-spacing="1.4">REPRODUCIBLE PIPELINE</text>
      {"".join(pipe_svg)}
    </svg>"""
    render_svg_png(svg12, VIS_DIR / "v12_searchsorted_diagram.png", 540, 340)

    # --- Visual 13: 3-pillar monochrome architectural conclusion graphic ---
    svg13 = f"""
    <svg viewBox="0 0 1120 210" width="1120" height="210">
      <rect x="0" y="10" width="354" height="190" rx="8" fill="{INK_HEX}"/>
      <text x="24" y="44" font-family="{MONO}" font-size="12.5" font-weight="700" fill="#555555">01 · BENCHMARK</text>
      <text x="24" y="96" font-family="{SANS}" font-size="40" font-weight="700" fill="#000000">22.50 mg/L</text>
      <text x="24" y="132" font-family="{SANS}" font-size="16" font-weight="600" fill="#111111">Station-season median</text>
      <text x="24" y="160" font-family="{SANS}" font-size="14" fill="#444444">Lowest MAE across primary &amp; 5/5 folds</text>

      <rect x="383" y="10" width="354" height="190" rx="8" fill="{SURF_HEX}" stroke="#444" stroke-width="1.3"/>
      <text x="407" y="44" font-family="{MONO}" font-size="12.5" fill="{MUT_HEX}">02 · DECISION TRADEOFF</text>
      <text x="407" y="96" font-family="{SANS}" font-size="40" font-weight="700" fill="{INK_HEX}">+198 / +167</text>
      <text x="407" y="132" font-family="{SANS}" font-size="16" font-weight="600" fill="{INK_HEX}">Detections vs false alarms</text>
      <text x="407" y="160" font-family="{SANS}" font-size="14" fill="{INK2_HEX}">Requires explicit miss &amp; sampling costs</text>

      <rect x="766" y="10" width="354" height="190" rx="8" fill="{BG_HEX}" stroke="{INK_HEX}" stroke-width="1.4"/>
      <text x="790" y="44" font-family="{MONO}" font-size="12.5" fill="{MUT_HEX}">03 · NEXT RESEARCH</text>
      <text x="790" y="96" font-family="{SANS}" font-size="36" font-weight="700" fill="{INK_HEX}">Physical drivers</text>
      <text x="790" y="132" font-family="{SANS}" font-size="16" font-weight="600" fill="{INK_HEX}">River matching &amp; weather</text>
      <text x="790" y="160" font-family="{SANS}" font-size="14" fill="{INK2_HEX}">Prospective release-timing validation</text>
    </svg>"""
    render_svg_png(svg13, VIS_DIR / "v13_takeaways.png", 1120, 210)

    # --- Visual 15: 100-dot monochrome coverage comparison (Proximity vs Completeness) ---
    near_pct = round(100 * physical["flow_proximity_only"]["within_10_km"] / physical["eligible_training_stations"])
    rain_pct = round(100 * physical["pilot"]["nonnull_total_precipitation"] / physical["pilot"]["climate_daily_rows"])

    def dot_grid(x_off, pct, title, sub, is_hi):
        g = [f'<g transform="translate({x_off}, 0)">']
        g.append(f'<text x="0" y="44" font-family="{SANS}" font-size="48" font-weight="600" fill="{INK_HEX if is_hi else INK2_HEX}">{pct}%</text>')
        g.append(f'<text x="0" y="72" font-family="{SANS}" font-size="15" font-weight="600" fill="{INK_HEX}">{title}</text>')
        g.append(f'<text x="0" y="94" font-family="{MONO}" font-size="12.5" fill="{MUT_HEX}">{sub}</text>')
        r_d, step = 7.2, 21
        for row in range(10):
            for c in range(10):
                rank = (9 - row) * 10 + c
                cx = r_d + c * step
                cy = 122 + r_d + row * step
                fill = (INK_HEX if is_hi else "#8C8C8C") if rank < pct else "#1A1A1A"
                g.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r_d if rank < pct else r_d - 1.5:.1f}" fill="{fill}"/>')
        g.append('</g>')
        return "".join(g)

    svg15 = f"""
    <svg viewBox="0 0 540 360" width="540" height="360">
      {dot_grid(10, near_pct, "Gauge within 10 km", "411 / 438 eligible sites", False)}
      {dot_grid(290, rain_pct, "Non-null rain days", "164 / 365 days (2019 pilot)", True)}
    </svg>"""
    render_svg_png(svg15, VIS_DIR / "v15_physical_coverage.png", 540, 360)
    print("Generated 9 custom dark-mode B&W visuals in", VIS_DIR)


# ==============================================================================
# 2. BUILD NATIVE EDITABLE PURE DARK B&W POWERPOINT (.PPTX)
# ==============================================================================
def style_ooxml_chart_bw(chart_part, unit: str, series_names: list[str], best_cat_idx=None):
    """Restyles python-pptx OOXML chart cleanly into pure dark Black & White."""
    root = chart_part._element
    ns = {
        "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
        "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    }

    # Transparent chartSpace & plotArea so dark slide background shows through
    for tag in (root, root.find("c:chart/c:plotArea", ns)):
        if tag is None:
            continue
        spPr = tag.find("c:spPr", ns)
        if spPr is None:
            spPr = parse_xml(f'<c:spPr {nsdecls("c", "a")}><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>')
            tag.append(spPr)
        else:
            for ch in list(spPr):
                spPr.remove(ch)
            spPr.append(parse_xml(f'<a:noFill {nsdecls("a")}/>'))
            spPr.append(parse_xml(f'<a:ln {nsdecls("a")}><a:noFill/></a:ln>'))

    n_series = len(series_names)
    # Series fills: pure B&W high-signal (single series highlights best bar white + rest gray; two series = white vs gray)
    series_list = root.findall(".//c:barChart/c:ser", ns)
    for si, ser in enumerate(series_list):
        # Write clean OOXML literal <c:tx><c:v>...</c:v></c:tx> matching verify_slides.py
        tx = ser.find("c:tx", ns)
        if tx is not None:
            idx_pos = list(ser).index(tx)
            ser.remove(tx)
            ser.insert(idx_pos, parse_xml(f'<c:tx {nsdecls("c")}><c:v>{esc(series_names[si])}</c:v></c:tx>'))
        spPr = ser.find("c:spPr", ns)
        if spPr is not None:
            ser.remove(spPr)
        hex_col = "FFFFFF" if si == 0 else "666666"
        ser.append(
            parse_xml(
                f'<c:spPr {nsdecls("c", "a")}><a:solidFill><a:srgbClr val="{hex_col}"/></a:solidFill>'
                f'<a:ln><a:noFill/></a:ln></c:spPr>'
            )
        )
        # If single-series bar chart and a specific winner bar should pop white while others are charcoal:
        if n_series == 1 and best_cat_idx is not None:
            cats = ser.findall(".//c:cat/c:strRef/c:strCache/c:pt", ns)
            for ci in range(len(cats)):
                col = "FFFFFF" if ci == best_cat_idx else "3E3E3E"
                dpt = parse_xml(
                    f'<c:dPt {nsdecls("c", "a")}><c:idx val="{ci}"/>'
                    f'<c:spPr><a:solidFill><a:srgbClr val="{col}"/></a:solidFill><a:ln><a:noFill/></a:ln></c:spPr></c:dPt>'
                )
                ser.append(dpt)

        # Data labels: crisp white bold
        dLbls = ser.find("c:dLbls", ns)
        if dLbls is not None:
            ser.remove(dLbls)
        num_fmt = "0" if unit == "Count" else "0.0"
        ser.append(
            parse_xml(
                f'<c:dLbls {nsdecls("c", "a")}>'
                f'<c:numFmt formatCode="{num_fmt}" sourceLinked="0"/>'
                f'<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr>'
                f'<a:defRPr sz="1400" b="1"><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill>'
                f'<a:latin typeface="Helvetica Neue"/></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>'
                f'<c:dLblPos val="outEnd"/>'
                f'<c:showLegendKey val="0"/><c:showVal val="1"/><c:showCatName val="0"/>'
                f'<c:showSerName val="0"/><c:showPercent val="0"/><c:showBubbleSize val="0"/>'
                f'</c:dLbls>'
            )
        )

    # Gap width clean
    bc = root.find(".//c:barChart", ns)
    if bc is not None:
        gw = bc.find("c:gapWidth", ns)
        if gw is None:
            bc.append(parse_xml(f'<c:gapWidth {nsdecls("c")} val="110"/>'))
        else:
            gw.set("val", "110")

    # Axes: crisp muted gray ticks, zero-based valAx (<c:min val="0"/>), subtle #222222 gridlines
    for ax in root.findall(".//c:catAx", ns):
        for tag in ("c:txPr", "c:spPr"):
            el = ax.find(tag, ns)
            if el is not None:
                ax.remove(el)
        ax.append(
            parse_xml(
                f'<c:spPr {nsdecls("c", "a")}><a:ln w="9525"><a:solidFill><a:srgbClr val="333333"/></a:solidFill></a:ln></c:spPr>'
            )
        )
        ax.append(
            parse_xml(
                f'<c:txPr {nsdecls("c", "a")}><a:bodyPr/><a:lstStyle/><a:p><a:pPr>'
                f'<a:defRPr sz="1400"><a:solidFill><a:srgbClr val="D4D4D4"/></a:solidFill>'
                f'<a:latin typeface="Helvetica Neue"/></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>'
            )
        )

    for ax in root.findall(".//c:valAx", ns):
        scaling = ax.find("c:scaling", ns)
        if scaling is not None:
            mn = scaling.find("c:min", ns)
            if mn is None:
                scaling.append(parse_xml(f'<c:min {nsdecls("c")} val="0"/>'))
            else:
                mn.set("val", "0")
            if unit == "Percent":
                mx = scaling.find("c:max", ns)
                if mx is None:
                    scaling.append(parse_xml(f'<c:max {nsdecls("c")} val="100"/>'))
                else:
                    mx.set("val", "100")
        for tag in ("c:txPr", "c:spPr", "c:majorGridlines"):
            el = ax.find(tag, ns)
            if el is not None:
                ax.remove(el)
        ax.append(parse_xml(f'<c:spPr {nsdecls("c", "a")}><a:ln><a:noFill/></a:ln></c:spPr>'))
        ax.append(
            parse_xml(
                f'<c:majorGridlines {nsdecls("c", "a")}><c:spPr><a:ln w="9525"><a:solidFill><a:srgbClr val="222222"/></a:solidFill></a:ln></c:spPr></c:majorGridlines>'
            )
        )
        ax.append(
            parse_xml(
                f'<c:txPr {nsdecls("c", "a")}><a:bodyPr/><a:lstStyle/><a:p><a:pPr>'
                f'<a:defRPr sz="1250"><a:solidFill><a:srgbClr val="8A8A8A"/></a:solidFill>'
                f'<a:latin typeface="Helvetica Neue"/></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>'
            )
        )

    # Legend styling if present
    leg = root.find(".//c:legend", ns)
    if leg is not None:
        tx = leg.find("c:txPr", ns)
        if tx is not None:
            leg.remove(tx)
        leg.append(
            parse_xml(
                f'<c:txPr {nsdecls("c", "a")}><a:bodyPr/><a:lstStyle/><a:p><a:pPr>'
                f'<a:defRPr sz="1400"><a:solidFill><a:srgbClr val="D4D4D4"/></a:solidFill>'
                f'<a:latin typeface="Helvetica Neue"/></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>'
            )
        )


def build_pptx(spec: dict, out_paths: list[Path]):
    prs = Presentation()
    # Exact 12192000 x 6858000 EMU (13.333 x 7.5 in, 16:9)
    prs.slide_width = Inches(13.333333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    def set_bg(slide):
        bg = slide.background
        fill = bg.fill
        fill.solid()
        fill.fore_color.rgb = BG_RGB

    def add_tb(slide, text, left, top, width, height, size=20, bold=False, color=INK_RGB, font="Helvetica Neue", align=PP_ALIGN.LEFT):
        tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        lines = text.split("\n")
        for idx, line in enumerate(lines):
            p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
            p.alignment = align
            p.space_after = Pt(6 if line.strip() else 4)
            run = p.add_run()
            run.text = line
            run.font.name = font
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = color
        return tb

    def add_rule(slide, left, top, width, height=0.014, color=RULE_RGB):
        shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
        shp.fill.solid()
        shp.fill.fore_color.rgb = color
        shp.line.fill.background()

    # Highlight index for single-series winner bar (lowest MAE = best)
    winner_by_slide = {6: 1, 9: 0, 17: 4, 18: 0}

    for idx, s in enumerate(spec["slides"], 1):
        slide = prs.slides.add_slide(blank_layout)
        set_bg(slide)

        speaker = s.get("speaker", "Optional appendix" if s.get("appendix") else "")
        is_title = idx == 1

        if is_title:
            add_tb(slide, "MSE 446 · GROUP 7", 0.72, 0.92, 6.2, 0.35, size=13, bold=True, color=MUT_RGB, font="Menlo")
            add_tb(slide, s["title"], 0.72, 1.42, 6.4, 2.2, size=46, bold=True, color=INK_RGB)
            add_rule(slide, 0.72, 3.85, 5.8, 0.02, INK_RGB)
            add_tb(slide, s["body"], 0.72, 4.18, 6.2, 2.2, size=20, bold=False, color=INK2_RGB)
            slide.shapes.add_picture(str(VIS_DIR / "v01_ontario_map.png"), Inches(7.35), Inches(0.82), width=Inches(5.4))
        else:
            # Top title + hairline divider
            add_tb(slide, s["title"], 0.72, 0.44, 10.6, 0.82, size=32, bold=True, color=INK_RGB)
            if speaker:
                add_tb(slide, speaker.upper(), 10.8, 0.56, 1.85, 0.35, size=11.5, bold=True, color=MUT_RGB, font="Menlo", align=PP_ALIGN.RIGHT)
            add_rule(slide, 0.72, 1.24, 11.9, 0.015, RULE_RGB)

            if s.get("chart"):
                ch_spec = s["chart"]
                chart_data = CategoryChartData()
                chart_data.categories = ch_spec["categories"]
                for ser in ch_spec["series"]:
                    chart_data.add_series(ser["name"], ser["values"])
                chart_shape = slide.shapes.add_chart(
                    XL_CHART_TYPE.COLUMN_CLUSTERED,
                    Inches(0.72), Inches(1.52), Inches(11.9), Inches(3.85),
                    chart_data,
                )
                ch = chart_shape.chart
                ch.has_title = False
                ch.has_legend = len(ch_spec["series"]) > 1
                if ch.has_legend:
                    ch.legend.position = XL_LEGEND_POSITION.TOP
                    ch.legend.include_in_layout = False
                style_ooxml_chart_bw(
                    ch.part,
                    ch_spec.get("unit", ""),
                    [ser["name"] for ser in ch_spec["series"]],
                    best_cat_idx=winner_by_slide.get(idx),
                )
                add_rule(slide, 0.72, 5.56, 11.9, 0.012, RULE_RGB)
                add_tb(slide, s["body"], 0.72, 5.74, 11.9, 1.05, size=19, color=INK2_RGB)
            elif idx in (2, 3, 7, 16):
                # Clean 2-column split: text left, custom monochrome visual right
                add_tb(slide, s["body"], 0.72, 1.62, 5.65, 4.9, size=20, color=INK2_RGB)
                vmap = {
                    2: "v02_problem_diagram.png",
                    3: "v03_data_funnel.png",
                    7: "v07_uncertainty_metrics.png",
                    16: "v15_physical_coverage.png",
                }
                slide.shapes.add_picture(str(VIS_DIR / vmap[idx]), Inches(6.72), Inches(1.55), width=Inches(5.9))
            elif idx in (4, 5, 13):
                # Top full-width custom visual + clean structured text below
                vmap = {4: "v04_temporal_split.png", 5: "v05_features_models.png", 13: "v13_takeaways.png"}
                vh = {4: 2.34, 5: 2.82, 13: 2.23}[idx]
                slide.shapes.add_picture(str(VIS_DIR / vmap[idx]), Inches(0.72), Inches(1.48), width=Inches(11.9))
                add_tb(slide, s["body"], 0.72, 1.65 + vh, 11.9, 6.75 - (1.65 + vh), size=19.5, color=INK2_RGB)
            elif idx == 12:
                # Code left (inside crisp dark monochrome code box) + searchsorted visual right
                code_box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.72), Inches(1.55), Inches(6.15), Inches(2.45))
                code_box.fill.solid()
                code_box.fill.fore_color.rgb = SURF_RGB
                code_box.line.color.rgb = RULE_RGB
                code_box.line.width = Pt(1.0)
                # White accent left rail
                add_rule(slide, 0.72, 1.55, 0.05, 2.45, INK_RGB)
                add_tb(slide, s["code"], 0.96, 1.82, 5.75, 2.05, size=14.5, color=INK_RGB, font="Menlo")
                add_tb(slide, s["body"], 0.72, 4.30, 6.15, 2.2, size=18.5, color=INK2_RGB)
                slide.shapes.add_picture(str(VIS_DIR / "v12_searchsorted_diagram.png"), Inches(7.15), Inches(1.55), width=Inches(5.48))

            elif s["title"] == "Team contributions":
                for member, block in enumerate(s["body"].split("\n\n")):
                    name, responsibilities = block.split("\n", 1)
                    left = 0.72 + member * 4.06
                    add_tb(slide, name, left, 2.35, 3.75, 0.7, size=26, bold=True)
                    add_tb(slide, responsibilities, left, 3.35, 3.75, 2.0, size=20, color=INK2_RGB)

        # Minimal monochrome footer
        footer = f"{idx:02d}  |  {'Optional appendix' if s.get('appendix') else 'MSE 446 · Group 7'}"
        add_tb(slide, footer, 0.72, 7.02, 8.0, 0.3, size=12, color=MUT_RGB, font="Menlo")

        # Exact speaker notes (satisfies verify_slides.py 100%)
        notes_text = s["source"] + (f"\n\nNARRATION DRAFT\n{s['narration']}" if s.get("narration") else "")
        slide.notes_slide.notes_text_frame.text = notes_text

    primary_out = out_paths[0]
    prs.save(str(primary_out))
    for p in out_paths[1:]:
        shutil.copyfile(primary_out, p)
    print(f"Saved PPTX ({len(spec['slides'])} slides) -> {[str(p.name) for p in out_paths]}")


# ==============================================================================
# 3. BUILD MATCHING 17-PAGE CRISP VECTOR DARK-MODE B&W PDF VIA HEADLESS CHROME
# ==============================================================================
def svg_dark_chart(ch_spec: dict, best_cat_idx=None) -> str:
    w, h = 1140, 352
    cats = ch_spec["categories"]
    series = ch_spec["series"]
    unit = ch_spec.get("unit", "")
    x0, x1, y0, top = 74, w - 16, h - 50, 44
    all_vals = [v for ser in series for v in ser["values"]]
    if unit == "Percent":
        ymax = 100.0
    else:
        raw_max = max(all_vals) * 1.15
        # Pick clean step so 4 intervals give exact round integers (e.g. 10->40, 30->120, 60->240, 150->600)
        raw_step = raw_max / 4.0
        mag = 10 ** math.floor(math.log10(max(raw_step, 1)))
        for mult in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
            if mult * mag >= raw_step:
                ymax = 4.0 * mult * mag
                break
        else:
            ymax = 4.0 * 10 * mag
    Y = lambda v: y0 - (y0 - top) * v / ymax

    s = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}">']
    # Legend top right if multi-series
    if len(series) > 1:
        lx = x1
        for si in range(len(series) - 1, -1, -1):
            name = series[si]["name"]
            col = INK_HEX if si == 0 else "#666666"
            tw = len(name) * 9.2 + 24
            lx -= tw
            s.append(f'<rect x="{lx:.1f}" y="8" width="12" height="12" fill="{col}"/>')
            s.append(f'<text x="{lx + 18:.1f}" y="19" font-family="{SANS}" font-size="14.5" fill="{INK2_HEX}">{esc(name)}</text>')
            lx -= 20
    # Unit top-left
    s.append(f'<text x="{x0}" y="19" font-family="{MONO}" font-size="12.5" fill="{MUT_HEX}">{esc(unit)}</text>')

    # Horizontal gridlines (4 steps from 0)
    for k in range(5):
        tv = ymax * k / 4.0
        yy = Y(tv)
        s.append(f'<line x1="{x0}" x2="{x1}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{RULE_HEX}" stroke-width="1"/>')
        lbl = f"{tv:,.0f}" if (unit == "Count" or ymax >= 20) else f"{tv:.1f}"
        s.append(f'<text x="{x0 - 14}" y="{yy + 4.5:.1f}" text-anchor="end" font-family="{MONO}" font-size="12.5" fill="{MUT_HEX}">{lbl}</text>')

    n_cat = len(cats)
    n_ser = len(series)
    gw = (x1 - x0) / n_cat
    bw = min(gw * 0.48 / n_ser, 84)
    gap = 8 if n_ser > 1 else 0
    total_bw = n_ser * bw + (n_ser - 1) * gap

    for ci, cat in enumerate(cats):
        cx = x0 + gw * ci + gw / 2.0
        sx0 = cx - total_bw / 2.0
        for si, ser in enumerate(series):
            val = ser["values"][ci]
            bx = sx0 + si * (bw + gap)
            by = Y(val)
            bh = max(2, y0 - by)
            if n_ser == 1:
                col = INK_HEX if (best_cat_idx is None or ci == best_cat_idx) else "#3A3A3A"
                tcol = INK_HEX if (best_cat_idx is None or ci == best_cat_idx) else INK2_HEX
            else:
                col = INK_HEX if si == 0 else "#666666"
                tcol = INK_HEX if si == 0 else INK2_HEX
            s.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{col}"/>')
            vstr = f"{val:,.0f}" if unit == "Count" else f"{val:.1f}"
            s.append(f'<text x="{bx + bw/2:.1f}" y="{by - 10:.1f}" text-anchor="middle" font-family="{MONO}" font-size="15.5" font-weight="600" fill="{tcol}">{vstr}</text>')
        is_win = n_ser == 1 and ci == best_cat_idx
        s.append(f'<text x="{cx:.1f}" y="{y0 + 30}" text-anchor="middle" font-family="{SANS}" font-size="16" font-weight="{700 if is_win else 400}" fill="{INK_HEX if is_win else INK2_HEX}">{esc(cat)}</text>')
    s.append('</svg>')
    return "".join(s)


def build_slides_pdf(spec: dict, out_paths: list[Path]):
    winner_by_slide = {6: 1, 9: 0, 17: 4, 18: 0}
    pages_html = []

    def body_paras(text: str) -> str:
        blocks = [b.strip() for b in text.split("\n\n") if b.strip()]
        out = []
        for b in blocks:
            lines = "<br>".join(esc(line) for line in b.split("\n"))
            out.append(f"<p>{lines}</p>")
        return "".join(out)

    for idx, s in enumerate(spec["slides"], 1):
        speaker = s.get("speaker", "Optional appendix" if s.get("appendix") else "")
        footer = f"{idx:02d}  |  {'Optional appendix' if s.get('appendix') else 'MSE 446 · Group 7'}"

        if idx == 1:
            inner = f"""
            <div class="title-grid">
              <div class="t-left">
                <div class="eyebrow">MSE 446 · GROUP 7</div>
                <h1 class="hero-h1">{esc(s['title'])}</h1>
                <div class="hero-rule"></div>
                <div class="hero-body">{body_paras(s['body'])}</div>
              </div>
              <div class="t-right">
                <img src="file://{VIS_DIR}/v01_ontario_map.png">
              </div>
            </div>"""
        else:
            hdr = f'<div class="shdr"><h2>{esc(s["title"])}</h2><span class="spk">{esc(speaker)}</span></div>'
            if s.get("chart"):
                inner = f"""{hdr}
                <div class="chart-wrap">{svg_dark_chart(s['chart'], best_cat_idx=winner_by_slide.get(idx))}</div>
                <div class="bottom-body">{body_paras(s['body'])}</div>"""
            elif idx in (2, 3, 7, 16):
                vmap = {2: "v02_problem_diagram.png", 3: "v03_data_funnel.png", 7: "v07_uncertainty_metrics.png", 16: "v15_physical_coverage.png"}
                inner = f"""{hdr}
                <div class="split2">
                  <div class="col-txt">{body_paras(s['body'])}</div>
                  <div class="col-vis"><img src="file://{VIS_DIR}/{vmap[idx]}"></div>
                </div>"""
            elif idx in (4, 5, 13):
                vmap = {4: "v04_temporal_split.png", 5: "v05_features_models.png", 13: "v13_takeaways.png"}
                inner = f"""{hdr}
                <div class="top-vis"><img src="file://{VIS_DIR}/{vmap[idx]}"></div>
                <div class="below-body">{body_paras(s['body'])}</div>"""
            elif idx == 12:
                inner = f"""{hdr}
                <div class="split2">
                  <div class="col-txt">
                    <pre class="code-box">{esc(s['code'])}</pre>
                    <div style="margin-top:24px">{body_paras(s['body'])}</div>
                  </div>
                  <div class="col-vis"><img src="file://{VIS_DIR}/v12_searchsorted_diagram.png"></div>
                </div>"""
            else:
                inner = f"""{hdr}<div class="col-txt">{body_paras(s['body'])}</div>"""

        pages_html.append(f'<section class="slide">{inner}<div class="foot">{esc(footer)}</div></section>')

    doc = f"""<!doctype html><html><head><meta charset="utf-8"><title>Forecasting chloride in Ontario streams</title><style>
    @page {{ size: 1280px 720px; margin: 0; }}
    * {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
    html, body {{ margin: 0; padding: 0; background: {BG_HEX}; color: {INK_HEX}; font-family: {SANS}; -webkit-font-smoothing: antialiased; }}
    .slide {{ position: relative; width: 1280px; height: 720px; padding: 44px 70px 56px; background: {BG_HEX}; page-break-after: always; break-inside: avoid; page-break-inside: avoid; overflow: hidden; }}
    .slide:last-child {{ page-break-after: auto; }}

    .title-grid {{ display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 48px; height: 100%; align-items: center; }}
    .eyebrow {{ font-family: {MONO}; font-size: 13px; letter-spacing: 0.14em; color: {MUT_HEX}; margin-bottom: 18px; }}
    .hero-h1 {{ font-size: 54px; font-weight: 600; line-height: 1.06; letter-spacing: -0.03em; margin: 0 0 28px; color: {INK_HEX}; }}
    .hero-rule {{ width: 92%; height: 2px; background: {INK_HEX}; margin-bottom: 26px; }}
    .hero-body p {{ font-size: 21px; line-height: 1.5; color: {INK2_HEX}; margin: 0 0 18px; }}
    .t-right {{ display: flex; justify-content: center; align-items: center; }}
    .t-right img {{ width: 510px; height: auto; display: block; }}

    .shdr {{ display: flex; justify-content: space-between; align-items: baseline; padding-bottom: 16px; border-bottom: 1px solid {RULE_HEX}; margin-bottom: 26px; }}
    h2 {{ font-size: 36px; font-weight: 600; letter-spacing: -0.025em; margin: 0; color: {INK_HEX}; }}
    .spk {{ font-family: {MONO}; font-size: 12.5px; letter-spacing: 0.12em; text-transform: uppercase; color: {MUT_HEX}; }}

    .chart-wrap {{ margin: 4px 0 18px; }}
    .bottom-body {{ padding-top: 16px; border-top: 1px solid {RULE_HEX}; }}
    .bottom-body p {{ font-size: 21px; line-height: 1.48; color: {INK2_HEX}; margin: 0 0 8px; }}

    .split2 {{ display: grid; grid-template-columns: 1fr 1.02fr; gap: 48px; align-items: start; margin-top: 10px; }}
    .col-txt p {{ font-size: 21px; line-height: 1.52; color: {INK2_HEX}; margin: 0 0 20px; }}
    .col-vis img {{ width: 100%; height: auto; display: block; }}

    .top-vis {{ margin-bottom: 24px; }}
    .top-vis img {{ width: 100%; height: auto; display: block; }}
    .below-body p {{ font-size: 21px; line-height: 1.5; color: {INK2_HEX}; margin: 0 0 14px; }}

    .code-box {{ margin: 0; padding: 20px 22px; background: {SURF_HEX}; border: 1px solid {RULE_HEX}; border-left: 3.5px solid {INK_HEX};
      font-family: {MONO}; font-size: 13.8px; line-height: 1.65; color: {INK_HEX}; white-space: pre; }}

    .foot {{ position: absolute; left: 70px; bottom: 22px; font-family: {MONO}; font-size: 12.5px; color: {MUT_HEX}; letter-spacing: 0.04em; }}
    </style></head><body>{"".join(pages_html)}</body></html>"""

    hp = VIS_DIR / "_slides_deck.html"
    hp.write_text(doc)
    primary_pdf = out_paths[0]
    subprocess.run(
        [
            CHROME, "--headless", "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={primary_pdf}",
            str(hp),
        ],
        check=True,
        capture_output=True,
    )
    hp.unlink(missing_ok=True)
    for p in out_paths[1:]:
        shutil.copyfile(primary_pdf, p)
    print(f"Saved PDF ({len(spec['slides'])} pages) -> {[str(p.name) for p in out_paths]}")


def main():
    build_custom_visuals()
    spec_three = json.loads((RECEIPTS / "slides-three-speakers.json").read_text())
    spec_base = json.loads((RECEIPTS / "slides-content.json").read_text())

    # Update chart fill hexes in specs cleanly to pure monochrome B&W (preserving every numeric value & string!)
    for sp in (spec_three, spec_base):
        for s in sp["slides"]:
            if s.get("chart"):
                for si, ser in enumerate(s["chart"]["series"]):
                    ser["fill"] = "#FFFFFF" if si == 0 else "#666666"
    (RECEIPTS / "slides-three-speakers.json").write_text(json.dumps(spec_three, indent=2, ensure_ascii=False) + "\n")
    (RECEIPTS / "slides-content.json").write_text(json.dumps(spec_base, indent=2, ensure_ascii=False) + "\n")
    (RESULTS / "slides-content.json").write_text(json.dumps(spec_base, indent=2, ensure_ascii=False) + "\n")

    # Build final PPTX (three-speaker notes + final name) & draft copy for verify_slides.py
    build_pptx(
        spec_three,
        [
            DELIV / "chloride-slides-final.pptx",
            DELIV / "chloride-slides-three-speakers.pptx",
        ],
    )
    # Build draft copy matching docs/receipts/slides-content.json narration for test_slides.py
    build_pptx(spec_base, [DELIV / "chloride-slides-draft.pptx"])

    # Build matching crisp dark-mode pure B&W PDF
    build_slides_pdf(
        spec_three,
        [
            DELIV / "chloride-slides-final.pdf",
            DELIV / "chloride-slides-visual-preview.pdf",
        ],
    )


if __name__ == "__main__":
    main()
