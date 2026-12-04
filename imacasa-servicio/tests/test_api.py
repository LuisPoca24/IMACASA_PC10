"""Pruebas del contrato de la API (Entrega 2). No necesitan el modelo real: usan un clasificador falso."""
import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import main
from app.model import Prediction, decide

AUTH = ("tester", "secreto")


class FakeClassifier:
    def __init__(self, p_defect=0.9, loaded=True):
        self.p, self._loaded, self.error = p_defect, loaded, None if loaded else "sin pesos"
        from app.model import ModelCard
        self.card = ModelCard(name="fake", version="9.9.9", classes=["Bueno", "Defectuoso"],
                              threshold=0.4, review_upper=0.7, dataset={"name": "ds_test"})

    @property
    def loaded(self):
        return self._loaded

    def load(self):
        pass

    def predict(self, arr):
        v, c, r = decide(self.p, self.card.threshold, self.card.review_upper)
        return Prediction(v, round(c, 4), self.p, r, 12.3)


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("QA_USER", AUTH[0])
    monkeypatch.setenv("QA_PASSWORD", AUTH[1])
    from app import store
    monkeypatch.setattr(store, "DATA_DIR", tmp_path)
    monkeypatch.setattr(store, "LOG_DB", tmp_path / "log.sqlite")
    fake = FakeClassifier()
    monkeypatch.setattr(main, "classifier", fake)
    with TestClient(main.app) as c:
        c.fake = fake
        yield c


def jpg(w=320, h=200, fmt="JPEG"):
    buf = io.BytesIO()
    Image.fromarray(np.full((h, w, 3), 128, np.uint8)).save(buf, format=fmt)
    return buf.getvalue()


def test_health_sin_auth(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_info_requiere_auth(client):
    assert client.get("/info").status_code == 401
    assert client.get("/info", auth=("x", "y")).status_code == 401


def test_info_con_auth(client):
    r = client.get("/info", auth=AUTH)
    body = r.json()
    assert r.status_code == 200
    assert body["estacion"] == "PC10" and body["modo"] == "a"
    for k in ("equipo", "version", "modelo", "timestamp"):
        assert k in body
    assert body["modelo"]["version"] == "9.9.9" and body["modelo"]["cargado"] is True


def test_predict_requiere_auth(client):
    assert client.post("/predict", files={"file": ("m.jpg", jpg(), "image/jpeg")}).status_code == 401


def test_predict_contrato_modo_a(client):
    r = client.post("/predict", auth=AUTH, files={"file": ("m.jpg", jpg(320, 200), "image/jpeg")})
    body = r.json()
    assert r.status_code == 200
    assert body["verdict"] in {"OK", "DEFECTO"}
    assert 0.0 <= body["confidence"] <= 1.0
    assert body["mode"] == "a"
    assert body["image_size"] == [320, 200]
    assert isinstance(body["inference_ms"], float)
    assert "detections" not in body  # solo modos b y c


@pytest.mark.parametrize("p,verdict,review", [(0.1, "OK", False), (0.5, "DEFECTO", True), (0.9, "DEFECTO", False)])
def test_regla_de_decision(client, p, verdict, review):
    client.fake.p = p
    body = client.post("/predict", auth=AUTH, files={"file": ("m.jpg", jpg(), "image/jpeg")}).json()
    assert body["verdict"] == verdict and body["review_required"] is review


def test_imagen_invalida(client):
    r = client.post("/predict", auth=AUTH, files={"file": ("m.jpg", b"no soy una imagen", "image/jpeg")})
    assert r.status_code == 400


def test_formato_no_admitido(client):
    r = client.post("/predict", auth=AUTH, files={"file": ("m.gif", jpg(fmt="GIF"), "image/gif")})
    assert r.status_code == 415


def test_archivo_demasiado_grande(client, monkeypatch):
    monkeypatch.setattr(main, "MAX_BYTES", 1000)
    r = client.post("/predict", auth=AUTH, files={"file": ("m.jpg", jpg(800, 800), "image/jpeg")})
    assert r.status_code == 413


def test_modelo_no_disponible(client, monkeypatch):
    monkeypatch.setattr(main, "classifier", FakeClassifier(loaded=False))
    r = client.post("/predict", auth=AUTH, files={"file": ("m.jpg", jpg(), "image/jpeg")})
    assert r.status_code == 503


def test_sin_credenciales_configuradas_nadie_entra(client, monkeypatch):
    monkeypatch.delenv("QA_PASSWORD")
    assert client.get("/info", auth=AUTH).status_code == 503


def test_cada_veredicto_queda_registrado(client):
    import sqlite3
    client.post("/predict", auth=AUTH, files={"file": ("m.jpg", jpg(), "image/jpeg")})
    from app import store
    with sqlite3.connect(store.LOG_DB) as db:
        row = db.execute("SELECT model_version, dataset_version FROM inspecciones").fetchone()
    assert row == ("9.9.9", "ds_test")


def test_pad_square_no_recorta():
    from app.model import pad_square
    img = np.zeros((300, 100, 3), np.uint8)
    out = pad_square(img)
    assert out.shape == (300, 300, 3)
    assert (out[:, 100:200] == 0).all()  # la imagen original queda completa en el centro


# --- Interfaz: roles, permisos y revisión humana -------------------------------------------

def _login(client, usuario, password, perfil):
    return client.post("/ui/api/login", json={"usuario": usuario, "password": password, "perfil": perfil})


def test_ui_login_por_rol(client):
    assert _login(client, "operario_pc10", "operario-pc10", "operario").status_code == 200
    assert _login(client, "operario_pc10", "mala", "operario").status_code == 401
    assert _login(client, "operario_pc10", "operario-pc10", "supervisor").status_code == 403


def test_ui_contrasenas_no_en_texto_plano(client):
    import sqlite3

    from app import store
    with sqlite3.connect(store.LOG_DB) as db:
        rows = db.execute("SELECT hash FROM usuarios").fetchall()
    assert rows and all("operario-pc10" not in r[0] and "supervisor-qa" not in r[0] for r in rows)


def test_ui_flujo_inspeccion_y_revision(client):
    op = _login(client, "operario_pc10", "operario-pc10", "operario").json()["token"]
    sup = _login(client, "supervisor_qa", "supervisor-qa", "supervisor").json()["token"]
    H = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    client.fake.p = 0.5  # zona de revisión
    r = client.post("/ui/api/inspect", headers=H(op), files={"file": ("m.jpg", jpg(), "image/jpeg")})
    assert r.status_code == 200 and r.json()["review_required"] is True
    iid = r.json()["inspection_id"]
    assert client.get(f"/ui/api/imagen/{iid}", headers=H(op)).status_code == 200
    # el operario no puede confirmar revisiones; el supervisor sí
    body = {"decision": "DEFECTO", "defecto": "Mal remachado"}
    assert client.post(f"/ui/api/revisiones/{iid}", headers=H(op), json=body).status_code == 403
    assert client.post(f"/ui/api/revisiones/{iid}", headers=H(sup), json=body).status_code == 200
    res = client.get("/ui/api/resumen", headers=H(sup)).json()
    assert res["revision"]["revisadas"] == 1
    assert res["defectos_confirmados"] == [{"defecto": "Mal remachado", "n": 1}]
    assert [e["demo"] for e in res["estaciones"]] == [True, False, True]


def test_reiniciar_historial_solo_supervisor(client):
    op = _login(client, "operario_pc10", "operario-pc10", "operario").json()["token"]
    sup = _login(client, "supervisor_qa", "supervisor-qa", "supervisor").json()["token"]
    H = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    for _ in range(2):
        client.post("/ui/api/inspect", headers=H(op), files={"file": ("m.jpg", jpg(), "image/jpeg")})
    assert client.delete("/ui/api/inspecciones", headers=H(op)).status_code == 403
    r = client.delete("/ui/api/inspecciones", headers=H(sup))
    assert r.status_code == 200 and r.json()["inspecciones_borradas"] == 2 and r.json()["fotos_borradas"] == 2
    assert client.get("/ui/api/inspecciones", headers=H(sup)).json()["total"] == 0
    # el login sigue funcionando: los usuarios no se borran
    assert _login(client, "operario_pc10", "operario-pc10", "operario").status_code == 200


def test_ui_sin_sesion(client):
    assert client.get("/ui/api/estado").status_code == 401
    assert client.get("/").status_code == 200  # redirige a la interfaz


def test_metricas_desde_confusion():
    from app.ui import metricas_desde_confusion
    m = metricas_desde_confusion(tp=6, fn=1, fp=4, tn=4)  # prueba del modelo v7
    assert m["accuracy"] == round(10 / 15, 4)
    assert m["precision"] == 0.6 and m["recall"] == round(6 / 7, 4)
    assert m["f1"] == round(2 * 0.6 * (6 / 7) / (0.6 + 6 / 7), 4)
    assert m["especificidad"] == 0.5 and m["tasa_falsos_pass"] == round(1 / 7, 4)


def test_metricas_solo_supervisor(client):
    op = _login(client, "operario_pc10", "operario-pc10", "operario").json()["token"]
    sup = _login(client, "supervisor_qa", "supervisor-qa", "supervisor").json()["token"]
    assert client.get("/ui/api/metricas", headers={"Authorization": f"Bearer {op}"}).status_code == 403
    body = client.get("/ui/api/metricas", headers={"Authorization": f"Bearer {sup}"}).json()
    assert body["modelo"]["version"] == "9.9.9" and "barrido_umbrales" in body
