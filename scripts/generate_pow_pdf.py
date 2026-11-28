"""Generate the Proof of Work PDF for NESFIC-D-07 using live GeoErosionModel outputs."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.rusle_engine import GeoErosionModel

OUT_DIR = ROOT / "outputs"
OUT_DIR.mkdir(exist_ok=True)
PDF_PATH = ROOT / "Proof_of_Work_NESFIC_D07.pdf"
ARTIFACT_PDF = Path("/Users/kalyan/.gemini/antigravity/brain/9e42803f-c455-4322-a4c9-6cdfc32a8934/Proof_of_Work_NESFIC_D07.pdf")

TIER_COLORS = {
    "Very High": "#b91c1c",
    "High": "#d95d16",
    "Moderate": "#d99b08",
    "Low": "#2e8b57",
    "Negligible": "#0e7490",
}


def build_charts(model: GeoErosionModel) -> tuple[Path, Path]:
    watersheds = model.get_all_watersheds("2026-Q3")

    # Chart 1: Spatial Map of Monitored Assam Micro-Watersheds
    map_img = OUT_DIR / "assam_risk_map.png"
    fig, ax = plt.subplots(figsize=(8.2, 4.4), dpi=180)
    for ws in watersheds:
        xs = [pt[1] for pt in ws["polygon"]]
        ys = [pt[0] for pt in ws["polygon"]]
        c = TIER_COLORS[ws["risk_tier"]]
        ax.fill(xs, ys, color=c, alpha=0.55, edgecolor=c, linewidth=1.2)
        if ws["is_pilot"]:
            ax.scatter(ws["lon"], ws["lat"], color="#111827", s=16, zorder=5)
            ax.annotate(ws["id"], (ws["lon"] + 0.05, ws["lat"] + 0.03), fontsize=6.5, fontweight="bold")

    for tier, c in TIER_COLORS.items():
        ax.scatter([], [], color=c, label=tier, s=60)
    ax.legend(title="Risk Tier", loc="lower right", fontsize=7.5, title_fontsize=8)
    ax.set_title("GeoErosion AI — Assam Micro-Watershed Risk Layer (2026 Q3 Monsoon Peak)", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Longitude (°E)")
    ax.set_ylabel("Latitude (°N)")
    ax.grid(True, linestyle="--", alpha=0.35)
    fig.tight_layout()
    fig.savefig(map_img)
    plt.close(fig)

    # Chart 2: Top 10 Priority Watersheds & Pilot Temporal Trajectory
    traj_img = OUT_DIR / "temporal_trajectory.png"
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.6, 3.6), dpi=180)

    top10 = watersheds[:10]
    names = [w["id"] for w in reversed(top10)]
    losses = [w["soil_loss_t_ha_yr"] for w in reversed(top10)]
    bar_colors = [TIER_COLORS[w["risk_tier"]] for w in reversed(top10)]
    ax1.barh(names, losses, color=bar_colors)
    ax1.set_title("Top 10 Priority Watersheds (t/ha/yr)", fontsize=9.5, fontweight="bold")
    ax1.set_xlabel("Estimated Soil Loss (t/ha/yr)", fontsize=8)
    ax1.tick_params(labelsize=7.5)

    pilot_ids = ["WS-KBA-01", "WS-KMR-01", "WS-GLP-01", "WS-KMR-04"]
    for pid in pilot_ids:
        ts = model.get_watershed_timeseries(pid)["timeseries"]
        ax2.plot([t["epoch"] for t in ts], [t["soil_loss_t_ha_yr"] for t in ts], marker="o", label=pid, linewidth=1.8)
    ax2.set_title("Seasonal Soil Loss Trajectory (Pilot Sites)", fontsize=9.5, fontweight="bold")
    ax2.set_ylabel("Soil Loss (t/ha/yr)", fontsize=8)
    ax2.legend(fontsize=7)
    ax2.tick_params(labelsize=7.5)
    ax2.grid(True, linestyle="--", alpha=0.35)

    fig.tight_layout()
    fig.savefig(traj_img)
    plt.close(fig)
    return map_img, traj_img


def generate_pdf() -> None:
    model = GeoErosionModel()
    map_img, traj_img = build_charts(model)
    watersheds = model.get_all_watersheds("2026-Q3")
    m = model.validation_metrics

    doc = SimpleDocTemplate(str(PDF_PATH), pagesize=A4, rightMargin=1.6 * cm, leftMargin=1.6 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Heading1"], fontSize=16, textColor=colors.HexColor("#0d2b24"), spaceAfter=6)
    h2_style = ParagraphStyle("H2Custom", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#0f5c4d"), spaceBefore=10, spaceAfter=4)
    body_style = ParagraphStyle("BodyCustom", parent=styles["BodyText"], fontSize=9.2, leading=13)

    story = [
        Paragraph("NESFIC-D-07: Proof of Work &amp; Working Prototype Evidence", title_style),
        Paragraph("<b>GeoErosion AI</b> — Soil Erosion Risk Mapping &amp; Monitoring Platform | Challenge Owner: Soil Conservation Department, Government of Assam", body_style),
        Spacer(1, 8),
        Paragraph("1. Working Prototype Summary", h2_style),
        Paragraph(
            "A full-stack prototype has been built and verified locally using FastAPI, scikit-learn Gradient Boosting, and an interactive Leaflet/Chart.js GIS Web Dashboard + Offline-First Mobile Field Companion. "
            "It computes Modified RUSLE factors (R, K, LS, C from Sentinel-2 NDVI, P) across 24 Assam micro-watersheds (including 12 pilot watersheds in Kamrup Rural, Goalpara, and Karbi Anglong) over 4 seasonal epochs, "
            "exports OGC-compliant GeoJSON/CSV layers, and closes the ground-truth feedback loop via field verification syncing.",
            body_style,
        ),
        Spacer(1, 6),
        Image(str(map_img), width=17.2 * cm, height=9.2 * cm),
        Spacer(1, 6),
        Paragraph("2. Model Validation &amp; Prioritisation Results", h2_style),
        Paragraph(
            f"5-fold stratified cross-validation on {m['training_samples']} Assam-calibrated reference records achieved <b>{m['overall_accuracy']}% Overall Accuracy</b>, "
            f"<b>Cohen's Kappa = {m['kappa_coefficient']}</b>, <b>Macro F1 = {m['macro_f1']}</b>, and <b>High-Risk Recall = {m['high_risk_recall']}%</b> ({m['model_version']}).",
            body_style,
        ),
        Spacer(1, 4),
        Image(str(traj_img), width=17.5 * cm, height=7.3 * cm),
        Spacer(1, 8),
        Paragraph("3. Top 8 Prioritised Micro-Watersheds (2026 Q3 Monsoon Peak)", h2_style),
    ]

    table_data = [["Rank", "ID", "Micro-Watershed", "District", "Loss (t/ha/yr)", "NDVI", "Risk Tier", "Trend"]]
    for w in watersheds[:8]:
        table_data.append([
            f"#{w['priority_rank']}", w["id"], w["name"], w["district"],
            str(w["soil_loss_t_ha_yr"]), str(w["ndvi"]), w["risk_tier"], w["bfast_trend"]
        ])

    tbl = Table(table_data, colWidths=[1.1 * cm, 2.1 * cm, 4.4 * cm, 2.5 * cm, 2.1 * cm, 1.3 * cm, 2.0 * cm, 1.9 * cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d2b24")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 8))
    story.append(Paragraph("4. User Journey, Offline Field Sync &amp; Compliance Verification", h2_style))
    story.append(Paragraph(
        "• <b>Planner Workflow:</b> Interactive district drill-down, RUSLE factor breakdown, GeoJSON/CSV priority export, and 1-click field task assignment.<br/>"
        "• <b>Field Officer Workflow:</b> Offline-first observation capture (GPS, rill/gully/sheet tags, severity, photo) queued locally and synced to recalibrate the ML model.<br/>"
        "• <b>Compliance:</b> DPDPA 2023 aligned (no PII), human-review advisory disclaimer, OGC GeoJSON export, and immutable SQLite audit logging.",
        body_style,
    ))

    doc.build(story)
    shutil.copy2(PDF_PATH, ARTIFACT_PDF)
    size_kb = round(PDF_PATH.stat().st_size / 1024, 1)
    print(f"Generated {PDF_PATH} ({size_kb} KB) and copied to {ARTIFACT_PDF}")


if __name__ == "__main__":
    generate_pdf()
