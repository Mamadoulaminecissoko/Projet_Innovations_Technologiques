import json
import os

import streamlit as st

from utils.database import add_triage_record, delete_triage_record, get_triage_history
from utils.medical_logic import evaluer_triage_pcime, grouper_structures_sante
from utils.profile_ui import render_sidebar_profile_selector

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Triage pédiatrique | MamaCare IA",
    page_icon="🩺",
    layout="wide",
)

DATA_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "data",
    "symptomes_pcime.json",
)

st.markdown("""
<style>
    .main-title {
        color: #176B87;
        font-size: 32px;
        font-weight: 800;
    }
    .subtitle {
        color: #64748b;
        font-size: 15px;
    }
    .section-title {
        color: #176B87;
        font-size: 21px;
        font-weight: 700;
    }
    div.stButton > button {
        background-color: #176B87;
        color: white;
        border-radius: 10px;
        padding: 12px 20px;
        font-weight: bold;
        border: none;
        width: 100%;
    }
    div.stButton > button:hover {
        background-color: #12536a;
        color: white;
    }
</style>
""", unsafe_allow_html=True)

active_profile = render_sidebar_profile_selector()


# --------------------------------------------------
# CHARGEMENT DES DONNEES
# --------------------------------------------------

@st.cache_data
def charger_donnees():
    with open(DATA_PATH, "r", encoding="utf-8") as fichier:
        return json.load(fichier)


try:
    data = charger_donnees()
except (FileNotFoundError, json.JSONDecodeError):
    st.error("Impossible de charger les données du module.")
    st.stop()


danger_signs = data.get("signes_generaux_danger_oms", [])
symptomes = data.get("symptomes_courants", [])
centres = data.get("centres_sante_ziguinchor", [])
centres_groupes = grouper_structures_sante(centres)


def afficher_structures_ziguinchor():
    st.markdown("### 🏥 Structures sanitaires référencées à Ziguinchor")
    st.warning(
        "Recherchez une structure capable de prendre en charge une urgence pédiatrique. "
        "Ne retardez pas la recherche d'une aide médicale pour remplir ce formulaire."
    )
    for categorie, liste in centres_groupes.items():
        if not liste:
            continue
        st.markdown(f"#### {categorie}")
        for centre in liste:
            with st.container(border=True):
                st.markdown("**🏥 " + centre["nom"] + "**")
                st.write("Type : " + centre["type"])
                st.write("Localisation : " + centre["quartier"])
                st.markdown(f"[📍 Ouvrir dans Google Maps (si connecté)]({centre['maps_url']})")


# --------------------------------------------------
# EN-TETE
# --------------------------------------------------

st.markdown(
    '<div class="main-title">🩺 MamaCare IA</div>',
    unsafe_allow_html=True,
)

st.subheader("Triage des symptômes pédiatriques")

st.markdown(
    '<div class="subtitle">'
    'Assistant d’orientation sanitaire '
    'pour les enfants de 0 à 5 ans.'
    '</div>',
    unsafe_allow_html=True,
)

st.divider()

st.info(
    "Ce module aide à reconnaître certains signes nécessitant "
    "une consultation. Il ne réalise aucun diagnostic médical, "
    "ne prescrit aucun médicament et ne remplace pas un professionnel de santé."
)

# --------------------------------------------------
# FORMULAIRE
# --------------------------------------------------

st.markdown(
    '<div class="section-title">👶 1. Informations sur l’enfant</div>',
    unsafe_allow_html=True,
)

default_age = 6
child_id = None
if active_profile is not None:
    child_id = active_profile["id"]
    default_age = min(60, int(active_profile["age_info"]["mois"]))
    st.caption(f"Âge pré-rempli depuis le profil actif : **{active_profile['pseudonyme']}** ({default_age} mois).")

with st.form("formulaire_triage"):

    col1, col2 = st.columns(2)

    with col1:
        age_mois = st.number_input(
            "Âge de l'enfant (en mois)",
            min_value=0,
            max_value=60,
            value=default_age,
            step=1,
        )

    with col2:
        duree_jours = st.number_input(
            "Durée de la maladie (en jours)",
            min_value=0,
            max_value=30,
            value=1,
            step=1,
        )

    st.divider()

    st.markdown(
        '<div class="section-title">'
        '🚨 2. Signes de danger'
        '</div>',
        unsafe_allow_html=True,
    )

    st.warning(
        "Cochez tous les signes observés. "
        "Si un signe de danger est présent, n'attendez pas "
        "le résultat du formulaire pour rechercher une aide médicale."
    )

    dangers_coches = []

    for signe in danger_signs:
        if st.checkbox(
            signe["label_fr"] + " (" + signe.get("label_wo", "") + ")",
            key="danger_" + signe["code"],
        ):
            dangers_coches.append(signe)

    st.divider()

    st.markdown(
        '<div class="section-title">'
        '🔍 3. Autres symptômes observés'
        '</div>',
        unsafe_allow_html=True,
    )

    symptomes_coches = []

    for symptome in symptomes:
        if st.checkbox(
            symptome["label_fr"],
            key="symptome_" + symptome["code"],
        ):
            symptomes_coches.append(symptome)

    st.divider()

    sauvegarder_histo = st.checkbox(
        "Conserver cette évaluation dans l'historique local (facultatif)",
        value=False,
    )

    evaluation = st.form_submit_button(
        "🔎 ÉVALUER LES SYMPTÔMES"
    )

# --------------------------------------------------
# ANALYSE ET ORIENTATION (MOTEUR PRIORITAIRE PCIME)
# --------------------------------------------------

if evaluation:
    st.divider()

    try:
        resultat = evaluer_triage_pcime(age_mois, duree_jours, dangers_coches, symptomes_coches)
    except ValueError as err:
        st.error(str(err))
        st.stop()

    niveau = resultat["niveau"]

    if niveau == "AUCUN":
        st.info(resultat["message"])
    elif niveau == "ROUGE":
        st.error(resultat["titre"])
        st.write(resultat["message"])

        if resultat["signes_generaux"]:
            st.markdown("### Signes généraux de danger sélectionnés")
            for signe in resultat["signes_generaux"]:
                st.write("- " + signe["label_fr"])

        if resultat["autres_signes_urgents"]:
            st.markdown("### Autres signes urgents sélectionnés")
            for signe in resultat["autres_signes_urgents"]:
                st.write("- " + signe["label_fr"])

        afficher_structures_ziguinchor()

    elif niveau == "JAUNE":
        st.warning(resultat["titre"])
        st.write(resultat["message"])
        for symptome in resultat["symptomes_courants"]:
            st.markdown("#### " + symptome["label_fr"])
            st.write(symptome.get("conseil_fr", ""))
        afficher_structures_ziguinchor()

    else:
        st.success(resultat["titre"])
        st.write(resultat["message"])
        for symptome in resultat["symptomes_courants"]:
            st.write("- " + symptome["label_fr"])
            st.write(symptome.get("conseil_fr", ""))

    # Sauvegarde facultative dans l'historique SQLite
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
        st.caption("✅ Évaluation enregistrée dans l'historique local.")

    # --------------------------------------------------
    # RÉSUMÉ DE L'ÉVALUATION
    # --------------------------------------------------

    st.divider()
    st.markdown("### 📋 Résumé de l'évaluation")

    col_age, col_duree = st.columns(2)
    with col_age:
        st.metric("Âge de l'enfant", str(age_mois) + " mois")
    with col_duree:
        st.metric("Durée de la maladie", str(duree_jours) + " jour(s)")

    st.caption(
        "Résultat fourni à titre d'orientation uniquement. "
        "Cet outil ne remplace pas une évaluation médicale. "
        "Une absence de signe sélectionné ne garantit pas l'absence de maladie."
    )

# --------------------------------------------------
# HISTORIQUE FACULTATIF DES ÉVALUATIONS
# --------------------------------------------------
historique = get_triage_history(child_id=child_id)
if historique:
    st.divider()
    with st.expander(f"🕒 Historique des évaluations enregistrées ({len(historique)})", expanded=False):
        for rec in historique:
            c1, c2 = st.columns([5, 1])
            with c1:
                st.write(
                    f"**{rec['date_evaluation']}** — {rec['resume']} "
                    f"(Âge : {rec['age_mois']} mois, Durée : {rec['duree_jours']} j)"
                )
                if rec["signes"]:
                    st.caption("Signes : " + ", ".join(rec["signes"]))
            with c2:
                if st.button("🗑️", key=f"del_triage_{rec['id']}"):
                    delete_triage_record(rec["id"])
                    st.rerun()
