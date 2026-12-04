"""Conecta el ENTRENAMIENTO con el SERVICIO.

Toma el best.pt de una corrida de Ultralytics y lo publica en models/ junto con su
ficha (model_card.json): versión, dataset con el que se entrenó (y su huella), umbral,
métricas de la corrida. El servicio lee esa ficha al arrancar y la muestra en /info;
cada veredicto queda registrado con la versión de modelo y de dataset que lo produjo.

Uso (Windows, desde la carpeta del servicio):
    python scripts/exportar_modelo.py ^
        --run "C:\\Users\\maria\\Downloads\\IMACASA\\runs\\classify\\runs_IMACASA\\PC10_mangos_v6" ^
        --dataset "C:\\Users\\maria\\Downloads\\IMACASA\\dataset_PC10_mangos_v6" ^
        --version 0.6.0 --threshold 0.5
"""
import argparse
import csv
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def dataset_fingerprint(root: Path) -> dict:
    """Huella del dataset: conteos por split/clase y un hash de la lista de archivos.
    Si cambia una sola imagen de lugar, cambia la huella."""
    counts, h = {}, hashlib.sha256()
    for split in ("train", "val", "test"):
        for cls_dir in sorted((root / split).glob("*")):
            if not cls_dir.is_dir():
                continue
            files = sorted(p.name for p in cls_dir.iterdir() if p.suffix.lower() in EXTS)
            counts[f"{split}/{cls_dir.name}"] = len(files)
            for f in files:
                h.update(f"{split}/{cls_dir.name}/{f}\n".encode())
    return {"name": root.name, "files_sha256": h.hexdigest()[:16], "counts": counts}


def last_metrics(run: Path) -> dict:
    """Última fila de results.csv de Ultralytics (métricas de VALIDACIÓN, no de prueba)."""
    path = run / "results.csv"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return {}
    last = {k.strip(): v.strip() for k, v in rows[-1].items()}
    return {"epochs_run": len(rows), "source": "results.csv (validación)",
            **{k: float(v) for k, v in last.items() if k.startswith("metrics/")}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="carpeta de la corrida (contiene weights/)")
    ap.add_argument("--weights-file", default="best.pt",
                    help="best.pt (pipeline anterior) o last.pt (entrenar_v7.py usa épocas fijas)")
    ap.add_argument("--dataset", required=True, help="carpeta del dataset usado en esa corrida")
    ap.add_argument("--version", required=True, help="versión del modelo, p. ej. 0.7.0")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--review-upper", type=float, default=None,
                    help="límite superior de la zona gris (DEFECTO + revisión)")
    ap.add_argument("--threshold-status", default="provisional",
                    choices=["provisional", "validacion_cruzada", "validado"])
    ap.add_argument("--defect-class", default="Defectuoso")
    ap.add_argument("--preprocess", default="none", choices=["none", "pad_square"],
                    help="pad_square para modelos entrenados con entrenar_v7.py")
    ap.add_argument("--metrics-json", default=None, help="metricas_v7.json para incluir en la ficha")
    ap.add_argument("--notes", default="")
    ap.add_argument("--out", default="models")
    args = ap.parse_args()

    run, out = Path(args.run), Path(args.out)
    best = run / "weights" / args.weights_file
    if not best.exists():
        raise SystemExit(f"No encontré {best}")
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy2(best, out / "best.pt")

    metrics_v7 = json.loads(Path(args.metrics_json).read_text(encoding="utf-8")) if args.metrics_json else None
    card = {
        "name": "yolo11s-cls-pc10-mangos",
        "version": args.version,
        "trained_at": datetime.fromtimestamp(best.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "weights": "best.pt",
        "weights_sha256": hashlib.sha256((out / "best.pt").read_bytes()).hexdigest()[:16],
        "run": run.name,
        "defect_class": args.defect_class,
        "threshold": args.threshold,
        "review_upper": args.review_upper,
        "threshold_status": args.threshold_status,
        "dataset": dataset_fingerprint(Path(args.dataset)),
        "preprocess": args.preprocess,
        "imgsz": (metrics_v7 or {}).get("entrenamiento", {}).get("imgsz"),
        "metrics": metrics_v7 or last_metrics(run),
        "notes": args.notes,
    }
    (out / "model_card.json").write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(card, indent=2, ensure_ascii=False))
    print(f"\nModelo publicado en {out.resolve()}. Reinicia el servicio para cargarlo.")


if __name__ == "__main__":
    main()
