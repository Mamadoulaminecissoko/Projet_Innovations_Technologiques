import difflib
import json
import os
from io import BytesIO

import streamlit as st

try:
    from gtts import gTTS
    HAS_GTTS = True
except ImportError:
    HAS_GTTS = False

st.set_page_config(page_title="1. Chatbot IA - MamaCare", page_icon="💬", layout="wide")

st.title("💬 Module 1 : Chatbot IA & Garde-Fou Éthique")
st.caption("Module géré par : **Mamadou SENE**")

st.warning(
    "⚠️ **Cadre Éthique Strict de l'OMS :** Cette IA informe et oriente uniquement à partir "
    "de sources validées. Elle **ne pose aucun diagnostic médical** et ne **prescrit aucun médicament**."
)

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "base_connaissances_ia.json")

faq_data = []
if os.path.exists(DATA_PATH):
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        faq_data = json.load(f).get("faq_medicale_validee", [])

langue = st.selectbox("🌐 Langue de réponse souhaitée :", ["Français", "Wolof", "Pulaar", "Sérère"])
lang_map = {"Français": "fr", "Wolof": "wo", "Pulaar": "pu", "Sérère": "sr"}
lang_key = lang_map[langue]

# Option micro natif Streamlit
with st.expander("🎙️ Poser une question à la voix (Français)", expanded=False):
    audio_question = st.audio_input("Appuyez sur le micro et posez votre question :")
    if audio_question is not None:
        try:
            import speech_recognition as sr_audio

            recognizer = sr_audio.Recognizer()
            with sr_audio.AudioFile(BytesIO(audio_question.getvalue())) as source:
                audio_data = recognizer.record(source)
            transcribed = recognizer.recognize_google(audio_data, language="fr-FR")
            st.session_state["chatbot_voice_text"] = transcribed
            st.success(f"📝 Question transcrite : **{transcribed}**")
        except ImportError:
            st.info(
                "Audio enregistré ! Pour activer la transcription vocale automatique en français, "
                "installez `SpeechRecognition` (`pip install SpeechRecognition`)."
            )
        except Exception as err:
            st.warning(f"Impossible de transcrire l'audio pour le moment ({err}). Utilisez la saisie texte ci-dessous.")

question_rapide = st.selectbox(
    "💡 Choisissez une question fréquente :",
    ["-- Écrire ma propre question ci-dessous --"] + [item["question_fr"] for item in faq_data],
)

default_text = st.session_state.get("chatbot_voice_text", "")
if not question_rapide.startswith("--"):
    default_text = question_rapide

user_prompt = st.text_input("Posez votre question sur la santé de votre enfant :", value=default_text)


def find_best_faq(query: str, items: list) -> dict | None:
    query_lower = query.lower().strip()
    best_item = None
    best_score = 0.0

    for item in items:
        score = 0.0
        for mot in item.get("mots_cles", []):
            if mot.lower() in query_lower:
                score += 2.0
        q_sim = difflib.SequenceMatcher(None, query_lower, item.get("question_fr", "").lower()).ratio()
        score += q_sim * 3.0
        if score > best_score:
            best_score = score
            best_item = item

    return best_item if best_score >= 1.5 else None


if st.button("Obtenir une réponse sécurisée", type="primary"):
    if not user_prompt.strip():
        st.warning("Veuillez poser une question.")
    else:
        matched = find_best_faq(user_prompt, faq_data)
        st.markdown("### 📋 Réponse de l'Assistante :")
        if matched:
            reponse = matched.get(f"reponse_{lang_key}") or matched["reponse_fr"]
            orientation = matched.get("orientation", "information")

            if orientation == "urgence_si_signes_alerte":
                st.warning(reponse)
            else:
                st.success(reponse)

            source = matched.get("source", {})
            if source.get("organisme"):
                st.caption(f"📚 Source : {source['organisme']} — {source.get('document', '')}")

            if lang_key == "fr" and HAS_GTTS:
                try:
                    buf = BytesIO()
                    gTTS(text=reponse, lang="fr").write_to_fp(buf)
                    st.audio(buf.getvalue(), format="audio/mpeg")
                except Exception:
                    pass
        else:
            st.info(
                "Pour toute question spécifique sur des symptômes non répertoriés dans notre base validée, "
                "veuillez consulter le poste de santé le plus proche avec le carnet de santé de l'enfant."
            )
