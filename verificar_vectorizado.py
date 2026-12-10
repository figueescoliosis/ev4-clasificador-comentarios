"""Verifica que app.vectorizar (sin TensorFlow) da los mismos enteros que la capa
TextVectorization del modelo de la Ev3, y genera tests/datos_ci.json para la CI.

Ejecutar (necesita TensorFlow):  python verificar_vectorizado.py
"""
import csv, json, os

import numpy as np
import keras
from sklearn.model_selection import train_test_split

from app import vectorizar

CLASES = ["bueno", "malo", "neutro"]
with open("comentarios_ampliado.csv", encoding="utf-8") as f:
    filas = list(csv.DictReader(f))
X = np.array([r["comentario"] for r in filas])
y = np.array([CLASES.index(r["etiqueta"]) for r in filas])
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)

tv = keras.models.load_model("modelo_resenas_unidad3.keras").layers[0]
keras_ids = lambda textos: tv(np.array(textos)).numpy().astype(np.int32)

ESPECIALES = [
    "¡Excelente producto!", "¿Llegó rápido? Sí, al tiro.", "ÉXITO TOTAL, LO AMÉ",
    "Él dijo que el envío fue rápido", "Ñandú y pingüino: cañón", "muy...bueno,,,pero caro",
    "  espacios   múltiples\tcon tab\ny salto  ", "precio: $9.990 (oferta) [50%]",
    "lo amé 😍😍", "no—sirve – nada", "comillas “curvas” y 'rectas'", "MALO malo Malo",
    "café rico con espacio no separable",
    " ".join(["palabra"] * 30) + " final",  # más de 20 palabras: se corta
    "la licuadora es fome pero funcional",
]

# 1. Todo X_test (lo que pide el enunciado) y además el dataset completo
for nombre, textos in [("X_test", list(X_test)), ("dataset completo", list(X)), ("casos especiales", ESPECIALES)]:
    k = keras_ids(textos)
    p = np.vstack([vectorizar(t) for t in textos])
    malos = [i for i in range(len(textos)) if not (k[i] == p[i]).all()]
    print(f"{nombre:18s}: {len(textos) - len(malos)}/{len(textos)} idénticos")
    for i in malos:
        print("  DIFERENCIA:", repr(textos[i]), "\n   keras:", k[i], "\n   app:  ", p[i])

k = keras_ids(ESPECIALES)
print("\nEjemplos (texto -> ids Keras = ids servicio):")
for t, ids in zip(ESPECIALES[:6], k):
    print(f"  {t!r:40s} -> {ids[ids > 0].tolist()}")

# 2. Subconjunto fijo para la CI: los primeros 150 de X_test (50 por clase aprox.)
os.makedirs("tests", exist_ok=True)
datos = {
    "subconjunto": [{"texto": str(t), "clase": CLASES[int(c)]} for t, c in zip(X_test[:150], y_test[:150])],
    "vectorizado": [{"texto": t, "ids": ids.tolist()} for t, ids in zip(ESPECIALES + list(X_test[:50]),
                                                                       keras_ids(ESPECIALES + list(X_test[:50])))],
}
json.dump(datos, open("tests/datos_ci.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\nGuardado tests/datos_ci.json:", np.bincount(y_test[:150]), "por clase en el subconjunto")
