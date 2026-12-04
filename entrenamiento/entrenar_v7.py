"""Entrenamiento v7 — clasificador de mangos PC10 (Bueno / Defectuoso), sin fuga de datos.

Qué hace, en orden:
  1. Construye el dataset v7 a partir de las FOTOS ORIGINALES de planta (sin copias de WhatsApp,
     sin imágenes externas, sin dudosos). Cada foto se rellena a cuadrado (no se recorta) para que
     YOLO no corte el mango con su recorte central.
  2. Aparta 2 machetes completos como PRUEBA (elegidos al azar con semilla entre los que tienen
     ambas clases). Nunca se usan para entrenar ni para elegir nada.
  3. Validación cruzada dejando un machete fuera (LOMO) sobre los demás: cada foto recibe una
     predicción de un modelo que nunca vio ese machete.
  4. Elige el umbral con esas predicciones (regla: cero falsos PASS) y la zona de revisión.
  5. Entrena el modelo final con todos los machetes de desarrollo y lo evalúa UNA vez en prueba.
  6. Guarda todo en reports_v7/: predicciones, barrido de umbrales, métricas y matrices.

Uso (Windows):
    python entrenar_v7.py --raw-dir "C:\\Users\\pocas\\Downloads\\drive-download-20261201T221518Z-1-001"

Requiere: pip install ultralytics pandas pillow matplotlib
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageOps

CLASES = ["Bueno", "Defectuoso"]
DEFECTO = "Defectuoso"
PAD_COLOR = (114, 114, 114)

# Aumentación coherente con el Checkpoint 4.6: sin cambios de tono/saturación, sin zoom/recorte,
# sin borrado aleatorio, sin RandAugment. Solo volteo horizontal y brillo moderado.
AUG = {"hsv_h": 0.0, "hsv_s": 0.0, "hsv_v": 0.2, "scale": 0.0, "fliplr": 0.5, "flipud": 0.0,
       "erasing": 0.0, "auto_augment": None, "mosaic": 0.0, "mixup": 0.0}


def pad_square(img: Image.Image, size: int) -> Image.Image:
    """Rellena a cuadrado con gris y redimensiona. Misma función que usa la API."""
    img = ImageOps.exif_transpose(img).convert("RGB")
    w, h = img.size
    side = max(w, h)
    canvas = Image.new("RGB", (side, side), PAD_COLOR)
    canvas.paste(img, ((side - w) // 2, (side - h) // 2))
    return canvas.resize((size, size), Image.Resampling.LANCZOS)


def build_cache(labels: pd.DataFrame, raw: Path, cache: Path, size: int) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    for f in labels.foto_original:
        out = cache / f
        if not out.exists():
            with Image.open(raw / f) as im:
                pad_square(im, size).save(out, quality=95)


def make_split_dir(root: Path, parts: dict[str, pd.DataFrame], cache: Path) -> Path:
    if root.exists():
        shutil.rmtree(root)
    for split, df in parts.items():
        for c in CLASES:
            (root / split / c).mkdir(parents=True, exist_ok=True)
        for r in df.itertuples():
            shutil.copy2(cache / r.foto_original, root / split / r.clase / r.foto_original)
    return root


def train(data: Path, out: Path, name: str, args) -> Path:
    from ultralytics import YOLO
    model = YOLO(args.base)
    model.train(data=str(data), epochs=args.epochs, imgsz=args.imgsz, batch=args.batch,
                device=args.device, project=str(out.resolve()), name=name, exist_ok=True, seed=args.seed,
                deterministic=True, patience=args.epochs + 1, plots=False, verbose=False,
                workers=0, **AUG)
    return out.resolve() / name / "weights" / "last.pt"  # épocas fijas: no se elige el modelo mirando val


def predict_probs(weights: Path, files: list[Path]) -> np.ndarray:
    from ultralytics import YOLO
    m = YOLO(str(weights), task="classify")
    idx = next(i for i, n in m.names.items() if n == DEFECTO)
    return np.array([float(m.predict(str(f), verbose=False)[0].probs.data[idx]) for f in files])


def sweep(y_true: np.ndarray, p: np.ndarray) -> pd.DataFrame:
    rows = []
    for t in np.round(np.arange(0.05, 0.96, 0.05), 2):
        pred = p >= t
        fp_pass = int(((y_true == 1) & ~pred).sum())   # defectuoso aprobado
        f_rej = int(((y_true == 0) & pred).sum())      # bueno rechazado
        tp = int(((y_true == 1) & pred).sum())
        tn = int(((y_true == 0) & ~pred).sum())
        rows.append({"umbral": t, "falsos_PASS": fp_pass, "falsos_rechazos": f_rej,
                     "recall_defecto": tp / max(1, tp + fp_pass), "especificidad": tn / max(1, tn + f_rej),
                     "accuracy": (tp + tn) / len(y_true)})
    return pd.DataFrame(rows)


def choose_threshold(sw: pd.DataFrame, p: np.ndarray, y: np.ndarray, max_reject: float) -> dict:
    """Umbral más alto con 0 falsos PASS. Si exige rechazar más de `max_reject` de los buenos,
    se usa el umbral más alto con recall de defecto >= 0.95 y se documenta."""
    ok = sw[sw.falsos_PASS == 0]
    rule = "cero falsos PASS en validación cruzada"
    if ok.empty or (1 - ok.iloc[-1].especificidad) > max_reject:
        ok = sw[sw.recall_defecto >= 0.95]
        rule = "recall de defecto >= 95 % (cero falsos PASS rechazaba demasiados buenos)"
    if ok.empty:
        # Ningún umbral alcanza la meta: se minimiza el costo suponiendo que un falso PASS
        # cuesta 10 veces un falso rechazo (supuesto a validar con IMACASA).
        cost = 10 * sw.falsos_PASS + sw.falsos_rechazos
        ok = sw.loc[[cost.idxmin()]]
        rule = ("ningún umbral logra cero falsos PASS ni recall >= 95 %; se elige el de menor costo "
                "(falso PASS = 10 x falso rechazo)")
    t = float(ok.iloc[-1].umbral)
    buenos = p[y == 0]
    upper = float(min(0.95, np.ceil((buenos.max() if len(buenos) else t) * 20) / 20 + 0.05))
    return {"umbral": t, "umbral_revision": max(upper, round(t + 0.05, 2)), "regla": rule}


def confusion(y: np.ndarray, pred: np.ndarray) -> dict:
    return {"real_Defectuoso_pred_DEFECTO": int(((y == 1) & pred).sum()),
            "real_Defectuoso_pred_OK (falso PASS)": int(((y == 1) & ~pred).sum()),
            "real_Bueno_pred_DEFECTO (falso rechazo)": int(((y == 0) & pred).sum()),
            "real_Bueno_pred_OK": int(((y == 0) & ~pred).sum())}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", required=True, help="carpeta con las fotos originales")
    ap.add_argument("--labels", default="v7_etiquetas_base.csv")
    ap.add_argument("--work", default="trabajo_v7")
    ap.add_argument("--reports", default="reports_v7")
    ap.add_argument("--base", default="yolo11s-cls.pt")
    ap.add_argument("--imgsz", type=int, default=320)
    ap.add_argument("--epochs", type=int, default=15)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--test-machetes", type=int, default=2)
    ap.add_argument("--max-reject", type=float, default=0.6,
                    help="fracción máxima de buenos rechazados aceptable para la regla de cero falsos PASS")
    args = ap.parse_args()

    raw, work, rep = Path(args.raw_dir), Path(args.work), Path(args.reports)
    rep.mkdir(parents=True, exist_ok=True)
    labels = pd.read_csv(args.labels)
    labels = labels[~labels.get("excluir", False).astype(bool)] if "excluir" in labels else labels
    labels = labels[["foto_original", "machete", "clase"]].reset_index(drop=True)
    cache = work / "cache"
    build_cache(labels, raw, cache, args.imgsz)

    # 1) Prueba: machetes completos, al azar con semilla, entre los que tienen ambas clases.
    both = sorted(m for m, g in labels.groupby("machete") if g.clase.nunique() == 2)
    test_m = sorted(random.Random(args.seed).sample(both, args.test_machetes))
    test = labels[labels.machete.isin(test_m)]
    dev = labels[~labels.machete.isin(test_m)]
    print(f"Prueba (apartada): {test_m} -> {len(test)} fotos {test.clase.value_counts().to_dict()}")
    print(f"Desarrollo: {sorted(dev.machete.unique())} -> {len(dev)} fotos {dev.clase.value_counts().to_dict()}")

    # 2) Validación cruzada dejando un machete fuera.
    oof = []
    for m in sorted(dev.machete.unique()):
        tr, va = dev[dev.machete != m], dev[dev.machete == m]
        d = make_split_dir(work / f"fold_{m}", {"train": tr, "val": va}, cache)
        w = train(d, work / "runs", f"fold_{m}", args)
        p = predict_probs(w, [cache / f for f in va.foto_original])
        oof.append(va.assign(p_defecto=p, fold=m))
        print(f"  fold {m}: {len(va)} fotos evaluadas")
    oof = pd.concat(oof)
    oof.to_csv(rep / "predicciones_validacion_cruzada.csv", index=False)
    y = (oof.clase == DEFECTO).astype(int).to_numpy()
    sw = sweep(y, oof.p_defecto.to_numpy())
    sw.to_csv(rep / "barrido_umbrales.csv", index=False)
    choice = choose_threshold(sw, oof.p_defecto.to_numpy(), y, args.max_reject)
    print("Umbral elegido:", choice)

    # 3) Modelo final con todo el desarrollo; prueba evaluada una sola vez.
    d = make_split_dir(work / "final", {"train": dev, "val": dev}, cache)  # val = train: la prueba no se toca
    w_final = train(d, work / "runs", "final", args)
    pt = predict_probs(w_final, [cache / f for f in test.foto_original])
    test = test.assign(p_defecto=pt)
    test["veredicto"] = np.where(pt >= choice["umbral"], "DEFECTO", "OK")
    test["revision"] = (pt >= choice["umbral"]) & (pt < choice["umbral_revision"])
    test.to_csv(rep / "predicciones_prueba.csv", index=False)
    yt = (test.clase == DEFECTO).astype(int).to_numpy()

    pred_oof = oof.p_defecto.to_numpy() >= choice["umbral"]
    metrics = {
        "dataset": {"fotos": len(labels), "machetes": labels.machete.nunique(),
                    "por_clase": labels.clase.value_counts().to_dict(),
                    "prueba_machetes": test_m, "prueba_fotos": len(test)},
        "entrenamiento": {"base": args.base, "imgsz": args.imgsz, "epochs": args.epochs, "seed": args.seed,
                          "aumentacion": {k: v for k, v in AUG.items()}, "preproceso": "relleno a cuadrado"},
        "umbral": choice,
        "validacion_cruzada": {"n": len(oof), **sw[sw.umbral == choice["umbral"]].iloc[0].to_dict(),
                               "confusion": confusion(y, pred_oof),
                               "accuracy_umbral_0.5": float(((oof.p_defecto >= 0.5).astype(int) == y).mean())},
        "prueba": {"n": len(test), "accuracy": float(((pt >= choice["umbral"]).astype(int) == yt).mean()),
                   "confusion": confusion(yt, pt >= choice["umbral"]),
                   "enviadas_a_revision": int(test.revision.sum())},
        "advertencia": "Métricas ilustrativas: pocas fotos y pocos machetes; etiquetas visuales del equipo, "
                       "no validadas por QA de IMACASA.",
    }
    (rep / "metricas_v7.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False, default=float),
                                          encoding="utf-8")
    # Dataset final publicado (para la ficha del modelo y para DVC).
    make_split_dir(Path("dataset_PC10_mangos_v7"), {"train": dev, "test": test}, cache)
    shutil.copytree(w_final.parent.parent, rep / "run_final", dirs_exist_ok=True)
    print(json.dumps(metrics, indent=2, ensure_ascii=False, default=float))


if __name__ == "__main__":
    main()
