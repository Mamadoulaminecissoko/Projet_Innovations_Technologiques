"""
Couche de persistance hybride MySQL / SQLite pour MamaCare IA.
- Utilise MySQL (via PyMySQL) lorsque MYSQL_HOST est configuré (ex: Docker Compose ou XAMPP).
- Bascule automatiquement sur SQLite local (local_data/mamacare.db) si MySQL n'est pas configuré
  ou lors des tests unitaires avec db_path explicite.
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


def _mysql_config() -> dict[str, Any] | None:
    host = os.getenv("MYSQL_HOST", "").strip()
    if not host:
        return None
    return {
        "host": host,
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "mamacare"),
        "password": os.getenv("MYSQL_PASSWORD", "mamacare_pass"),
        "database": os.getenv("MYSQL_DATABASE", "mamacare_db"),
        "charset": "utf8mb4",
        "connect_timeout": 5,
    }


def _use_mysql(db_path: Path | str | None) -> bool:
    if db_path is not None:
        return False
    return _mysql_config() is not None


def get_backend_name() -> str:
    """Indique quel moteur de base de données est actif (MySQL ou SQLite)."""
    cfg = _mysql_config()
    if cfg:
        try:
            import pymysql

            conn = pymysql.connect(**cfg)
            conn.close()
            return f"MySQL ({cfg['database']})"
        except Exception:
            return "SQLite local (repli)"
    return "SQLite local"


@contextmanager
def _get_connection(db_path: Path | str | None = None):
    """Retourne un tuple (conn, is_mysql) avec commit/rollback et fermeture garantis."""
    if _use_mysql(db_path):
        cfg = _mysql_config()
        try:
            import pymysql
            from pymysql.cursors import DictCursor

            conn = pymysql.connect(**cfg, cursorclass=DictCursor)
            try:
                yield conn, True
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
            return
        except Exception:
            # Repli transparent sur SQLite si MySQL est momentanément injoignable
            pass

    target = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn, False
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _normalize_row(row: Any) -> dict[str, Any]:
    d = dict(row)
    for k in ("date_naissance", "date_administration", "date_mesure"):
        if k in d and isinstance(d[k], (date, datetime)):
            d[k] = d[k].strftime("%Y-%m-%d")
    return d


def _query(conn: Any, is_mysql: bool, sql: str, params: tuple = ()) -> Any:
    if is_mysql:
        cur = conn.cursor()
        cur.execute(sql.replace("?", "%s"), params)
        return cur
    return conn.execute(sql, params)


def init_db(db_path: Path | str | None = None) -> None:
    """Initialise le schéma (MySQL ou SQLite) s'il n'existe pas encore."""
    with _get_connection(db_path) as (conn, is_mysql):
        if is_mysql:
            stmts = [
                """
                CREATE TABLE IF NOT EXISTS child_profiles (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    pseudonyme VARCHAR(100) NOT NULL,
                    sexe ENUM('garcon', 'fille') NOT NULL,
                    date_naissance DATE NOT NULL,
                    notes TEXT,
                    created_at VARCHAR(32) NOT NULL,
                    updated_at VARCHAR(32) NOT NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """,
                """
                CREATE TABLE IF NOT EXISTS vaccinations (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    child_id INT NOT NULL,
                    vaccine_key VARCHAR(255) NOT NULL,
                    etape VARCHAR(120) NOT NULL,
                    vaccin_nom VARCHAR(150) NOT NULL,
                    date_administration DATE NOT NULL,
                    notes TEXT,
                    UNIQUE KEY uq_child_vaccine (child_id, vaccine_key),
                    CONSTRAINT fk_vax_child FOREIGN KEY (child_id) REFERENCES child_profiles(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """,
                """
                CREATE TABLE IF NOT EXISTS growth_measurements (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    child_id INT NOT NULL,
                    date_mesure DATE NOT NULL,
                    age_mois DOUBLE NOT NULL,
                    poids_kg DOUBLE NOT NULL,
                    taille_cm DOUBLE NULL,
                    notes TEXT,
                    created_at VARCHAR(32) NOT NULL,
                    CONSTRAINT fk_growth_child FOREIGN KEY (child_id) REFERENCES child_profiles(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """,
                """
                CREATE TABLE IF NOT EXISTS triage_history (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    child_id INT NULL,
                    date_evaluation VARCHAR(32) NOT NULL,
                    age_mois INT NOT NULL,
                    duree_jours INT NOT NULL,
                    niveau_alerte VARCHAR(20) NOT NULL,
                    signes_json TEXT NOT NULL,
                    resume VARCHAR(255) NOT NULL,
                    CONSTRAINT fk_triage_child FOREIGN KEY (child_id) REFERENCES child_profiles(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """,
            ]
            cur = conn.cursor()
            for s in stmts:
                cur.execute(s)
        else:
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
    dob = date.fromisoformat(date_naissance) if isinstance(date_naissance, str) else date_naissance
    ref = reference_date or date.today()
    jours = (ref - dob).days
    if jours < 0:
        raise ValueError("La date de naissance ne peut pas être dans le futur.")

    mois = (ref.year - dob.year) * 12 + (ref.month - dob.month)
    if ref.day < dob.day:
        mois -= 1
    mois = max(0, mois)
    return {
        "jours": jours,
        "semaines": jours // 7,
        "mois": mois,
        "mois_decimal": round(jours / 30.4375, 2),
    }


def _normalize_sexe(sexe: str) -> str:
    s = (sexe or "").strip().lower()
    return "garcon" if ("gar" in s or s == "m") else "fille"


# ---------------------------------------------------------------------------
# CRUD PROFIL ENFANT
# ---------------------------------------------------------------------------

def list_profiles(db_path: Path | str | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(
            conn,
            is_mysql,
            "SELECT id, pseudonyme, sexe, date_naissance, notes, created_at, updated_at "
            "FROM child_profiles ORDER BY updated_at DESC, id DESC",
        )
        return [_normalize_row(r) for r in cur.fetchall()]


def get_profile(child_id: int, db_path: Path | str | None = None) -> dict[str, Any] | None:
    init_db(db_path)
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(
            conn,
            is_mysql,
            "SELECT id, pseudonyme, sexe, date_naissance, notes, created_at, updated_at "
            "FROM child_profiles WHERE id = ?",
            (child_id,),
        )
        row = cur.fetchone()
        return _normalize_row(row) if row else None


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
    calculer_age_enfant(dob_str)

    sexe_norm = _normalize_sexe(sexe)
    now = datetime.now().isoformat(timespec="seconds")

    init_db(db_path)
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(
            conn,
            is_mysql,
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
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(
            conn,
            is_mysql,
            "UPDATE child_profiles SET pseudonyme = ?, sexe = ?, date_naissance = ?, notes = ?, updated_at = ? "
            "WHERE id = ?",
            (clean_name, sexe_norm, dob_str, notes.strip(), now, child_id),
        )
        return cur.rowcount > 0


def delete_profile(child_id: int, db_path: Path | str | None = None) -> bool:
    init_db(db_path)
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(conn, is_mysql, "DELETE FROM child_profiles WHERE id = ?", (child_id,))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# CRUD VACCINATIONS
# ---------------------------------------------------------------------------

def get_vaccinations(child_id: int, db_path: Path | str | None = None) -> dict[str, dict[str, Any]]:
    init_db(db_path)
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(
            conn,
            is_mysql,
            "SELECT id, child_id, vaccine_key, etape, vaccin_nom, date_administration, notes "
            "FROM vaccinations WHERE child_id = ?",
            (child_id,),
        )
        return {row["vaccine_key"]: _normalize_row(row) for row in cur.fetchall()}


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
    date.fromisoformat(date_str)

    init_db(db_path)
    with _get_connection(db_path) as (conn, is_mysql):
        if is_mysql:
            sql = (
                "INSERT INTO vaccinations (child_id, vaccine_key, etape, vaccin_nom, date_administration, notes) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON DUPLICATE KEY UPDATE date_administration = VALUES(date_administration), notes = VALUES(notes)"
            )
        else:
            sql = (
                "INSERT INTO vaccinations (child_id, vaccine_key, etape, vaccin_nom, date_administration, notes) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(child_id, vaccine_key) DO UPDATE SET "
                "date_administration = excluded.date_administration, notes = excluded.notes"
            )
        _query(conn, is_mysql, sql, (child_id, vaccine_key, etape, vaccin_nom, date_str, notes.strip()))


def delete_vaccination(child_id: int, vaccine_key: str, db_path: Path | str | None = None) -> bool:
    init_db(db_path)
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(
            conn,
            is_mysql,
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
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(
            conn,
            is_mysql,
            "INSERT INTO growth_measurements (child_id, date_mesure, age_mois, poids_kg, taille_cm, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (child_id, date_str, float(age_mois), float(poids_kg), float(taille_cm) if taille_cm else None, notes.strip(), now),
        )
        return int(cur.lastrowid)


def get_growth_measurements(child_id: int, db_path: Path | str | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(
            conn,
            is_mysql,
            "SELECT id, child_id, date_mesure, age_mois, poids_kg, taille_cm, notes, created_at "
            "FROM growth_measurements WHERE child_id = ? ORDER BY date_mesure ASC, id ASC",
            (child_id,),
        )
        return [_normalize_row(r) for r in cur.fetchall()]


def delete_growth_measurement(measurement_id: int, db_path: Path | str | None = None) -> bool:
    init_db(db_path)
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(conn, is_mysql, "DELETE FROM growth_measurements WHERE id = ?", (measurement_id,))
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
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(
            conn,
            is_mysql,
            "INSERT INTO triage_history (child_id, date_evaluation, age_mois, duree_jours, niveau_alerte, signes_json, resume) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (child_id, now, int(age_mois), int(duree_jours), niveau_alerte, json.dumps(signes, ensure_ascii=False), resume),
        )
        return int(cur.lastrowid)


def get_triage_history(child_id: int | None = None, limit: int = 15, db_path: Path | str | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with _get_connection(db_path) as (conn, is_mysql):
        if child_id is not None:
            cur = _query(
                conn,
                is_mysql,
                "SELECT * FROM triage_history WHERE child_id = ? ORDER BY date_evaluation DESC, id DESC LIMIT ?",
                (child_id, limit),
            )
        else:
            cur = _query(
                conn,
                is_mysql,
                "SELECT * FROM triage_history ORDER BY date_evaluation DESC, id DESC LIMIT ?",
                (limit,),
            )
        results = []
        for r in cur.fetchall():
            item = _normalize_row(r)
            try:
                item["signes"] = json.loads(item.get("signes_json", "[]"))
            except json.JSONDecodeError:
                item["signes"] = []
            results.append(item)
        return results


def delete_triage_record(record_id: int, db_path: Path | str | None = None) -> bool:
    init_db(db_path)
    with _get_connection(db_path) as (conn, is_mysql):
        cur = _query(conn, is_mysql, "DELETE FROM triage_history WHERE id = ?", (record_id,))
        return cur.rowcount > 0
