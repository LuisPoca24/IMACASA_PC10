"""Registro persistente (SQLite): inspecciones, usuarios con rol y revisiones humanas de QA.

SQLite basta para el demo y corre dentro del contenedor. El plan de producción usa PostgreSQL
con el mismo esquema (ver README).
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
LOG_DB = Path(os.getenv("LOG_DB", DATA_DIR / "inspecciones.sqlite"))

INSPECCIONES_COLS = {
    "id": "TEXT PRIMARY KEY", "ts": "TEXT", "estacion": "TEXT", "archivo": "TEXT", "verdict": "TEXT",
    "confidence": "REAL", "p_defect": "REAL", "review_required": "INTEGER", "inference_ms": "REAL",
    "model_version": "TEXT", "dataset_version": "TEXT", "threshold": "REAL",
    "usuario": "TEXT", "origen": "TEXT", "imagen": "TEXT",
}

DEFECTOS_PC10 = [
    "Largo fuera de tolerancia", "Ancho fuera de tolerancia", "Espesor fuera de medida", "Mal acabado",
    "Mal ajuste", "Mal remachado", "Remaches con óxido", "Desface de cacha",
]


@contextmanager
def connect(path: Path | None = None):
    db = sqlite3.connect(path or LOG_DB)
    db.row_factory = sqlite3.Row
    try:
        yield db
        db.commit()
    finally:
        db.close()


def init(path: Path | None = None) -> None:
    path = path or LOG_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as db:
        cols = ", ".join(f"{k} {v}" for k, v in INSPECCIONES_COLS.items())
        db.execute(f"CREATE TABLE IF NOT EXISTS inspecciones ({cols})")
        existing = {r["name"] for r in db.execute("PRAGMA table_info(inspecciones)")}
        for k, v in INSPECCIONES_COLS.items():  # migración simple de registros anteriores
            if k not in existing:
                db.execute(f"ALTER TABLE inspecciones ADD COLUMN {k} {v}")
        db.execute("""CREATE TABLE IF NOT EXISTS usuarios (
            usuario TEXT PRIMARY KEY, rol TEXT NOT NULL, estacion TEXT, nombre TEXT,
            salt TEXT NOT NULL, hash TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS revisiones (
            inspeccion_id TEXT PRIMARY KEY REFERENCES inspecciones(id), ts TEXT, revisor TEXT,
            decision TEXT, defecto TEXT, nota TEXT)""")


def log_inspection(row: dict, path: Path | None = None) -> None:
    keys = [k for k in INSPECCIONES_COLS if k in row]
    try:
        with connect(path) as db:
            db.execute(f"INSERT INTO inspecciones ({', '.join(keys)}) VALUES ({', '.join('?' * len(keys))})",
                       [row[k] for k in keys])
    except sqlite3.Error:
        pass  # el registro nunca debe tumbar una inspección


def clear_history(path: Path | None = None) -> int:
    """Borra todas las inspecciones y sus revisiones de QA. Los usuarios se conservan."""
    with connect(path) as db:
        n = db.execute("SELECT COUNT(*) FROM inspecciones").fetchone()[0]
        db.execute("DELETE FROM revisiones")
        db.execute("DELETE FROM inspecciones")
    return n


# --- Contraseñas (nunca en texto plano): PBKDF2-SHA256 con sal ---------------------------------

def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()
    return salt, digest


def upsert_user(usuario: str, password: str, rol: str, estacion: str, nombre: str) -> None:
    salt, digest = hash_password(password)
    with connect() as db:
        db.execute("INSERT OR REPLACE INTO usuarios VALUES (?,?,?,?,?,?)",
                   (usuario, rol, estacion, nombre, salt, digest))


def check_user(usuario: str, password: str) -> dict | None:
    with connect() as db:
        r = db.execute("SELECT * FROM usuarios WHERE usuario = ?", (usuario,)).fetchone()
    if not r:
        hash_password(password)  # mismo tiempo de respuesta exista o no el usuario
        return None
    _, digest = hash_password(password, r["salt"])
    if not hmac.compare_digest(digest, r["hash"]):
        return None
    return {"usuario": r["usuario"], "rol": r["rol"], "estacion": r["estacion"], "nombre": r["nombre"]}


def seed_demo_users() -> None:
    """Usuarios del demo. Las contraseñas salen de variables de entorno; si no se definen,
    se usan las del README (solo para el demo académico, nunca en producción)."""
    upsert_user("operario_pc10", os.getenv("UI_OPERARIO_PASSWORD", "operario-pc10"),
                "operario", "PC10", "Operario PC10")
    upsert_user("supervisor_qa", os.getenv("UI_SUPERVISOR_PASSWORD", "supervisor-qa"),
                "supervisor", "PC10", "Supervisor de calidad")
