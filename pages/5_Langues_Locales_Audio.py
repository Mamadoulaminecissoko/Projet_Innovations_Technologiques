import json
from io import BytesIO
from pathlib import Path

import streamlit as st
from gtts import gTTS
from gtts.lang import tts_langs
from gtts.tts import gTTSError

from utils.ui_theme import inject_premium_theme, render_page_header

st.set_page_config(
    page_title="Conseils Vocaux — MamaCare IA",
    page_icon="🌿",
    layout="wide",
)

active_profile = inject_premium_theme(active_page="audio")

render_page_header(
    "Conseils Vocaux en Langues Nationales",
    "Bibliothèque audio hors-ligne en Français, Wolof, Pulaar et Sérère.",
    "audio",
    active_profile,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "langues_locales.json"
AUDIO_DIRECTORY = PROJECT_ROOT / "assets" / "audio"


@st.cache_data(show_spinner=False)
def generate_speech(text: str, language_code: str) -> bytes:
    audio = BytesIO()
    gTTS(text=text, lang=language_code).write_to_fp(audio)
    return audio.getvalue()


try:
    with DATA_PATH.open(encoding="utf-8") as data_file:
        data = json.load(data_file)
except FileNotFoundError:
    st.error(f"Fichier de données introuvable : {DATA_PATH}")
    st.stop()
except json.JSONDecodeError as error:
    st.error(f"Le fichier de données contient du JSON invalide : {error}")
    st.stop()

languages = data.get("langues_supportees", [])
messages = data.get("messages_cles", [])
if not languages or not messages:
    st.error("Le fichier de données doit contenir des langues et des messages.")
    st.stop()

if data.get("avertissement_medical"):
    st.markdown(f'<div class="mc-ethic-strip">{data["avertissement_medical"]}</div>', unsafe_allow_html=True)

# --- Barre de filtres moderne (Langue + Thème) ---
with st.container(border=True):
    f_col1, f_col2 = st.columns([2.2, 1.4], vertical_alignment="center")
    with f_col1:
        language_names = [language["nom"] for language in languages]
        default_audio_lang = st.session_state.get("global_lang", language_names[0])
        default_audio_idx = language_names.index(default_audio_lang) if default_audio_lang in language_names else 0
        selected_language_name = st.radio(
            "Langue d'écoute",
            language_names,
            index=default_audio_idx,
            horizontal=True,
        )
        st.session_state["global_lang"] = selected_language_name
    with f_col2:
        categories = ["Tous les thèmes"] + sorted({message.get("categorie", "Autres") for message in messages})
        selected_category = st.selectbox("Filtrer par thème", categories)

selected_language = next(language for language in languages if language["nom"] == selected_language_name)
language_code = selected_language["code"]

visible_messages = [
    message for message in messages
    if selected_category == "Tous les thèmes" or message.get("categorie", "Autres") == selected_category
]

try:
    supported_tts_languages = tts_langs()
except Exception:
    supported_tts_languages = {}

st.markdown(
    f'<div class="mc-section-header">'
    f'<span class="mc-section-title">Bibliothèque audio — {selected_language_name}</span>'
    f'<span class="mc-status-pill mc-status-tag">{len(visible_messages)} enregistrement(s)</span>'
    f'</div>',
    unsafe_allow_html=True,
)

# --- Grille 2 colonnes minimaliste ---
grid_cols = st.columns(2, gap="medium")
for idx, message in enumerate(visible_messages):
    message_id = message["id"]
    text = message.get(language_code) or message.get("fr")
    category = message.get("categorie", "Conseil")

    with grid_cols[idx % 2]:
        st.markdown(
            f"""
            <div class="mc-audio-card">
                <span class="mc-status-pill mc-status-tag">{category}</span>
                <div style="font-family:'Manrope',sans-serif;font-weight:700;font-size:1.05rem;color:#0B4F43;margin-top:0.5rem;">
                    {message['titre']}
                </div>
                <div class="mc-audio-transcript">{text}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        recording_path = AUDIO_DIRECTORY / f"{message_id}_{language_code}.mp3"
        if recording_path.is_file():
            try:
                st.audio(recording_path.read_bytes(), format="audio/mpeg")
            except OSError:
                st.warning("Le fichier audio local n'a pas pu être lu.")
        elif language_code in supported_tts_languages:
            if st.button(f"Écouter en {selected_language_name}", key=f"audio_{message_id}_{language_code}"):
                try:
                    audio_bytes = generate_speech(text, language_code)
                    st.audio(audio_bytes, format="audio/mpeg")
                except gTTSError as error:
                    st.error(f"La synthèse vocale n'a pas pu être générée ({error}).")
        else:
            st.caption(f"Enregistrement `{message_id}_{language_code}.mp3` non disponible dans `assets/audio/`.")

        st.write("")

st.caption("Les enregistrements locaux fonctionnent hors-ligne. La synthèse vocale de secours nécessite une connexion Internet.")
