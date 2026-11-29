"""
Système de design unifié MamaCare IA (UI/UX Premium) :
- Injection CSS responsive (Inter / DM Sans, palette #0B4F43 / #167D68 / #EAF5F0 / #F8FAF8 / #E9B96E)
- Sidebar vert profond avec navigation personnalisée + profil enfant SQLite + mission éthique
- Bibliothèque d'icônes SVG cohérente (sans emojis dans la navigation principale)
- En-tête minimaliste partagé pour les 5 modules
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit as st

from utils.profile_ui import render_sidebar_profile_selector

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSS_PATH = PROJECT_ROOT / "assets" / "styles.css"

ICONS: dict[str, str] = {
    "logo": (
        '<svg width="48" height="48" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<path d="M32 54C32 54 11 41.5 11 24.5C11 16.8 17 11 24.2 11C28.4 11 31.2 13.2 32 15.6C32.8 13.2 35.6 11 39.8 11C47 11 53 16.8 53 24.5C53 41.5 32 54 32 54Z" '
        'stroke="#FFFFFF" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>'
        '<circle cx="25.5" cy="24.5" r="4.2" fill="#FFFFFF"/>'
        '<circle cx="38.5" cy="28" r="3.2" fill="#EAF5F0"/>'
        '<path d="M21 37C22.5 32.2 26 30.5 30 31.8C32.5 32.6 34.5 35.2 36 37.5" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round"/>'
        '<circle cx="48" cy="14" r="3.2" fill="#E9B96E"/>'
        '</svg>'
    ),
    "heart": (
        '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#167D68" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>'
        '</svg>'
    ),
    "shield": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#E9B96E" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>'
        '<path d="m9 12 2 2 4-4"/>'
        '</svg>'
    ),
    "shield_white": (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>'
        '<path d="m9 12 2 2 4-4"/>'
        '</svg>'
    ),
    "map_pin": (
        '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#167D68" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/>'
        '<circle cx="12" cy="10" r="3"/>'
        '</svg>'
    ),
    "grid": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#0B4F43" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect width="7" height="7" x="3" y="3" rx="1.5"/>'
        '<rect width="7" height="7" x="14" y="3" rx="1.5"/>'
        '<rect width="7" height="7" x="14" y="14" rx="1.5"/>'
        '<rect width="7" height="7" x="3" y="14" rx="1.5"/>'
        '</svg>'
    ),
    "chat": (
        '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0B4F43" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>'
        '<path d="M8 10h.01"/><path d="M12 10h.01"/><path d="M16 10h.01"/>'
        '</svg>'
    ),
    "triage": (
        '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0B4F43" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4.8 2.3A.3.3 0 1 0 5 2H4a2 2 0 0 0-2 2v5a6 6 0 0 0 6 6v0a6 6 0 0 0 6-6V4a2 2 0 0 0-2-2h-1a.2.2 0 1 0 .3.3"/>'
        '<path d="M8 15v1a6 6 0 0 0 6 6v0a6 6 0 0 0 6-6v-4"/>'
        '<circle cx="20" cy="10" r="2"/>'
        '</svg>'
    ),
    "nutrition": (
        '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0B4F43" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 20.94c1.5 0 2.75 1.06 4 1.06 3 0 6-8 6-12.22A4.91 4.91 0 0 0 17 5c-2.22 0-3.2 1.44-5 1.44S9.22 5 7 5a4.91 4.91 0 0 0-5 4.78C2 14 5 22 8 22c1.25 0 2.5-1.06 4-1.06Z"/>'
        '<path d="M10 2c1 .5 2 2 2 5"/>'
        '</svg>'
    ),
    "vaccins": (
        '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0B4F43" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="m18 2 4 4"/><path d="m17 7 3-3"/>'
        '<path d="M19 9 8.7 19.3c-1 1-2.5 1-3.4 0l-.6-.6c-1-1-1-2.5 0-3.4L15 5"/>'
        '<path d="m9 11 4 4"/><path d="m5 19-3 3"/><path d="m14 4 6 6"/>'
        '</svg>'
    ),
    "audio": (
        '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0B4F43" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3"/>'
        '</svg>'
    ),
    "info": (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#167D68" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>'
        '</svg>'
    ),
}

NAV_ITEMS = [
    ("home", "app.py", "Accueil"),
    ("chatbot", "pages/1_Chatbot_IA.py", "Assistant IA Multilingue"),
    ("triage", "pages/2_Triage_Symptomes.py", "Triage des Symptômes"),
    ("nutrition", "pages/3_Nutrition_OMS.py", "Nutrition & Croissance OMS"),
    ("vaccins", "pages/4_Calendrier_Vaccinal.py", "Carnet de Santé & Vaccination"),
    ("audio", "pages/5_Langues_Locales_Audio.py", "Conseils Vocaux"),
]


def inject_premium_theme(active_page: str = "home") -> dict[str, Any] | None:
    """
    Injecte le CSS global premium et affiche la sidebar vert profond unifiée
    (Logo + Navigation active + Profil enfant SQLite + Mission éthique).
    Retourne le profil enfant actif (ou None).
    """
    if CSS_PATH.is_file():
        css = CSS_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

    with st.sidebar:
        st.markdown(
            f"""
            <div class="mc-sidebar-brand">
                {ICONS['logo']}
                <div class="mc-sidebar-brand-title">MamaCare IA</div>
                <div class="mc-sidebar-brand-sub">Santé Maternelle &amp; Pédiatrique</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Navigation personnalisée épurée (sans emojis)
        for key, page_path, label in NAV_ITEMS:
            if key == active_page:
                st.markdown('<div class="mc-nav-active">', unsafe_allow_html=True)
                st.page_link(page_path, label=label, use_container_width=True)
                st.markdown("</div>", unsafe_allow_html=True)
            else:
                st.page_link(page_path, label=label, use_container_width=True)

    # Profil enfant persistant SQLite dans la sidebar
    active_profile = render_sidebar_profile_selector()

    with st.sidebar:
        st.markdown(
            f"""
            <div class="mc-mission-card">
                {ICONS['shield']}
                <p><strong>Informer &bull; Sensibiliser et Orienter</strong><br/>
                Ne remplace jamais un avis médical.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    return active_profile


def render_page_header(
    title: str,
    subtitle: str,
    icon_key: str,
    active_profile: dict[str, Any] | None = None,
) -> None:
    """Affiche un en-tête de module minimaliste et cohérent sur toutes les pages."""
    icon_svg = ICONS.get(icon_key, ICONS["heart"])
    profile_badge = ""
    if active_profile is not None:
        initial = active_profile["pseudonyme"][0].upper()
        sexe_txt = "Garçon" if active_profile["sexe"] == "garcon" else "Fille"
        age_m = active_profile.get("age_info", {}).get("mois", 0)
        profile_badge = (
            f'<div class="mc-profile-pill">'
            f'<span class="mc-avatar-dot">{initial}</span>'
            f'<div><div style="font-weight:700;font-size:0.86rem;line-height:1.15;">{active_profile["pseudonyme"]}</div>'
            f'<div style="font-size:0.75rem;color:#71817B;">{age_m} mois &bull; {sexe_txt}</div></div>'
            f'</div>'
        )

    st.markdown(
        f"""
        <div class="mc-page-header">
            <div class="mc-page-header-left">
                <div class="mc-page-icon-box">{icon_svg}</div>
                <div>
                    <h1 class="mc-page-title">{title}</h1>
                    <p class="mc-page-subtitle">{subtitle}</p>
                </div>
            </div>
            {profile_badge}
        </div>
        """,
        unsafe_allow_html=True,
    )
