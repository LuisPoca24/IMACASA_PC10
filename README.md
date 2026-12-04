# IMACASA · Inspección visual PASS/FAIL · Estación PC10 (Montaje)

Demo funcional de inspección visual de machetes para la línea de producción de IMACASA.
El sistema responde si una pieza tiene un defecto visible (**DEFECTO**) o no (**OK**), con
una confianza, y envía a revisión humana las piezas de confianza intermedia.

Alcance declarado: **(a) Pass/Fail** (ver reporte, sección II).

## Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| `imacasa-servicio/` | Servicio de inferencia (FastAPI), interfaz web, Dockerfile y pruebas |
| `entrenamiento/` | Scripts y métricas del entrenamiento (YOLO11s-cls, versión 7) |
| `evidencias/` | Respuestas JSON de las pruebas del servicio |
| `.github/workflows/ci.yml` | CI: linter, pruebas y construcción de la imagen Docker |

## Endpoints de la API

| Método | Ruta | Autenticación | Descripción |
|---|---|---|---|
| GET | `/health` | No | Estado del servicio: `{"status": "ok"}` |
| GET | `/info` | Basic | Equipo, estación, versión, modo, modelo y timestamp |
| POST | `/predict` | Basic | Recibe una imagen (campo `file`, multipart) y responde el veredicto |

Interfaz web: `http://localhost:8000/ui/` (operario y supervisor, con inicio de sesión).

## Correr el servicio en local (Windows, PowerShell)

```powershell
cd imacasa-servicio
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt -r requirements-dev.txt

$env:QA_USER="qa"
$env:QA_PASSWORD="cambia-esta-clave"
$env:UI_OPERARIO_PASSWORD="operario-pc10"
$env:UI_SUPERVISOR_PASSWORD="supervisor-qa"

python -m uvicorn app.main:app --port 8000
```

Pruebas y formato:

```powershell
python -m ruff check app tests scripts
python -m pytest -q
```

## Correr con Docker

```bash
cd imacasa-servicio
docker build -t imacasa-pc10 .
docker run -p 8000:8000 \
  -e QA_USER=qa -e QA_PASSWORD=cambia-esta-clave \
  -e UI_OPERARIO_PASSWORD=operario-pc10 -e UI_SUPERVISOR_PASSWORD=supervisor-qa \
  imacasa-pc10
```

Ejemplo de prueba de la API:

```bash
curl -i http://localhost:8000/health
curl -i -u qa:cambia-esta-clave http://localhost:8000/info
curl -i -u qa:cambia-esta-clave -F "file=@machete.jpg" http://localhost:8000/predict
```

## Reproducir el entrenamiento

Los scripts están en `entrenamiento/`. El dataset de fotos **no** está en el repositorio
(es material interno del equipo). Con el dataset local en la carpeta indicada en
`entrenamiento/LEEME_V7.md`, el proceso completo genera `reports_v7/`, incluidas las métricas
(`metricas_v7.json`) y el barrido de umbrales. El modelo exportado a `imacasa-servicio/models/`
es el resultado de ese proceso.

## Métricas del modelo (versión 0.7.0)

Umbral elegido: 0.05 · zona de revisión: 0.95 · evaluación sin fuga de datos (división por machete físico).

| Evaluación | Accuracy | F1 | AUC |
|---|---|---|---|
| Prueba (2 machetes apartados) | 66.7 % | 0.706 | 0.714 |
| Validación cruzada (un machete fuera) | 64.8 % | 0.725 | 0.643 |

Estas métricas son ilustrativas: pocas fotos, pocos machetes y etiquetas visuales no validadas
por QA de IMACASA.

## Licencia y uso

Proyecto académico del curso Ingeniería de la IA (Reto IMACASA). Uso interno del equipo.
