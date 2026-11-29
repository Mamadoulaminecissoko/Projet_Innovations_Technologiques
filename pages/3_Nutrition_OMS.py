import json
import os
from datetime import date

import matplotlib.pyplot as plt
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

render_page_header(
    "Nutrition & Croissance OMS",
    "Suivi pondéral (0 à 5 ans) et valorisation des aliments locaux du Sénégal.",
    "nutrition",
    active_profile,
)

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

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Courbe & Mesures",
    "Guide Alimentaire",
    "Recettes Locales",
    "Hygiène & Prévention",
    "Fiche Bilan & PDF",
])

# =============================================================
# ONGLET 1 : SUIVI PONDÉRAL, HISTORIQUE & COURBE OMS
# =============================================================
with tab1:
    child_id = active_profile["id"] if active_profile else None
    mesures_historique = get_growth_measurements(child_id) if child_id is not None else []

    with st.container(border=True):
        st.markdown('<div class="mc-step-title">Saisie d\'une mesure de croissance</div>', unsafe_allow_html=True)

        if active_profile is not None:
            nom_enfant = active_profile["pseudonyme"]
            sexe_key = active_profile["sexe"]
            sexe_label = "Garçon" if sexe_key == "garcon" else "Fille"
            age_profil = min(60, int(active_profile["age_info"]["mois"]))
            dob_str = active_profile["date_naissance"]

            col_f1, col_f2, col_f3, col_f4 = st.columns([1.8, 1.5, 1.7, 2.0])
            with col_f1:
                date_mesure = st.date_input("Date de pesée", value=date.today(), max_value=date.today(), key="nutri_date")
                try:
                    age_calc = calculer_age_enfant(dob_str, reference_date=date_mesure)
                    age_mois = min(60.0, float(age_calc["mois_decimal"]))
                except ValueError:
                    age_mois = float(age_profil)
            with col_f2:
                default_poids = float(mesures_historique[-1]["poids_kg"]) if mesures_historique else 8.2
                poids_actuel = st.number_input("Poids (kg)", min_value=1.5, max_value=35.0, value=default_poids, step=0.1, key="nutri_poids")
            with col_f3:
                default_taille = float(mesures_historique[-1]["taille_cm"]) if (mesures_historique and mesures_historique[-1].get("taille_cm")) else 0.0
                taille_saisie = st.number_input("Taille (cm, optionnel)", min_value=0.0, max_value=140.0, value=default_taille, step=0.5, key="nutri_taille")
                taille_cm = taille_saisie if taille_saisie >= 25.0 else None
            with col_f4:
                note_mesure = st.text_input("Observation (optionnel)", value="", key="nutri_note")
                if st.button("Enregistrer la mesure", type="primary", key="nutri_save_btn", use_container_width=True):
                    try:
                        add_growth_measurement(child_id, date_mesure, age_mois, poids_actuel, taille_cm, note_mesure)
                        st.success("Mesure enregistrée dans l'historique.")
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))
        else:
            dob_str = None
            col_f1, col_f2, col_f3, col_f4 = st.columns([2, 1.5, 2, 1.5])
            with col_f1:
                nom_enfant = st.text_input("Prénom de l'enfant", value="Awa", key="nutri_nom")
            with col_f2:
                sexe_label = st.selectbox("Sexe", ["Fille", "Garçon"], key="nutri_sexe")
                sexe_key = "garcon" if "Garçon" in sexe_label else "fille"
            with col_f3:
                age_mois = float(st.slider("Âge (mois)", min_value=0, max_value=60, value=9, step=1, key="nutri_age"))
            with col_f4:
                poids_actuel = st.number_input("Poids (kg)", min_value=1.5, max_value=35.0, value=8.2, step=0.1, key="nutri_poids")
            taille_cm = None
            st.caption("Créez un profil enfant dans la barre latérale pour sauvegarder l'historique des pesées et tailles.")

    seuils = calculer_seuils_oms(age_mois, sexe_key, normes_oms)
    statut = evaluer_statut_nutritionnel(poids_actuel, seuils, nb_mesures=max(1, len(mesures_historique)))
    ecart_kg = poids_actuel - seuils["mediane"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Poids mesuré", f"{poids_actuel:.1f} kg")
    m2.metric("Médiane OMS", f"{seuils['mediane']:.1f} kg")
    signe = "+" if ecart_kg >= 0 else ""
    m3.metric("Z-score estimé", f"{statut['z_score']:+.2f} SD", delta=f"{signe}{ecart_kg:.1f} kg")
    m4.metric("Seuil -2SD OMS", f"{seuils['sd2neg']:.1f} kg")

    alert_cls = (
        "mc-alert-red" if statut["code"] == "ROUGE"
        else ("mc-alert-amber" if statut["code"] == "JAUNE" else "mc-alert-green")
    )
    st.markdown(
        f'<div class="{alert_cls}">'
        f'<h3>{statut["statut"]}</h3>'
        f'<p>{statut["message"]}<br/><strong>{statut["action"]}</strong></p>'
        f'</div>',
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.markdown('<div class="mc-step-title">Courbe de suivi Poids / Âge OMS (0 à 60 mois)</div>', unsafe_allow_html=True)

        fig, ax = plt.subplots(figsize=(10, 4.6))
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#F8FAF8")
        ages = seuils["ages_courbe"]
        sd3neg = seuils["sd3neg_courbe"]
        sd2neg = seuils["sd2neg_courbe"]
        med = seuils["mediane_courbe"]
        sd2pos = seuils["sd2pos_courbe"]

        ax.fill_between(ages, sd2neg, sd2pos, color="#EAF5F0", alpha=0.92, label="Zone de référence OMS (-2SD à +2SD)")
        ax.fill_between(ages, sd3neg, sd2neg, color="#FEF3C7", alpha=0.75, label="Alerte modérée (-3SD à -2SD)")
        ax.fill_between(ages, 0, sd3neg, color="#FEE2E2", alpha=0.65, label="Alerte sévère (<-3SD)")

        ax.plot(ages, med, color="#0B4F43", linewidth=2.2, linestyle="-", label="Médiane OMS (Référence)")
        ax.plot(ages, sd2neg, color="#D97706", linewidth=1.4, linestyle="--", label="Seuil -2 Écart-Type")
        ax.plot(ages, sd3neg, color="#DC2626", linewidth=1.4, linestyle="--", label="Seuil -3 Écart-Type")

        if len(mesures_historique) >= 2:
            ax.plot(
                [m["age_mois"] for m in mesures_historique],
                [m["poids_kg"] for m in mesures_historique],
                color="#167D68", linewidth=2.2, marker="o", markersize=6, zorder=4,
                label=f"Évolution enregistrée ({len(mesures_historique)} mesures)",
            )

        point_color = "#C81E1E" if statut["code"] == "ROUGE" else ("#B45309" if statut["code"] == "JAUNE" else ("#0B4F43" if statut["code"] == "VERT" else "#2563EB"))
        ax.scatter([age_mois], [poids_actuel], color=point_color, s=145, zorder=5, edgecolor="#FFFFFF", linewidth=2.2, label=f"Mesure actuelle ({poids_actuel:.1f} kg)")
        ax.annotate(
            f"{nom_enfant} ({poids_actuel:.1f} kg)",
            xy=(age_mois, poids_actuel),
            xytext=(min(age_mois + 2.0, 46), poids_actuel + 1.0),
            bbox=dict(boxstyle="round,pad=0.35", fc="#FFFFFF", ec=point_color, lw=1.3),
            arrowprops=dict(arrowstyle="->", connectionstyle="arc3,rad=0.18", color=point_color, lw=1.3),
            fontweight="bold", color="#172B27",
        )

        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#CBD5E1")
        ax.spines["bottom"].set_color("#CBD5E1")
        ax.set_xlabel("Âge de l'enfant (mois)", fontsize=9.5, color="#172B27")
        ax.set_ylabel("Poids (kg)", fontsize=9.5, color="#172B27")
        ax.set_xlim(0, 60)
        ax.set_ylim(0, max(26, float(poids_actuel + 3)))
        ax.grid(True, linestyle=":", color="#CBD5E1", alpha=0.7)
        ax.legend(loc="upper left", fontsize=8.2, frameon=True, facecolor="#FFFFFF", edgecolor="#E2ECE7")

        st.pyplot(fig)
        plt.close(fig)

    if mesures_historique:
        with st.expander(f"Historique des mesures enregistrées ({len(mesures_historique)})", expanded=False):
            for m in reversed(mesures_historique):
                c_txt, c_del = st.columns([5, 1])
                taille_str = f" • Taille : {m['taille_cm']:.1f} cm" if m.get("taille_cm") else ""
                note_str = f" — {m['notes']}" if m.get("notes") else ""
                with c_txt:
                    st.write(f"**{m['date_mesure']}** ({m['age_mois']:.1f} mois) : **{m['poids_kg']:.1f} kg**{taille_str}{note_str}")
                with c_del:
                    if st.button("Supprimer", key=f"del_meas_{m['id']}", use_container_width=True):
                        delete_growth_measurement(m["id"])
                        st.rerun()

# =============================================================
# ONGLET 2 : GUIDE ALIMENTAIRE OFFICIEL
# =============================================================
with tab2:
    options_tranches = [f"{t['tranche']} — {t['titre']}" for t in tranches_age]
    idx_default = 0 if age_mois <= 6 else (1 if age_mois <= 8 else (2 if age_mois <= 11 else (3 if age_mois <= 23 else min(4, len(options_tranches) - 1))))

    tranche_choisie = st.selectbox("Tranche d'âge à consulter", options_tranches, index=idx_default)
    item_tranche = tranches_age[options_tranches.index(tranche_choisie)]

    st.markdown(
        f'<div class="mc-card">'
        f'<span class="mc-status-pill mc-status-tag">{item_tranche.get("badge", item_tranche["tranche"])}</span>'
        f'<h3 style="margin:0.55rem 0 0.25rem 0;color:#0B4F43;">{item_tranche["titre"]} ({item_tranche["tranche"]})</h3>'
        f'</div>',
        unsafe_allow_html=True,
    )

    col_fr, col_wo = st.columns(2)
    with col_fr:
        with st.container(border=True):
            st.markdown("**Recommandation officielle (Français)**")
            st.write(item_tranche["recommandation_fr"])
    with col_wo:
        with st.container(border=True):
            st.markdown("**Recommandation en Wolof**")
            st.write(item_tranche["recommandation_wo"])

    c_f, c_c, c_q = st.columns(3)
    c_f.metric("Fréquence", item_tranche.get("frequence", "À la demande").split("(")[0].strip())
    c_c.metric("Consistance", item_tranche.get("consistance", "Adaptée").split("(")[0].strip()[:26])
    c_q.metric("Repère", "Colostrum / Lait" if "colostrum" in item_tranche else "Portion progressive")

    col_ok, col_no = st.columns(2)
    with col_ok:
        with st.container(border=True):
            st.markdown("**Aliments locaux recommandés**")
            for alim in item_tranche.get("aliments_conseilles", ["Lait maternel exclusif à 100 %"]):
                st.write(f"- {alim}")
    with col_no:
        with st.container(border=True):
            st.markdown("**Aliments et pratiques déconseillés**")
            for interdit in item_tranche.get("aliments_interdits", []):
                st.write(f"- {interdit}")

# =============================================================
# ONGLET 3 : RECETTES LOCALES ENRICHIES
# =============================================================
with tab3:
    recette_noms = [rec["nom"] for rec in recettes]
    recette_selection = st.selectbox("Choisir une recette pédiatrique locale", recette_noms)
    r = next(item for item in recettes if item["nom"] == recette_selection)

    r_c1, r_c2, r_c3 = st.columns(3)
    r_c1.metric("Âge d'introduction", r["age_cible"])
    r_c2.metric("Temps de cuisson", r["temps_preparation"])
    r_c3.metric("Coût estimé", r["cout"])

    st.markdown(f'<div class="mc-ethic-strip"><strong>Valeur nutritionnelle OMS :</strong> {r["valeur_nutritionnelle"]}</div>', unsafe_allow_html=True)

    col_ing, col_prep = st.columns([1, 1.8])
    with col_ing:
        with st.container(border=True):
            st.markdown("**Ingrédients locaux**")
            for ing in r["ingredients"]:
                st.write(f"- {ing}")
    with col_prep:
        with st.container(border=True):
            st.markdown("**Étapes de préparation**")
            for etape in r["etapes"]:
                st.write(etape)
            st.caption(f"Conseil OMS : {r['astuce_oms']}")

# =============================================================
# ONGLET 4 : HYGIÈNE & PRÉVENTION
# =============================================================
with tab4:
    st.markdown('<div class="mc-step-title">Règles essentielles d\'hygiène du sevrage</div>', unsafe_allow_html=True)
    for rh in regles_hygiene:
        with st.expander(rh["regle"], expanded=False):
            st.write(rh["detail"])

    st.markdown('<div class="mc-step-title" style="margin-top:1rem;">Signes cliniques de malnutrition à faire évaluer d\'urgence</div>', unsafe_allow_html=True)
    c_al1, c_al2 = st.columns(2)
    with c_al1:
        st.markdown(
            '<div class="mc-alert-red">'
            '<h3>Kwashiorkor (carence en protéines)</h3>'
            '<p>Œdèmes symétriques sur le dos des pieds et jambes, visage gonflé, cheveux cassants ou décolorés, perte d\'appétit et apathie.</p>'
            '</div>',
            unsafe_allow_html=True,
        )
    with c_al2:
        st.markdown(
            '<div class="mc-alert-red">'
            '<h3>Marasme (fonte énergétique sévère)</h3>'
            '<p>Amaigrissement extrême, fonte musculaire visible, côtes saillantes, visage creusé et grande fatigue.</p>'
            '</div>',
            unsafe_allow_html=True,
        )

# =============================================================
# ONGLET 5 : FICHE BILAN & EXPORT PDF
# =============================================================
with tab5:
    taille_txt = f"{taille_cm:.1f} cm" if taille_cm else "Non renseignée"
    fiche_texte = (
        f"FICHE DE SUIVI NUTRITIONNEL PÉDIATRIQUE (OMS) — MAMACARE IA\n"
        f"Enfant : {nom_enfant} ({sexe_label}) | Âge : {age_mois:.1f} mois\n"
        f"Poids : {poids_actuel:.1f} kg | Taille : {taille_txt}\n"
        f"Médiane OMS : {seuils['mediane']:.1f} kg | Z-score estimé : {statut['z_score']:+.2f} SD\n"
        f"Indicateur : {statut['statut']}\n"
        f"Orientation : {statut['action']}\n"
        f"Tranche alimentaire : {item_tranche['tranche']} — {item_tranche['titre']}\n"
        f"Recette conseillée : {r['nom']}\n\n"
        f"MENTION : Document de suivi personnel généré par MamaCare IA. Ne remplace pas le carnet officiel ni un avis médical.\n"
    )

    with st.container(border=True):
        st.markdown('<div class="mc-step-title">Exporter le bilan de suivi nutritionnel</div>', unsafe_allow_html=True)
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
                    label=f"Télécharger la Fiche PDF ({nom_enfant})",
                    data=pdf_nutri,
                    file_name=f"Fiche_Nutrition_MamaCare_{nom_enfant}_{int(age_mois)}mois.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                )
            except Exception as err:
                st.error(f"Erreur lors de la génération du PDF : {err}")
        with col_dl2:
            st.download_button(
                label=f"Télécharger la Fiche Texte (.txt)",
                data=fiche_texte,
                file_name=f"Fiche_Nutrition_MamaCare_{nom_enfant}_{int(age_mois)}mois.txt",
                mime="text/plain",
                use_container_width=True,
            )

        st.text_area("Aperçu du récapitulatif", value=fiche_texte, height=220)
