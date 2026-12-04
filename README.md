# IMACASA · Inspección visual PASS/FAIL · Estación PC10 (Montaje)

Demo funcional de inspección visual de machetes para la línea de producción de IMACASA.
El sistema responde si una pieza tiene un defecto visible (**DEFECTO**) o no (**OK**), con
una confianza, y envía a revisión humana las piezas de confianza intermedia.

Alcance declarado: **(a) Pass/Fail** (ver reporte, sección II).

## Servicio en vivo (túnel público)

| | |
|---|---|
| URL del túnel | https://enactment-manicotti-kissing.ngrok-free.dev |
| Interfaz web | https://enactment-manicotti-kissing.ngrok-free.dev/ui/ |
| Túnel | ngrok con dominio estático (la URL no cambia al reiniciar) |
| Credenciales de prueba | Ver la portada del reporte |

Prueba rápida:

```bash
curl -i https://enactment-manicotti-kissing.ngrok-free.dev/health
curl -i https://enactment-manicotti-kissing.ngrok-free.dev/info
curl -i -u <usuario>:<contraseña> https://enactment-manicotti-kissing.ngrok-free.dev/info
curl -i -u <usuario>:<contraseña> -F "file=@ejemplos/20261111_103556.jpg" https://enactment-manicotti-kissing.ngrok-free.dev/predict
```

Resultados esperados: `/health` 200, `/info` sin credenciales 401, `/info` con credenciales 200 + JSON,
`/predict` 200 + veredicto.

Para levantar el túnel (con el servicio corriendo en el puerto 8000):

```powershell
ngrok http --domain=enactment-manicotti-kissing.ngrok-free.dev 8000
```

## Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| `imacasa-servicio/` | Servicio de inferencia (FastAPI), interfaz web, Dockerfile y pruebas |
| `entrenamiento/` | Scripts y métricas del entrenamiento (YOLO11s-cls, versión 7) |
| `ejemplos/` | Fotos de prueba para `/predict` (OK, defecto, caso dudoso y caso de falla) |
| `evidencias/` | Respuestas JSON de las pruebas del servicio |
| `.github/workflows/ci.yml` | CI: linter, pruebas y construcción de la imagen Docker |

## Fotos de ejemplo

Las cuatro fotos son de machetes que el modelo no vio al entrenar.

| Foto | Etiqueta | Veredicto del servicio |
|---|---|---|
| `20261111_103644.jpg` | Bueno | OK (0.99) |
| `20261111_103556.jpg` | Defectuoso | DEFECTO (1.00) |
| `20261111_103511.jpg` | Defectuoso | DEFECTO (0.81), enviado a revisión |
| `20261111_103744.jpg` | Defectuoso | OK (0.99): caso de falla, falso PASS |

## Endpoints de la API

| Método | Ruta | Autenticación | Descripción |
|---|---|---|---|
| GET | `/health` | No | Estado del servicio: `{"status": "ok"}` |
| GET | `/info` | Basic | Equipo, estación, versión, modo, modelo y timestamp |
| POST | `/predict` | Basic | Recibe una imagen (campo `file`, multipart) y responde el veredicto |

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

Interfaz local: `http://localhost:8000/ui/` (operario y supervisor, con inicio de sesión).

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

Ejemplo de prueba local:

```bash
curl -i http://localhost:8000/health
curl -i -u qa:cambia-esta-clave http://localhost:8000/info
curl -i -u qa:cambia-esta-clave -F "file=@ejemplos/20261111_103556.jpg" http://localhost:8000/predict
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
