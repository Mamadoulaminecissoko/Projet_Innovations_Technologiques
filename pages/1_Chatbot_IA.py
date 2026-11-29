import difflib
import hashlib
import json
from io import BytesIO
from pathlib import Path

import streamlit as st

from utils.medical_logic import ask_gemini_safe, detecter_urgence_texte
from utils.ui_theme import inject_premium_theme, render_page_header

try:
    from gtts import gTTS
    HAS_GTTS = True
except ImportError:
    HAS_GTTS = False

st.set_page_config(page_title="Assistant IA — MamaCare IA", page_icon="🌿", layout="wide")
active_profile = inject_premium_theme(active_page="chatbot")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "base_connaissances_ia.json"
LOCALES_PATH = PROJECT_ROOT / "data" / "langues_locales.json"
AUDIO_DIR = PROJECT_ROOT / "assets" / "audio"

# Correspondance entre les FAQ du chatbot et les messages édités + enregistrés en audio
FAQ_TO_AUDIO_ID = {
    "faq_1": "allaitement_exclusif",
    "faq_2": "danger_urgence",
    "faq_3": "sro_diarrhee",
}

GREETING_KEYWORDS = {"bonjour", "bonsoir", "salut", "salam", "hello", "nanga def", "bienvenue", "coucou"}


@st.cache_data
def load_faq_data() -> list:
    try:
        if DATA_PATH.is_file():
            with DATA_PATH.open("r", encoding="utf-8") as f:
                return json.load(f).get("faq_medicale_validee", [])
    except (OSError, json.JSONDecodeError):
        return []
    return []


@st.cache_data
def load_edited_messages() -> dict:
    """Charge les textes officiels édités (qui correspondent mot pour mot aux 16 audios)."""
    try:
        if LOCALES_PATH.is_file():
            with LOCALES_PATH.open("r", encoding="utf-8") as f:
                msgs = json.load(f).get("messages_cles", [])
                return {m["id"]: m for m in msgs}
    except (OSError, json.JSONDecodeError):
        return {}
    return {}


@st.cache_data(show_spinner=False)
def generate_fr_tts(text: str) -> bytes | None:
    if not HAS_GTTS:
        return None
    try:
        buf = BytesIO()
        gTTS(text=text, lang="fr").write_to_fp(buf)
        return buf.getvalue()
    except Exception:
        return None


def find_best_faq(query: str, items: list) -> dict | None:
    query_lower = query.lower().strip()
    best_item = None
    best_score = 0.0

    for item in items:
        score = 0.0
        for mot in item.get("mots_cles", []):
            if mot.lower() in query_lower:
                score += 2.5
        q_sim = difflib.SequenceMatcher(None, query_lower, item.get("question_fr", "").lower()).ratio()
        score += q_sim * 3.0
        if score > best_score:
            best_score = score
            best_item = item

    return best_item if best_score >= 1.5 else None


def resolve_message_for_language(msg: dict, lang_key: str, faq_by_id: dict, edited_msgs: dict) -> tuple[str, bytes | None]:
    """Résout dynamiquement le texte ET l'audio d'une réponse selon la langue active."""
    msg_type = msg.get("msg_type", "fallback")
    ref_id = msg.get("ref_id")

    # 1. Message édité directement (ex: bienvenue, danger_urgence)
    if msg_type == "edited" and ref_id in edited_msgs:
        edited_obj = edited_msgs[ref_id]
        text = edited_obj.get(lang_key) or edited_obj.get("fr", "")
        audio_file = AUDIO_DIR / f"{ref_id}_{lang_key}.mp3"
        audio_bytes = audio_file.read_bytes() if audio_file.is_file() else None
        return text, audio_bytes

    # 2. Message lié à une FAQ
    if msg_type == "faq" and ref_id in faq_by_id:
        faq_item = faq_by_id[ref_id]
        audio_id = FAQ_TO_AUDIO_ID.get(ref_id)
        if audio_id and audio_id in edited_msgs:
            edited_obj = edited_msgs[audio_id]
            text = edited_obj.get(lang_key) or edited_obj.get("fr", "")
            audio_file = AUDIO_DIR / f"{audio_id}_{lang_key}.mp3"
            audio_bytes = audio_file.read_bytes() if audio_file.is_file() else None
            return text, audio_bytes

        text = faq_item.get(f"reponse_{lang_key}") or faq_item["reponse_fr"]
        audio_bytes = generate_fr_tts(text) if lang_key == "fr" else None
        return text, audio_bytes

    # 3. Réponse générée par Gemini (si activé et configuré)
    if msg_type == "gemini" and msg.get("content"):
        text = msg["content"]
        audio_bytes = generate_fr_tts(text) if lang_key == "fr" else None
        return text, audio_bytes

    # 4. Message de secours (fallback strict anti-hallucination)
    fallback_texts = {
        "fr": (
            "Je n'ai pas trouvé de réponse médicale validée pour cette question précise dans ma base OMS. "
            "Par précaution, veuillez consulter le poste de santé le plus proche avec le carnet de santé de l'enfant."
        ),
        "wo": (
            "Amul ma tontu bu wér ci laaj bii ci sama base OMS. "
            "Ngir kaarange, demal ci poste de santé bi gën a jege ak carnet de santé xale bi."
        ),
        "pu": (
            "Mi heɓaani jaabawol tabitngol e ngol naamnal e base OMS. "
            "Yah to safrirde ɓurnde ɓadaade e carnet cellal cukalel ngel."
        ),
        "sr": (
            "[Traduction en sérère à valider] Par précaution, veuillez consulter le poste de santé le plus proche avec le carnet de santé de l'enfant."
        ),
    }
    text = fallback_texts.get(lang_key, fallback_texts["fr"])
    audio_bytes = generate_fr_tts(text) if lang_key == "fr" else None
    return text, audio_bytes


def build_assistant_entry(user_text: str, lang_name: str, faq_items: list) -> dict:
    clean_lower = user_text.lower().strip()

    # PRIORITÉ ABSOLUE : Détection d'un signe d'urgence vitale dans la question
    if detecter_urgence_texte(user_text):
        return {
            "role": "assistant",
            "msg_type": "edited",
            "ref_id": "danger_urgence",
            "orientation": "urgence_si_signes_alerte",
            "source": "Alerte Sécurité OMS/PCIME — Orientation d'urgence immédiate",
        }

    # Salutation simple
    if any(word in clean_lower for word in GREETING_KEYWORDS) and len(clean_lower.split()) <= 4:
        return {
            "role": "assistant",
            "msg_type": "edited",
            "ref_id": "bienvenue",
            "orientation": "information",
            "source": "MamaCare IA — Accueil multilingue",
        }

    # Recherche dans la base de connaissances validée locale
    matched = find_best_faq(user_text, faq_items)
    if matched:
        source = matched.get("source", {})
        source_text = (
            f"{source['organisme']} — {source.get('document', '')}"
            if source.get("organisme")
            else ""
        )
        return {
            "role": "assistant",
            "msg_type": "faq",
            "ref_id": matched.get("id"),
            "orientation": matched.get("orientation", "information"),
            "source": source_text,
        }

    # Secours IA Gemini (uniquement si GEMINI_API_KEY est configurée, sans PII enfant)
    gemini_reply, gemini_err = ask_gemini_safe(user_text, lang_name, faq_items)
    if gemini_reply:
        return {
            "role": "assistant",
            "msg_type": "gemini",
            "ref_id": None,
            "content": gemini_reply,
            "orientation": "consultation",
            "source": "Assistance IA encadrée (ne remplace pas un professionnel de santé)",
        }

    source_fallback = "Charte éthique MamaCare IA — Ne jamais inventer de réponse médicale"
    if gemini_err:
        source_fallback = f"{gemini_err} | {source_fallback}"

    return {
        "role": "assistant",
        "msg_type": "fallback",
        "ref_id": None,
        "orientation": "consultation",
        "source": source_fallback,
    }


def submit_question(question_text: str, lang_name: str, faq_items: list) -> None:
    clean = question_text.strip()
    if not clean:
        return
    st.session_state["chat_history"].append({"role": "user", "content": clean})
    st.session_state["chat_history"].append(build_assistant_entry(clean, lang_name, faq_items))


faq_data = load_faq_data()
faq_by_id = {item["id"]: item for item in faq_data}
edited_messages = load_edited_messages()

# --- Initialisation de la session ---
if "chat_history" not in st.session_state or (
    st.session_state["chat_history"] and "msg_type" not in st.session_state["chat_history"][0]
):
    st.session_state["chat_history"] = [
        {
            "role": "assistant",
            "msg_type": "edited",
            "ref_id": "bienvenue",
            "orientation": "information",
            "source": "",
        }
    ]
if "voice_draft" not in st.session_state:
    st.session_state["voice_draft"] = ""
if "last_audio_hash" not in st.session_state:
    st.session_state["last_audio_hash"] = None
if "audio_widget_key" not in st.session_state:
    st.session_state["audio_widget_key"] = 0

# --- En-tête minimaliste ---
render_page_header(
    "Assistant IA Multilingue",
    "Information et orientation pédiatrique basées sur les directives officielles de l'OMS.",
    "chat",
    active_profile,
)

st.warning(
    "Cadre éthique OMS : cette assistante informe et oriente uniquement à partir de sources validées. "
    "Elle ne pose aucun diagnostic médical et ne prescrit aucun médicament."
)

# Barre de réglages : Langue + Effacer conversation
col_lang, col_reset = st.columns([3, 1])
with col_lang:
    lang_options = ["Français", "Wolof", "Pulaar", "Sérère"]
    default_lang_idx = lang_options.index(st.session_state.get("global_lang", "Français"))
    langue = st.selectbox(
        "Langue de réponse :",
        lang_options,
        index=default_lang_idx,
    )
    st.session_state["global_lang"] = langue
lang_map = {"Français": "fr", "Wolof": "wo", "Pulaar": "pu", "Sérère": "sr"}
lang_key = lang_map[langue]

with col_reset:
    st.write("")
    st.write("")
    if st.button("🗑️ Nouvelle discussion", use_container_width=True):
        st.session_state["chat_history"] = st.session_state["chat_history"][:1]
        st.session_state["voice_draft"] = ""
        st.session_state["last_audio_hash"] = None
        st.session_state["audio_widget_key"] += 1
        st.rerun()

# --- Questions rapides ---
if faq_data:
    st.markdown("**💡 Questions rapides :**")
    quick_cols = st.columns(min(len(faq_data), 3))
    for idx, item in enumerate(faq_data):
        with quick_cols[idx % 3]:
            label = item["question_fr"]
            short_label = label if len(label) <= 46 else label[:43] + "..."
            if st.button(short_label, key=f"quick_{item['id']}", use_container_width=True):
                submit_question(label, langue, faq_data)
                st.rerun()

st.divider()

# --- Zone d'enregistrement vocal avec prévisualisation et validation ---
with st.container(border=True):
    st.markdown("#### 🎙️ Poser une question à la voix")
    st.caption("Parlez en français dans le micro : votre question sera transcrite pour vérification, et l'assistante vous répondra dans la langue choisie ci-dessus.")
    audio_question = st.audio_input(
        "Cliquez sur le micro pour enregistrer votre question en français, puis stoppez :",
        key=f"voice_recorder_{st.session_state['audio_widget_key']}",
    )

    if audio_question is not None:
        audio_bytes = audio_question.getvalue()
        audio_hash = hashlib.md5(audio_bytes).hexdigest()

        if audio_hash != st.session_state["last_audio_hash"]:
            st.session_state["last_audio_hash"] = audio_hash
            with st.spinner("Transcription de votre message vocal en cours..."):
                try:
                    import speech_recognition as sr_audio

                    recognizer = sr_audio.Recognizer()
                    with sr_audio.AudioFile(BytesIO(audio_bytes)) as source:
                        audio_data = recognizer.record(source)
                    transcribed_text = recognizer.recognize_google(audio_data, language="fr-FR")
                    st.session_state["voice_draft"] = transcribed_text
                except ImportError:
                    st.error("La bibliothèque `SpeechRecognition` n'est pas installée.")
                except sr_audio.UnknownValueError:
                    st.warning("La voix n'a pas été reconnue clairement. Réessayez plus près du micro ou écrivez votre question.")
                except sr_audio.RequestError:
                    st.warning("Service de transcription vocale indisponible (vérifiez votre connexion Internet). Utilisez la saisie texte.")
                except Exception as err:
                    st.warning(f"Impossible de traiter l'enregistrement audio ({err}). Utilisez la saisie texte ci-dessous.")

    if st.session_state["voice_draft"]:
        st.info("📝 **Vérifiez votre message transcrit** (vous pouvez le corriger avant d'envoyer ou l'annuler) :")
        edited_draft = st.text_area(
            "Texte transcrit :",
            value=st.session_state["voice_draft"],
            height=80,
            key="voice_draft_editor",
            label_visibility="collapsed",
        )
        btn_send, btn_cancel = st.columns(2)
        with btn_send:
            if st.button("✅ Valider et envoyer", type="primary", use_container_width=True):
                submit_question(edited_draft, langue, faq_data)
                st.session_state["voice_draft"] = ""
                st.session_state["last_audio_hash"] = None
                st.session_state["audio_widget_key"] += 1
                st.rerun()
        with btn_cancel:
            if st.button("❌ Annuler (ne pas envoyer)", use_container_width=True):
                st.session_state["voice_draft"] = ""
                st.session_state["last_audio_hash"] = None
                st.session_state["audio_widget_key"] += 1
                st.rerun()

# --- Affichage dynamique de l'historique dans la langue sélectionnée ---
st.markdown(f"### 💭 Conversation ({langue})")
for idx, msg in enumerate(st.session_state["chat_history"]):
    with st.chat_message(msg["role"]):
        if msg["role"] == "assistant":
            text_display, audio_bytes = resolve_message_for_language(msg, lang_key, faq_by_id, edited_messages)
            orientation = msg.get("orientation", "information")

            if orientation == "urgence_si_signes_alerte":
                st.error(text_display)
            elif orientation == "consultation":
                st.info(text_display)
            else:
                st.markdown(text_display)

            if msg.get("source"):
                st.caption(f"📚 Source : {msg['source']}")

            if audio_bytes:
                st.audio(audio_bytes, format="audio/mpeg")
        else:
            st.markdown(msg["content"])

# --- Saisie texte classique en bas ---
typed_question = st.chat_input("Ou écrivez votre question ici...")
if typed_question:
    submit_question(typed_question, langue, faq_data)
    st.rerun()
