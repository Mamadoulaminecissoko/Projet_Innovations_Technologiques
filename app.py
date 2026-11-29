import base64
from pathlib import Path

import streamlit as st

from utils.ui_theme import ICONS, inject_premium_theme

st.set_page_config(
    page_title="MamaCare IA — Santé Maternelle & Pédiatrie",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

PROJECT_ROOT = Path(__file__).resolve().parent
HERO_IMG_PATH = PROJECT_ROOT / "assets" / "images" / "hero_mother_child.jpg"
AUDIO_DIR = PROJECT_ROOT / "assets" / "audio"

active_profile = inject_premium_theme(active_page="home")


@st.cache_data
def get_hero_image_b64() -> str | None:
    if HERO_IMG_PATH.is_file():
        return base64.b64encode(HERO_IMG_PATH.read_bytes()).decode("ascii")
    return None


# --- En-tête minimaliste ---
top_left, top_mid, top_right = st.columns([2.2, 1.5, 2.3])

with top_left:
    st.markdown(
        f'<div class="mc-pill">{ICONS["map_pin"]} <span>Ziguinchor, Sénégal</span></div>',
        unsafe_allow_html=True,
    )

with top_mid:
    lang_options = ["Français", "Wolof", "Pulaar", "Sérère"]
    default_lang_idx = lang_options.index(st.session_state.get("global_lang", "Français"))
    selected_lang = st.selectbox(
        "Langue",
        options=lang_options,
        index=default_lang_idx,
        key="home_lang_selector",
        label_visibility="collapsed",
    )
    st.session_state["global_lang"] = selected_lang

with top_right:
    if active_profile is not None:
        initial = active_profile["pseudonyme"][0].upper()
        sexe_txt = "Garçon" if active_profile["sexe"] == "garcon" else "Fille"
        age_m = active_profile.get("age_info", {}).get("mois", 0)
        profile_html = (
            f'<div style="display:flex;justify-content:flex-end;">'
            f'<div class="mc-profile-pill">'
            f'<span class="mc-avatar-dot">{initial}</span>'
            f'<div>'
            f'<div style="font-weight:700;font-size:0.86rem;line-height:1.15;color:#172B27;">{active_profile["pseudonyme"]}</div>'
            f'<div style="font-size:0.74rem;color:#71817B;">{age_m} mois &bull; {sexe_txt}</div>'
            f'</div>'
            f'</div></div>'
        )
    else:
        profile_html = (
            '<div style="display:flex;justify-content:flex-end;">'
            '<div class="mc-pill" style="color:#71817B;">Aucun profil actif &bull; Menu à gauche</div>'
            '</div>'
        )
    st.markdown(profile_html, unsafe_allow_html=True)

st.write("")

# --- Hero Section asymétrique ---
hero_left, hero_right = st.columns([1.15, 1.0], gap="large", vertical_alignment="center")

with hero_left:
    st.markdown(
        f"""
        <div class="mc-hero-greeting">
            <span>Bonjour, Maman !</span> {ICONS['heart']}
        </div>
        <div class="mc-hero-sub">
            Ensemble pour la santé et le bien-être de votre
            <span class="mc-gold-underline">enfant</span>
        </div>
        <div class="mc-hero-badge">
            {ICONS['shield_white']}
            <span>Une enfance en bonne santé, un avenir plus serein !</span>
        </div>
        <p style="margin-top:1rem;font-size:0.86rem;color:#71817B;max-width:440px;line-height:1.5;">
            Information et orientation en santé maternelle et pédiatrique (0–5 ans),
            basées sur les recommandations de l'OMS et du Ministère de la Santé du Sénégal.
        </p>
        """,
        unsafe_allow_html=True,
    )

with hero_right:
    hero_b64 = get_hero_image_b64()
    if hero_b64:
        st.markdown(
            f'<div class="mc-hero-photo-wrap">'
            f'<img src="data:image/jpeg;base64,{hero_b64}" alt="Mère sénégalaise et son enfant" />'
            f'</div>',
            unsafe_allow_html=True,
        )

# --- Accès rapide aux 5 services ---
st.markdown(
    f"""
    <div class="mc-section-header">
        <div class="mc-section-title">{ICONS['grid']} <span>Accès rapide</span></div>
        <span style="font-size:0.82rem;color:#167D68;font-weight:600;">5 services disponibles</span>
    </div>
    """,
    unsafe_allow_html=True,
)

services = [
    ("chat", "Assistant IA Multilingue", "Posez vos questions à l'écrit ou à la voix", "pages/1_Chatbot_IA.py", "tint-mint"),
    ("triage", "Triage des Symptômes", "Vérifiez les signes d'alerte PCIME", "pages/2_Triage_Symptomes.py", ""),
    ("nutrition", "Nutrition & Croissance", "Suivez la courbe OMS et recettes locales", "pages/3_Nutrition_OMS.py", "tint-mint"),
    ("vaccins", "Carnet & Vaccination", "Ne ratez plus une dose du PEV", "pages/4_Calendrier_Vaccinal.py", "tint-warm"),
    ("audio", "Conseils Vocaux", "Écoutez en Wolof, Pulaar et Sérère", "pages/5_Langues_Locales_Audio.py", ""),
]

cols = st.columns(5, gap="small")
for col, (icon_key, title, desc, page_path, tint_class) in zip(cols, services):
    with col:
        st.markdown(
            f"""
            <div class="mc-service-card {tint_class}">
                <div>
                    <div class="mc-service-icon">{ICONS[icon_key]}</div>
                    <div class="mc-service-title">{title}</div>
                    <div class="mc-service-desc">{desc}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.page_link(page_path, label="Accéder →", use_container_width=True)

# --- Bandeau Conseil du jour avec lecture audio réelle ---
lang_map = {"Français": "fr", "Wolof": "wo", "Pulaar": "pu", "Sérère": "sr"}
lang_code = lang_map.get(selected_lang, "fr")
tip_audio_path = AUDIO_DIR / f"allaitement_exclusif_{lang_code}.mp3"

st.markdown('<div class="mc-tip-bar">', unsafe_allow_html=True)
tip_c1, tip_c2 = st.columns([2.2, 1.3], vertical_alignment="center")
with tip_c1:
    st.markdown(
        f"""
        <div style="display:flex;align-items:center;gap:0.75rem;">
            <div style="flex-shrink:0;">{ICONS['info']}</div>
            <div>
                <div style="font-weight:700;font-size:0.95rem;color:#172B27;">Conseil du jour ({selected_lang})</div>
                <div style="font-size:0.84rem;color:#71817B;">
                    L'allaitement maternel exclusif est recommandé jusqu'à 6 mois, sans eau ni tisane.
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with tip_c2:
    if tip_audio_path.is_file():
        st.audio(tip_audio_path.read_bytes(), format="audio/mpeg")
st.markdown("</div>", unsafe_allow_html=True)
