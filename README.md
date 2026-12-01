# 🤱 MamaCare IA — Santé Maternelle & Pédiatrie (0–5 ans)

🌐 **Application en ligne :** [Accéder à MamaCare IA](https://projetinnovationstechnologiques-2g5f7dp9zdzzsxqbasd2y3.streamlit.app/)

**Université Assane Seck de Ziguinchor (UASZ)** — UFR Sciences et Technologies — Département d'Informatique  
**Licence 3 Ingénierie Informatique — Cours : Innovation Technologique (Groupe N° 10)**

---

## 🎯 Présentation du Projet

**MamaCare IA** est une plateforme web et mobile d'accompagnement en **santé maternelle et pédiatrique** conçue pour les mères et agents de santé du Sénégal (en particulier en Casamance).  
Elle brise la barrière linguistique en rendant les directives officielles de l'**OMS**, de l'**UNICEF** et du **Ministère de la Santé et de l'Action Sociale du Sénégal (PEV / PCIME)** accessibles en **Français, Wolof, Pulaar et Sérère**, à l'écrit comme à l'oral.

> ⚖️ **Charte Éthique Stricte :** *Informer, sensibiliser et orienter — jamais diagnostiquer.*  
> L'application ne pose aucun diagnostic médical, ne prescrit aucun médicament et redirige immédiatement vers une structure de santé en présence de tout signe de danger.

---

## ✨ Fonctionnalités Principales (6 Pages Cohérentes)

1. **Accueil / Dashboard (`app.py`)**
   - Salutation personnalisée, sélecteur de langue global synchronisé, accès rapide aux 5 services et *Conseil du jour* avec lecture audio directe.
   - Gestion centralisée du **profil enfant** dans la barre latérale (création, sélection, modification, suppression en cascade).
2. **Assistant IA Multilingue (`pages/1_Chatbot_IA.py`)**
   - Interface conversationnelle avec synchronisation instantanée de la langue (**Français, Wolof, Pulaar, Sérère**) et lecture audio intégrée.
   - **Saisie vocale au microphone** (Français) avec prévisualisation modifiable et boutons **Envoyer / Annuler** avant envoi.
   - **Détection prioritaire des signes d'urgence vitale** dans les questions + support optionnel et sécurisé de l'API **Google Gemini** (`GEMINI_API_KEY`).
3. **Triage des Symptômes — Protocole OMS/PCIME (`pages/2_Triage_Symptomes.py`)**
   - Moteur de triage à **priorité stricte** (`ROUGE` > `JAUNE` > `VERT`) : un symptôme bénin ne diminue jamais la gravité d'un signe d'alerte.
   - Orientation immédiate vers les **structures sanitaires de Ziguinchor** (Hôpitaux, Centres de santé, Postes de santé) avec liens Google Maps et historique facultatif.
4. **Nutrition & Croissance OMS (`pages/3_Nutrition_OMS.py`)**
   - Calcul des **repères et Z-scores Poids/Âge OMS** selon l'âge et le sexe du profil actif.
   - Historique persistant des pesées et tailles + tracé de la **courbe d'évolution** sur le graphique OMS (`matplotlib`).
   - Guide alimentaire par tranche d'âge (Français & Wolof), recettes locales sénégalaises (*rouye*, niébé, moringa, *bouye*) et **export PDF imprimable**.
5. **Carnet de Santé & Vaccination PEV (`pages/4_Calendrier_Vaccinal.py`)**
   - Calcul automatique des échéances du **Programme Élargi de Vaccination (PEV) du Sénégal** (naissance à 15 mois).
   - Sauvegarde des doses reçues avec **date réelle d'administration**, distinction claire (`Reçue`, `En retard`, `À venir`), barre de progression, simulateur de rappel SMS/WhatsApp et **export PDF imprimable**.
6. **Conseils Vocaux en Langues Nationales (`pages/5_Langues_Locales_Audio.py`)**
   - Bibliothèque audio **100 % fonctionnelle hors-ligne** embarquant **16 enregistrements vocaux réels** (4 conseils clés × 4 langues : Français, Wolof, Pulaar, Sérère), filtrable par thème.

---

## 🏗️ Architecture Technique & Persistance

- **Frontend / App :** Python 3.12 + Streamlit (Design System unifié Manrope/Inter, responsive desktop & mobile).
- **Base de données hybride (`utils/database.py`) :**
  - **MySQL 8.0** (via `PyMySQL`) en environnement Docker Compose avec **phpMyAdmin** et **3 profils enfants de démonstration** pré-chargés (`sql/init_mamacare_mysql.sql`).
  - **SQLite local** en repli automatique (zéro dépendance serveur pour le déploiement rapide sur Streamlit Cloud).
- **Exports PDF (`utils/pdf_export.py`) :** Génération de fiches imprimables avec `ReportLab` comportant la mention légale de non-substitution au carnet officiel.
- **Qualité & Tests (`tests/test_mamacare.py`) :** Suite de **7 tests automatisés** couvrant syntaxe, JSON, 16 audios, calcul d'âge, CRUD + cascade SQLite, calendrier PEV, courbes OMS, triage PCIME, détection d'urgences et génération PDF.

---

## 🚀 Démarrage Rapide

### Option 1 : Avec Docker Compose (Recommandé — App + MySQL 8 + phpMyAdmin + Données démo)
```bash
git clone https://github.com/Mamadoulaminecissoko/Projet_Innovations_Technologiques.git
cd Projet_Innovations_Technologiques
docker compose up -d --build
```
- **Application MamaCare IA :** http://localhost:8501
- **phpMyAdmin (`mamacare_db`) :** http://localhost:8085 *(utilisateur : `mamacare` / mot de passe : `mamacare_pass`)*

### Option 2 : En local avec Python (mode SQLite)
```bash
pip install -r requirements.txt
streamlit run app.py
```

### Lancer les tests automatisés
```bash
python -m unittest discover -s tests -v
```

---

## 👥 Équipe du Projet (Groupe N° 10 — L3-2I UASZ)

| Membre | Responsabilité principale |
| :--- | :--- |
| **Mamadou SENE** | Assistant IA multilingue & base de connaissances médicale |
| **Mamadou Lamine CISSOKO** | Triage pédiatrique (PCIME) & orientation structures sanitaires |
| **Adja Fatou Binetou SARR** | Nutrition infantile, courbes OMS & recettes locales |
| **Colle SYLL** | Carnet de santé, calendrier vaccinal PEV & coordination technique |
| **Mame Diarra NDIAYE** | Bibliothèque vocale & langues nationales (Wolof, Pulaar, Sérère) |

---

## 🔮 Perspectives d'Évolution (v2)
- Enregistrement vocal des noms de vaccins et rappels en Wolof, Pulaar et Sérère pour l'accessibilité totale des mères non alphabétisées.
- Reconnaissance vocale native (ASR) dédiée au Wolof, Pulaar et Sérère.
- Relecture et validation clinique officielle par une sage-femme du District Sanitaire de Ziguinchor.
- Envoi réel de notifications SMS / WhatsApp pour les rendez-vous PEV.
