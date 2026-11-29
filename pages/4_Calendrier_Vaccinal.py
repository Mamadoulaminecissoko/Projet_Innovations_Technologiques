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
from utils.ui_theme import inject_premium_theme, render_page_header

st.set_page_config(
    page_title="Carnet de Santé & Vaccination — MamaCare IA",
    page_icon="🌿",
    layout="wide",
)

active_profile = inject_premium_theme(active_page="vaccins")

render_page_header(
    "Carnet de Santé & Vaccination",
    "Suivi chronologique du Programme Élargi de Vaccination (PEV) du Sénégal.",
    "vaccins",
    active_profile,
)

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "vaccins_pev_senegal.json")

try:
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
        calendrier = data.get("calendrier", [])
except (FileNotFoundError, json.JSONDecodeError) as err:
    st.error(f"Impossible de charger le calendrier vaccinal officiel : {err}")
    st.stop()

# --- Profil enfant synchronisé ---
if active_profile is not None:
    child_id = active_profile["id"]
    prenom_enfant = active_profile["pseudonyme"]
    sexe_enfant = "Garçon" if active_profile["sexe"] == "garcon" else "Fille"
    date_naissance = date.fromisoformat(active_profile["date_naissance"])
else:
    child_id = None
    with st.container(border=True):
        st.markdown('<div class="mc-step-title">Profil de l\'enfant</div>', unsafe_allow_html=True)
        col1, col2, col3 = st.columns([2, 1.5, 2])
        with col1:
            prenom_enfant = st.text_input("Prénom du bébé", value="Moussa")
        with col2:
            sexe_enfant = st.selectbox("Sexe", ["Garçon", "Fille"])
        with col3:
            date_naissance = st.date_input("Date de naissance", value=date.today() - timedelta(days=75), max_value=date.today())
        if st.button("Enregistrer ce profil pour sauvegarder les vaccins", type="primary"):
            try:
                new_id = create_profile(prenom_enfant, sexe_enfant, date_naissance)
                st.session_state["active_child_id"] = new_id
                st.success("Profil enregistré.")
                st.rerun()
            except ValueError as err:
                st.error(str(err))

try:
    age_info = calculer_age_enfant(date_naissance)
except ValueError as err:
    st.error(str(err))
    st.stop()

if child_id is not None:
    doses_enregistrees = get_vaccinations(child_id)
else:
    if "vaccins_session_dict" not in st.session_state:
        st.session_state["vaccins_session_dict"] = {}
    doses_enregistrees = st.session_state["vaccins_session_dict"]

eval_pev = evaluer_calendrier_pev(date_naissance, calendrier, doses_enregistrees)

# --- Tableau de bord résumé du carnet + Export PDF ---
k1, k2, k3, k4 = st.columns([1.2, 1.2, 1.2, 1.6])
k1.metric("Doses reçues", f"{eval_pev['doses_recues']} / {eval_pev['total_doses']}")
k2.metric("Doses en retard", str(eval_pev["doses_en_retard"]))
k3.metric("Doses à venir", str(eval_pev["doses_a_venir"]))
with k4:
    try:
        pdf_bytes = generer_pdf_carnet_vaccinal(prenom_enfant, sexe_enfant, date_naissance, age_info, eval_pev)
        st.write("")
        st.download_button(
            label="Exporter le Carnet (PDF)",
            data=pdf_bytes,
            file_name=f"Carnet_Vaccinal_MamaCare_{prenom_enfant}.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )
    except Exception as err:
        st.error(f"Erreur PDF : {err}")

st.progress(eval_pev["pourcentage"] / 100)
st.caption(
    f"Couverture actuelle : **{eval_pev['pourcentage']}%** • "
    f"{prenom_enfant} ({sexe_enfant}, {age_info['mois']} mois / {age_info['jours']} jours)"
)

if eval_pev["etapes_en_retard"]:
    st.markdown(
        f'<div class="mc-alert-red">'
        f'<h3>Rattrapage vaccinal recommandé ({eval_pev["doses_en_retard"]} dose(s) en retard)</h3>'
        f'<p>Présentez-vous au poste de santé avec le carnet officiel : la vaccination est gratuite et on ne recommence jamais à zéro.</p>'
        f'</div>',
        unsafe_allow_html=True,
    )
elif eval_pev["prochain_rdv"]:
    step_p, date_p = eval_pev["prochain_rdv"]
    jours_restants = max(0, (date_p - date.today()).days)
    st.markdown(
        f'<div class="mc-alert-green">'
        f'<h3>Prochaine échéance : {step_p["etape"]}</h3>'
        f'<p>Prévue le <strong>{date_p.strftime("%d/%m/%Y")}</strong> (dans {jours_restants} jour(s)).</p>'
        f'</div>',
        unsafe_allow_html=True,
    )

# --- Timeline chronologique PEV ---
st.markdown('<div class="mc-section-title" style="margin:1.1rem 0 0.65rem 0;">Calendrier chronologique PEV Sénégal</div>', unsafe_allow_html=True)

for etape in eval_pev["etapes"]:
    date_prevue = etape["date_prevue"]
    statut_etape = etape["statut"]

    if statut_etape == "RECUE":
        pill_html = '<span class="mc-status-pill mc-status-done">Reçue</span>'
        label_prefix = "Validé"
    elif statut_etape == "EN_RETARD":
        pill_html = '<span class="mc-status-pill mc-status-late">En retard</span>'
        label_prefix = "En retard"
    else:
        pill_html = '<span class="mc-status-pill mc-status-upcoming">À venir</span>'
        label_prefix = "À venir"

    with st.expander(
        f"{etape['etape']}  •  Échéance : {date_prevue.strftime('%d/%m/%Y')}  ({label_prefix})",
        expanded=(statut_etape == "EN_RETARD"),
    ):
        st.markdown(
            f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.5rem;">'
            f'<span style="font-size:0.84rem;color:#71817B;">Âge recommandé : <strong>{etape["age_cible_label"]}</strong></span>'
            f'{pill_html}'
            f'</div>',
            unsafe_allow_html=True,
        )

        for dose in etape["doses"]:
            cle_vaccin = dose["cle"]
            est_fait = dose["statut"] == "RECUE"
            col_chk, col_dt = st.columns([3.2, 1.8])

            with col_chk:
                check = st.checkbox(
                    f"**{dose['nom']}** — {dose['protection']}",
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
                        "Date réelle",
                        value=default_admin_date,
                        min_value=date_naissance,
                        max_value=date.today(),
                        key=f"vax_dt_{child_id}_{cle_vaccin}",
                        label_visibility="collapsed",
                    )
                else:
                    date_admin = None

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

# --- Rappels & Informations utiles ---
st.write("")
col_rem, col_faq = st.columns([1.3, 1.0], gap="large")

with col_rem:
    with st.container(border=True):
        st.markdown('<div class="mc-step-title">Aperçu de rappel personnalisé</div>', unsafe_allow_html=True)
        c_l, c_c = st.columns(2)
        with c_l:
            langue_sms = st.selectbox("Langue", ["Français", "Wolof"], key="vax_sms_lang")
        with c_c:
            canal = st.selectbox("Canal", ["SMS", "WhatsApp", "Vocal"], key="vax_sms_canal")

        prochain_rdv = eval_pev["prochain_rdv"]
        cible_etape = prochain_rdv[0]["etape"] if prochain_rdv else "Vaccination à jour"
        cible_date = prochain_rdv[1].strftime("%d/%m/%Y") if prochain_rdv else "N/A"

        if langue_sms == "Français":
            message_texte = (
                f"Bonjour, rappel de santé pour {prenom_enfant} : le prochain vaccin ({cible_etape}) "
                f"est prévu le {cible_date}. La vaccination est gratuite au poste de santé. Pensez au carnet."
            )
        else:
            message_texte = (
                f"Nanga def Yaay ! Rappel wér-gi-yaram ngir {prenom_enfant} : ñaqam bi war ({cible_etape}) "
                f"mi ngi war a am ci bésu {cible_date}. Ñaq yi amul fey ci poste de santé bi."
            )

        st.text_area("Message préparé", value=message_texte, height=95, label_visibility="collapsed")
        if st.button("Préparer le rappel", use_container_width=True):
            st.success(f"Aperçu {canal} prêt à être transmis.")

with col_faq:
    with st.container(border=True):
        st.markdown('<div class="mc-step-title">Bon à savoir</div>', unsafe_allow_html=True)
        with st.expander("Fièvre légère après un vaccin"):
            st.write(
                "Une légère fièvre ou une sensibilité locale est fréquente. Découvrez légèrement le bébé, "
                "poursuivez l'allaitement et consultez si la fièvre dépasse 38,5 °C ou dure plus de 48h."
            )
        with st.expander("Vaccination gratuite à Ziguinchor"):
            st.write(
                "Disponible gratuitement dans les postes et centres de santé publics : "
                "Centre de Santé Silence, Postes de Néma, Lyndiane, Kandé, et Hôpital de la Paix."
            )
        st.caption("Vérifiez toujours les campagnes complémentaires sur le carnet de santé officiel.")
