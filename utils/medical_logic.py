"""
Logique métier validée pour MamaCare IA :
- Calendrier vaccinal PEV Sénégal
- Calculs OMS Poids/Âge et indicateurs de suivi nutritionnel
- Moteur de triage PCIME à priorité stricte (jamais de diagnostic)
- Détection des urgences et intégration Gemini sécurisée pour le Chatbot
- Organisation des structures sanitaires de Ziguinchor
"""

from __future__ import annotations

import os
import urllib.parse
from datetime import date, timedelta
from typing import Any

import numpy as np


# ---------------------------------------------------------------------------
# 1. CALENDRIER VACCINAL PEV SÉNÉGAL
# ---------------------------------------------------------------------------

def evaluer_calendrier_pev(
    date_naissance: date | str,
    calendrier: list[dict[str, Any]],
    doses_enregistrees: dict[str, dict[str, Any]],
    reference_date: date | None = None,
) -> dict[str, Any]:
    """
    Calcule les échéances PEV à partir de la date de naissance et classe chaque étape/dose
    en RECUE, EN_RETARD ou A_VENIR.
    """
    dob = date.fromisoformat(date_naissance) if isinstance(date_naissance, str) else date_naissance
    ref = reference_date or date.today()
    if ref < dob:
        raise ValueError("La date de naissance ne peut pas être dans le futur.")

    etapes_evaluees = []
    total_doses = 0
    doses_recues = 0
    doses_en_retard = 0
    doses_a_venir = 0
    prochain_rdv = None
    etapes_en_retard = []

    for step in calendrier:
        date_prevue = dob + timedelta(days=int(step.get("age_cible_jours", 0)))
        est_echue = ref >= date_prevue
        doses_step = []

        for v in step.get("vaccins", []):
            total_doses += 1
            cle = f"{step['etape']}_{v['nom']}"
            record = doses_enregistrees.get(cle)
            if record is not None:
                statut_dose = "RECUE"
                doses_recues += 1
                date_admin = record.get("date_administration")
            elif est_echue:
                statut_dose = "EN_RETARD"
                doses_en_retard += 1
                date_admin = None
            else:
                statut_dose = "A_VENIR"
                doses_a_venir += 1
                date_admin = None

            doses_step.append(
                {
                    "cle": cle,
                    "nom": v["nom"],
                    "protection": v.get("protection", ""),
                    "statut": statut_dose,
                    "date_administration": date_admin,
                }
            )

        toutes_recues = all(d["statut"] == "RECUE" for d in doses_step) and len(doses_step) > 0
        if toutes_recues:
            statut_etape = "RECUE"
        elif est_echue:
            statut_etape = "EN_RETARD"
            etapes_en_retard.append((step, date_prevue))
        else:
            statut_etape = "A_VENIR"

        if not toutes_recues and prochain_rdv is None:
            prochain_rdv = (step, date_prevue)

        etapes_evaluees.append(
            {
                "etape": step["etape"],
                "age_cible_label": step.get("age_cible_label", ""),
                "age_cible_jours": int(step.get("age_cible_jours", 0)),
                "date_prevue": date_prevue,
                "statut": statut_etape,
                "doses": doses_step,
            }
        )

    pourcentage = int(round((doses_recues / total_doses) * 100)) if total_doses > 0 else 0

    return {
        "etapes": etapes_evaluees,
        "total_doses": total_doses,
        "doses_recues": doses_recues,
        "doses_en_retard": doses_en_retard,
        "doses_a_venir": doses_a_venir,
        "pourcentage": pourcentage,
        "prochain_rdv": prochain_rdv,
        "etapes_en_retard": etapes_en_retard,
    }


# ---------------------------------------------------------------------------
# 2. NUTRITION & COURBES OMS POIDS/ÂGE
# ---------------------------------------------------------------------------

def calculer_seuils_oms(age_mois: float, sexe_key: str, normes_oms: dict[str, Any]) -> dict[str, Any]:
    """Interpole linéairement les seuils officiels OMS (-3SD, -2SD, Médiane, +2SD)."""
    ages = np.array(normes_oms.get("ages_mois", []), dtype=float)
    if len(ages) == 0:
        raise ValueError("Les tables de référence OMS sont absentes ou vides.")

    sexe_norm = "garcons" if "gar" in (sexe_key or "").lower() else "filles"
    sexe_data = normes_oms.get(sexe_norm, {})

    sd3neg_arr = np.array(sexe_data.get("sd3neg", []), dtype=float)
    sd2neg_arr = np.array(sexe_data.get("sd2neg", []), dtype=float)
    med_arr = np.array(sexe_data.get("mediane", []), dtype=float)
    sd2pos_arr = np.array(sexe_data.get("sd2pos", []), dtype=float)

    age_clamped = float(np.clip(age_mois, ages[0], ages[-1]))

    return {
        "sd3neg": float(np.interp(age_clamped, ages, sd3neg_arr)),
        "sd2neg": float(np.interp(age_clamped, ages, sd2neg_arr)),
        "mediane": float(np.interp(age_clamped, ages, med_arr)),
        "sd2pos": float(np.interp(age_clamped, ages, sd2pos_arr)),
        "ages_courbe": ages,
        "sd3neg_courbe": sd3neg_arr,
        "sd2neg_courbe": sd2neg_arr,
        "mediane_courbe": med_arr,
        "sd2pos_courbe": sd2pos_arr,
    }


def estimer_zscore_poids_age(poids_kg: float, seuils: dict[str, Any]) -> float:
    """
    Estime le Z-score Poids-pour-Âge par interpolation linéaire par morceaux entre
    les repères officiels OMS (-3SD, -2SD, 0SD, +2SD).
    """
    sd3 = seuils["sd3neg"]
    sd2 = seuils["sd2neg"]
    med = seuils["mediane"]
    sd2p = seuils["sd2pos"]

    if poids_kg >= med:
        ecart = max(sd2p - med, 0.01)
        return round(2.0 * (poids_kg - med) / ecart, 2)
    if poids_kg >= sd2:
        ecart = max(med - sd2, 0.01)
        return round(-2.0 * (med - poids_kg) / ecart, 2)
    ecart_bas = max(sd2 - sd3, 0.01)
    return round(-2.0 - (sd2 - poids_kg) / ecart_bas, 2)


def evaluer_statut_nutritionnel(
    poids_kg: float,
    seuils: dict[str, Any],
    nb_mesures: int = 1,
) -> dict[str, Any]:
    """
    Évalue l'indicateur pondéral Poids/Âge selon les repères OMS.
    Rappelle explicitement qu'il s'agit d'un indicateur de suivi (jamais d'un diagnostic)
    et qu'une seule mesure isolée nécessite un suivi clinique dans le temps.
    """
    z_score = estimer_zscore_poids_age(poids_kg, seuils)
    note_mesure_unique = (
        " Note : une seule mesure isolée ne suffit pas pour interpréter la croissance ; "
        "enregistrez plusieurs pesées dans le temps et faites vérifier par un professionnel de santé."
        if nb_mesures <= 1
        else f" Suivi basé sur {nb_mesures} mesures enregistrées."
    )

    if poids_kg < seuils["sd3neg"]:
        return {
            "code": "ROUGE",
            "z_score": z_score,
            "statut": "Indicateur d'alerte sévère (Poids < -3SD OMS)",
            "couleur": "error",
            "symbole": "🔴",
            "message": f"Poids situé sous le seuil OMS -3SD (Z-score estimé : {z_score:+.2f}).{note_mesure_unique}",
            "action": "🚨 ORIENTATION URGENTE : Faire évaluer l'enfant rapidement au poste de santé ou au Centre de Récupération Nutritionnelle (CREN).",
        }
    if poids_kg < seuils["sd2neg"]:
        return {
            "code": "JAUNE",
            "z_score": z_score,
            "statut": "Indicateur d'insuffisance pondérale modérée (-3SD à -2SD OMS)",
            "couleur": "warning",
            "symbole": "🟡",
            "message": f"Poids situé entre -3SD et -2SD selon les repères OMS (Z-score estimé : {z_score:+.2f}).{note_mesure_unique}",
            "action": "⚠️ VIGILANCE NUTRITIONNELLE : Enrichir les repas avec des produits locaux nutritifs et faire vérifier la courbe au poste de santé.",
        }
    if poids_kg <= seuils["sd2pos"]:
        return {
            "code": "VERT",
            "z_score": z_score,
            "statut": "Indicateur dans la zone de référence OMS (-2SD à +2SD)",
            "couleur": "success",
            "symbole": "🟢",
            "message": f"Poids situé dans la zone de référence OMS (Z-score estimé : {z_score:+.2f}).{note_mesure_unique}",
            "action": "✅ SUIVI RÉGULIER : Poursuivre l'alimentation adaptée à l'âge et les pesées mensuelles au poste de santé.",
        }
    return {
        "code": "ORANGE",
        "z_score": z_score,
        "statut": "Indicateur au-dessus de +2SD OMS",
        "couleur": "info",
        "symbole": "🔵",
        "message": f"Poids situé au-dessus du repère +2SD OMS (Z-score estimé : {z_score:+.2f}).{note_mesure_unique}",
        "action": "ℹ️ CONSEIL DE SUIVI : Éviter les aliments trop sucrés et demander l'avis d'un professionnel lors du suivi habituel.",
    }


# ---------------------------------------------------------------------------
# 3. MOTEUR DE TRIAGE PCIME (PRIORITÉ STRICTE)
# ---------------------------------------------------------------------------

CODES_DANGER_GENERAL = {
    "incapable_boire_teter",
    "vomit_tout",
    "convulsions",
    "lethargique_inconscient",
}


def evaluer_triage_pcime(
    age_mois: int | None,
    duree_jours: int,
    dangers_coches: list[dict[str, Any]],
    symptomes_coches: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Évalue les symptômes sélectionnés selon une priorité stricte :
    1. Validation de l'âge (0 à 60 mois).
    2. ROUGE : signe général de danger, autre signe urgent, fièvre chez < 2 mois,
       ou combinaison fièvre + diarrhée prolongée (>= 3 jours) chez nourrisson < 6 mois.
    3. JAUNE : symptôme de gravité JAUNE ou symptôme léger persistant >= 5 jours.
    4. VERT : uniquement symptôme léger.
    Un symptôme bénin ne diminue JAMAIS un niveau d'alerte plus grave.
    """
    if age_mois is None or age_mois < 0 or age_mois > 60:
        raise ValueError("L'âge de l'enfant doit être renseigné entre 0 et 60 mois.")
    if duree_jours < 0:
        raise ValueError("La durée de la maladie ne peut pas être négative.")

    if not dangers_coches and not symptomes_coches:
        return {
            "niveau": "AUCUN",
            "categorie": "aucun_symptome",
            "titre": "Aucun symptôme sélectionné",
            "message": (
                "Aucun symptôme n'a été sélectionné. L'application ne peut pas établir "
                "d'orientation. Cela ne garantit pas l'absence de maladie."
            ),
            "signes_generaux": [],
            "autres_signes_urgents": [],
            "symptomes_courants": [],
            "afficher_structures": False,
        }

    codes_symptomes = {s.get("code") for s in symptomes_coches}
    signes_generaux = [s for s in dangers_coches if s.get("code") in CODES_DANGER_GENERAL]
    autres_signes_urgents = [s for s in dangers_coches if s.get("code") not in CODES_DANGER_GENERAL]

    # PRIORITÉ 1A : Signes généraux de danger PCIME
    if signes_generaux:
        return {
            "niveau": "ROUGE",
            "categorie": "signe_general_danger",
            "titre": "🔴 ALERTE ROUGE — SIGNE GÉNÉRAL DE DANGER",
            "message": (
                "Au moins un signe général de danger a été signalé. "
                "Conduisez l'enfant immédiatement vers une structure de santé. "
                "Ne donnez aucun médicament sans avis médical."
            ),
            "signes_generaux": signes_generaux,
            "autres_signes_urgents": autres_signes_urgents,
            "symptomes_courants": symptomes_coches,
            "afficher_structures": True,
        }

    # PRIORITÉ 1B : Fièvre chez un nourrisson de moins de 2 mois
    if age_mois < 2 and "fievre_simple" in codes_symptomes:
        return {
            "niveau": "ROUGE",
            "categorie": "fievre_nourrisson",
            "titre": "🔴 ALERTE ROUGE — ÉVALUATION MÉDICALE URGENTE (NOURRISSON < 2 MOIS)",
            "message": (
                "Une fièvre chez un nourrisson de moins de deux mois nécessite "
                "une évaluation médicale immédiate dans une structure de santé."
            ),
            "signes_generaux": [],
            "autres_signes_urgents": autres_signes_urgents,
            "symptomes_courants": symptomes_coches,
            "afficher_structures": True,
        }

    # PRIORITÉ 1C : Autres signes urgents (détresse respiratoire, sang dans les selles)
    if autres_signes_urgents:
        return {
            "niveau": "ROUGE",
            "categorie": "autre_signe_urgent",
            "titre": "🔴 ALERTE ROUGE — SIGNE NÉCESSITANT UNE ÉVALUATION URGENTE",
            "message": (
                "Un signe nécessitant une évaluation médicale urgente a été sélectionné. "
                "Recherchez une aide médicale sans attendre."
            ),
            "signes_generaux": [],
            "autres_signes_urgents": autres_signes_urgents,
            "symptomes_courants": symptomes_coches,
            "afficher_structures": True,
        }

    # PRIORITÉ 1D : Combinaison à risque élevé (fièvre + diarrhée prolongée >= 3j chez < 6 mois)
    if age_mois < 6 and {"fievre_simple", "diarrhee_simple"}.issubset(codes_symptomes) and duree_jours >= 3:
        return {
            "niveau": "ROUGE",
            "categorie": "combinaison_risque",
            "titre": "🔴 ALERTE ROUGE — COMBINAISON DE SYMPTÔMES À RISQUE CHEZ LE NOURRISSON",
            "message": (
                "L'association d'une fièvre et d'une diarrhée durant 3 jours ou plus chez un nourrisson "
                "de moins de 6 mois expose à un risque élevé de déshydratation. Consultez sans délai."
            ),
            "signes_generaux": [],
            "autres_signes_urgents": [],
            "symptomes_courants": symptomes_coches,
            "afficher_structures": True,
        }

    # PRIORITÉ 2 : Symptôme JAUNE ou persistance >= 5 jours
    if any(s.get("gravite") == "JAUNE" for s in symptomes_coches) or duree_jours >= 5:
        extra = (
            " La durée prolongée des symptômes justifie une consultation rapide."
            if duree_jours >= 5
            else ""
        )
        return {
            "niveau": "JAUNE",
            "categorie": "consultation_rapide",
            "titre": "🟡 ALERTE JAUNE — AVIS MÉDICAL RECOMMANDÉ",
            "message": (
                "Les symptômes sélectionnés nécessitent une évaluation adaptée par un professionnel de santé."
                + extra
            ),
            "signes_generaux": [],
            "autres_signes_urgents": [],
            "symptomes_courants": symptomes_coches,
            "afficher_structures": True,
        }

    # PRIORITÉ 3 : Symptômes légers uniquement
    return {
        "niveau": "VERT",
        "categorie": "surveillance",
        "titre": "🟢 ZONE VERTE — AUCUN SIGNE URGENT IDENTIFIÉ",
        "message": (
            "Les symptômes sélectionnés sont classés comme légers. Surveillez l'évolution "
            "de l'enfant et consultez un professionnel de santé si l'état s'aggrave."
        ),
        "signes_generaux": [],
        "autres_signes_urgents": [],
        "symptomes_courants": symptomes_coches,
        "afficher_structures": False,
    }


# ---------------------------------------------------------------------------
# 4. STRUCTURES SANITAIRES DE ZIGUINCHOR
# ---------------------------------------------------------------------------

def grouper_structures_sante(centres: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """
    Organise les structures sanitaires de Ziguinchor par catégorie
    (Hôpitaux, Centres de santé, Postes de santé) et génère un lien de navigation
    Google Maps basé uniquement sur le nom/quartier existant (sans inventer d'adresse ni de numéro).
    """
    groupes: dict[str, list[dict[str, Any]]] = {
        "Hôpitaux": [],
        "Centres de santé": [],
        "Postes de santé": [],
    }
    for centre in centres:
        nom = centre.get("nom", "")
        quartier = centre.get("quartier", "Ziguinchor")
        type_str = (centre.get("type", "") + " " + nom).lower()
        query = urllib.parse.quote_plus(f"{nom}, {quartier}, Ziguinchor, Sénégal")
        enriched = {
            **centre,
            "maps_url": f"https://www.google.com/maps/search/?api=1&query={query}",
        }
        if "hôpital" in type_str or "hopital" in type_str:
            groupes["Hôpitaux"].append(enriched)
        elif "centre de santé" in type_str or "centre de sante" in type_str:
            groupes["Centres de santé"].append(enriched)
        else:
            groupes["Postes de santé"].append(enriched)
    return groupes


# ---------------------------------------------------------------------------
# 5. CHATBOT : DÉTECTION D'URGENCE & INTÉGRATION GEMINI SÉCURISÉE
# ---------------------------------------------------------------------------

EMERGENCY_PATTERNS = [
    "convulsion", "convulse", "daanu", "corps raide",
    "inconscient", "ne se réveille pas", "ne se reveille pas", "léthargique", "lethargique", "tayel",
    "ne respire plus", "mal à respirer", "mal a respirer", "respiration rapide", "jafe nooy", "étouffe", "etouffe",
    "sang dans les selles", "deret",
    "vomit tout", "waccu lépp", "waccu lepp",
    "incapable de boire", "incapable de téter", "refuse de téter", "mënul namp", "menul namp",
]


def detecter_urgence_texte(texte: str) -> bool:
    """Détecte la mention d'un signe d'urgence vitale dans une question utilisateur."""
    lower = (texte or "").lower()
    return any(pattern in lower for pattern in EMERGENCY_PATTERNS)


def ask_gemini_safe(question: str, langue_nom: str, faq_context: list[dict[str, Any]]) -> tuple[str | None, str | None]:
    """
    Appelle Google Gemini de manière sécurisée si GEMINI_API_KEY est configurée.
    - N'expose jamais la clé API.
    - N'envoie aucune donnée personnelle de l'enfant.
    - Retourne (reponse, message_erreur_clair).
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None, None

    try:
        import google.generativeai as genai
    except ImportError:
        return None, "Le module `google-generativeai` n'est pas installé."

    system_prompt = (
        "Tu es MamaCare IA, un assistant d'information et d'orientation en santé maternelle et pédiatrique "
        "(enfants 0 à 5 ans, contexte Sénégal / OMS). "
        "RÈGLES STRICTES : "
        "1) Tu n'es PAS un médecin. Ne pose JAMAIS de diagnostic médical. "
        "2) Ne prescris JAMAIS de médicament ni de dosage. "
        "3) Si la question évoque un signe grave, oriente immédiatement vers un poste ou centre de santé. "
        "4) Réponds simplement, clairement et brièvement dans la langue demandée (" + langue_nom + "). "
        "5) Si l'information nécessite une évaluation clinique, oriente vers une sage-femme ou un médecin."
    )

    context_lines = [
        f"- Q: {item.get('question_fr', '')} | R: {item.get('reponse_fr', '')}"
        for item in faq_context[:8]
    ]
    full_prompt = (
        f"{system_prompt}\n\n"
        f"Base de référence validée :\n" + "\n".join(context_lines) + "\n\n"
        f"Question posée : {question}"
    )

    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.5-flash")
        response = model.generate_content(full_prompt)
        text = getattr(response, "text", None)
        if text and text.strip():
            return text.strip(), None
        return None, "Le service d'IA n'a pas renvoyé de réponse exploitable."
    except Exception as exc:
        err_name = type(exc).__name__.lower()
        if "quota" in str(exc).lower() or "429" in str(exc) or "resourceexhausted" in err_name:
            return None, "Limite de requêtes IA atteinte temporairement. Utilisation de la base validée locale."
        return None, "Service IA en ligne indisponible actuellement. Utilisation de la base validée locale."
