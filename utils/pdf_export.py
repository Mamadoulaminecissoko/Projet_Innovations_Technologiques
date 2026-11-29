"""
Génération de documents PDF de suivi imprimables (Carnet Vaccinal & Fiche Nutritionnelle)
avec ReportLab pour MamaCare IA.
"""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PRIMARY_HEX = colors.HexColor("#0F766E")
LIGHT_BG = colors.HexColor("#F0FDF4")
BORDER_GRAY = colors.HexColor("#CBD5E1")
WARN_RED = colors.HexColor("#B91C1C")
DISCLAIMER_TEXT = (
    "MENTION IMPORTANTE : Ce document est un support de suivi personnel généré par MamaCare IA. "
    "Il ne constitue pas un diagnostic médical et ne remplace en aucun cas le carnet de santé officiel "
    "ni une consultation auprès d'un professionnel de santé."
)


def _base_styles():
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "MC_Title",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=PRIMARY_HEX,
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "MC_Sub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "MC_H2",
        parent=styles["Heading2"],
        fontSize=11.5,
        textColor=PRIMARY_HEX,
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "MC_Body",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
    )
    disclaimer_style = ParagraphStyle(
        "MC_Disclaimer",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=WARN_RED,
    )
    return title_style, subtitle_style, heading_style, body_style, disclaimer_style


def generer_pdf_carnet_vaccinal(
    prenom: str,
    sexe: str,
    date_naissance: date | str,
    age_info: dict[str, Any],
    eval_pev: dict[str, Any],
) -> bytes:
    """Génère un PDF imprimable du suivi vaccinal PEV Sénégal."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
    )
    title_st, sub_st, h2_st, body_st, disc_st = _base_styles()

    dob_str = date_naissance.strftime("%d/%m/%Y") if isinstance(date_naissance, date) else str(date_naissance)
    gen_date = datetime.now().strftime("%d/%m/%Y à %H:%M")

    elements = [
        Paragraph("MamaCare IA — Carnet de Suivi Vaccinal (PEV Sénégal)", title_st),
        Paragraph(f"Document généré le {gen_date}", sub_st),
        Paragraph("1. Informations de l'enfant", h2_st),
    ]

    info_table = Table(
        [
            ["Prénom / Pseudonyme", prenom, "Sexe", sexe],
            [
                "Date de naissance",
                dob_str,
                "Âge",
                f"{age_info.get('mois', 0)} mois ({age_info.get('jours', 0)} jours)",
            ],
            [
                "Couverture vaccinale",
                f"{eval_pev['doses_recues']} / {eval_pev['total_doses']} doses ({eval_pev['pourcentage']}%)",
                "Doses en retard",
                str(eval_pev["doses_en_retard"]),
            ],
        ],
        colWidths=[3.8 * cm, 4.8 * cm, 3.4 * cm, 5.2 * cm],
    )
    info_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.extend([info_table, Spacer(1, 10), Paragraph("2. Détail du calendrier vaccinal PEV", h2_st)])

    rows = [["Étape", "Vaccin", "Date prévue", "Statut", "Date réelle"]]
    statut_labels = {
        "RECUE": "Reçue",
        "EN_RETARD": "En retard",
        "A_VENIR": "À venir",
    }
    for etape in eval_pev.get("etapes", []):
        date_prev = etape["date_prevue"].strftime("%d/%m/%Y")
        for dose in etape["doses"]:
            date_reelle = "-"
            if dose.get("date_administration"):
                try:
                    date_reelle = date.fromisoformat(dose["date_administration"]).strftime("%d/%m/%Y")
                except ValueError:
                    date_reelle = str(dose["date_administration"])
            rows.append(
                [
                    Paragraph(etape["etape"], body_st),
                    Paragraph(dose["nom"], body_st),
                    date_prev,
                    statut_labels.get(dose["statut"], dose["statut"]),
                    date_reelle,
                ]
            )

    vax_table = Table(rows, colWidths=[3.8 * cm, 5.6 * cm, 2.5 * cm, 2.5 * cm, 2.8 * cm], repeatRows=1)
    vax_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_HEX),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.extend([vax_table, Spacer(1, 14), Paragraph(DISCLAIMER_TEXT, disc_st)])

    doc.build(elements)
    return buf.getvalue()


def generer_pdf_fiche_nutrition(
    prenom: str,
    sexe_label: str,
    age_mois: float,
    date_naissance: str | None,
    poids_kg: float,
    taille_cm: float | None,
    seuils: dict[str, Any],
    statut: dict[str, Any],
    mesures_historique: list[dict[str, Any]],
    tranche_info: dict[str, Any] | None = None,
) -> bytes:
    """Génère une fiche de suivi nutritionnel PDF imprimable avec historique des mesures."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
    )
    title_st, sub_st, h2_st, body_st, disc_st = _base_styles()
    gen_date = datetime.now().strftime("%d/%m/%Y à %H:%M")

    elements = [
        Paragraph("MamaCare IA — Fiche de Suivi Nutritionnel Pédiatrique (OMS)", title_st),
        Paragraph(f"Document généré le {gen_date}", sub_st),
        Paragraph("1. Profil & Mesure actuelle", h2_st),
    ]

    taille_txt = f"{taille_cm:.1f} cm" if taille_cm else "Non renseignée"
    dob_txt = date_naissance or "Non renseignée"
    z_txt = f"{statut.get('z_score', 0.0):+.2f}" if "z_score" in statut else "N/A"

    info_table = Table(
        [
            ["Prénom / Pseudonyme", prenom, "Sexe", sexe_label],
            ["Date de naissance", dob_txt, "Âge actuel", f"{age_mois:.1f} mois"],
            ["Poids actuel", f"{poids_kg:.1f} kg", "Taille actuelle", taille_txt],
            ["Médiane OMS (réf.)", f"{seuils['mediane']:.1f} kg", "Z-score estimé", z_txt],
        ],
        colWidths=[3.8 * cm, 4.8 * cm, 3.6 * cm, 5.0 * cm],
    )
    info_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.extend(
        [
            info_table,
            Spacer(1, 10),
            Paragraph("2. Indicateur de suivi pondéral (OMS)", h2_st),
            Paragraph(f"<b>{statut.get('statut', '')}</b>", body_st),
            Paragraph(statut.get("message", ""), body_st),
            Spacer(1, 4),
            Paragraph(f"<b>Orientation :</b> {statut.get('action', '')}", body_st),
        ]
    )

    if mesures_historique:
        elements.extend([Spacer(1, 8), Paragraph("3. Historique des mesures enregistrées", h2_st)])
        m_rows = [["Date", "Âge (mois)", "Poids (kg)", "Taille (cm)", "Notes"]]
        for m in mesures_historique:
            m_date = m.get("date_mesure", "")
            try:
                m_date = date.fromisoformat(m_date).strftime("%d/%m/%Y")
            except ValueError:
                pass
            t_val = f"{m['taille_cm']:.1f}" if m.get("taille_cm") else "-"
            m_rows.append(
                [
                    m_date,
                    f"{m.get('age_mois', 0):.1f}",
                    f"{m.get('poids_kg', 0):.1f}",
                    t_val,
                    Paragraph(m.get("notes", "") or "-", body_st),
                ]
            )
        hist_table = Table(m_rows, colWidths=[2.8 * cm, 2.5 * cm, 2.5 * cm, 2.6 * cm, 6.8 * cm], repeatRows=1)
        hist_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_HEX),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(hist_table)

    if tranche_info:
        elements.extend(
            [
                Spacer(1, 8),
                Paragraph(f"4. Repères alimentaires ({tranche_info.get('tranche', '')})", h2_st),
                Paragraph(tranche_info.get("recommandation_fr", ""), body_st),
            ]
        )

    elements.extend([Spacer(1, 14), Paragraph(DISCLAIMER_TEXT, disc_st)])
    doc.build(elements)
    return buf.getvalue()
