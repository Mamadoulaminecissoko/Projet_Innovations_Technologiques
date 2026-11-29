"""Suite de tests automatisés pour MamaCare IA."""

import glob
import json
import py_compile
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from utils.database import (
    add_growth_measurement,
    add_triage_record,
    calculer_age_enfant,
    create_profile,
    delete_profile,
    delete_vaccination,
    get_growth_measurements,
    get_profile,
    get_triage_history,
    get_vaccinations,
    list_profiles,
    update_profile,
    upsert_vaccination,
)
from utils.medical_logic import (
    calculer_seuils_oms,
    detecter_urgence_texte,
    estimer_zscore_poids_age,
    evaluer_calendrier_pev,
    evaluer_statut_nutritionnel,
    evaluer_triage_pcime,
    grouper_structures_sante,
)
from utils.pdf_export import generer_pdf_carnet_vaccinal, generer_pdf_fiche_nutrition

ROOT = Path(__file__).resolve().parents[1]


class TestMamaCareFunctional(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_mamacare.db"

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_01_syntax_and_json_and_audio(self):
        py_files = [str(ROOT / "app.py")] + glob.glob(str(ROOT / "pages" / "*.py")) + glob.glob(str(ROOT / "utils" / "*.py"))
        for f in py_files:
            py_compile.compile(f, doraise=True)

        for jf in glob.glob(str(ROOT / "data" / "*.json")):
            with open(jf, encoding="utf-8") as fh:
                json.load(fh)

        locales = json.loads((ROOT / "data" / "langues_locales.json").read_text(encoding="utf-8"))
        for lang in locales["langues_supportees"]:
            for msg in locales["messages_cles"]:
                audio_file = ROOT / "assets" / "audio" / f"{msg['id']}_{lang['code']}.mp3"
                self.assertTrue(audio_file.is_file(), f"Audio manquant: {audio_file.name}")
                self.assertGreater(audio_file.stat().st_size, 1000)

    def test_02_age_calculation(self):
        ref = date(2026, 11, 29)
        age = calculer_age_enfant(date(2026, 5, 29), reference_date=ref)
        self.assertEqual(age["mois"], 6)
        self.assertEqual(age["jours"], 184)

        with self.assertRaises(ValueError):
            calculer_age_enfant(ref + timedelta(days=1), reference_date=ref)

    def test_03_sqlite_profile_and_cascade_delete(self):
        cid = create_profile("Awa", "Fille", date.today() - timedelta(days=120), db_path=self.db_path)
        prof = get_profile(cid, db_path=self.db_path)
        self.assertIsNotNone(prof)
        self.assertEqual(prof["pseudonyme"], "Awa")
        self.assertEqual(prof["sexe"], "fille")

        update_profile(cid, "Awa S.", "Fille", date.today() - timedelta(days=125), db_path=self.db_path)
        self.assertEqual(get_profile(cid, db_path=self.db_path)["pseudonyme"], "Awa S.")

        upsert_vaccination(cid, "Naissance (J0 à J14)_BCG", "Naissance (J0 à J14)", "BCG", date.today() - timedelta(days=120), db_path=self.db_path)
        self.assertIn("Naissance (J0 à J14)_BCG", get_vaccinations(cid, db_path=self.db_path))

        add_growth_measurement(cid, date.today() - timedelta(days=30), 3.0, 5.8, 60.0, db_path=self.db_path)
        add_growth_measurement(cid, date.today(), 4.0, 6.4, 62.5, db_path=self.db_path)
        self.assertEqual(len(get_growth_measurements(cid, db_path=self.db_path)), 2)

        add_triage_record(4, 1, "VERT", ["Toux légère"], "Zone verte", child_id=cid, db_path=self.db_path)
        self.assertEqual(len(get_triage_history(child_id=cid, db_path=self.db_path)), 1)

        # Annulation d'un vaccin
        self.assertTrue(delete_vaccination(cid, "Naissance (J0 à J14)_BCG", db_path=self.db_path))
        self.assertEqual(len(get_vaccinations(cid, db_path=self.db_path)), 0)

        # Suppression cascade du profil
        self.assertTrue(delete_profile(cid, db_path=self.db_path))
        self.assertEqual(len(list_profiles(db_path=self.db_path)), 0)
        self.assertEqual(len(get_growth_measurements(cid, db_path=self.db_path)), 0)
        self.assertEqual(len(get_triage_history(child_id=cid, db_path=self.db_path)), 0)

    def test_04_pev_schedule_and_pdf(self):
        pev = json.loads((ROOT / "data" / "vaccins_pev_senegal.json").read_text(encoding="utf-8"))
        dob = date(2026, 9, 1)
        ref = date(2026, 11, 29)  # ~89 jours -> Naissance (0j), 6 sem (42j), 10 sem (70j) échus
        doses = {
            "Naissance (J0 à J14)_BCG": {"date_administration": "2026-09-02"},
            "Naissance (J0 à J14)_VPO 0": {"date_administration": "2026-09-02"},
            "Naissance (J0 à J14)_Hépatite B (dose naissance)": {"date_administration": "2026-09-02"},
        }
        res = evaluer_calendrier_pev(dob, pev["calendrier"], doses, reference_date=ref)
        self.assertEqual(res["doses_recues"], 3)
        self.assertEqual(res["doses_en_retard"], 8)  # 4 à 6 sem + 4 à 10 sem
        self.assertEqual(res["etapes"][0]["statut"], "RECUE")
        self.assertEqual(res["etapes"][1]["statut"], "EN_RETARD")
        self.assertEqual(res["etapes"][-1]["statut"], "A_VENIR")

        age_info = calculer_age_enfant(dob, reference_date=ref)
        pdf = generer_pdf_carnet_vaccinal("Moussa", "Garçon", dob, age_info, res)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1500)

    def test_05_nutrition_oms_and_pdf(self):
        nutri = json.loads((ROOT / "data" / "nutrition_oms.json").read_text(encoding="utf-8"))
        seuils_g = calculer_seuils_oms(6, "garcon", nutri["normes_croissance_poids_age"])
        self.assertAlmostEqual(seuils_g["mediane"], 7.9, places=1)
        self.assertEqual(estimer_zscore_poids_age(7.9, seuils_g), 0.0)

        st_rouge = evaluer_statut_nutritionnel(5.2, seuils_g, nb_mesures=1)
        self.assertEqual(st_rouge["code"], "ROUGE")
        self.assertIn("une seule mesure", st_rouge["message"].lower())

        st_vert = evaluer_statut_nutritionnel(7.9, seuils_g, nb_mesures=3)
        self.assertEqual(st_vert["code"], "VERT")

        pdf = generer_pdf_fiche_nutrition(
            "Awa", "Fille", 6.0, "2026-05-29", 7.3, 66.0, seuils_g, st_vert,
            [{"date_mesure": "2026-11-29", "age_mois": 6.0, "poids_kg": 7.3, "taille_cm": 66.0, "notes": "OK"}],
            nutri["tranches_age"][0],
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1500)

    def test_06_triage_pcime_priority_and_structures(self):
        pcime = json.loads((ROOT / "data" / "symptomes_pcime.json").read_text(encoding="utf-8"))
        conv = next(s for s in pcime["signes_generaux_danger_oms"] if s["code"] == "convulsions")
        fievre = next(s for s in pcime["symptomes_courants"] if s["code"] == "fievre_simple")
        diarrhee = next(s for s in pcime["symptomes_courants"] if s["code"] == "diarrhee_simple")
        toux = next(s for s in pcime["symptomes_courants"] if s["code"] == "toux_rhume")

        # Danger + symptôme bénin => TOUJOURS ROUGE
        r1 = evaluer_triage_pcime(12, 1, [conv], [toux])
        self.assertEqual(r1["niveau"], "ROUGE")
        self.assertTrue(r1["afficher_structures"])

        # Fièvre chez nourrisson < 2 mois => ROUGE + structures affichées
        r2 = evaluer_triage_pcime(1, 1, [], [fievre])
        self.assertEqual(r2["niveau"], "ROUGE")
        self.assertTrue(r2["afficher_structures"])

        # Combinaison fièvre + diarrhée >= 3 jours chez < 6 mois => ROUGE
        r3 = evaluer_triage_pcime(4, 3, [], [fievre, diarrhee])
        self.assertEqual(r3["niveau"], "ROUGE")

        # Fièvre simple chez 18 mois => JAUNE
        r4 = evaluer_triage_pcime(18, 1, [], [fievre, toux])
        self.assertEqual(r4["niveau"], "JAUNE")

        # Toux légère seule => VERT
        r5 = evaluer_triage_pcime(18, 1, [], [toux])
        self.assertEqual(r5["niveau"], "VERT")

        # Aucun symptôme => AUCUN
        r6 = evaluer_triage_pcime(12, 1, [], [])
        self.assertEqual(r6["niveau"], "AUCUN")

        # Structures groupées
        groupes = grouper_structures_sante(pcime["centres_sante_ziguinchor"])
        self.assertGreaterEqual(len(groupes["Hôpitaux"]), 2)
        self.assertGreaterEqual(len(groupes["Centres de santé"]), 1)
        self.assertGreaterEqual(len(groupes["Postes de santé"]), 1)

    def test_07_chatbot_emergency_detection(self):
        self.assertTrue(detecter_urgence_texte("Mon bébé fait des convulsions depuis 5 minutes"))
        self.assertTrue(detecter_urgence_texte("Xale bi dafa daanu"))
        self.assertFalse(detecter_urgence_texte("Que donner à manger à 6 mois ?"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
