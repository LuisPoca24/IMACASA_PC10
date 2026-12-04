"""Carga del modelo entrenado y su ficha (model_card.json), y la regla de decisión."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

MODELS_DIR = Path(os.getenv("MODELS_DIR", Path(__file__).resolve().parents[1] / "models"))


@dataclass
class Prediction:
    verdict: str            # "OK" | "DEFECTO"
    confidence: float       # confianza en el veredicto devuelto (0-1)
    p_defect: float         # probabilidad de la clase defectuosa (0-1)
    review_required: bool   # zona gris: DEFECTO por precaución, QA debe confirmar
    inference_ms: float


@dataclass
class ModelCard:
    """Lo que el entrenamiento le entrega al servicio. La escribe scripts/exportar_modelo.py."""
    name: str = "sin-modelo"
    version: str = "0.0.0"
    trained_at: str | None = None
    weights: str = "best.pt"
    classes: list[str] = field(default_factory=list)
    defect_class: str = "Defectuoso"
    threshold: float = 0.5
    review_upper: float | None = None
    threshold_status: str = "provisional"
    preprocess: str = "none"  # "pad_square": rellenar a cuadrado igual que en el entrenamiento v7
    imgsz: int | None = None  # tamaño al que el entrenamiento redimensionó (LANCZOS) antes de guardar
    dataset: dict = field(default_factory=dict)
    metrics: dict = field(default_factory=dict)
    notes: str = ""

    @classmethod
    def load(cls, path: Path) -> "ModelCard":
        data = json.loads(path.read_text(encoding="utf-8"))
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)


PAD_COLOR = (114, 114, 114)


def pad_square(image_rgb: np.ndarray) -> np.ndarray:
    """Rellena a cuadrado con gris (sin recortar), igual que entrenar_v7.py. Evita que el recorte
    central de YOLO-cls corte el mango en fotos verticales u horizontales."""
    h, w = image_rgb.shape[:2]
    side = max(h, w)
    canvas = np.full((side, side, 3), PAD_COLOR, dtype=image_rgb.dtype)
    y0, x0 = (side - h) // 2, (side - w) // 2
    canvas[y0:y0 + h, x0:x0 + w] = image_rgb
    return canvas


def match_training_cache(image_rgb: np.ndarray, size: int, jpeg_quality: int = 95) -> np.ndarray:
    """Reproduce exactamente cómo entrenar_v7.py guardó las imágenes de entrenamiento:
    redimensionado LANCZOS a `size` y JPEG calidad 95. Sin el paso JPEG, la probabilidad de una
    misma foto llegó a cambiar de 0.01 a 0.13: el modelo es sensible a la compresión."""
    import io

    from PIL import Image
    img = Image.fromarray(image_rgb).resize((size, size), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=jpeg_quality)
    buf.seek(0)
    return np.asarray(Image.open(buf).convert("RGB"))


def decide(p_defect: float, threshold: float, review_upper: float | None) -> tuple[str, float, bool]:
    """Regla de decisión. Nunca aprueba por duda:
    p < umbral -> OK; umbral <= p < review_upper -> DEFECTO + revisión; p >= review_upper -> DEFECTO."""
    if p_defect < threshold:
        return "OK", 1.0 - p_defect, False
    review = review_upper is not None and p_defect < review_upper
    return "DEFECTO", p_defect, review


class Classifier:
    def __init__(self, models_dir: Path = MODELS_DIR):
        self.models_dir = Path(models_dir)
        self.card = ModelCard()
        self.model = None
        self.error: str | None = None
        self._defect_idx: int | None = None

    @property
    def loaded(self) -> bool:
        return self.model is not None

    def load(self) -> None:
        card_path = self.models_dir / "model_card.json"
        try:
            if card_path.exists():
                self.card = ModelCard.load(card_path)
            weights = self.models_dir / self.card.weights
            if not weights.exists():
                raise FileNotFoundError(f"No existe {weights}")
            from ultralytics import YOLO  # import tardío: las pruebas del contrato no lo necesitan

            self.model = YOLO(str(weights), task="classify")
            names = self.model.names
            matches = [i for i, n in names.items() if n == self.card.defect_class]
            if not matches:
                raise ValueError(f"La clase '{self.card.defect_class}' no está en el modelo: {names}")
            self._defect_idx = matches[0]
            if not self.card.classes:
                self.card.classes = [names[i] for i in sorted(names)]
            self.error = None
        except Exception as exc:  # el servicio arranca igual; /predict responde 503
            self.model, self.error = None, f"{type(exc).__name__}: {exc}"

    def predict(self, image_rgb: np.ndarray) -> Prediction:
        if not self.loaded:
            raise RuntimeError(self.error or "Modelo no cargado")
        t0 = time.perf_counter()
        if self.card.preprocess == "pad_square":
            image_rgb = pad_square(image_rgb)
            if self.card.imgsz:
                image_rgb = match_training_cache(image_rgb, self.card.imgsz)
        bgr = np.ascontiguousarray(image_rgb[..., ::-1])  # Ultralytics espera BGR
        result = self.model.predict(bgr, verbose=False)[0]
        p_defect = float(result.probs.data[self._defect_idx])
        ms = (time.perf_counter() - t0) * 1000
        verdict, conf, review = decide(p_defect, self.card.threshold, self.card.review_upper)
        return Prediction(verdict, round(conf, 4), round(p_defect, 4), review, round(ms, 1))
