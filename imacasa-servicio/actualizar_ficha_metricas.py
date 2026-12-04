"""Agrega a models/model_card.json el AUC de prueba y el barrido de umbrales,
para que la sección «Métricas del modelo» del dashboard tenga todos los datos.

Uso (desde la carpeta imacasa-servicio):
    python actualizar_ficha_metricas.py --reports "..\\Entrenamiento\\reports_v7"
"""
import argparse
import csv
import json
from pathlib import Path


def auc(y, p):
    """AUC = probabilidad de que un defectuoso tenga más p(defecto) que un bueno (empates cuentan 0.5)."""
    pos = [pi for yi, pi in zip(y, p) if yi == 1]
    neg = [pi for yi, pi in zip(y, p) if yi == 0]
    if not pos or not neg:
        return None
    s = sum(1.0 if a > b else 0.5 if a == b else 0.0 for a in pos for b in neg)
    return round(s / (len(pos) * len(neg)), 3)


def resumen(bloque):
    """Métricas a partir de la matriz de confusión guardada (clase positiva = DEFECTO)."""
    c = bloque.get("confusion") or {}
    def get(prefix):
        return int(next(v for k, v in c.items() if k.startswith(prefix)))
    vp, fn = get("real_Defectuoso_pred_DEFECTO"), get("real_Defectuoso_pred_OK")
    fp, vn = get("real_Bueno_pred_DEFECTO"), get("real_Bueno_pred_OK")
    def div(a, b):
        return a / b if b else float("nan")
    precision, recall = div(vp, vp + fp), div(vp, vp + fn)
    return {
        "n": vp + fn + fp + vn, "vp": vp, "fn (falsos PASS)": fn, "fp (falsos rechazos)": fp, "vn": vn,
        "accuracy": div(vp + vn, vp + fn + fp + vn), "precision": precision, "recall": recall,
        "f1": div(2 * precision * recall, precision + recall), "especificidad": div(vn, vn + fp),
        "auc": bloque.get("auc"),
    }


def imprimir(card):
    m = card["metrics"]
    print("\n" + "=" * 60)
    print(f"MODELO {card.get('name')} v{card.get('version')}")
    print("=" * 60)
    print(f"Umbral elegido ............ {card.get('threshold')}")
    print(f"Zona de revisión hasta .... {card.get('review_upper')}")
    print(f"Regla ..................... {(m.get('umbral') or {}).get('regla', '—')}")
    for nombre, clave in (("PRUEBA (2 machetes apartados)", "prueba"),
                          ("VALIDACIÓN CRUZADA (un machete fuera)", "validacion_cruzada")):
        r = resumen(m[clave])
        print(f"\n--- {nombre} · {r['n']} fotos ---")
        print(f"Accuracy .......... {r['accuracy']:.1%}")
        print(f"Precisión ......... {r['precision']:.1%}")
        print(f"Recall ............ {r['recall']:.1%}")
        print(f"F1-score .......... {r['f1']:.3f}")
        print(f"Especificidad ..... {r['especificidad']:.1%}")
        print(f"AUC ............... {r['auc']}")
        print(f"Matriz: VP={r['vp']}  falsos PASS={r['fn (falsos PASS)']}  "
              f"falsos rechazos={r['fp (falsos rechazos)']}  VN={r['vn']}")
    print("\n" + (m.get("advertencia") or ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reports", required=True, help="carpeta reports_v7 del entrenamiento")
    ap.add_argument("--card", default="models/model_card.json")
    a = ap.parse_args()
    rep, card_path = Path(a.reports), Path(a.card)
    card = json.loads(card_path.read_text(encoding="utf-8"))
    m = card.setdefault("metrics", {})

    with open(rep / "predicciones_prueba.csv", encoding="utf-8") as fh:
        t = list(csv.DictReader(fh))
    m.setdefault("prueba", {})["auc"] = auc([r["clase"] == "Defectuoso" for r in t], [float(r["p_defecto"]) for r in t])

    with open(rep / "predicciones_validacion_cruzada.csv", encoding="utf-8") as fh:
        o = list(csv.DictReader(fh))
    m.setdefault("validacion_cruzada", {})["auc"] = auc([r["clase"] == "Defectuoso" for r in o],
                                                        [float(r["p_defecto"]) for r in o])

    with open(rep / "barrido_umbrales.csv", encoding="utf-8") as fh:
        m["barrido_umbrales"] = [{k: float(v) for k, v in r.items()} for r in csv.DictReader(fh)]

    card_path.write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Ficha actualizada. Umbrales en el barrido:", len(m["barrido_umbrales"]))
    imprimir(card)


if __name__ == "__main__":
    main()