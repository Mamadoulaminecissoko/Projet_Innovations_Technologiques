import streamlit as st
from utils.profile_ui import render_sidebar_profile_selector

st.set_page_config(
    page_title="MamaCare IA — Santé Maternelle & Pédiatrie",
    page_icon="🤱",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Barre latérale sobre et professionnelle
with st.sidebar:
    st.markdown("## 🤱 MamaCare IA")
    st.caption("Santé Maternelle & Pédiatrie (0–5 ans)")
    st.divider()
    st.markdown("**🌐 Langues disponibles :**")
    st.markdown("Français • Wolof • Pulaar • Sérère")
    st.divider()
    st.warning(
        "⚖️ **Charte Éthique OMS**\n\n"
        "Informer et orienter uniquement — **jamais diagnostiquer** ni prescrire de médicament."
    )

render_sidebar_profile_selector()

# En-tête principal
st.title("🤱 MamaCare IA")
st.subheader("Plateforme multilingue d'accompagnement en santé maternelle et pédiatrique")
st.caption(
    "Recommandations basées sur les directives officielles de l'OMS, de l'UNICEF "
    "et du Ministère de la Santé et de l'Action Sociale du Sénégal."
)

st.info(
    "💡 **Accès rapide & inclusif :** Retrouvez des conseils fiables en **Français, Wolof, Pulaar et Sérère** "
    "pour le suivi quotidien des enfants de 0 à 5 ans."
)

st.markdown("### 🧭 Services disponibles")

col1, col2, col3 = st.columns(3)

with col1:
    with st.container(border=True):
        st.markdown("#### 💬 Assistant IA")
        st.write(
            "Posez vos questions par écrit ou à la voix et obtenez des réponses validées "
            "avec lecture audio dans votre langue."
        )
        st.page_link("pages/1_Chatbot_IA.py", label="Ouvrir l'Assistant IA →", use_container_width=True)

with col2:
    with st.container(border=True):
        st.markdown("#### 🩺 Triage des Symptômes")
        st.write(
            "Évaluez rapidement les symptômes (protocole OMS/PCIME) pour distinguer "
            "les soins à domicile des signes d'urgence."
        )
        st.page_link("pages/2_Triage_Symptomes.py", label="Vérifier des symptômes →", use_container_width=True)

with col3:
    with st.container(border=True):
        st.markdown("#### 🥣 Nutrition Infantile")
        st.write(
            "Suivez la courbe de croissance Poids/Âge (OMS) et découvrez des recettes "
            "adaptées aux produits locaux sénégalais."
        )
        st.page_link("pages/3_Nutrition_OMS.py", label="Ouvrir le guide Nutrition →", use_container_width=True)

col4, col5 = st.columns(2)

with col4:
    with st.container(border=True):
        st.markdown("#### 💉 Carnet & Calendrier Vaccinal")
        st.write(
            "Suivez les vaccins gratuits du Programme Élargi de Vaccination (PEV) du Sénégal "
            "et générez des rappels personnalisés."
        )
        st.page_link("pages/4_Calendrier_Vaccinal.py", label="Consulter le Carnet Vaccinal →", use_container_width=True)

with col5:
    with st.container(border=True):
        st.markdown("#### 🔊 Conseils Vocaux Multilingues")
        st.write(
            "Écoutez les conseils essentiels (allaitement, SRO, urgences) directement "
            "en Français, Wolof, Pulaar et Sérère."
        )
        st.page_link("pages/5_Langues_Locales_Audio.py", label="Écouter les conseils audio →", use_container_width=True)

st.markdown("---")
st.caption("MamaCare IA — Outil d'information et d'orientation en santé maternelle et infantile. En cas d'urgence, contactez immédiatement le poste de santé le plus proche.")
