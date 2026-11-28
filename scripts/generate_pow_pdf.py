"""Generate the visually enriched Proof of Work PDF for NESFIC-D-07."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from PIL import Image as PILImage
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


def scaled_image(path: Path, max_w_cm: float = 17.2, max_h_cm: float = 9.5) -> Image:
    with PILImage.open(path) as im:
        w, h = im.size
    aspect = h / float(w)
    width = max_w_cm * cm
    height = width * aspect
    if height > max_h_cm * cm:
        height = max_h_cm * cm
        width = height / aspect
    return Image(str(path), width=width, height=height)


def generate_pdf() -> None:
    model = GeoErosionModel()
    watersheds = model.get_all_watersheds("2026-Q3")
    m = model.validation_metrics

    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=A4,
        rightMargin=1.6 * cm,
        leftMargin=1.6 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Heading1"], fontSize=15.5, textColor=colors.HexColor("#0d2b24"), spaceAfter=4)
    h2_style = ParagraphStyle("H2Custom", parent=styles["Heading2"], fontSize=11.8, textColor=colors.HexColor("#0f5c4d"), spaceBefore=8, spaceAfter=4)
    body_style = ParagraphStyle("BodyCustom", parent=styles["BodyText"], fontSize=8.9, leading=12.6, spaceAfter=4)
    cap_style = ParagraphStyle("CapCustom", parent=body_style, fontSize=7.7, textColor=colors.HexColor("#475569"), alignment=1, spaceAfter=6)

    story = [
        Paragraph("NESFIC-D-07: Proof of Work &amp; Live Prototype Evidence", title_style),
        Paragraph(
            "<b>GeoErosion AI</b> — Soil Erosion Risk Mapping &amp; Monitoring Platform | "
            "<b>Lead Applicant:</b> Kalyanjit Hatibaruah (Flugelsoft Labs) | "
            "<b>Live URL:</b> https://assam-soil-erosion-gis.pages.dev/",
            body_style,
        ),
        Spacer(1, 6),
        Paragraph("1. Live Deployed Application (Cloudflare Pages + Edge Workers)", h2_style),
        Paragraph(
            "The full-stack prototype is live at <b>https://assam-soil-erosion-gis.pages.dev/</b>. "
            "It computes Modified RUSLE factors (R, K, LS, C from Sentinel-2 NDVI, P) across 24 Assam micro-watersheds (12 in pilot districts Kamrup Rural, Goalpara, and Karbi Anglong) "
            "over 4 seasonal epochs, exports OGC-compliant GeoJSON/CSV layers, and persists field verification tasks, observations, and offline sync queues in browser localStorage.",
            body_style,
        ),
        scaled_image(OUT_DIR / "live_dashboard.png", max_w_cm=17.4, max_h_cm=9.4),
        Paragraph("Figure 1: Live GIS Risk Dashboard showing Assam sub-watershed risk map, KPI cards, and Priority Ranking.", cap_style),

        scaled_image(OUT_DIR / "live_detail.png", max_w_cm=17.4, max_h_cm=9.4),
        Paragraph("Figure 2: Watershed Drill-Down (WS-KBA-01 Diphu-Lumding Hill Slope) with RUSLE factor breakdown &amp; 4-epoch trajectory.", cap_style),

        scaled_image(OUT_DIR / "live_field_app.png", max_w_cm=17.4, max_h_cm=9.0),
        Paragraph("Figure 3: Offline-First Mobile Field Companion with GPS auto-fill, erosion feature tagging, and localStorage sync.", cap_style),

        Paragraph("2. Spatial Risk Layer &amp; RUSLE Factor Breakdown", h2_style),
        scaled_image(OUT_DIR / "assam_risk_map.png", max_w_cm=17.2, max_h_cm=8.8),
        Paragraph("Figure 4: Spatial Risk Classification across 24 Monitored Assam Micro-Watersheds (2026 Q3 Monsoon Peak).", cap_style),

        scaled_image(OUT_DIR / "rusle_factors_panel.png", max_w_cm=17.2, max_h_cm=8.8),
        Paragraph("Figure 5: 4-Panel RUSLE Factor Breakdown (R, LS, Sentinel-2 NDVI, and Soil Loss A) across Pilot Sites.", cap_style),

        Paragraph("3. Model Validation &amp; Prioritisation Metrics", h2_style),
        Paragraph(
            f"5-fold stratified cross-validation on {m['training_samples']} Assam-calibrated reference records achieved "
            f"<b>{m['overall_accuracy']}% Overall Accuracy</b>, <b>Cohen's Kappa = {m['kappa_coefficient']}</b>, "
            f"<b>Macro F1 = {m['macro_f1']}</b>, and <b>High-Risk Recall = {m['high_risk_recall']}%</b> ({m['model_version']}).",
            body_style,
        ),
        scaled_image(OUT_DIR / "confusion_matrix.png", max_w_cm=12.0, max_h_cm=8.0),
        Paragraph("Figure 6: 5-Fold Cross-Validation Confusion Matrix across all 5 Risk Tiers.", cap_style),

        scaled_image(OUT_DIR / "temporal_trajectory.png", max_w_cm=17.4, max_h_cm=7.2),
        Paragraph("Figure 7: Top-10 Priority Watersheds &amp; Seasonal Soil Loss Trajectory.", cap_style),

        Paragraph("4. Top 8 Prioritised Micro-Watersheds (2026 Q3 Monsoon Peak)", h2_style),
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
    story.append(Paragraph(
        "<b>Disclaimer &amp; Governance:</b> GeoErosion AI outputs are advisory spatial risk estimates; human officer verification is required before conservation work order issuance. "
        "© 2026 Flugelsoft Labs. All rights reserved.",
        body_style,
    ))

    doc.build(story)
    shutil.copy2(PDF_PATH, ARTIFACT_PDF)
    size_kb = round(PDF_PATH.stat().st_size / 1024, 1)
    print(f"Generated {PDF_PATH} ({size_kb} KB) and copied to {ARTIFACT_PDF}")


if __name__ == "__main__":
    generate_pdf()
