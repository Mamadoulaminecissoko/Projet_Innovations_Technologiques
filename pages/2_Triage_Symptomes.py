import json
import os

import streamlit as st

from utils.database import add_triage_record, delete_triage_record, get_triage_history
from utils.medical_logic import evaluer_triage_pcime, grouper_structures_sante
from utils.ui_theme import inject_premium_theme, render_page_header

st.set_page_config(
    page_title="Triage des Symptômes — MamaCare IA",
    page_icon="🌿",
    layout="wide",
)

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "symptomes_pcime.json")
active_profile = inject_premium_theme(active_page="triage")


@st.cache_data
def charger_donnees():
    with open(DATA_PATH, "r", encoding="utf-8") as fichier:
        return json.load(fichier)


try:
    data = charger_donnees()
except (FileNotFoundError, json.JSONDecodeError):
    st.error("Impossible de charger les données du module de triage.")
    st.stop()

danger_signs = data.get("signes_generaux_danger_oms", [])
symptomes = data.get("symptomes_courants", [])
centres = data.get("centres_sante_ziguinchor", [])
centres_groupes = grouper_structures_sante(centres)


def afficher_structures_ziguinchor():
    st.markdown('<div class="mc-section-title" style="margin:1.1rem 0 0.6rem 0;">Structures sanitaires à Ziguinchor</div>', unsafe_allow_html=True)
    for categorie, liste in centres_groupes.items():
        if not liste:
            continue
        st.markdown(f'<div style="font-weight:700;font-size:0.9rem;color:#0B4F43;margin:0.65rem 0 0.35rem 0;">{categorie}</div>', unsafe_allow_html=True)
        for centre in liste:
            st.markdown(
                f"""
                <div class="mc-facility-card">
                    <div>
                        <div style="font-weight:700;font-size:0.94rem;color:#172B27;">{centre['nom']}</div>
                        <div style="font-size:0.82rem;color:#71817B;margin-top:0.15rem;">{centre['quartier']} &bull; {centre['type']}</div>
                    </div>
                    <a class="mc-facility-link" href="{centre['maps_url']}" target="_blank" rel="noopener">Localiser sur Maps →</a>
                </div>
                """,
                unsafe_allow_html=True,
            )


render_page_header(
    "Triage des Symptômes (PCIME)",
    "Évaluation structurée des signes d'alerte pour orienter les enfants de 0 à 5 ans.",
    "triage",
    active_profile,
)

st.markdown(
    '<div class="mc-ethic-strip">'
    'Ce module aide à reconnaître les signes nécessitant une consultation. '
    'Il ne réalise <strong>aucun diagnostic médical</strong>, ne prescrit aucun médicament et ne remplace pas un professionnel de santé.'
    '</div>',
    unsafe_allow_html=True,
)

default_age = 6
child_id = None
if active_profile is not None:
    child_id = active_profile["id"]
    default_age = min(60, int(active_profile["age_info"]["mois"]))

with st.form("formulaire_triage"):
    # Étape 1 : Informations enfant
    st.markdown('<div class="mc-step-title"><span class="mc-step-badge">1</span> Informations sur l\'enfant</div>', unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1:
        age_mois = st.number_input("Âge de l'enfant (en mois)", min_value=0, max_value=60, value=default_age, step=1)
    with col2:
        duree_jours = st.number_input("Durée des symptômes (en jours)", min_value=0, max_value=30, value=1, step=1)

    st.divider()

    # Étape 2 : Signes de danger
    st.markdown('<div class="mc-step-title"><span class="mc-step-badge">2</span> Signes de danger immédiat (Protocole OMS)</div>', unsafe_allow_html=True)
    st.caption("Si un signe ci-dessous est présent, n'attendez pas pour consulter une structure de santé.")

    dangers_coches = []
    d_col1, d_col2 = st.columns(2)
    for idx, signe in enumerate(danger_signs):
        target_col = d_col1 if idx % 2 == 0 else d_col2
        with target_col:
            wo_part = f" — {signe['label_wo']}" if signe.get("label_wo") else ""
            if st.checkbox(f"{signe['label_fr']}{wo_part}", key="danger_" + signe["code"]):
                dangers_coches.append(signe)

    st.divider()

    # Étape 3 : Autres symptômes
    st.markdown('<div class="mc-step-title"><span class="mc-step-badge">3</span> Autres symptômes observés</div>', unsafe_allow_html=True)
    symptomes_coches = []
    for symptome in symptomes:
        if st.checkbox(symptome["label_fr"], key="symptome_" + symptome["code"]):
            symptomes_coches.append(symptome)

    st.divider()

    c_save, c_btn = st.columns([2, 1.2], vertical_alignment="center")
    with c_save:
        sauvegarder_histo = st.checkbox("Conserver cette évaluation dans l'historique local (facultatif)", value=False)
    with c_btn:
        evaluation = st.form_submit_button("Évaluer les symptômes", use_container_width=True)

if evaluation:
    try:
        resultat = evaluer_triage_pcime(age_mois, duree_jours, dangers_coches, symptomes_coches)
    except ValueError as err:
        st.error(str(err))
        st.stop()

    niveau = resultat["niveau"]

    if niveau == "AUCUN":
        st.info(resultat["message"])
    elif niveau == "ROUGE":
        st.markdown(
            f'<div class="mc-alert-red"><h3>{resultat["titre"]}</h3><p>{resultat["message"]}</p></div>',
            unsafe_allow_html=True,
        )
        if resultat["signes_generaux"] or resultat["autres_signes_urgents"]:
            with st.container(border=True):
                st.markdown("**Signes urgents identifiés :**")
                for signe in resultat["signes_generaux"] + resultat["autres_signes_urgents"]:
                    st.write(f"- {signe['label_fr']}")
        afficher_structures_ziguinchor()
    elif niveau == "JAUNE":
        st.markdown(
            f'<div class="mc-alert-amber"><h3>{resultat["titre"]}</h3><p>{resultat["message"]}</p></div>',
            unsafe_allow_html=True,
        )
        for symptome in resultat["symptomes_courants"]:
            with st.container(border=True):
                st.markdown(f"**{symptome['label_fr']}**")
                st.write(symptome.get("conseil_fr", ""))
        afficher_structures_ziguinchor()
    else:
        st.markdown(
            f'<div class="mc-alert-green"><h3>{resultat["titre"]}</h3><p>{resultat["message"]}</p></div>',
            unsafe_allow_html=True,
        )
        for symptome in resultat["symptomes_courants"]:
            with st.container(border=True):
                st.markdown(f"**{symptome['label_fr']}**")
                st.write(symptome.get("conseil_fr", ""))

    if sauvegarder_histo and niveau != "AUCUN":
        signes_noms = [s["label_fr"] for s in dangers_coches] + [s["label_fr"] for s in symptomes_coches]
        add_triage_record(
            age_mois=int(age_mois),
            duree_jours=int(duree_jours),
            niveau_alerte=niveau,
            signes=signes_noms,
            resume=resultat["titre"],
            child_id=child_id,
        )
        st.caption("Évaluation enregistrée dans l'historique local.")

    st.write("")
    m1, m2 = st.columns(2)
    m1.metric("Âge évalué", f"{age_mois} mois")
    m2.metric("Durée déclarée", f"{duree_jours} jour(s)")

    st.caption(
        "Orientation fournie à titre préventif. Une absence de signe coché ne garantit pas l'absence de maladie."
    )

historique = get_triage_history(child_id=child_id)
if historique:
    st.write("")
    with st.expander(f"Historique des évaluations enregistrées ({len(historique)})", expanded=False):
        for rec in historique:
            c1, c2 = st.columns([5, 1])
            with c1:
                st.write(f"**{rec['date_evaluation']}** — {rec['resume']} ({rec['age_mois']} mois, {rec['duree_jours']} j)")
                if rec["signes"]:
                    st.caption("Signes : " + ", ".join(rec["signes"]))
            with c2:
                if st.button("Supprimer", key=f"del_triage_{rec['id']}", use_container_width=True):
                    delete_triage_record(rec["id"])
                    st.rerun()
