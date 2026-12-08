"""Structured medical report (patient view + professional view) and PDF rendering."""
from __future__ import annotations

import hashlib
import io
import json
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

STATUS_LABELS = {
    "draft": {"en": "AI-generated draft — not reviewed by a clinician", "fr": "Brouillon généré par IA — non relu par un clinicien"},
    "shared": {"en": "Shared with a clinician — awaiting review", "fr": "Partagé avec un clinicien — en attente de relecture"},
    "approved": {"en": "Reviewed and approved by a clinician", "fr": "Relu et approuvé par un clinicien"},
    "rejected": {"en": "Rejected by the reviewing clinician", "fr": "Rejeté par le clinicien relecteur"},
    "changes_requested": {"en": "Clinician requested corrections", "fr": "Le clinicien a demandé des corrections"},
}

_T = {
    "title": {"en": "Consultation summary", "fr": "Résumé de consultation"},
    "patient_view": {"en": "For you", "fr": "Pour vous"},
    "pro_view": {"en": "For the clinician", "fr": "Pour le professionnel de santé"},
    "cc": {"en": "Main concern", "fr": "Motif principal"},
    "triage": {"en": "Safety triage (rule-based)", "fr": "Triage de sécurité (règles)"},
    "findings": {"en": "Reported symptoms", "fr": "Symptômes déclarés"},
    "negatives": {"en": "Pertinent negatives", "fr": "Signes négatifs pertinents"},
    "details": {"en": "History of present complaint", "fr": "Histoire de la plainte"},
    "hyp": {"en": "AI hypotheses (not diagnoses)", "fr": "Hypothèses IA (pas des diagnostics)"},
    "next": {"en": "Recommended next steps", "fr": "Prochaines étapes recommandées"},
    "sources": {"en": "General information sources", "fr": "Sources d'information générale"},
    "status": {"en": "Validation status", "fr": "Statut de validation"},
    "integrity": {"en": "Integrity (SHA-256)", "fr": "Intégrité (SHA-256)"},
    "generated": {"en": "Generated", "fr": "Généré le"},
    "patient": {"en": "Patient", "fr": "Patient"},
    "review": {"en": "Clinical review", "fr": "Relecture clinique"},
    "none": {"en": "None recorded", "fr": "Aucun"},
    "source_col": {"en": "Source", "fr": "Source"},
}


def build_report_content(*, consultation, profile, assessment: dict, transcript_excerpt: list[dict]) -> dict:
    lang = assessment["language"]
    patient_lang = lang
    return {
        "schema": "medverse.report.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "language": patient_lang,
        "consultation_id": consultation.id,
        "persona": consultation.persona_id,
        "patient": {
            "display_name": profile.display_name,
            "birth_year": profile.birth_year,
            "sex": profile.sex,
        },
        "assessment": assessment,
        "patient_summary": _patient_summary(assessment),
        "professional_summary": _professional_summary(assessment),
        "transcript_excerpt": transcript_excerpt[-30:],
        "ai_generated": True,
    }


def _patient_summary(a: dict) -> str:
    lang = a["language"]
    cc = a["chief_complaint"].get("label") or a["chief_complaint"].get("patient_words") or "—"
    found = ", ".join(f["label"] for f in a["reported_findings"]) or "—"
    intro = {
        "en": f"You described: {cc}. Symptoms noted: {found}.",
        "fr": f"Vous avez décrit : {cc}. Symptômes notés : {found}.",
        "ar": f"وصفتَ: {cc}. الأعراض المسجلة: {found}.",
    }[lang if lang in ("en", "fr", "ar") else "en"]
    return f"{intro} {a['triage']['headline']} {' '.join(a['next_steps'])}"


def _professional_summary(a: dict) -> dict:
    """Clinician register: always English + structured (international handoff)."""
    det = {d["id"]: d["value"] for d in a["details"]}
    return {
        "cc": a["chief_complaint"].get("concept"),
        "hpi": {k: det.get(k) for k in ("duration", "onset", "severity", "frequency", "locations", "aggravating", "relieving", "temperature_c")},
        "positives": [f["id"] for f in a["reported_findings"]],
        "negatives": [f["id"] for f in a["pertinent_negatives"]],
        "unknown": [f["id"] for f in a["unknown"]],
        "pmh": det.get("history"),
        "meds": det.get("medications"),
        "allergies": det.get("allergies"),
        "triage_level": a["triage"]["level"],
        "rules": [d["rule_id"] for d in a["triage"]["drivers"]],
        "protocol_version": a["triage"]["protocol_version"],
        "protocol_clinically_reviewed": a["triage"]["clinically_reviewed"],
        "model_hypotheses": [h["label"] for h in a.get("hypotheses", [])],
    }


def integrity_hash(content: dict) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


# ───────────────────────────── PDF ─────────────────────────────
NAVY = colors.HexColor("#0E1A2B")
INK = colors.HexColor("#1B2433")
MUTED = colors.HexColor("#6B7280")
RULE = colors.HexColor("#D9D3C7")
LEVEL_COLORS = {"emergency": "#B42318", "urgent": "#B54708", "soon": "#2E6F95", "routine": "#2F6F5E"}


def render_pdf(report, reviews: list | None = None) -> bytes:
    """Renders Latin-script content (EN/FR). Arabic reports are printed from the web view,
    which shapes Arabic text correctly; the PDF then uses the English clinician register."""
    content = report.content
    a = content["assessment"]
    lang = content.get("language", "en")
    pdf_lang = lang if lang in ("en", "fr") else "en"
    t = lambda k: _T[k][pdf_lang]  # noqa: E731

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title="MEDVERSE AI report", author="MEDVERSE AI (AI-generated)")
    h1 = ParagraphStyle("h1", fontName="Times-Bold", fontSize=22, leading=26, textColor=NAVY, spaceAfter=4)
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=MUTED, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("b", fontName="Helvetica", fontSize=10, leading=14, textColor=INK, alignment=TA_LEFT)
    small = ParagraphStyle("s", parent=body, fontSize=8, leading=11, textColor=MUTED)
    level = a["triage"]["level"]
    level_style = ParagraphStyle("lv", parent=body, fontName="Helvetica-Bold", textColor=colors.HexColor(LEVEL_COLORS[level]))

    def esc(s) -> str:
        return (str(s) if s is not None else "—").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    status_text = STATUS_LABELS.get(report.status, STATUS_LABELS["draft"])[pdf_lang]
    story = [
        Paragraph("MEDVERSE <font color='#8A6F3E'>AI</font>", ParagraphStyle("brand", parent=small, fontName="Helvetica-Bold", fontSize=9, textColor=NAVY)),
        Spacer(1, 4),
        Paragraph(t("title"), h1),
        Paragraph(f"{t('generated')} {esc(content['generated_at'][:16].replace('T', ' '))} UTC · ID {report.id[:12]}", small),
        Spacer(1, 6),
        Table([[Paragraph(f"<b>{t('status')}:</b> {esc(status_text)}", body)]], colWidths=[174 * mm],
              style=TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F4EFE6")), ("BOX", (0, 0), (-1, -1), 0.6, RULE),
                                ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)])),
        Spacer(1, 4),
    ]
    p = content["patient"]
    story.append(Paragraph(f"<b>{t('patient')}:</b> {esc(p.get('display_name'))} · {esc(p.get('birth_year'))} · {esc(p.get('sex'))}", body))
    story.append(HRFlowable(width="100%", thickness=0.6, color=RULE, spaceBefore=8, spaceAfter=2))

    story.append(Paragraph(t("triage").upper(), h2))
    story.append(Paragraph(esc(a["triage"]["headline"]) if pdf_lang == lang else level.upper(), level_style))
    for d in a["triage"]["drivers"]:
        story.append(Paragraph(f"• {esc(d['rule_id'])} — {esc(d['title'])}", body))
    story.append(Paragraph(f"Protocol {esc(a['triage']['protocol_version'])} · clinically reviewed: {'yes' if a['triage']['clinically_reviewed'] else 'NO (draft)'}", small))

    story.append(Paragraph(t("patient_view").upper(), h2))
    story.append(Paragraph(esc(content["patient_summary"]) if pdf_lang == lang else esc(_patient_summary_en(a)), body))

    story.append(Paragraph(t("pro_view").upper(), h2))
    ps = content["professional_summary"]
    rows = [["Field", "Value"], ["Chief complaint", esc(ps.get("cc"))]]
    for k, v in (ps.get("hpi") or {}).items():
        if v:
            rows.append([k.replace("_", " ").capitalize(), esc(v)])
    rows += [["Positives", esc(", ".join(ps.get("positives") or []) or "—")],
             ["Negatives", esc(", ".join(ps.get("negatives") or []) or "—")],
             ["Unknown", esc(", ".join(ps.get("unknown") or []) or "—")],
             ["PMH", esc(ps.get("pmh"))], ["Medications", esc(ps.get("meds"))], ["Allergies", esc(ps.get("allergies"))]]
    story.append(_table(rows, body))

    story.append(Paragraph(t("details").upper(), h2))
    drows = [[t("details"), "", t("source_col")]] + [[esc(d["label"]), esc(d["value"]), esc(d["provenance_label"])] for d in a["details"]] if pdf_lang == lang else [["Field", "Value", "Source"]] + [[esc(d["id"]), esc(d["value"]), esc(d["provenance"])] for d in a["details"]]
    story.append(_table(drows, body, widths=[45, 90, 39]))

    story.append(Paragraph(t("hyp").upper(), h2))
    if a.get("hypotheses"):
        for h in a["hypotheses"]:
            story.append(Paragraph(f"• <b>{esc(h['label'])}</b> — {esc(h['why'])} <font color='#6B7280'>[model hypothesis]</font>", body))
    else:
        story.append(Paragraph(esc(a["hypotheses_note"]) if pdf_lang == lang else "MEDVERSE does not make diagnoses.", body))

    story.append(Paragraph(t("next").upper(), h2))
    for s in (a["next_steps"] if pdf_lang == lang else []):
        story.append(Paragraph(f"• {esc(s)}", body))

    if a.get("education"):
        story.append(Paragraph(t("sources").upper(), h2))
        for e in a["education"]:
            story.append(Paragraph(f"• {esc(e['title'])} — {esc(e['publisher'])}, {esc(e['url'])} (retrieved {esc(e['retrieved_on'])})", small))

    if reviews:
        story.append(Paragraph(t("review").upper(), h2))
        for r in reviews:
            story.append(Paragraph(f"• {esc(r['decision'])} by {esc(r['reviewer'])} on {esc(r['at'][:16])}: {esc(r.get('comments') or '')}", body))

    story.append(HRFlowable(width="100%", thickness=0.6, color=RULE, spaceBefore=10, spaceAfter=4))
    story.append(Paragraph(esc(a["disclaimer"]) if pdf_lang == lang else "Generated by an AI assistant from patient-reported information. Not a medical diagnosis.", small))
    story.append(Paragraph(f"{t('integrity')}: {report.integrity_hash}", small))

    def _footer(canvas, _doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 9 * mm, "MEDVERSE AI — AI-generated document, not a diagnosis. Synthetic-data prototype.")
        canvas.drawRightString(192 * mm, 9 * mm, f"{_doc.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()


def _patient_summary_en(a: dict) -> str:
    return f"Chief concern: {a['chief_complaint'].get('concept') or '—'}. Triage level: {a['triage']['level']}."


def _table(rows, body, widths=(55, 119)):
    from reportlab.platypus import Paragraph as P

    data = [[P(str(c), body) for c in r] for r in rows]
    tbl = Table(data, colWidths=[w * mm for w in widths])
    tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F4EFE6")),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tbl
