import json
import os
from datetime import date, timedelta

import streamlit as st

from utils.database import (
    calculer_age_enfant,
    create_profile,
    delete_vaccination,
    get_vaccinations,
    upsert_vaccination,
)
from utils.medical_logic import evaluer_calendrier_pev
from utils.pdf_export import generer_pdf_carnet_vaccinal
from utils.profile_ui import render_sidebar_profile_selector

st.set_page_config(
    page_title="4. Carnet & Calendrier Vaccinal - MamaCare IA",
    page_icon="💉",
    layout="wide",
)

# -------------------------------------------------------------
# TITRE ET EN-TÊTE DU MODULE
# -------------------------------------------------------------
st.title("💉 Carnet de Santé & Rappels Vaccinaux")
st.caption("Programme Élargi de Vaccination (PEV) — Ministère de la Santé du Sénégal")

st.markdown("""
Ce module permet aux mères et aux sages-femmes de suivre précisément les vaccins obligatoires et gratuits de l'enfant 
selon le calendrier officiel du Sénégal, de simuler des rappels SMS/WhatsApp et de calculer le taux de couverture vaccinale.
""")

active_profile = render_sidebar_profile_selector()

# -------------------------------------------------------------
# CHARGEMENT DES DONNÉES DU SÉNÉGAL
# -------------------------------------------------------------
DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "vaccins_pev_senegal.json")

calendrier = []
recommandation_cle = "La vaccination protège votre enfant. Elle est 100% gratuite dans tous les postes de santé du Sénégal."

try:
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
        calendrier = data.get("calendrier", [])
        recommandation_cle = data.get("recommandation_cle", recommandation_cle)
except (FileNotFoundError, json.JSONDecodeError) as err:
    st.error(f"Impossible de charger le calendrier vaccinal officiel : {err}")
    st.stop()

# -------------------------------------------------------------
# PROFIL DE L'ENFANT (SYNCHRONISÉ AVEC SQLITE)
# -------------------------------------------------------------
st.markdown("### 👶 Profil de l'enfant")

if active_profile is not None:
    child_id = active_profile["id"]
    prenom_enfant = active_profile["pseudonyme"]
    sexe_enfant = "Garçon" if active_profile["sexe"] == "garcon" else "Fille"
    date_naissance = date.fromisoformat(active_profile["date_naissance"])
    st.caption("Profil synchronisé automatiquement depuis la barre latérale (sauvegarde persistante activée).")
else:
    child_id = None
    with st.container():
        col1, col2, col3 = st.columns([2, 2, 2])
        with col1:
            prenom_enfant = st.text_input("Prénom du bébé :", value="Moussa")
        with col2:
            sexe_enfant = st.selectbox("Sexe :", ["Garçon", "Fille"])
        with col3:
            date_naissance = st.date_input(
                "Date de naissance :",
                value=date.today() - timedelta(days=75),
                max_value=date.today(),
            )
    if st.button("💾 Enregistrer ce profil pour conserver les vaccins"):
        try:
            new_id = create_profile(prenom_enfant, sexe_enfant, date_naissance)
            st.session_state["active_child_id"] = new_id
            st.success("Profil enregistré ! Vos vaccinations seront désormais sauvegardées.")
            st.rerun()
        except ValueError as err:
            st.error(str(err))

# Calcul exact de l'âge
try:
    age_info = calculer_age_enfant(date_naissance)
except ValueError as err:
    st.error(f"⚠️ {err}")
    st.stop()

st.info(
    f"📌 **{prenom_enfant}** ({sexe_enfant}) est âgé(e) de : **{age_info['jours']} jours** "
    f"(soit **{age_info['semaines']} semaines** / **{age_info['mois']} mois**)."
)

# -------------------------------------------------------------
# RÉCUPÉRATION DES VACCINS ENREGISTRÉS (SQLITE OU SESSION)
# -------------------------------------------------------------
if child_id is not None:
    doses_enregistrees = get_vaccinations(child_id)
else:
    if "vaccins_session_dict" not in st.session_state:
        st.session_state["vaccins_session_dict"] = {}
    doses_enregistrees = st.session_state["vaccins_session_dict"]

eval_pev = evaluer_calendrier_pev(date_naissance, calendrier, doses_enregistrees)

# -------------------------------------------------------------
# STATISTIQUES & COUVERTURE VACCINALE
# -------------------------------------------------------------
st.markdown("### 📊 Couverture vaccinale actuelle")
st.progress(eval_pev["pourcentage"] / 100)
st.caption(
    f"**{eval_pev['doses_recues']} / {eval_pev['total_doses']} doses administrées ({eval_pev['pourcentage']}%)** "
    f"• En retard : **{eval_pev['doses_en_retard']}** • À venir : **{eval_pev['doses_a_venir']}**"
)

st.markdown("---")

# -------------------------------------------------------------
# CALENDRIER PEV DÉTAILLÉ (DATES RÉELLES + PERSISTANCE)
# -------------------------------------------------------------
st.markdown("### 📅 Calendrier Vaccinal Officiel (PEV Sénégal)")
st.caption("Cochez les vaccins reçus et indiquez la date réelle d'administration (sauvegarde automatique) :")

for etape in eval_pev["etapes"]:
    date_prevue = etape["date_prevue"]
    statut_etape = etape["statut"]

    if statut_etape == "RECUE":
        badge = "🟢 VALIDÉ"
    elif statut_etape == "EN_RETARD":
        badge = "🔴 EN RETARD / DÛ MAINTENANT"
    else:
        badge = "⏳ PROGRAMMÉ"

    with st.expander(
        f"{badge} — {etape['etape']} (Prévu le : {date_prevue.strftime('%d/%m/%Y')})",
        expanded=(statut_etape == "EN_RETARD"),
    ):
        st.write(f"**Âge recommandé :** {etape['age_cible_label']}")
        st.write("**Vaccins de cette étape :**")

        for dose in etape["doses"]:
            cle_vaccin = dose["cle"]
            est_fait = dose["statut"] == "RECUE"
            col_chk, col_dt = st.columns([3, 2])

            with col_chk:
                check = st.checkbox(
                    f"**{dose['nom']}** — Protège contre : *{dose['protection']}*",
                    value=est_fait,
                    key=f"vax_chk_{child_id}_{cle_vaccin}",
                )

            default_admin_date = (
                date.fromisoformat(dose["date_administration"])
                if dose.get("date_administration")
                else min(date.today(), max(date_naissance, date_prevue))
            )

            with col_dt:
                if check:
                    date_admin = st.date_input(
                        "Date réelle :",
                        value=default_admin_date,
                        min_value=date_naissance,
                        max_value=date.today(),
                        key=f"vax_dt_{child_id}_{cle_vaccin}",
                        label_visibility="collapsed",
                    )
                else:
                    date_admin = None

            # Persistance immédiate si changement d'état ou de date
            if check and (not est_fait or (date_admin and date_admin.isoformat() != dose.get("date_administration"))):
                if child_id is not None:
                    upsert_vaccination(child_id, cle_vaccin, etape["etape"], dose["nom"], date_admin)
                else:
                    st.session_state["vaccins_session_dict"][cle_vaccin] = {
                        "vaccine_key": cle_vaccin,
                        "etape": etape["etape"],
                        "vaccin_nom": dose["nom"],
                        "date_administration": date_admin.isoformat(),
                    }
                st.rerun()
            elif not check and est_fait:
                if child_id is not None:
                    delete_vaccination(child_id, cle_vaccin)
                else:
                    st.session_state["vaccins_session_dict"].pop(cle_vaccin, None)
                st.rerun()

# -------------------------------------------------------------
# EXPORT PDF IMPRIMABLE DU CARNET VACCINAL
# -------------------------------------------------------------
st.markdown("---")
st.markdown("### 📄 Récapitulatif & Exportation du Carnet (PDF)")
try:
    pdf_bytes = generer_pdf_carnet_vaccinal(
        prenom=prenom_enfant,
        sexe=sexe_enfant,
        date_naissance=date_naissance,
        age_info=age_info,
        eval_pev=eval_pev,
    )
    st.download_button(
        label=f"📥 Télécharger le Carnet Vaccinal de {prenom_enfant} (PDF imprimable)",
        data=pdf_bytes,
        file_name=f"Carnet_Vaccinal_MamaCare_{prenom_enfant}.pdf",
        mime="application/pdf",
    )
except Exception as err:
    st.error(f"Erreur lors de la génération du PDF : {err}")

# -------------------------------------------------------------
# ALERTES & SIMULATEUR DE RAPPEL SMS / WHATSAPP
# -------------------------------------------------------------
st.markdown("---")
st.markdown("### 🔔 Alertes et Rappels Automatiques")

if eval_pev["etapes_en_retard"]:
    st.error(
        f"⚠️ **ATTENTION :** {len(eval_pev['etapes_en_retard'])} étape(s) vaccinale(s) accuse(nt) un retard "
        f"({eval_pev['doses_en_retard']} dose(s)). Rendez-vous au poste de santé le plus proche avec le carnet de santé."
    )
elif eval_pev["prochain_rdv"]:
    step_p, date_p = eval_pev["prochain_rdv"]
    jours_restants = (date_p - date.today()).days
    st.success(
        f"✅ Prochaine séance : **{step_p['etape']}** prévue le **{date_p.strftime('%d/%m/%Y')}** "
        f"(dans {max(0, jours_restants)} jours)."
    )
else:
    st.success("🎉 Toutes les doses du calendrier PEV référencées dans ce carnet sont enregistrées.")

# Générateur de notification pour la mère
st.markdown("#### 📲 Simuler un Rappel pour la maman")
col_lang, col_canal = st.columns(2)
with col_lang:
    langue_sms = st.selectbox("Langue du rappel :", ["Français", "Wolof"])
with col_canal:
    canal = st.selectbox("Canal d'envoi :", ["SMS Classique", "Message WhatsApp", "Message Vocal"])

prochain_rdv = eval_pev["prochain_rdv"]
cible_etape = prochain_rdv[0]["etape"] if prochain_rdv else "Vaccination à jour"
cible_date = prochain_rdv[1].strftime("%d/%m/%Y") if prochain_rdv else "N/A"

if langue_sms == "Français":
    message_texte = (
        f"Salam Mme ! Rappel de santé pour {prenom_enfant} : "
        f"son prochain vaccin ({cible_etape}) est prévu pour le {cible_date}. "
        f"La vaccination protège contre les maladies graves et est ENTIÈREMENT GRATUITE au poste de santé. "
        f"N'oubliez pas d'apporter son carnet de santé."
    )
else:
    message_texte = (
        f"Nanga def Yaay ! Rappel wér-gi-yaram ngir {prenom_enfant} : "
        f"ñaqam bi war ({cible_etape}) mi ngi war a am ci bésu {cible_date}. "
        f"Ñaq yi amul benn fey ci poste de santé bi, te dafay aar sa doom ci feebar yu tar. "
        f"Bul fatte yóbbaale carnet de santé bi."
    )

st.text_area("Aperçu du message généré automatiquement :", value=message_texte, height=110)

if st.button("🚀 Déclencher la simulation d'envoi"):
    st.success(f"Simulation enregistrée ({canal}) : aperçu prêt à être transmis.")
    st.balloons()

# -------------------------------------------------------------
# FOIRE AUX QUESTIONS & CENTRES DE SANTÉ LOCAUX (ZIGUINCHOR)
# -------------------------------------------------------------
st.markdown("---")
st.markdown("### 🏥 Bon à savoir pour les mamans")

with st.expander("❓ Mon enfant a un peu de fièvre après le vaccin, que faire ?"):
    st.write("""
    Une légère fièvre ou une petite douleur à l'endroit de la piqûre est une réaction normale qui prouve que le corps fabrique ses défenses.
    - Déshabillez un peu le bébé.
    - Donnez-lui le sein souvent.
    - Si la fièvre dépasse 38,5°C ou dure plus de 48h, demandez conseil à la sage-femme du poste de santé.
    """)

with st.expander("❓ Où faire vacciner mon enfant à Ziguinchor ?"):
    st.write("""
    La vaccination est disponible **gratuitement** dans tous les centres publics :
    - **Centre de Santé de Silence** (Ziguinchor Ville)
    - **Poste de santé de Néma**
    - **Poste de santé de Lyndiane**
    - **Poste de santé de Kandé**
    - **Hôpital de la Paix de Ziguinchor** (Service de Pédiatrie)
    """)

st.caption(
    "Note PEV Sénégal : ce calendrier reprend les principales étapes du PEV (naissance à 15 mois). "
    "Vérifiez toujours les campagnes complémentaires (ex. vitamine A, déparasitage, rappels locaux) sur le carnet officiel."
)
