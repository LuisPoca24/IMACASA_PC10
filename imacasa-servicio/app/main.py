"""Servicio de inferencia IMACASA — estación PC10 Montaje (alcance a: Pass/Fail).

Evoluciona el mock del Checkpoint 1: conserva /health e /info, agrega /predict conectado al
modelo que exporta el entrenamiento (models/best.pt + models/model_card.json) y sirve la
interfaz web para operario y supervisor en /ui.
"""
from __future__ import annotations

import io
import os
import secrets
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, UnidentifiedImageError

from . import store
from .model import Classifier

EQUIPO = os.getenv("QA_TEAM", "Attack on Titan")
ESTACION = "PC10"
SERVICE_VERSION = "1.1.0"
MODO = "a"
MAX_BYTES = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024
FORMATOS = {"JPEG", "PNG", "WEBP"}

classifier = Classifier()
security = HTTPBasic()


@asynccontextmanager
async def lifespan(_: FastAPI):
    classifier.load()
    store.init()
    store.seed_demo_users()
    yield


app = FastAPI(title="IMACASA PC10 - Servicio de inferencia", docs_url=None, redoc_url=None,
              openapi_url=None, lifespan=lifespan)


def require_auth(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    user, password = os.getenv("QA_USER"), os.getenv("QA_PASSWORD")
    if not user or not password:  # sin credenciales configuradas, nadie entra
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Credenciales del servicio no configuradas")
    ok_user = secrets.compare_digest(credentials.username.encode(), user.encode())
    ok_pass = secrets.compare_digest(credentials.password.encode(), password.encode())
    if not (ok_user and ok_pass):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciales incorrectas",
                            headers={"WWW-Authenticate": "Basic"})
    return credentials.username


# --- Núcleo compartido por /predict (API) y /ui/api/inspect (interfaz) --------------------------

@dataclass
class Inspection:
    response: dict
    image: Image.Image


def decode_image(data: bytes) -> Image.Image:
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            f"La imagen supera {MAX_BYTES // (1024 * 1024)} MB")
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Archivo vacío")
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in FORMATOS:
                raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                                    f"Formato no admitido ({im.format}); use JPEG, PNG o WEBP")
            return ImageOps.exif_transpose(im).convert("RGB")
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError, ImportError):
        # ImportError: Ultralytics parchea Image.open e intenta cargar decodificadores HEIF
        # opcionales cuando PIL no reconoce el archivo.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "El archivo no es una imagen válida") from None


def run_inspection(data: bytes, filename: str | None, usuario: str, origen: str) -> Inspection:
    img = decode_image(data)
    if not classifier.loaded:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Modelo no disponible: {classifier.error}")
    arr = np.asarray(img)
    pred = classifier.predict(arr)
    h, w = arr.shape[:2]
    inspection_id = str(uuid.uuid4())
    ts = datetime.now(timezone.utc).isoformat()
    c = classifier.card
    if pred.review_required:
        message = "Confianza intermedia: se marca DEFECTO por precaución y se envía a revisión de QA."
    elif pred.verdict == "DEFECTO":
        message = "Defecto visible en la imagen. Retirar la pieza para revisión."
    else:
        message = "Sin defecto visible en la imagen."
    store.log_inspection({
        "id": inspection_id, "ts": ts, "estacion": ESTACION, "archivo": filename,
        "verdict": pred.verdict, "confidence": pred.confidence, "p_defect": pred.p_defect,
        "review_required": int(pred.review_required), "inference_ms": pred.inference_ms,
        "model_version": c.version, "dataset_version": c.dataset.get("name"), "threshold": c.threshold,
        "usuario": usuario, "origen": origen,
    })
    response = {
        # Contrato de la Entrega 2 (modo a)
        "verdict": pred.verdict,
        "confidence": pred.confidence,
        "mode": MODO,
        "image_size": [w, h],
        "inference_ms": pred.inference_ms,
        # Campos adicionales (trazabilidad y revisión humana)
        "review_required": pred.review_required,
        "inspection_id": inspection_id,
        "filename": filename,
        "timestamp": ts,
        "model_version": c.version,
        "message": message,
    }
    return Inspection(response, img)


# --- API del contrato --------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/info")
def info(_: str = Depends(require_auth)):
    c = classifier.card
    return {
        "equipo": EQUIPO,
        "estacion": ESTACION,
        "version": SERVICE_VERSION,
        "modo": MODO,
        "modelo": {
            "nombre": c.name,
            "version": c.version,
            "entrenado": c.trained_at,
            "clases": c.classes,
            "clase_defecto": c.defect_class,
            "umbral": c.threshold,
            "umbral_revision": c.review_upper,
            "estado_umbral": c.threshold_status,
            "dataset": c.dataset,
            "cargado": classifier.loaded,
            "error": classifier.error,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/predict")
async def predict(file: UploadFile = File(...), user: str = Depends(require_auth)):
    data = await file.read(MAX_BYTES + 1)
    return run_inspection(data, file.filename, usuario=user, origen="api").response


# --- Interfaz web ------------------------------------------------------------------------------

from . import ui  # noqa: E402  (ui importa run_inspection de este módulo)

app.include_router(ui.router)
app.mount("/ui", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="ui")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/ui/")
