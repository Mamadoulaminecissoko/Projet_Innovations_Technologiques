"""
Couche de persistance locale SQLite pour MamaCare IA.
Stocke uniquement les données minimales de suivi dans local_data/mamacare.db
(exclu de Git via .gitignore). Compatible avec une migration future vers PostgreSQL/MySQL.
"""

from __future__ import annotations

from contextlib import contextmanager
import json
import os
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = Path(os.getenv("MAMACARE_DB_PATH", str(PROJECT_ROOT / "local_data" / "mamacare.db")))


@contextmanager
def _get_connection(db_path: Path | str | None = None):
    target = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str | None = None) -> None:
    """Initialise le schéma SQLite s'il n'existe pas encore."""
    with _get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS child_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pseudonyme TEXT NOT NULL,
                sexe TEXT NOT NULL CHECK(sexe IN ('garcon', 'fille')),
                date_naissance TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS vaccinations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                child_id INTEGER NOT NULL,
                vaccine_key TEXT NOT NULL,
                etape TEXT NOT NULL,
                vaccin_nom TEXT NOT NULL,
                date_administration TEXT NOT NULL,
                notes TEXT DEFAULT '',
                UNIQUE(child_id, vaccine_key),
                FOREIGN KEY (child_id) REFERENCES child_profiles(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS growth_measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                child_id INTEGER NOT NULL,
                date_mesure TEXT NOT NULL,
                age_mois REAL NOT NULL,
                poids_kg REAL NOT NULL,
                taille_cm REAL,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (child_id) REFERENCES child_profiles(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS triage_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                child_id INTEGER,
                date_evaluation TEXT NOT NULL,
                age_mois INTEGER NOT NULL,
                duree_jours INTEGER NOT NULL,
                niveau_alerte TEXT NOT NULL,
                signes_json TEXT NOT NULL,
                resume TEXT NOT NULL,
                FOREIGN KEY (child_id) REFERENCES child_profiles(id) ON DELETE CASCADE
            );
            """
        )


def calculer_age_enfant(
    date_naissance: date | str,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Calcule l'âge exact en jours, semaines et mois calendaires."""
    if isinstance(date_naissance, str):
        dob = date.fromisoformat(date_naissance)
    else:
        dob = date_naissance

    ref = reference_date or date.today()
    jours = (ref - dob).days
    if jours < 0:
        raise ValueError("La date de naissance ne peut pas être dans le futur.")

    mois = (ref.year - dob.year) * 12 + (ref.month - dob.month)
    if ref.day < dob.day:
        mois -= 1
    mois = max(0, mois)
    semaines = jours // 7
    mois_decimal = round(jours / 30.4375, 2)

    return {
        "jours": jours,
        "semaines": semaines,
        "mois": mois,
        "mois_decimal": mois_decimal,
    }


def _normalize_sexe(sexe: str) -> str:
    s = (sexe or "").strip().lower()
    if "gar" in s or s == "m":
        return "garcon"
    return "fille"


# ---------------------------------------------------------------------------
# CRUD PROFIL ENFANT
# ---------------------------------------------------------------------------

def list_profiles(db_path: Path | str | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with _get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT id, pseudonyme, sexe, date_naissance, notes, created_at, updated_at "
            "FROM child_profiles ORDER BY updated_at DESC, id DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_profile(child_id: int, db_path: Path | str | None = None) -> dict[str, Any] | None:
    init_db(db_path)
    with _get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, pseudonyme, sexe, date_naissance, notes, created_at, updated_at "
            "FROM child_profiles WHERE id = ?",
            (child_id,),
        ).fetchone()
        return dict(row) if row else None


def create_profile(
    pseudonyme: str,
    sexe: str,
    date_naissance: date | str,
    notes: str = "",
    db_path: Path | str | None = None,
) -> int:
    clean_name = (pseudonyme or "").strip()
    if not clean_name:
        raise ValueError("Le prénom ou pseudonyme de l'enfant est obligatoire.")

    dob_str = date_naissance.isoformat() if isinstance(date_naissance, date) else str(date_naissance)
    calculer_age_enfant(dob_str)  # Valide que la date n'est pas dans le futur

    sexe_norm = _normalize_sexe(sexe)
    now = datetime.now().isoformat(timespec="seconds")

    init_db(db_path)
    with _get_connection(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO child_profiles (pseudonyme, sexe, date_naissance, notes, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (clean_name, sexe_norm, dob_str, notes.strip(), now, now),
        )
        return int(cur.lastrowid)


def update_profile(
    child_id: int,
    pseudonyme: str,
    sexe: str,
    date_naissance: date | str,
    notes: str = "",
    db_path: Path | str | None = None,
) -> bool:
    clean_name = (pseudonyme or "").strip()
    if not clean_name:
        raise ValueError("Le prénom ou pseudonyme de l'enfant est obligatoire.")

    dob_str = date_naissance.isoformat() if isinstance(date_naissance, date) else str(date_naissance)
    calculer_age_enfant(dob_str)

    sexe_norm = _normalize_sexe(sexe)
    now = datetime.now().isoformat(timespec="seconds")

    init_db(db_path)
    with _get_connection(db_path) as conn:
        cur = conn.execute(
            "UPDATE child_profiles SET pseudonyme = ?, sexe = ?, date_naissance = ?, notes = ?, updated_at = ? "
            "WHERE id = ?",
            (clean_name, sexe_norm, dob_str, notes.strip(), now, child_id),
        )
        return cur.rowcount > 0


def delete_profile(child_id: int, db_path: Path | str | None = None) -> bool:
    """Supprime le profil enfant et toutes ses données associées (CASCADE)."""
    init_db(db_path)
    with _get_connection(db_path) as conn:
        cur = conn.execute("DELETE FROM child_profiles WHERE id = ?", (child_id,))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# CRUD VACCINATIONS
# ---------------------------------------------------------------------------

def get_vaccinations(child_id: int, db_path: Path | str | None = None) -> dict[str, dict[str, Any]]:
    """Retourne un dictionnaire {vaccine_key: {...}} pour l'enfant donné."""
    init_db(db_path)
    with _get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT id, child_id, vaccine_key, etape, vaccin_nom, date_administration, notes "
            "FROM vaccinations WHERE child_id = ?",
            (child_id,),
        ).fetchall()
        return {row["vaccine_key"]: dict(row) for row in rows}


def upsert_vaccination(
    child_id: int,
    vaccine_key: str,
    etape: str,
    vaccin_nom: str,
    date_administration: date | str,
    notes: str = "",
    db_path: Path | str | None = None,
) -> None:
    date_str = date_administration.isoformat() if isinstance(date_administration, date) else str(date_administration)
    date.fromisoformat(date_str)  # Valide le format ISO

    init_db(db_path)
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO vaccinations (child_id, vaccine_key, etape, vaccin_nom, date_administration, notes)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(child_id, vaccine_key) DO UPDATE SET
                date_administration = excluded.date_administration,
                notes = excluded.notes
            """,
            (child_id, vaccine_key, etape, vaccin_nom, date_str, notes.strip()),
        )


def delete_vaccination(child_id: int, vaccine_key: str, db_path: Path | str | None = None) -> bool:
    init_db(db_path)
    with _get_connection(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM vaccinations WHERE child_id = ? AND vaccine_key = ?",
            (child_id, vaccine_key),
        )
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# CRUD MESURES DE CROISSANCE (POIDS / TAILLE)
# ---------------------------------------------------------------------------

def add_growth_measurement(
    child_id: int,
    date_mesure: date | str,
    age_mois: float,
    poids_kg: float,
    taille_cm: float | None = None,
    notes: str = "",
    db_path: Path | str | None = None,
) -> int:
    if poids_kg <= 0 or poids_kg > 50:
        raise ValueError("Le poids doit être compris entre 0,1 kg et 50 kg.")
    if taille_cm is not None and (taille_cm < 25 or taille_cm > 140):
        raise ValueError("La taille doit être comprise entre 25 cm et 140 cm.")
    if age_mois < 0 or age_mois > 60:
        raise ValueError("L'âge de suivi pédiatrique doit être compris entre 0 et 60 mois.")

    date_str = date_mesure.isoformat() if isinstance(date_mesure, date) else str(date_mesure)
    date.fromisoformat(date_str)
    now = datetime.now().isoformat(timespec="seconds")

    init_db(db_path)
    with _get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO growth_measurements (child_id, date_mesure, age_mois, poids_kg, taille_cm, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (child_id, date_str, float(age_mois), float(poids_kg), float(taille_cm) if taille_cm else None, notes.strip(), now),
        )
        return int(cur.lastrowid)


def get_growth_measurements(child_id: int, db_path: Path | str | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with _get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT id, child_id, date_mesure, age_mois, poids_kg, taille_cm, notes, created_at "
            "FROM growth_measurements WHERE child_id = ? ORDER BY date_mesure ASC, id ASC",
            (child_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_growth_measurement(measurement_id: int, db_path: Path | str | None = None) -> bool:
    init_db(db_path)
    with _get_connection(db_path) as conn:
        cur = conn.execute("DELETE FROM growth_measurements WHERE id = ?", (measurement_id,))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# CRUD HISTORIQUE TRIAGE (FACULTATIF)
# ---------------------------------------------------------------------------

def add_triage_record(
    age_mois: int,
    duree_jours: int,
    niveau_alerte: str,
    signes: list[str],
    resume: str,
    child_id: int | None = None,
    db_path: Path | str | None = None,
) -> int:
    now = datetime.now().isoformat(timespec="seconds")
    init_db(db_path)
    with _get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO triage_history (child_id, date_evaluation, age_mois, duree_jours, niveau_alerte, signes_json, resume)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (child_id, now, int(age_mois), int(duree_jours), niveau_alerte, json.dumps(signes, ensure_ascii=False), resume),
        )
        return int(cur.lastrowid)


def get_triage_history(child_id: int | None = None, limit: int = 15, db_path: Path | str | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with _get_connection(db_path) as conn:
        if child_id is not None:
            rows = conn.execute(
                "SELECT * FROM triage_history WHERE child_id = ? ORDER BY date_evaluation DESC, id DESC LIMIT ?",
                (child_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM triage_history ORDER BY date_evaluation DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        results = []
        for r in rows:
            item = dict(r)
            try:
                item["signes"] = json.loads(item.get("signes_json", "[]"))
            except json.JSONDecodeError:
                item["signes"] = []
            results.append(item)
        return results


def delete_triage_record(record_id: int, db_path: Path | str | None = None) -> bool:
    init_db(db_path)
    with _get_connection(db_path) as conn:
        cur = conn.execute("DELETE FROM triage_history WHERE id = ?", (record_id,))
        return cur.rowcount > 0
