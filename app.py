import streamlit as st

st.set_page_config(
    page_title="MamaCare IA - Santé Maternelle & Pédiatrie",
    page_icon="🤱",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Barre latérale institutionnelle
with st.sidebar:
    st.markdown("## 🤱 MamaCare IA")
    st.caption("Université Assane Seck de Ziguinchor (UASZ)\nL3 Ingénierie Informatique — Groupe N° 10")
    st.divider()
    st.markdown("**👥 Équipe du projet :**")
    st.markdown(
        "- Mamadou SENE *(Chatbot IA)*\n"
        "- Mamadou Lamine CISSOKO *(Triage PCIME)*\n"
        "- Adja Fatou Binetou SARR *(Nutrition OMS)*\n"
        "- Colle SYLL *(Calendrier Vaccinal)*\n"
        "- Mame Diarra NDIAYE *(Langues & Audio)*"
    )
    st.divider()
    st.warning(
        "⚖️ **Charte Éthique OMS :**\n"
        "Informer et orienter, **jamais diagnostiquer** ni prescrire de médicament."
    )

# En-tête principal
st.title("🤱 MamaCare IA — Assistante Santé Maternelle & Pédiatrie")
st.caption("Plateforme multilingue (Français, Wolof, Pulaar, Sérère) basée sur les directives de l'OMS et du Ministère de la Santé du Sénégal.")

st.info(
    "💡 **Notre mission :** Briser la barrière linguistique et offrir aux mères un accès immédiat, "
    "fiable et vocal aux conseils de prévention pédiatrique (0 à 5 ans)."
)

st.markdown("### 🧭 Modules de la plateforme")

col1, col2, col3 = st.columns(3)

with col1:
    with st.container(border=True):
        st.markdown("### 💬 1. Chatbot IA Médical")
        st.caption("**Responsable : Mamadou SENE**")
        st.write(
            "Posez vos questions à l'écrit ou au micro à une IA encadrée par les directives "
            "de l'OMS et du Ministère de la Santé du Sénégal."
        )

with col2:
    with st.container(border=True):
        st.markdown("### 🩺 2. Triage des Symptômes")
        st.caption("**Responsable : Mamadou Lamine CISSOKO**")
        st.write(
            "Évaluation rapide selon le protocole OMS/PCIME (Vert, Jaune, Rouge) et "
            "orientation immédiate vers les centres de santé de Ziguinchor."
        )

with col3:
    with st.container(border=True):
        st.markdown("### 🥣 3. Nutrition Infantile OMS")
        st.caption("**Responsable : Adja Fatou Binetou SARR**")
        st.write(
            "Guide nutritionnel de 0 à 5 ans adapté aux aliments locaux sénégalais "
            "(rouye enrichi, bouye, niébé, moringa) et suivi Poids/Âge."
        )

col4, col5 = st.columns(2)

with col4:
    with st.container(border=True):
        st.markdown("### 💉 4. Calendrier Vaccinal PEV")
        st.caption("**Responsable : Colle SYLL**")
        st.write(
            "Carnet numérique et calcul automatique des échéances du Programme Élargi "
            "de Vaccination (PEV) du Sénégal avec rappels SMS/WhatsApp."
        )

with col5:
    with st.container(border=True):
        st.markdown("### 🔊 5. Langues Locales & Audio")
        st.caption("**Responsable : Mame Diarra NDIAYE**")
        st.write(
            "Conseils vocaux et écrits disponibles en **Français, Wolof, Pulaar et Sérère** "
            "pour les mères non francophones."
        )

st.markdown("---")
st.markdown("👉 **Utilisez le menu à gauche pour ouvrir l'un des 5 modules.**")
