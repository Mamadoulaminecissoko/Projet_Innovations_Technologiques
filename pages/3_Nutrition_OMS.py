import json
import os
from datetime import date

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from utils.database import (
    add_growth_measurement,
    calculer_age_enfant,
    delete_growth_measurement,
    get_growth_measurements,
)
from utils.medical_logic import calculer_seuils_oms, evaluer_statut_nutritionnel
from utils.pdf_export import generer_pdf_fiche_nutrition
from utils.ui_theme import inject_premium_theme, render_page_header

st.set_page_config(
    page_title="Nutrition & Croissance OMS — MamaCare IA",
    page_icon="🌿",
    layout="wide",
)

active_profile = inject_premium_theme(active_page="nutrition")

# -------------------------------------------------------------
# TITRE & EN-TÊTE DU MODULE
# -------------------------------------------------------------
render_page_header(
    "Nutrition & Croissance OMS",
    "Suivi pondéral (0 à 5 ans) et valorisation des aliments locaux du Sénégal.",
    "nutrition",
    active_profile,
)

# -------------------------------------------------------------
# CHARGEMENT DES DONNÉES NUTRITIONNELLES
# -------------------------------------------------------------
DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "nutrition_oms.json")

try:
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
except (FileNotFoundError, json.JSONDecodeError) as err:
    st.error(f"Impossible de charger les références nutritionnelles OMS : {err}")
    st.stop()

normes_oms = data.get("normes_croissance_poids_age", {})
tranches_age = data.get("tranches_age", [])
recettes = data.get("recettes_locales_enrichies", [])
regles_hygiene = data.get("regles_hygiene_sevrage", [])

# -------------------------------------------------------------
# INTERFACE PRINCIPALE PAR ONGLETS
# -------------------------------------------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Évaluation & Courbe OMS",
    "🥗 Guide Alimentaire selon l'Âge",
    "🍲 Recettes Locales Fortifiées",
    "🛡️ Hygiène & Prévention",
    "📄 Fiche Bilan Téléchargeable",
])

# =============================================================
# ONGLET 1 : CALCULATEUR, HISTORIQUE ET COURBE OFFICIELLE OMS
# =============================================================
with tab1:
    st.subheader("📈 Suivi de la Croissance Pondérale (Repères OMS)")
    st.write("Saisissez les mesures de l'enfant pour visualiser sa position et son évolution sur la courbe OMS.")

    child_id = active_profile["id"] if active_profile else None
    mesures_historique = get_growth_measurements(child_id) if child_id is not None else []

    if active_profile is not None:
        nom_enfant = active_profile["pseudonyme"]
        sexe_key = active_profile["sexe"]
        sexe_label = "Garçon 👦" if sexe_key == "garcon" else "Fille 👧"
        age_profil = min(60, int(active_profile["age_info"]["mois"]))
        dob_str = active_profile["date_naissance"]
        st.caption(f"Profil actif synchronisé : **{nom_enfant}** ({sexe_label}, {age_profil} mois).")

        col_form1, col_form2, col_form3, col_form4 = st.columns([2, 2, 2, 2])
        with col_form1:
            date_mesure = st.date_input("Date de la pesée :", value=date.today(), max_value=date.today(), key="nutri_date")
            try:
                age_calc = calculer_age_enfant(dob_str, reference_date=date_mesure)
                age_mois = min(60.0, float(age_calc["mois_decimal"]))
            except ValueError:
                age_mois = float(age_profil)
        with col_form2:
            default_poids = float(mesures_historique[-1]["poids_kg"]) if mesures_historique else 8.2
            poids_actuel = st.number_input("Poids (kg) :", min_value=1.5, max_value=35.0, value=default_poids, step=0.1, key="nutri_poids")
        with col_form3:
            default_taille = float(mesures_historique[-1]["taille_cm"]) if (mesures_historique and mesures_historique[-1].get("taille_cm")) else 0.0
            taille_saisie = st.number_input("Taille (cm, optionnel) :", min_value=0.0, max_value=140.0, value=default_taille, step=0.5, key="nutri_taille")
            taille_cm = taille_saisie if taille_saisie >= 25.0 else None
        with col_form4:
            note_mesure = st.text_input("Observation (optionnel) :", value="", key="nutri_note")
            if st.button("💾 Enregistrer la mesure", key="nutri_save_btn", use_container_width=True):
                try:
                    add_growth_measurement(child_id, date_mesure, age_mois, poids_actuel, taille_cm, note_mesure)
                    st.success("Mesure enregistrée dans l'historique.")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))
    else:
        dob_str = None
        col_form1, col_form2, col_form3, col_form4 = st.columns([2, 2, 2, 2])
        with col_form1:
            nom_enfant = st.text_input("Prénom de l'enfant :", value="Awa", key="nutri_nom")
        with col_form2:
            sexe_label = st.selectbox("Sexe de l'enfant :", ["Fille 👧", "Garçon 👦"], key="nutri_sexe")
            sexe_key = "garcon" if "Garçon" in sexe_label else "fille"
        with col_form3:
            age_mois = float(st.slider("Âge (en mois) :", min_value=0, max_value=60, value=9, step=1, key="nutri_age"))
        with col_form4:
            poids_actuel = st.number_input("Poids actuel (kg) :", min_value=1.5, max_value=35.0, value=8.2, step=0.1, key="nutri_poids")
        taille_cm = None
        st.caption("Astuce : créez un profil enfant dans la barre latérale pour enregistrer l'historique des pesées et tailles.")

    # Calculs des repères OMS
    seuils = calculer_seuils_oms(age_mois, sexe_key, normes_oms)
    nb_mesures_eval = max(1, len(mesures_historique))
    statut = evaluer_statut_nutritionnel(poids_actuel, seuils, nb_mesures=nb_mesures_eval)
    ecart_kg = poids_actuel - seuils["mediane"]

    st.markdown("---")

    # Affichage des métriques clés
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric("Poids mesuré", f"{poids_actuel:.1f} kg")
    with m2:
        st.metric("Poids Médian OMS (Réf.)", f"{seuils['mediane']:.1f} kg")
    with m3:
        signe = "+" if ecart_kg >= 0 else ""
        st.metric("Z-score estimé (Poids/Âge)", f"{statut['z_score']:+.2f} SD", delta=f"{signe}{ecart_kg:.1f} kg")
    with m4:
        st.metric("Seuil Alerte (-2SD OMS)", f"{seuils['sd2neg']:.1f} kg")

    # Message d'indicateur (non diagnostique)
    if statut["couleur"] == "error":
        st.error(f"### {statut['symbole']} {statut['statut']}\n**{statut['message']}**\n\n{statut['action']}")
    elif statut["couleur"] == "warning":
        st.warning(f"### {statut['symbole']} {statut['statut']}\n**{statut['message']}**\n\n{statut['action']}")
    elif statut["couleur"] == "success":
        st.success(f"### {statut['symbole']} {statut['statut']}\n**{statut['message']}**\n\n{statut['action']}")
    else:
        st.info(f"### {statut['symbole']} {statut['statut']}\n**{statut['message']}**\n\n{statut['action']}")

    # Graphique Courbe de Croissance OMS (+ trajectoire historique si plusieurs mesures)
    st.markdown("#### 📉 Courbe de Croissance Poids / Âge OMS (0 à 60 mois)")

    fig, ax = plt.subplots(figsize=(10, 4.8))
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAF8")
    ages = seuils["ages_courbe"]
    sd3neg = seuils["sd3neg_courbe"]
    sd2neg = seuils["sd2neg_courbe"]
    med = seuils["mediane_courbe"]
    sd2pos = seuils["sd2pos_courbe"]

    ax.fill_between(ages, sd2neg, sd2pos, color="#EAF5F0", alpha=0.9, label="Zone de référence OMS (-2SD à +2SD)")
    ax.fill_between(ages, sd3neg, sd2neg, color="#FEF3C7", alpha=0.75, label="Alerte modérée (-3SD à -2SD)")
    ax.fill_between(ages, 0, sd3neg, color="#FEE2E2", alpha=0.65, label="Alerte sévère (<-3SD)")

    ax.plot(ages, med, color="#0B4F43", linewidth=2.2, linestyle="-", label="Médiane OMS (Référence)")
    ax.plot(ages, sd2neg, color="#D97706", linewidth=1.4, linestyle="--", label="Seuil -2 Écart-Type")
    ax.plot(ages, sd3neg, color="#DC2626", linewidth=1.4, linestyle="--", label="Seuil -3 Écart-Type")

    if len(mesures_historique) >= 2:
        hist_ages = [m["age_mois"] for m in mesures_historique]
        hist_poids = [m["poids_kg"] for m in mesures_historique]
        ax.plot(hist_ages, hist_poids, color="#167D68", linewidth=2.2, marker="o", markersize=6, zorder=4, label=f"Évolution enregistrée ({len(mesures_historique)} mesures)")

    point_color = "#DC2626" if statut["code"] == "ROUGE" else ("#D97706" if statut["code"] == "JAUNE" else ("#0B4F43" if statut["code"] == "VERT" else "#2563EB"))
    ax.scatter([age_mois], [poids_actuel], color=point_color, s=150, zorder=5, edgecolor="#FFFFFF", linewidth=2.2, label=f"Mesure actuelle ({poids_actuel:.1f} kg)")

    ax.annotate(
        f"{nom_enfant} ({poids_actuel:.1f} kg)",
        xy=(age_mois, poids_actuel),
        xytext=(min(age_mois + 2.0, 46), poids_actuel + 1.0),
        bbox=dict(boxstyle="round,pad=0.35", fc="#FFFFFF", ec=point_color, lw=1.3),
        arrowprops=dict(arrowstyle="->", connectionstyle="arc3,rad=0.18", color=point_color, lw=1.3),
        fontweight="bold",
        color="#172B27",
    )

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.set_title(f"Courbe de Suivi Poids / Âge OMS — {sexe_label}", fontsize=12, fontweight="bold", color="#0B4F43", pad=12)
    ax.set_xlabel("Âge de l'enfant (en mois)", fontsize=9.5, color="#172B27")
    ax.set_ylabel("Poids (kg)", fontsize=9.5, color="#172B27")
    ax.set_xlim(0, 60)
    ax.set_ylim(0, max(26, float(poids_actuel + 3)))
    ax.grid(True, linestyle=":", color="#CBD5E1", alpha=0.7)
    ax.legend(loc="upper left", fontsize=8.2, frameon=True, facecolor="#FFFFFF", edgecolor="#E4EDE8")

    st.pyplot(fig)
    plt.close(fig)

    if mesures_historique:
        with st.expander(f"📋 Historique des mesures enregistrées ({len(mesures_historique)})", expanded=False):
            for m in reversed(mesures_historique):
                c_txt, c_del = st.columns([5, 1])
                taille_str = f" • Taille : {m['taille_cm']:.1f} cm" if m.get("taille_cm") else ""
                note_str = f" — *{m['notes']}*" if m.get("notes") else ""
                with c_txt:
                    st.write(f"**{m['date_mesure']}** ({m['age_mois']:.1f} mois) : **{m['poids_kg']:.1f} kg**{taille_str}{note_str}")
                with c_del:
                    if st.button("🗑️", key=f"del_meas_{m['id']}"):
                        delete_growth_measurement(m["id"])
                        st.rerun()

# =============================================================
# ONGLET 2 : GUIDE ALIMENTAIRE OFFICIEL SELON L'ÂGE
# =============================================================
with tab2:
    st.subheader("🥗 Recommandations Nutritionnelles OMS & Ministère de la Santé")

    options_tranches = [f"{t['tranche']} — {t['titre']}" for t in tranches_age]

    if age_mois <= 6:
        idx_default = 0
    elif age_mois <= 8:
        idx_default = 1
    elif age_mois <= 11:
        idx_default = 2
    elif age_mois <= 23:
        idx_default = 3
    else:
        idx_default = min(4, len(options_tranches) - 1)

    tranche_choisie = st.selectbox("Sélectionnez la tranche d'âge à consulter :", options_tranches, index=idx_default)
    item_tranche = tranches_age[options_tranches.index(tranche_choisie)]

    st.markdown(f"### 📌 {item_tranche['titre']} (`{item_tranche['tranche']}`)")
    st.caption(f"Badge officiel : **{item_tranche.get('badge', '')}**")

    col_guide_fr, col_guide_wo = st.columns(2)
    with col_guide_fr:
        st.info(f"**🇫🇷 Recommandation Officielle (Français) :**\n\n{item_tranche['recommandation_fr']}")
    with col_guide_wo:
        st.success(f"**🇸🇳 Recommandation ci Wolof :**\n\n*{item_tranche['recommandation_wo']}*")

    c_freq, c_consist, c_quant = st.columns(3)
    with c_freq:
        st.write(f"⏰ **Fréquence :** {item_tranche.get('frequence', 'Non spécifié')}")
    with c_consist:
        st.write(f"🥣 **Consistance :** {item_tranche.get('consistance', 'Non spécifié')}")
    with c_quant:
        if "quantite" in item_tranche:
            st.write(f"🥄 **Quantité par repas :** {item_tranche['quantite']}")
        elif "colostrum" in item_tranche:
            st.write(f"💧 **Colostrum :** {item_tranche['colostrum']}")

    st.markdown("---")
    col_conseils, col_interdits = st.columns(2)

    with col_conseils:
        st.markdown("#### ✅ Aliments locaux hautement recommandés :")
        if "aliments_conseilles" in item_tranche:
            for alim in item_tranche["aliments_conseilles"]:
                st.markdown(f"- 🍲 **{alim}**")
        else:
            st.markdown("- 🤱 **Lait maternel exclusif à 100% (Aucun autre aliment)**")

    with col_interdits:
        st.markdown("#### 🚫 Pratiques et aliments formellement déconseillés :")
        for interdit in item_tranche.get("aliments_interdits", []):
            st.markdown(f"- ❌ *{interdit}*")

# =============================================================
# ONGLET 3 : RECETTES LOCALES ENRICHIES DU SÉNÉGAL
# =============================================================
with tab3:
    st.subheader("🍲 Guide des Recettes Fortifiées Locales (Casamance & Sénégal)")
    st.write("Recettes pédiatriques équilibrées à base d'ingrédients locaux sains, peu coûteux et très riches en micronutriments.")

    recette_noms = [r["nom"] for r in recettes]
    recette_selection = st.selectbox("Choisissez une recette pédiatrique à préparer :", recette_noms)
    r = next(item for item in recettes if item["nom"] == recette_selection)

    st.markdown(f"### {r['nom']}")

    r_c1, r_c2, r_c3 = st.columns(3)
    with r_c1:
        st.info(f"👶 **Âge d'introduction :** {r['age_cible']}")
    with r_c2:
        st.warning(f"⏱️ **Temps de cuisson :** {r['temps_preparation']}")
    with r_c3:
        st.success(f"💰 **Coût :** {r['cout']}")

    st.markdown(f"**🌟 Valeur Nutritionnelle OMS :** {r['valeur_nutritionnelle']}")

    col_rec_ing, col_rec_prep = st.columns([1, 2])
    with col_rec_ing:
        st.markdown("#### 🛒 Ingrédients locaux :")
        for ing in r["ingredients"]:
            st.markdown(f"- {ing}")

    with col_rec_prep:
        st.markdown("#### 👩‍🍳 Préparation étape par étape :")
        for etape in r["etapes"]:
            st.write(etape)

    st.markdown(f"> 💡 **Conseil d'expert OMS :** {r['astuce_oms']}")

# =============================================================
# ONGLET 4 : HYGIÈNE & PRÉVENTION DE LA MALNUTRITION
# =============================================================
with tab4:
    st.subheader("🛡️ Hygiène du Sevrage & Dépistage Précoce")

    st.markdown("#### 💧 Les 4 Règles d'Or de l'Hygiène pour éviter les diarrhées mortelles")
    st.caption("Au Sénégal, la diarrhée du nourrisson lors de la diversification est souvent causée par le manque d'eau propre ou l'usage de biberons.")

    for rh in regles_hygiene:
        with st.expander(f"📌 {rh['regle']}", expanded=True):
            st.write(rh["detail"])

    st.markdown("---")
    st.markdown("#### 🔍 Signes d'alerte clinique de la malnutrition à surveiller chez l'enfant :")

    c_alerte1, c_alerte2 = st.columns(2)
    with c_alerte1:
        st.error("""
        **1. Le Kwashiorkor (Malnutrition par carence en protéines) :**
        - Enflure / œdème qui commence par le dos des deux pieds et des jambes (fait le test du godet : presser avec le pouce 3 secondes, l'empreinte reste marquée).
        - Visage boursouflé (« visage lunaire »).
        - Cheveux cassants, décolorés (roux ou grisâtres).
        - Tristesse, apathie et perte totale d'appétit.
        """)
    with c_alerte2:
        st.error("""
        **2. Le Marasme (Malnutrition par fonte énergétique totale) :**
        - Émaciation extrême : la peau sur les os, fonte visible des muscles des fesses (« culotte flottante »).
        - Côtes et os saillants bien visibles.
        - Visage de vieillard ridé.
        - Enfant anxieux et affamé au début, puis léthargique.
        """)

# =============================================================
# ONGLET 5 : FICHE BILAN NUTRITIONNEL TÉLÉCHARGEABLE (TXT + PDF)
# =============================================================
with tab5:
    st.subheader("📄 Fiche Bilan Nutritionnelle Personnalisée")
    st.write("Générez et téléchargez le compte-rendu pour le suivi de l'enfant ou pour l'équipe du poste de santé.")

    taille_txt = f"{taille_cm:.1f} cm" if taille_cm else "Non renseignée"
    fiche_texte = f"""======================================================================
               FICHE DE SUIVI NUTRITIONNEL PÉDIATRIQUE (OMS)
                          PLATEFORME MAMACARE IA
======================================================================

1. IDENTITÉ DE L'ENFANT
----------------------------------------------------------------------
Prénom / Pseudonyme : {nom_enfant}
Sexe                : {sexe_label}
Âge actuel          : {age_mois:.1f} mois
Poids mesuré        : {poids_actuel:.1f} kg
Taille mesurée      : {taille_txt}

2. ANALYSE SELON LES REPÈRES DE L'OMS (INDICATEUR DE SUIVI)
----------------------------------------------------------------------
Poids Médian de référence (OMS)   : {seuils['mediane']:.1f} kg
Seuil Insuffisance Modérée (-2SD) : {seuils['sd2neg']:.1f} kg
Seuil Alerte Sévère (-3SD)        : {seuils['sd3neg']:.1f} kg
Z-score estimé (Poids/Âge)        : {statut['z_score']:+.2f} SD
Écart par rapport à la médiane    : {ecart_kg:+.1f} kg

3. INDICATEUR ET ORIENTATION (NE CONSTITUE PAS UN DIAGNOSTIC)
----------------------------------------------------------------------
Indicateur : {statut['statut']}
Détail     : {statut['message']}
Conduite recommandée :
{statut['action']}

4. CONSEILS ALIMENTAIRES POUR CET ÂGE ({item_tranche['tranche']})
----------------------------------------------------------------------
Titre : {item_tranche['titre']}
Recommandation officielle :
{item_tranche['recommandation_fr']}

Recommandation en Wolof :
{item_tranche['recommandation_wo']}

Fréquence recommandée : {item_tranche.get('frequence', 'Selon besoin')}
Consistance adaptée   : {item_tranche.get('consistance', 'Aliments sains')}

5. RECETTE LOCALE CASAMANÇAISE CONSEILLÉE
----------------------------------------------------------------------
Nom de la recette : {r['nom']}
Ingrédients :
{chr(10).join(['- ' + ing for ing in r['ingredients']])}

Préparation :
{chr(10).join([etape for etape in r['etapes']])}

MENTION : Document de suivi généré par MamaCare IA. Ne remplace pas le carnet
de santé officiel ni une consultation médicale.
======================================================================
"""

    st.text_area("Aperçu de la fiche récapitulative :", value=fiche_texte, height=320)

    col_dl1, col_dl2 = st.columns(2)
    with col_dl1:
        try:
            pdf_nutri = generer_pdf_fiche_nutrition(
                prenom=nom_enfant,
                sexe_label=sexe_label,
                age_mois=age_mois,
                date_naissance=dob_str,
                poids_kg=poids_actuel,
                taille_cm=taille_cm,
                seuils=seuils,
                statut=statut,
                mesures_historique=mesures_historique,
                tranche_info=item_tranche,
            )
            st.download_button(
                label=f"📄 Télécharger la Fiche Nutrition de {nom_enfant} (PDF imprimable)",
                data=pdf_nutri,
                file_name=f"Fiche_Nutrition_MamaCare_{nom_enfant}_{int(age_mois)}mois.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        except Exception as err:
            st.error(f"Erreur lors de la génération du PDF : {err}")
    with col_dl2:
        st.download_button(
            label=f"📥 Télécharger la Fiche Nutrition de {nom_enfant} (.txt)",
            data=fiche_texte,
            file_name=f"Fiche_Nutrition_MamaCare_{nom_enfant}_{int(age_mois)}mois.txt",
            mime="text/plain",
            use_container_width=True,
        )

st.markdown("---")
st.caption("MamaCare IA — Nutrition Pédiatrique & Suivi de Croissance OMS (indicateurs de suivi, ne remplace pas un avis médical)")
