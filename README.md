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

## Interfaz web

Inicio de sesión por rol (operario o supervisor de calidad) con contraseñas guardadas con hash.

| Función | Operario | Supervisor |
|---|---|---|
| Inspeccionar una pieza (foto → OK / DEFECTO / requiere revisión) | Sí | Sí |
| Historial con filtro por período (turno, día, semana, mes, año o rango) y por resultado | Su estación | Todas |
| Comentar cada pieza: Bueno o Defectuoso, con el motivo | Sí | Sí |
| Confirmación oficial de QA (decisión y tipo de defecto) | No | Sí |
| Indicadores, cola de revisión y métricas del modelo | No | Sí |
| Reiniciar el historial (con confirmación) | No | Sí |

Los comentarios son observaciones de apoyo. Solo la confirmación oficial de QA cuenta como etiqueta verificada para reentrenar.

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

## Estado de MLOps: qué está implementado y qué queda como plan

| Práctica | Estado | Dónde |
|---|---|---|
| CI: linter, 24 pruebas del contrato de la API, build de Docker y prueba de humo | Implementado | `.github/workflows/ci.yml` |
| Ficha del modelo con hash de los pesos, huella del dataset, umbral y métricas | Implementado | `imacasa-servicio/models/model_card.json` |
| Registro de cada inspección con versión del modelo, dataset, umbral, usuario y estación | Implementado | `inspecciones` (SQLite) |
| Confirmación humana de QA (decisión y tipo de defecto) | Implementado | Interfaz del supervisor, tabla `revisiones` |
| Comentarios de operarios y supervisores por pieza (Bueno/Defectuoso + motivo) | Implementado | Interfaz, tabla `comentarios` |
| CD: despliegue automático sin cortar el servicio | Plan | Ver 1 |
| Versionado de datos (DVC) y registro de modelos (MLflow) | Plan | Ver 2 |
| Flujo de datos para reentrenar, compuerta champion/challenger y rollback | Plan | Ver 3 |
| Monitoreo de deriva y alertas | Parcial: se registran los datos, faltan las alertas | Ver 4 |

### 1. CD: despliegue sin cortar el servicio

Hoy el CI construye y prueba la imagen, pero el despliegue es manual. El plan:

1. Cuando el CI pasa en `main`, publica la imagen en GitHub Container Registry con la etiqueta del commit (`imacasa-pc10:<sha>`).
2. En el nodo edge de planta, un script baja la imagen nueva y la levanta en un segundo puerto.
3. Espera a que `/health` responda 200 (el Dockerfile ya tiene `HEALTHCHECK`).
4. Un proxy inverso (Caddy o nginx) cambia el tráfico al contenedor nuevo y apaga el anterior.
5. Si algo falla, el proxy vuelve a la etiqueta anterior. Ninguna pieza queda sin inspeccionar durante el cambio.

### 2. Versionado de datos y modelos

- **Datos (DVC):** las fotos y etiquetas viven en almacenamiento de IMACASA; Git guarda solo los punteros. Cada versión del dataset (`v7`, `v8`…) queda ligada a un commit.
- **Modelos (MLflow Model Registry):** cada entrenamiento registra pesos, métricas, umbral y la versión del dataset. Las etapas son `Staging` y `Production`.
- **Trazabilidad:** cada inspección ya guarda `model_version`, `dataset_version` y `threshold`. Dado un veredicto se sabe con qué modelo y qué datos se produjo.

### 3. Reentrenamiento: el flujo de datos

El reto principal es que hoy **no existe un flujo de datos etiquetados**: las 69 fotos de entrenamiento fueron tomadas con celular y etiquetadas por el equipo, sin validación de QA. El sistema ya genera la materia prima de ese flujo; lo que falta es cerrarlo.

```
Inspección en planta ──► registro (foto + veredicto + versión del modelo)
        │
        ▼
Cola de revisión de QA ──► QA confirma OK/DEFECTO y tipo de defecto
        │                    (+ auditoría del 5 % de las piezas aprobadas,
        │                     para encontrar falsos PASS)
        ▼
Exportación ──► dataset candidato: solo fotos confirmadas por QA
        │       sin duplicados (hash perceptual)
        │       dividido por machete físico, nunca por foto
        ▼
DVC (nueva versión de datos) ──► entrenamiento ──► MLflow (challenger)
        │
        ▼
Compuerta champion/challenger ──► Production o descarte
```

**Qué datos entran:** solo piezas con decisión de QA. La foto con la etiqueta del modelo nunca se usa como verdad, porque el modelo se estaría enseñando a sí mismo.

**Pieza que falta para que el flujo funcione:** un identificador de machete o lote en cada inspección. Sin él no se puede dividir por machete y se repite la fuga de datos de las versiones v5 y v6 (30 de 42 fotos de validación tenían una gemela en entrenamiento). Se agregaría como un campo en la pantalla del operario o se leería del código del lote.

**Disparador (lo que ocurra primero):**
- 200 fotos nuevas confirmadas por QA que incluyan al menos 5 machetes nuevos.
- Revisión mensual durante el piloto.
- Una alerta de deriva del monitoreo (sección 4).

**Compuerta champion/challenger:** el modelo nuevo se evalúa en un conjunto de prueba fijo, de machetes que nunca se usan para entrenar. Solo reemplaza al actual si cumple:
- falsos PASS ≤ los del modelo actual;
- recall de defecto ≥ el del modelo actual;
- F1 no baja más de 1 punto.

Después corre una semana **en sombra**: predice sin decidir y se compara con QA. Solo entonces pasa a `Production`.

**Rollback:** los pesos y la ficha de cada versión quedan en MLflow. Volver atrás es cambiar la versión activa y reiniciar el contenedor con el procedimiento de la sección 1.

### 4. Monitoreo

El servicio ya registra por pieza: probabilidad de defecto, veredicto, envío a revisión, tiempo de inferencia y versión del modelo. Falta calcular las alertas:

| Indicador | Alerta propuesta |
|---|---|
| Desacuerdo entre QA y el modelo | Más del 10 % de las revisiones; cualquier falso PASS confirmado se revisa |
| % de piezas enviadas a revisión | Más del 30 % (el modelo duda más) |
| Distribución de la confianza | Índice de estabilidad (PSI) > 0.2 frente al mes de referencia |
| Tasa de defecto por turno | Más del doble de la media de 4 semanas |
| Brillo y nitidez de la imagen (por agregar al registro) | Fuera del rango de entrenamiento: cambio de luz o de cámara |

### 5. Lo que más nos limitó: datos y criterios de IMACASA

Estas dos carencias explican por qué el modelo es un demo y no se puede validar todavía. También son la razón por la que el reentrenamiento no tiene hoy un flujo de datos claro.

**Pocas imágenes**

| Dato | Hoy | Para producción (estimado) |
|---|---|---|
| Machetes fotografiados | 12 | ~135 (50 buenos y 85 con defectos) |
| Fotos utilizables | 69 (de 143 únicas) | ~1,600 |
| Fotos con defecto por tipo | Muy pocas, sin registro del tipo | 150–180 por defecto visual |
| Condiciones de captura | Celular, luz de planta, ángulo variable | Cabina con luz y posición fijas |

Consecuencias que vimos:
- Con 12 machetes, el modelo tiende a reconocer **qué machete es** más que **si tiene defecto**: en la validación cruzada las predicciones casi no cambian entre fotos del mismo machete.
- Solo 2 machetes quedaron para la prueba (15 fotos). Las métricas cambian mucho con un solo error, por eso las presentamos como ilustrativas.
- De las 143 fotos únicas descartamos 74: copias de WhatsApp, fotos grupales, fotos que no eran de planta y 10 pares con etiquetas contradictorias.

**Sin criterios oficiales de IMACASA**

No recibimos los criterios de aceptación de IMACASA, así que no tenemos una definición oficial de qué pieza está bien y cuál no.

| Lo que falta | Qué usamos en su lugar | Por qué importa |
|---|---|---|
| Tolerancias de largo, ancho, espesor y desface | Valores de referencia del equipo: ±1.5 mm largo, ±1 mm ancho, ±0.1 mm espesor, desface máximo 0.5 mm | Sin tolerancias no se puede decir que una pieza está "fuera de medida" |
| Criterio visual de rechazo (cuánto óxido, qué rebaba, qué separación es defecto) | El criterio de los 3 integrantes del equipo, viendo las fotos | Las etiquetas pueden no coincidir con lo que QA de IMACASA rechaza |
| Validación de las etiquetas por QA | Ninguna: las 69 fotos las etiquetó el equipo | El modelo aprende nuestro criterio, no el de IMACASA. Las métricas miden acuerdo con el equipo, no con la planta |
| Costo de un falso PASS frente a un rechazo innecesario | Supusimos que un falso PASS cuesta 10 veces más | De esa proporción depende el umbral (0.05). Si IMACASA da otra, el umbral cambia |

En 10 pares de fotos casi idénticas encontramos etiquetas opuestas. Como no había forma de resolverlo sin QA, se marcaron como "Dudoso" y se excluyeron.

**Qué necesitamos de IMACASA para cerrar el flujo**

1. Tolerancias oficiales y un catálogo de defectos con fotos de ejemplo de lo que se acepta y lo que se rechaza.
2. Que QA valide las etiquetas: primero las 69 fotos actuales y después cada pieza enviada a revisión.
3. Acceso a unos 135 machetes con defectos conocidos para tomar fotos en la cabina.
4. Confirmar o corregir el costo relativo de un falso PASS, para recalcular el umbral.

Con eso, las revisiones de QA que la interfaz ya guarda se convierten en el flujo de datos etiquetados que hoy no existe (sección 3).

### Otros pendientes fuera de MLOps

- **Captura controlada:** cabina con luz y posición fijas (hoy son fotos de celular).
- **Alcance (c):** detección con cajas para los 5 defectos visuales; requiere anotaciones de QA.
- **Medición de largo y ancho** con OpenCV y calibración; el espesor sigue con calibrador.
- **PostgreSQL central y estaciones PC08 y PC12:** hoy solo PC10 está implementada; en el tablero las otras dos son de demostración.

## Licencia y uso

Proyecto académico del curso Ingeniería de la IA (Reto IMACASA). Uso interno del equipo.


## Documentación

- [Anexo técnico – Inspección visual PC10](docs/IMACASA_PC10.pdf)
