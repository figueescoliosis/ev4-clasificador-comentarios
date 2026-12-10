"""Servicio de clasificación de comentarios (bueno / malo / neutro).

Solo depende de numpy y onnxruntime: sin TensorFlow.
Ejecutar:  uvicorn app:app --port 8000
"""
import json
import os
import re

import numpy as np
import onnxruntime as ort
from fastapi import FastAPI
from pydantic import BaseModel, Field, field_validator

CLASES = ["bueno", "malo", "neutro"]  # mismo orden que en el entrenamiento
LARGO = 20
DIR = os.path.dirname(os.path.abspath(__file__))
MODELO = os.environ.get("MODELO", os.path.join(DIR, "modelo", "modelo.onnx"))

with open(os.path.join(DIR, "modelo", "vocabulario.json"), encoding="utf-8") as f:
    INDICE = {p: i for i, p in enumerate(json.load(f))}  # '' = 0 (relleno), [UNK] = 1

# Mismos signos que quita TextVectorization (lower_and_strip_punctuation)
PUNT = re.compile(rb"""[!"#$%&()\*\+,\-\./:;<=>?@\[\\\]^_`{|}~']""")


def vectorizar(texto: str) -> np.ndarray:
    """Replica TextVectorization: trabaja en bytes UTF-8 porque tf.strings.lower
    solo pasa a minúsculas las letras ASCII ('É' queda 'É') y split separa por
    espacios ASCII."""
    limpio = PUNT.sub(b"", texto.encode("utf-8").lower())
    ids = [INDICE.get(p.decode("utf-8"), 1) for p in limpio.split()][:LARGO]
    return np.array([ids + [0] * (LARGO - len(ids))], dtype=np.int32)


opciones = ort.SessionOptions()
opciones.intra_op_num_threads = 1  # el servidor tiene 1 vCPU compartida
opciones.inter_op_num_threads = 1
sesion = ort.InferenceSession(MODELO, opciones, providers=["CPUExecutionProvider"])
ENTRADA = sesion.get_inputs()[0].name

app = FastAPI(title="Clasificador de comentarios")


class Comentario(BaseModel):
    texto: str = Field(min_length=1, max_length=1000)

    @field_validator("texto")
    @classmethod
    def no_vacio(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("el comentario no puede estar vacío ni ser solo espacios")
        return v


@app.get("/salud")
def salud():
    return {"estado": "ok", "modelo": os.path.basename(MODELO)}


@app.post("/clasificar")
def clasificar(c: Comentario):
    p = sesion.run(None, {ENTRADA: vectorizar(c.texto)})[0][0]
    return {"clase": CLASES[int(p.argmax())],
            "probabilidades": {k: round(float(v), 4) for k, v in zip(CLASES, p)}}
