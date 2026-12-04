# IMACASA PC10 — Servicio de inferencia (alcance a: Pass/Fail)

Evolución del mock del Checkpoint 1. Conserva `/health` e `/info` y agrega `/predict`
conectado al modelo YOLO11s-cls que produce el entrenamiento.

```
entrenamiento (pc10_pipeline.py)          servicio (este repo)
runs/.../weights/best.pt  ──┐
dataset_PC10_mangos_vX/   ──┼─► scripts/exportar_modelo.py ─► models/best.pt
umbral elegido            ──┘                                 models/model_card.json
                                                                   │
                                   /info muestra versión, dataset y umbral
                                   /predict registra cada veredicto con esa versión
```

## Interfaz web (operario y supervisor)

Abrir `http://localhost:8000` (o la URL del túnel). La interfaz usa la misma API y el mismo modelo.

| Perfil | Usuario | Contraseña (demo) | Puede |
|---|---|---|---|
| Operario | `operario_pc10` | `operario-pc10` | Inspeccionar fotos, ver resultado e historial de su turno |
| Supervisor de calidad | `supervisor_qa` | `supervisor-qa` | Indicadores, historial filtrable, confirmar piezas en revisión (QA) |

Las contraseñas se guardan con hash PBKDF2 (nunca en texto plano) y se cambian con las variables
`UI_OPERARIO_PASSWORD` y `UI_SUPERVISOR_PASSWORD`. Cada rol solo entra con su perfil.

- **Operario:** sube o arrastra la foto → la imagen aparece con el veredicto (Aprobado / Rechazado /
  Requiere revisión), confianza, probabilidad de defecto, tiempo y versión del modelo; KPIs e historial del turno.
- **Supervisor:** total, aprobados, rechazados, tasa de aprobación; distribución de resultados; defectos
  confirmados por QA (el modelo en modo a no identifica el tipo: lo registra QA); evolución por día;
  acuerdo modelo-QA y falsos PASS detectados; estado de PC08/PC10/PC12 (PC08 y PC12 marcados como
  datos de demostración); historial con filtros; cola de revisión donde QA confirma cada pieza.
- Las confirmaciones de QA (`revisiones`) son las etiquetas verificadas para el reentrenamiento.
- Logo oficial: copiar el archivo a `app/static/logo.png` y se usa automáticamente.

## Endpoints

| Método | Ruta | Auth | Respuesta |
|---|---|---|---|
| GET | `/health` | no | `200 {"status":"ok"}` |
| GET | `/info` | Basic | equipo, estación, versión, modo `a`, modelo (versión, dataset, umbral, cargado), timestamp |
| POST | `/predict` | Basic | `verdict`, `confidence`, `mode`, `image_size`, `inference_ms` + campos extra |

Campos extra de `/predict`: `review_required` (zona gris → DEFECTO por precaución),
`inspection_id`, `filename`, `timestamp`, `model_version`, `message`.

Errores: 400 imagen inválida o vacía · 401 credenciales · 413 > 10 MB · 415 formato no admitido ·
503 modelo no cargado o credenciales del servicio sin configurar.

Regla de decisión: `p(Defectuoso) < umbral` → OK; `umbral ≤ p < umbral_revision` → DEFECTO + revisión;
`p ≥ umbral_revision` → DEFECTO. Nunca se aprueba por duda.

## 1. Publicar un modelo entrenado

```cmd
python scripts\exportar_modelo.py --run "RUTA\runs\classify\runs_IMACASA\PC10_mangos_v6" --dataset "RUTA\dataset_PC10_mangos_v6" --version 0.6.0 --threshold 0.5
```

Copia `best.pt` a `models/` y escribe `models/model_card.json` con la huella del dataset y las
métricas de validación de la corrida. `--threshold-status provisional` hasta elegir el umbral con
validación limpia.

## 2. Correr sin Docker (Windows)

```cmd
python -m venv .venv
.venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-dev.txt
set QA_USER=imacasa
set QA_PASSWORD=una-clave
uvicorn app.main:app --port 8000
```

## 3. Correr con Docker

```cmd
docker build -t imacasa-pc10 .
docker run -p 8000:8000 -e QA_USER=imacasa -e QA_PASSWORD=una-clave imacasa-pc10
```

## 4. Prueba en vivo (lo que hará el profesor)

```bash
curl -i https://<url>/health
curl -i https://<url>/info                                   # 401
curl -i -u imacasa:<clave> https://<url>/info                # 200
curl -i -u imacasa:<clave> -F "file=@machete.jpg" https://<url>/predict
```

## Pruebas y CI

`pytest -q` corre 14 pruebas del contrato (no necesitan el modelo). `.github/workflows/ci.yml`
corre linter + pruebas en cada push, construye la imagen Docker y le hace una prueba de humo.

## Registro de inspecciones

Cada `/predict` se guarda en `data/inspecciones.sqlite` con id, veredicto, confianza, p(defecto),
revisión, tiempo, versión de modelo, dataset y umbral. Es la base del monitoreo (tasa de defecto,
confianza media, % a revisión) y de la trazabilidad que pide MLOps.

**Modelo incluido:** v0.7.0, entrenado con `entrenar_v7.py` (solo fotos originales de planta,
división por machete). Umbral 0.05 y zona de revisión hasta 0.95, elegidos con validación cruzada.
`preprocess: pad_square` + `imgsz: 320` en la ficha hacen que la API prepare cada foto exactamente
igual que el entrenamiento (relleno a cuadrado, LANCZOS, JPEG 95); verificado: misma probabilidad
en las 15 fotos de prueba. Métricas ilustrativas en `models/model_card.json`.
