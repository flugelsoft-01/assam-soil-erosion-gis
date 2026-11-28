"""Generate a visually enriched Proposal PDF (Proposal_NESFIC_D07.pdf) from NESFIC-D-07-Proposal.md."""

from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "outputs"
MD_PATH = Path("/Users/kalyan/.gemini/antigravity/brain/9e42803f-c455-4322-a4c9-6cdfc32a8934/NESFIC-D-07-Proposal.md")
PDF_PATH = ROOT / "Proposal_NESFIC_D07.pdf"
ARTIFACT_PDF = Path("/Users/kalyan/.gemini/antigravity/brain/9e42803f-c455-4322-a4c9-6cdfc32a8934/Proposal_NESFIC_D07.pdf")

SECTION_IMAGES: dict[str, tuple[Path, str]] = {
    "2. Proposed Solution & Key Features": (
        OUT_DIR / "workflow_comparison.png",
        "Figure 1: Operational Transformation — Current Manual Workflow vs. GeoErosion AI Closed-Loop System",
    ),
    "4. Technology & Solution Architecture": (
        OUT_DIR / "live_dashboard.png",
        "Figure 2: Live GeoErosion AI GIS Dashboard Deployed at https://assam-soil-erosion-gis.pages.dev/",
    ),
    "5. Development Methodology & Intermediate Steps": (
        OUT_DIR / "architecture_diagram.png",
        "Figure 3: End-to-End 4-Layer Solution Architecture (Data Ingestion, RUSLE+ML, Edge API, User Interfaces)",
    ),
    "7. Data & Information Requirements": (
        OUT_DIR / "gantt_timeline.png",
        "Figure 4: 9-Month (36-Week) Indicative Development & Pilot Validation Roadmap",
    ),
}


def md_inline_to_rl(text: str) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
    escaped = re.sub(r"\*(.+?)\*", r"<i>\1</i>", escaped)
    escaped = re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", escaped)
    return escaped


def scaled_image(path: Path, max_w_cm: float = 17.2) -> Image:
    with PILImage.open(path) as im:
        w, h = im.size
    aspect = h / float(w)
    width = max_w_cm * cm
    height = width * aspect
    if height > 10.5 * cm:
        height = 10.5 * cm
        width = height / aspect
    return Image(str(path), width=width, height=height)


def build_proposal_pdf() -> None:
    raw = MD_PATH.read_text(encoding="utf-8")
    lines = raw.splitlines()

    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=A4,
        rightMargin=1.6 * cm,
        leftMargin=1.6 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    h1_style = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=15.5, textColor=colors.HexColor("#0d2b24"), spaceAfter=4)
    h2_style = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=12.2, textColor=colors.HexColor("#0f5c4d"), spaceBefore=10, spaceAfter=4)
    h3_style = ParagraphStyle("H3", parent=styles["Heading3"], fontSize=10.0, textColor=colors.HexColor("#1e293b"), spaceBefore=6, spaceAfter=2)
    body_style = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=8.9, leading=12.5, spaceAfter=4)
    bullet_style = ParagraphStyle("Bullet", parent=body_style, leftIndent=12, bulletIndent=4, spaceAfter=2.5)
    caption_style = ParagraphStyle("Cap", parent=body_style, fontSize=7.8, textColor=colors.HexColor("#475569"), alignment=1, spaceAfter=8)
    code_style = ParagraphStyle("Code", parent=styles["Code"], fontName="Courier", fontSize=7.0, leading=9.0, backColor=colors.HexColor("#f1f5f9"))

    story = [
        Paragraph(
            "<b>Lead Applicant:</b> Kalyanjit Hatibaruah &nbsp;|&nbsp; <b>Organization:</b> Flugelsoft Labs &nbsp;|&nbsp; "
            "<b>Live Prototype:</b> https://assam-soil-erosion-gis.pages.dev/",
            ParagraphStyle("MetaBanner", parent=body_style, fontSize=8.2, textColor=colors.HexColor("#0f5c4d"), spaceAfter=6),
        )
    ]

    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped or stripped == "---":
            i += 1
            continue

        if stripped.startswith("```"):
            i += 1
            code_lines = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            story.append(Preformatted("\n".join(code_lines), code_style))
            story.append(Spacer(1, 5))
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and lines[i + 1].strip().startswith("|"):
            tbl_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i].strip())
                i += 1
            rows = []
            for idx, tl in enumerate(tbl_lines):
                if idx == 1 and set(tl.replace("|", "").replace("-", "").replace(":", "").strip()) == set():
                    continue
                cells = [Paragraph(md_inline_to_rl(c.strip()), ParagraphStyle("Cell", parent=body_style, fontSize=7.7, leading=10.0)) for c in tl.strip("|").split("|")]
                rows.append(cells)
            if rows:
                ncols = max(len(r) for r in rows)
                col_w = (17.6 * cm) / ncols
                tbl = Table(rows, colWidths=[col_w] * ncols, repeatRows=1)
                tbl.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d2b24")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]))
                story.append(tbl)
                story.append(Spacer(1, 6))
            continue

        if stripped.startswith("# "):
            story.append(Paragraph(md_inline_to_rl(stripped[2:]), h1_style))
        elif stripped.startswith("## "):
            heading_text = stripped[3:]
            if heading_text in SECTION_IMAGES:
                img_path, caption = SECTION_IMAGES[heading_text]
                if img_path.exists():
                    story.append(Spacer(1, 4))
                    story.append(scaled_image(img_path))
                    story.append(Paragraph(caption, caption_style))
            story.append(Paragraph(md_inline_to_rl(heading_text), h2_style))
        elif stripped.startswith("### "):
            story.append(Paragraph(md_inline_to_rl(stripped[4:]), h3_style))
        elif stripped.startswith("- ") or stripped.startswith("* "):
            story.append(Paragraph(f"• {md_inline_to_rl(stripped[2:])}", bullet_style))
        elif re.match(r"^\d+\.\s+", stripped):
            story.append(Paragraph(md_inline_to_rl(stripped), bullet_style))
        else:
            story.append(Paragraph(md_inline_to_rl(stripped), body_style))

        i += 1

    doc.build(story)
    shutil.copy2(PDF_PATH, ARTIFACT_PDF)
    size_kb = round(PDF_PATH.stat().st_size / 1024, 1)
    print(f"Generated {PDF_PATH} ({size_kb} KB) and copied to {ARTIFACT_PDF}")


if __name__ == "__main__":
    build_proposal_pdf()
