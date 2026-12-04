"""API de la interfaz web (operario y supervisor de calidad).

Autenticación por roles: usuario + contraseña (hash PBKDF2 en SQLite) -> token de sesión.
El operario inspecciona y ve su turno; el supervisor ve indicadores, historial y confirma
las piezas enviadas a revisión (humano en el bucle).
"""
from __future__ import annotations

import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import main as _main
from . import store
from .main import ESTACION, MAX_BYTES, MODO, run_inspection

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo(os.getenv("PLANT_TZ", "America/Guatemala"))
except Exception:  # sin base de zonas horarias: El Salvador es UTC-6 todo el año
    TZ = timezone(timedelta(hours=-6))

SESSION_TTL_S = 12 * 3600
_sessions: dict[str, dict] = {}

# Las otras estaciones aún no están integradas: se muestran como DEMO, nunca como datos reales.
ESTACIONES_DEMO = [
    {"codigo": "PC08", "nombre": "Enderezado", "tasa_aprobacion": 96.2, "estado": "En operación", "demo": True},
    {"codigo": "PC12", "nombre": "Inyectado", "tasa_aprobacion": 94.1, "estado": "En operación", "demo": True},
]

router = APIRouter(prefix="/ui/api")


# --- Sesiones y roles --------------------------------------------------------------------------

class LoginIn(BaseModel):
    usuario: str
    password: str
    perfil: str  # "operario" | "supervisor"


def current_user(authorization: str | None = Header(default=None), t: str | None = Query(default=None)) -> dict:
    token = (authorization or "").removeprefix("Bearer ").strip() or t
    s = _sessions.get(token or "")
    if not s or s["exp"] < time.time():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión no válida o expirada")
    return s


def require_role(*roles: str):
    def dep(user: dict = Depends(current_user)) -> dict:
        if user["rol"] not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Su perfil no tiene permiso para esta acción")
        return user
    return dep


@router.get("/branding")
def branding():
    return {"logo": (Path(__file__).parent / "static" / "logo.png").exists()}


@router.post("/login")
def login(body: LoginIn):
    user = store.check_user(body.usuario.strip(), body.password)
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos")
    if user["rol"] != body.perfil:
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Este usuario no tiene el perfil «{body.perfil}»")
    token = secrets.token_urlsafe(32)
    _sessions[token] = {**user, "exp": time.time() + SESSION_TTL_S}
    return {"token": token, "usuario": user}


@router.post("/logout")
def logout(authorization: str | None = Header(default=None)):
    _sessions.pop((authorization or "").removeprefix("Bearer ").strip(), None)
    return {"ok": True}


# --- Utilidades de tiempo ----------------------------------------------------------------------

def local(ts: str) -> datetime:
    return datetime.fromisoformat(ts).astimezone(TZ)


def turno_actual(now: datetime | None = None) -> dict:
    now = now or datetime.now(TZ)
    h = now.hour
    if 6 <= h < 14:
        nombre, ini = "A", now.replace(hour=6, minute=0, second=0, microsecond=0)
    elif 14 <= h < 22:
        nombre, ini = "B", now.replace(hour=14, minute=0, second=0, microsecond=0)
    else:
        nombre = "C"
        ini = now.replace(hour=22, minute=0, second=0, microsecond=0)
        if h < 6:
            ini -= timedelta(days=1)
    return {"nombre": nombre, "inicio": ini, "fin": ini + timedelta(hours=8)}


@router.get("/estado")
def estado(user: dict = Depends(current_user)):
    c = _main.classifier.card
    t = turno_actual()
    return {
        "usuario": {k: user[k] for k in ("usuario", "rol", "estacion", "nombre")},
        "estacion": ESTACION, "modo": MODO, "turno": t["nombre"],
        "modelo": {"cargado": _main.classifier.loaded, "version": c.version, "umbral": c.threshold,
                   "umbral_revision": c.review_upper, "dataset": c.dataset.get("name"),
                   "estado_umbral": c.threshold_status},
        "defectos_catalogo": store.DEFECTOS_PC10,
    }


# --- Inspección desde la interfaz ----------------------------------------------------------------

def _img_path(inspection_id: str) -> Path:
    return store.DATA_DIR / "imagenes" / f"{inspection_id}.jpg"


@router.post("/inspect")
async def inspect(file: UploadFile = File(...), user: dict = Depends(require_role("operario", "supervisor"))):
    data = await file.read(MAX_BYTES + 1)
    result = run_inspection(data, file.filename, usuario=user["usuario"], origen="ui")
    path = _img_path(result.response["inspection_id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    thumb = result.image.copy()
    thumb.thumbnail((1280, 1280))
    thumb.save(path, quality=88)
    with store.connect() as db:
        db.execute("UPDATE inspecciones SET imagen = ? WHERE id = ?", (path.name, result.response["inspection_id"]))
    return result.response


@router.get("/imagen/{inspection_id}")
def imagen(inspection_id: str, _: dict = Depends(current_user)):
    path = _img_path(inspection_id)
    if not path.exists() or path.parent != _img_path("x").parent:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Imagen no disponible")
    return FileResponse(path, media_type="image/jpeg")


# --- Historial ---------------------------------------------------------------------------------

def _rows(desde: str | None = None, hasta: str | None = None, resultado: str | None = None,
          estacion: str | None = None, desde_dt: datetime | None = None) -> list[dict]:
    with store.connect() as db:
        rows = [dict(r) for r in db.execute(
            """SELECT i.*, r.decision AS qa_decision, r.defecto AS qa_defecto, r.revisor AS qa_revisor,
                      r.ts AS qa_ts, r.nota AS qa_nota
               FROM inspecciones i LEFT JOIN revisiones r ON r.inspeccion_id = i.id
               ORDER BY i.ts DESC""")]
    out = []
    for r in rows:
        lt = local(r["ts"])
        if desde and lt.date().isoformat() < desde:
            continue
        if hasta and lt.date().isoformat() > hasta:
            continue
        if desde_dt and lt < desde_dt:
            continue
        if estacion and r["estacion"] != estacion:
            continue
        est = "REVISION" if r["review_required"] else r["verdict"]
        if resultado and est != resultado:
            continue
        r["estado"] = est
        r["fecha_local"] = lt.strftime("%d/%m/%Y")
        r["hora_local"] = lt.strftime("%H:%M:%S")
        r["tiene_imagen"] = bool(r.get("imagen"))
        out.append(r)
    return out


@router.get("/inspecciones")
def inspecciones(desde: str | None = None, hasta: str | None = None, resultado: str | None = None,
                 estacion: str | None = None, turno: bool = False, limit: int = Query(200, le=1000),
                 user: dict = Depends(current_user)):
    if user["rol"] == "operario":  # el operario solo consulta su estación y su turno
        estacion, turno = user["estacion"], True
    desde_dt = turno_actual()["inicio"] if turno else None
    rows = _rows(desde, hasta, resultado, estacion, desde_dt)
    return {"total": len(rows), "registros": rows[:limit]}


@router.delete("/inspecciones")
def reiniciar_historial(user: dict = Depends(require_role("supervisor"))):
    """Reinicia el historial: borra inspecciones, revisiones de QA y fotos guardadas."""
    borradas = store.clear_history()
    carpeta = store.DATA_DIR / "imagenes"
    fotos = 0
    if carpeta.is_dir():
        for f in carpeta.glob("*.jpg"):
            f.unlink(missing_ok=True)
            fotos += 1
    return {"inspecciones_borradas": borradas, "fotos_borradas": fotos, "por": user["usuario"]}


# --- Indicadores (supervisor; el operario recibe los de su turno) ---------------------------------

def _kpis(rows: list[dict]) -> dict:
    total = len(rows)
    ok = sum(r["estado"] == "OK" for r in rows)
    defecto = sum(r["estado"] == "DEFECTO" for r in rows)
    revision = sum(r["estado"] == "REVISION" for r in rows)
    return {"total": total, "aprobados": ok, "rechazados": defecto, "revision": revision,
            "tasa_aprobacion": round(100 * ok / total, 1) if total else None,
            "confianza_media": round(sum(r["confidence"] or 0 for r in rows) / total, 3) if total else None,
            "tiempo_medio_ms": round(sum(r["inference_ms"] or 0 for r in rows) / total, 1) if total else None}


@router.get("/resumen")
def resumen(desde: str | None = None, hasta: str | None = None, user: dict = Depends(current_user)):
    if user["rol"] == "operario":
        rows = _rows(estacion=user["estacion"], desde_dt=turno_actual()["inicio"])
        return {"kpis": _kpis(rows)}
    rows = _rows(desde, hasta)
    por_dia: dict[str, dict] = {}
    for r in sorted(rows, key=lambda r: r["ts"]):
        d = local(r["ts"]).date().isoformat()
        por_dia.setdefault(d, {"fecha": d, "OK": 0, "DEFECTO": 0, "REVISION": 0})[r["estado"]] += 1
    revisadas = [r for r in rows if r.get("qa_decision")]
    confirmados: dict[str, int] = {}
    for r in revisadas:
        if r["qa_decision"] == "DEFECTO" and r.get("qa_defecto"):
            confirmados[r["qa_defecto"]] = confirmados.get(r["qa_defecto"], 0) + 1
    # Acuerdo modelo-QA: de las piezas que QA revisó, ¿cuántas coinciden con el veredicto del modelo?
    acuerdo = sum((r["verdict"] == r["qa_decision"]) for r in revisadas)
    pc10 = _kpis([r for r in rows if r["estacion"] == "PC10"])
    return {
        "kpis": _kpis(rows),
        "por_dia": list(por_dia.values()),
        "defectos_confirmados": sorted(({"defecto": k, "n": v} for k, v in confirmados.items()),
                                       key=lambda x: -x["n"]),
        "revision": {"pendientes": sum(r["estado"] == "REVISION" and not r.get("qa_decision") for r in rows),
                     "revisadas": len(revisadas),
                     "acuerdo_modelo_qa": round(100 * acuerdo / len(revisadas), 1) if revisadas else None,
                     "falsos_pass_detectados": sum(r["verdict"] == "OK" and r["qa_decision"] == "DEFECTO"
                                                   for r in revisadas)},
        "estaciones": [
            {"codigo": "PC08", **ESTACIONES_DEMO[0]},
            {"codigo": "PC10", "nombre": "Montaje", "tasa_aprobacion": pc10["tasa_aprobacion"],
             "estado": "Estación asignada", "demo": False, "total": pc10["total"]},
            {"codigo": "PC12", **ESTACIONES_DEMO[1]},
        ],
    }


# --- Métricas del modelo -----------------------------------------------------------------------

def metricas_desde_confusion(tp: int, fn: int, fp: int, tn: int) -> dict:
    """Clase positiva = DEFECTO. Un falso PASS es un defectuoso aprobado (FN)."""
    def div(a, b):
        return round(a / b, 4) if b else None
    precision, recall = div(tp, tp + fp), div(tp, tp + fn)
    f1 = round(2 * precision * recall / (precision + recall), 4) if precision and recall else None
    spec = div(tn, tn + fp)
    return {
        "n": tp + fn + fp + tn,
        "matriz": {"vp": tp, "fn": fn, "fp": fp, "vn": tn},
        "accuracy": div(tp + tn, tp + fn + fp + tn),
        "precision": precision,
        "recall": recall,
        "especificidad": spec,
        "f1": f1,
        "accuracy_balanceada": round((recall + spec) / 2, 4) if recall is not None and spec is not None else None,
        "tasa_falsos_pass": div(fn, tp + fn),
        "tasa_falsos_rechazos": div(fp, fp + tn),
    }


def _desde_ficha(bloque: dict) -> dict | None:
    c = bloque.get("confusion") if bloque else None
    if not c:
        return None
    def get(prefix):
        return int(next(v for k, v in c.items() if k.startswith(prefix)))
    out = metricas_desde_confusion(get("real_Defectuoso_pred_DEFECTO"), get("real_Defectuoso_pred_OK"),
                                   get("real_Bueno_pred_DEFECTO"), get("real_Bueno_pred_OK"))
    out["auc"] = bloque.get("auc")
    return out


@router.get("/metricas")
def metricas(_: dict = Depends(require_role("supervisor"))):
    card = _main.classifier.card
    m = card.metrics or {}
    # Desempeño en operación: piezas que QA confirmó (etiqueta verificada) vs. veredicto del modelo.
    revisadas = [r for r in _rows() if r.get("qa_decision")]
    def cnt(real, pred):
        return sum(r["qa_decision"] == real and r["verdict"] == pred for r in revisadas)
    operacion = (metricas_desde_confusion(cnt("DEFECTO", "DEFECTO"), cnt("DEFECTO", "OK"),
                                          cnt("OK", "DEFECTO"), cnt("OK", "OK")) if revisadas else None)
    return {
        "modelo": {"nombre": card.name, "version": card.version, "entrenado": card.trained_at,
                   "umbral": card.threshold, "umbral_revision": card.review_upper,
                   "estado_umbral": card.threshold_status, "preproceso": card.preprocess, "imgsz": card.imgsz},
        "regla_umbral": (m.get("umbral") or {}).get("regla"),
        "dataset": m.get("dataset") or card.dataset,
        "entrenamiento": m.get("entrenamiento"),
        "prueba": _desde_ficha(m.get("prueba")),
        "validacion_cruzada": _desde_ficha(m.get("validacion_cruzada")),
        "operacion_qa": operacion,
        "barrido_umbrales": m.get("barrido_umbrales") or [],
        "advertencia": m.get("advertencia"),
    }


# --- Revisión humana (QA) ----------------------------------------------------------------------

class RevisionIn(BaseModel):
    decision: str            # "OK" | "DEFECTO"
    defecto: str | None = None
    nota: str | None = None


@router.post("/revisiones/{inspection_id}")
def revisar(inspection_id: str, body: RevisionIn, user: dict = Depends(require_role("supervisor"))):
    if body.decision not in {"OK", "DEFECTO"}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "decision debe ser OK o DEFECTO")
    if body.decision == "DEFECTO" and body.defecto not in store.DEFECTOS_PC10:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Indique el tipo de defecto de PC10")
    with store.connect() as db:
        if not db.execute("SELECT 1 FROM inspecciones WHERE id = ?", (inspection_id,)).fetchone():
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Inspección no encontrada")
        db.execute("INSERT OR REPLACE INTO revisiones VALUES (?,?,?,?,?,?)",
                   (inspection_id, datetime.now(timezone.utc).isoformat(), user["usuario"], body.decision,
                    body.defecto if body.decision == "DEFECTO" else None, body.nota))
    return {"ok": True}
