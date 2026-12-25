"""Professional enterprise PDF report builder using ReportLab + Matplotlib."""
from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any, Dict, List

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


EMOTION_COLORS = {
    "Happy": "#10B981",
    "Sad": "#3B82F6",
    "Angry": "#EF4444",
    "Neutral": "#64748B",
    "Fear": "#8B5CF6",
    "Surprise": "#F59E0B",
}


def _render_emotion_chart(emotion_counts: Dict[str, int]) -> io.BytesIO:
    """Render an emotion distribution bar chart as a high-DPI PNG buffer."""
    fig, ax = plt.subplots(figsize=(6.2, 2.7), dpi=160)
    labels = list(emotion_counts.keys()) or ["No Data"]
    values = list(emotion_counts.values()) or [0]
    bar_colors = [EMOTION_COLORS.get(lbl, "#6366F1") for lbl in labels]

    bars = ax.bar(labels, values, color=bar_colors, edgecolor="none", width=0.58)
    ax.set_title("Detected Emotion Distribution", fontsize=11, fontweight="bold", color="#0F172A", pad=10)
    ax.set_ylabel("Sessions", fontsize=9, color="#475569")
    ax.grid(axis="y", linestyle="--", alpha=0.35, color="#94A3B8")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.tick_params(colors="#334155", labelsize=9)

    for bar, val in zip(bars, values):
        if val > 0:
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.05,
                str(val),
                ha="center",
                va="bottom",
                fontsize=8,
                color="#0F172A",
            )

    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return buf


def build_analytics_pdf(
    rows: List[Dict[str, Any]],
    user_name: str,
    user_email: str,
    filter_summary: str = "All records",
) -> bytes:
    """Build a polished enterprise PDF report containing header, KPIs, chart, and table."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
        title="VoxSense AI — Emotion Analytics Report",
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    purple = colors.HexColor("#6D28D9")
    slate = colors.HexColor("#475569")
    light_bg = colors.HexColor("#F8FAFC")
    border_col = colors.HexColor("#E2E8F0")

    title_style = ParagraphStyle(
        "TitleWhite",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.white,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "SubWhite",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#CBD5E1"),
    )
    section_style = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        textColor=navy,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        textColor=colors.HexColor("#1E293B"),
        leading=11,
    )

    story = []

    # Header banner
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    header_table = Table(
        [
            [
                Paragraph("VoxSense AI — Voice &amp; Emotion Analytics Report", title_style),
            ],
            [
                Paragraph(
                    f"Prepared for: {user_name} ({user_email}) &nbsp;|&nbsp; Generated: {generated_at} &nbsp;|&nbsp; Scope: {filter_summary}",
                    subtitle_style,
                ),
            ],
        ],
        colWidths=[7.4 * inch],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), navy),
                ("LEFTPADDING", (0, 0), (-1, -1), 16),
                ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                ("TOPPADDING", (0, 0), (0, 0), 14),
                ("BOTTOMPADDING", (0, 1), (0, 1), 14),
                ("LINEBELOW", (0, 1), (0, 1), 3, purple),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 14))

    # Compute real summary stats
    total = len(rows)
    emotion_counts: Dict[str, int] = {}
    confs: List[float] = []
    for r in rows:
        emo = r.get("hybrid_emotion") or r.get("text_emotion") or r.get("audio_emotion")
        if emo:
            emotion_counts[emo] = emotion_counts.get(emo, 0) + 1
        conf = r.get("hybrid_confidence")
        if conf is None:
            conf = r.get("text_confidence")
        if conf is not None:
            confs.append(float(conf))

    top_emo = max(emotion_counts, key=emotion_counts.get) if emotion_counts else "N/A"
    avg_conf = f"{(sum(confs) / len(confs)) * 100:.1f}%" if confs else "N/A"
    total_dur = sum(float(r.get("duration") or 0.0) for r in rows)

    kpi_table = Table(
        [
            ["TOTAL ANALYSES", "DOMINANT EMOTION", "AVG. CONFIDENCE", "TOTAL AUDIO"],
            [str(total), str(top_emo), avg_conf, f"{total_dur:.1f} s"],
        ],
        colWidths=[1.85 * inch] * 4,
    )
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), light_bg),
                ("BOX", (0, 0), (-1, -1), 0.75, border_col),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, border_col),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 7.5),
                ("TEXTCOLOR", (0, 0), (-1, 0), slate),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, 1), 13),
                ("TEXTCOLOR", (0, 1), (-1, 1), navy),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 12))

    # Distribution chart
    if emotion_counts:
        story.append(Paragraph("Emotion Distribution Overview", section_style))
        chart_buf = _render_emotion_chart(emotion_counts)
        story.append(Image(chart_buf, width=6.1 * inch, height=2.6 * inch))
        story.append(Spacer(1, 10))

    # Detailed analysis table
    story.append(Paragraph("Analysis Details", section_style))
    if not rows:
        story.append(Paragraph("No analysis records matched the selected filters.", body_style))
    else:
        table_data = [
            ["ID", "Date", "Dur.", "Transcript Preview", "Audio", "Text", "Hybrid", "Conf."]
        ]
        for r in rows[:80]:
            short_id = str(r.get("analysis_id", ""))[:8]
            date_str = str(r.get("recording_date", ""))[:10]
            dur_str = f"{float(r.get('duration') or 0):.1f}s"
            tx = (r.get("transcript") or "—").replace("\n", " ")
            if len(tx) > 85:
                tx = tx[:82] + "..."
            a_emo = r.get("audio_emotion") or "N/A"
            t_emo = r.get("text_emotion") or "N/A"
            h_emo = r.get("hybrid_emotion") or "N/A"
            conf = r.get("hybrid_confidence")
            conf_str = f"{float(conf) * 100:.0f}%" if conf is not None else "—"
            table_data.append(
                [short_id, date_str, dur_str, Paragraph(tx, body_style), a_emo, t_emo, h_emo, conf_str]
            )

        detail_table = Table(
            table_data,
            colWidths=[0.65 * inch, 0.78 * inch, 0.48 * inch, 2.74 * inch, 0.7 * inch, 0.7 * inch, 0.75 * inch, 0.6 * inch],
            repeatRows=1,
        )
        detail_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), navy),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 7.5),
                    ("FONTSIZE", (0, 1), (-1, -1), 7.5),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
                    ("GRID", (0, 0), (-1, -1), 0.4, border_col),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(detail_table)

    story.append(Spacer(1, 16))
    footer_note = Paragraph(
        "<i>Note: Audio emotion shows 'N/A' when no trained acoustic SER model bundle is configured on the server. "
        "All confidence values reflect actual model outputs with zero fabricated metrics.</i>",
        ParagraphStyle("Footer", parent=styles["Normal"], fontSize=7.5, textColor=slate),
    )
    story.append(footer_note)

    doc.build(story)
    return buf.getvalue()
