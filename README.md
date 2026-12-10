# Evaluación 4: clasificador de comentarios en producción

Machine Learning (TIEL26). Benjamín Figueroa y Raphael Cid.

El modelo LSTM de la Evaluación 3 (bueno / malo / neutro) se optimizó y se sirve como API con
**ONNX Runtime, sin TensorFlow**. Modelo en producción: `modelo/modelo.onnx` (ONNX con pesos int8 y
embedding recortado; 47 KB, p95 ≈ 2 ms con 1 hilo, accuracy 97,67 %, igual que la base).

## Servicio

```bash
pip install -r requirements.txt
uvicorn app:app --port 8000
```

- `GET /salud` → `{"estado": "ok", "modelo": "modelo.onnx"}`
- `POST /clasificar` con `{"texto": "llegó al tiro y funciona bacán"}` →
  `{"clase": "bueno", "probabilidades": {"bueno": 0.76, "malo": 0.20, "neutro": 0.03}}`
- Si el texto está vacío, es solo espacios o tiene más de 1.000 caracteres, responde 422.
- La variable de entorno `MODELO` cambia el archivo del modelo; sirve para volver a una versión anterior.

## Pruebas y CI

`pytest -q` verifica el formato de la respuesta, el rechazo de entradas inválidas, que el vectorizado sea
idéntico a TextVectorization, el accuracy (≥ 0,95 sobre 150 comentarios fijos de X_test), la latencia p95
(≤ 20 ms) y el tamaño del modelo (≤ 82 KB). GitHub Actions corre las pruebas en cada push
(`.github/workflows/ci.yml`).

## Reproducir la optimización (Python 3.12, requiere TensorFlow)

```bash
pip install -r requirements-optimizacion.txt
python optimizar.py              # línea base, TFLite, poda, ONNX -> artefactos/ y resultados.json
python verificar_vectorizado.py  # equivalencia del vectorizado -> tests/datos_ci.json
python informe.py                # Informe_Ev4.docx
```
