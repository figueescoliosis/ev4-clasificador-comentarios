"""Pruebas automáticas del servicio (se ejecutan con: pytest -q).

Umbrales (justificación en el informe):
- ACC_MIN 0.95: el modelo base logra 0.9767 en X_test y 0.98 en este subconjunto
  (147/150); el criterio de aceptación tolera hasta 2 pp menos que la base.
- LAT_P95_MAX_MS 20: criterio de aceptación (p95 por comentario, 1 hilo), medido
  sobre la petición HTTP completa, no solo el modelo.
- TAM_MAX_KB 82: 50 % de la referencia TFLite float32 (164 KB).
"""
import json
import os
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

import app as servicio

ACC_MIN, LAT_P95_MAX_MS, TAM_MAX_KB = 0.95, 20.0, 82
DATOS = json.load(open(os.path.join(os.path.dirname(__file__), "datos_ci.json"), encoding="utf-8"))
cliente = TestClient(servicio.app)


def pedir(texto):
    return cliente.post("/clasificar", json={"texto": texto})


def test_salud():
    r = cliente.get("/salud")
    assert r.status_code == 200 and r.json()["estado"] == "ok"


def test_formato_respuesta():
    r = pedir("excelente producto, llegó al tiro")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"clase", "probabilidades"}
    assert body["clase"] in servicio.CLASES
    assert set(body["probabilidades"]) == set(servicio.CLASES)
    assert abs(sum(body["probabilidades"].values()) - 1) < 1e-2
    assert body["clase"] == max(body["probabilidades"], key=body["probabilidades"].get)


@pytest.mark.parametrize("cuerpo", [{"texto": ""}, {"texto": "   "}, {}, {"texto": 123}, {"texto": "a" * 1001}])
def test_entradas_invalidas_son_rechazadas(cuerpo):
    assert cliente.post("/clasificar", json=cuerpo).status_code == 422


@pytest.mark.parametrize("caso", DATOS["vectorizado"], ids=lambda c: c["texto"][:30])
def test_vectorizado_igual_a_textvectorization(caso):
    assert servicio.vectorizar(caso["texto"])[0].tolist() == caso["ids"]


def test_accuracy_minima():
    sub = DATOS["subconjunto"]
    acc = np.mean([pedir(c["texto"]).json()["clase"] == c["clase"] for c in sub])
    print(f"accuracy subconjunto fijo ({len(sub)}): {acc:.4f}")
    assert acc >= ACC_MIN


def test_latencia_p95():
    textos = [c["texto"] for c in DATOS["subconjunto"][:20]]
    for t in textos:
        pedir(t)  # calentamiento
    lat = []
    for i in range(200):
        t0 = time.perf_counter()
        pedir(textos[i % len(textos)])
        lat.append((time.perf_counter() - t0) * 1000)
    p95 = np.percentile(lat, 95)
    print(f"latencia p95: {p95:.2f} ms")
    assert p95 <= LAT_P95_MAX_MS


def test_tamano_modelo():
    kb = os.path.getsize(servicio.MODELO) / 1024
    print(f"tamaño modelo: {kb:.1f} KB")
    assert kb <= TAM_MAX_KB
