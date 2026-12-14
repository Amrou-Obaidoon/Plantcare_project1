"""PDF diagnosis report generation (FR6, UC06)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import config

GREEN = colors.HexColor("#1F5130")
LIGHT_GREEN = colors.HexColor("#E8F0E6")


def _resolve(path_value: str | None) -> Path | None:
    if not path_value:
        return None
    path = Path(path_value)
    return path if path.is_absolute() else config.BASE_DIR / path


def _styles():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Title"],
            fontSize=17,
            leading=21,
            textColor=GREEN,
            spaceAfter=2 * mm,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Subtitle",
            parent=styles["Normal"],
            fontSize=9,
            leading=12,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#5A6B5E"),
            spaceAfter=4 * mm,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionHead",
            parent=styles["Heading2"],
            fontSize=11.5,
            leading=14,
            textColor=GREEN,
            spaceBefore=3 * mm,
            spaceAfter=1.5 * mm,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Body",
            parent=styles["Normal"],
            fontSize=9.2,
            leading=13,
            spaceAfter=2 * mm,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Small",
            parent=styles["Normal"],
            fontSize=7.6,
            leading=10,
            textColor=colors.HexColor("#6B7A6E"),
        )
    )
    return styles


def _scaled_image(path: Path, max_width: float, max_height: float):
    with PILImage.open(path) as image:
        width, height = image.size
    ratio = min(max_width / width, max_height / height)
    return Image(str(path), width=width * ratio, height=height * ratio)


def generate_report(bundle: dict, output_path: Path) -> Path:
    """Render one diagnosis session to a PDF and return its path."""
    session = bundle["session"]
    image_row = bundle["image"]
    result = bundle["result"]
    disease = bundle["disease"]
    treatments = bundle["treatments"]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = _styles()
    document = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        title=f"PlantCare Diagnosis Report #{session['SessionID']}",
        author="AI-Based PlantCare Diagnosis System",
    )

    story = [
        Paragraph("AI-Based PlantCare Diagnosis System", styles["ReportTitle"]),
        Paragraph(
            "Diagnosis Report &middot; Department of Computer Science, Dhofar University &middot; CMPS 449",
            styles["Subtitle"],
        ),
    ]

    generated = datetime.now().strftime("%d %B %Y, %H:%M")
    meta_rows = [
        ["Report ID", f"PCR-{session['SessionID']:05d}", "Diagnosis session", str(session["SessionID"])],
        ["Session date", str(session["SessionDate"]).replace("T", " "), "Report generated", generated],
        ["Image file", image_row["FileName"] if image_row else "n/a", "Format", image_row["FileFormat"] if image_row else "n/a"],
        ["Classification engine", str(result["Engine"]), "Confidence threshold", f"{config.CONFIDENCE_THRESHOLD * 100:.0f}%"],
    ]
    meta_table = Table(meta_rows, colWidths=[30 * mm, 55 * mm, 30 * mm, 55 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#5A6B5E")),
                ("TEXTCOLOR", (2, 0), (2, -1), colors.HexColor("#5A6B5E")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("LINEBELOW", (0, 0), (-1, -2), 0.3, colors.HexColor("#DCE5DC")),
            ]
        )
    )
    story += [meta_table, Spacer(1, 4 * mm)]

    story.append(Paragraph("Uploaded specimen", styles["SectionHead"]))
    image_path = _resolve(image_row["PreprocessedPath"] or session["ImagePath"])
    if image_path and image_path.is_file():
        story.append(_scaled_image(image_path, 70 * mm, 70 * mm))
    else:
        story.append(
            Paragraph(
                "<i>The uploaded image has passed the local retention window and is no "
                "longer stored on the server.</i>",
                styles["Body"],
            )
        )

    story.append(Paragraph("Diagnosis result", styles["SectionHead"]))
    verdict_rows = [
        ["Detected condition", disease["DiseaseName"] if disease else "Unknown"],
        ["Category", disease["DiseaseType"] if disease else "n/a"],
        ["Severity", disease["Severity"] if disease else "n/a"],
        ["Confidence score", f"{float(result['ConfidenceScore']) * 100:.2f}%"],
        ["Processing time", f"{result['ProcessingMs'] or 0} ms"],
    ]
    verdict = Table(verdict_rows, colWidths=[50 * mm, 110 * mm])
    verdict.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_GREEN),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 0), (0, -1), GREEN),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD8C9")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story += [verdict, Spacer(1, 2 * mm)]

    if disease:
        story.append(Paragraph(disease["Description"], styles["Body"]))
    if float(result["ConfidenceScore"]) < config.CONFIDENCE_THRESHOLD:
        story.append(
            Paragraph(
                "<b>Low-confidence result.</b> The model returned a score below the "
                f"{config.CONFIDENCE_THRESHOLD * 100:.0f}% threshold. Re-photograph the "
                "plant in bright, diffuse light against a plain background and submit "
                "again before acting on this diagnosis.",
                styles["Body"],
            )
        )

    story.append(Paragraph("Treatment recommendations", styles["SectionHead"]))
    if treatments:
        for treatment in treatments:
            story.append(
                Paragraph(
                    f"<b>{treatment['TreatmentType']} control.</b> {treatment['Instructions']}",
                    styles["Body"],
                )
            )
            story.append(
                Paragraph(
                    f"<i>Prevention:</i> {treatment['PreventionAdvice']}",
                    styles["Body"],
                )
            )
    else:
        story.append(
            Paragraph(
                "No treatment entry is available for this condition. Isolate the plant, "
                "remove severely affected foliage and consult a horticulturist.",
                styles["Body"],
            )
        )

    story += [
        Spacer(1, 6 * mm),
        Paragraph(
            "This report is generated automatically for educational purposes as part of "
            "CMPS 449 Final Year Project I. It is not a substitute for professional "
            "agronomic advice. Chemical products must be applied strictly according to "
            "their label instructions.",
            styles["Small"],
        ),
    ]

    document.build(story)
    return output_path
