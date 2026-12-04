# Entrenamiento v7 — mangos PC10 sin fuga de datos

## Qué cambia respecto a v2–v6

| Problema encontrado en v5/v6 | Corrección en v7 |
|---|---|
| 63 imágenes externas, todas en train/Bueno (el modelo podía aprender "foto de catálogo = Bueno") | Solo fotos originales de planta |
| Copias de WhatsApp de la misma foto, a veces con la clase contraria | Una sola copia por foto (la original del celular) |
| 10 fotos con la misma imagen en Bueno y en Defectuoso | Marcadas Dudoso → fuera del entrenamiento, pendientes de QA de IMACASA |
| Val/test con machetes que también estaban en train | Prueba = 2 machetes completos apartados; validación cruzada dejando un machete fuera |
| Aumentaciones de YOLO por defecto (tono, saturación, zoom-recorte, borrado, RandAugment) | Apagadas: solo volteo horizontal y brillo ±20 % (Checkpoint 4.6) |
| Recorte central de YOLO-cls: en fotos 9:16 se pierde ~44 % de la imagen | Relleno a cuadrado (sin recortar), igual en entrenamiento y en la API |
| Aumentación solo de Defectuoso en v6 | Misma aumentación para ambas clases, al vuelo |
| best.pt elegido mirando validación | Épocas fijas (last.pt); la prueba se evalúa una sola vez |
| Umbral fijo 0.5 | Umbral elegido con la validación cruzada: cero falsos PASS |

## Archivos

- `v7_etiquetas_base.csv` — una fila por foto original: machete, clase, si se excluye y por qué.
- `entrenar_v7.py` — todo el proceso, reproducible con semilla 42.
- `reports_v7/` — resultados: `metricas_v7.json`, `barrido_umbrales.csv`,
  `predicciones_validacion_cruzada.csv`, `predicciones_prueba.csv`, `run_final/weights/last.pt`.

## Correrlo (PowerShell, en esta carpeta)

```powershell
python -m pip install ultralytics pandas pillow
python entrenar_v7.py --raw-dir "C:\Users\pocas\Downloads\drive-download-20261201T221518Z-1-001"
```

En CPU tarda ~25 minutos (10 folds + modelo final).

## Publicarlo en el servicio

```powershell
cd ..\imacasa-servicio
python scripts\exportar_modelo.py --run "..\imacasa-entrenamiento\reports_v7\run_final" --dataset "..\imacasa-entrenamiento\dataset_PC10_mangos_v7" --version 0.7.0 --threshold <umbral> --review-upper <umbral_revision> --threshold-status validado --preprocess pad_square --metrics-json "..\imacasa-entrenamiento\reports_v7\metricas_v7.json"
```

Los valores `<umbral>` y `<umbral_revision>` están en `reports_v7/metricas_v7.json`.
