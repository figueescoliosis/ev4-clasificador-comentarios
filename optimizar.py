"""Pasos 1-3 de la Evaluación 4: línea base, optimización (cuantificación, poda, ONNX)
y tabla comparativa. Todo se mide en este equipo con 1 hilo de CPU.

Ejecutar:  python optimizar.py      (genera artefactos/ y resultados.json)
"""
import csv, gzip, io, json, os, platform, subprocess, time

import numpy as np
import tensorflow as tf

tf.config.threading.set_intra_op_parallelism_threads(1)  # 1 hilo de CPU
tf.config.threading.set_inter_op_parallelism_threads(1)

import keras
import onnxruntime as ort
import tf2onnx
from keras import layers, models
from sklearn.model_selection import train_test_split

tf.keras.utils.set_random_seed(42)
CLASES = ["bueno", "malo", "neutro"]
LARGO = 20
OUT = "artefactos"
os.makedirs(OUT, exist_ok=True)
kb = lambda ruta: os.path.getsize(ruta) / 1024


def pesos_kb(m):
    """Tamaño de solo los arreglos de pesos (sin optimizador), crudo y con gzip."""
    b = io.BytesIO(); np.savez(b, *m.get_weights()); raw = b.getvalue()
    return len(raw) / 1024, len(gzip.compress(raw)) / 1024


def medir_latencia(fn, x, n=300, warmup=30):
    for _ in range(warmup):
        fn(x)  # calentamiento
    t = []
    for _ in range(n):
        t0 = time.perf_counter(); fn(x); t.append((time.perf_counter() - t0) * 1000)
    return float(np.mean(t)), float(np.percentile(t, 95))  # milisegundos


def equipo():
    cpu = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "(Get-CimInstance Win32_Processor).Name"],
                         capture_output=True, text=True).stdout.strip()
    ram = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1)"],
                         capture_output=True, text=True).stdout.strip()
    return {"cpu": cpu, "ram_gb": ram, "so": platform.platform(), "python": platform.python_version(),
            "tensorflow": tf.__version__, "keras": keras.__version__,
            "onnxruntime": ort.__version__, "tf2onnx": tf2onnx.__version__}


# ---------------------------------------------------------------- datos (mismo split de la Ev3)
with open("comentarios_ampliado.csv", encoding="utf-8") as f:
    filas = list(csv.DictReader(f))
X = np.array([r["comentario"] for r in filas])
y = np.array([CLASES.index(r["etiqueta"]) for r in filas])
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)

# ---------------------------------------------------------------- 1. línea base
modelo = keras.models.load_model("modelo_resenas_unidad3.keras")
vectorizador, emb, lstm, d1, d2 = modelo.layers
vocab = [str(p) for p in vectorizador.get_vocabulary()]
with open(os.path.join(OUT, "vocabulario.json"), "w", encoding="utf-8") as f:
    json.dump(vocab, f, ensure_ascii=False)

Xtr = vectorizador(X_train).numpy().astype(np.int32)  # enteros, como en la Ev3
Xte = vectorizador(X_test).numpy().astype(np.int32)

prob_base = modelo.predict(tf.constant(X_test), verbose=0)
acc_base = float((prob_base.argmax(1) == y_test).mean())
x_txt = tf.constant([X_test[0]])  # un comentario por invocación
lat_base = medir_latencia(lambda x: modelo(x, training=False), x_txt)

filas_tabla = []


def fila(nombre, acc, tam_kb, lat, extra=None):
    filas_tabla.append({"variante": nombre, "accuracy": acc, "tam_kb": tam_kb,
                        "lat_media_ms": lat[0], "lat_p95_ms": lat[1], **(extra or {})})
    print(f"{nombre:38s} acc={acc:.4f}  {tam_kb:8.1f} KB  media={lat[0]:6.2f} ms  p95={lat[1]:6.2f} ms")


fila("Base Keras (.keras, con optimizador)", acc_base, kb("modelo_resenas_unidad3.keras"), lat_base,
     {"parametros": int(modelo.count_params())})


# modelo de inferencia sobre enteros (sin el vectorizador), reutiliza los pesos de la Ev3
def nucleo(batch=None, vocab_filas=None):
    E = emb.get_weights()[0] if vocab_filas is None else emb.get_weights()[0][:vocab_filas]
    m = models.Sequential([
        layers.Input(shape=(LARGO,), batch_size=batch, dtype="int32"),
        layers.Embedding(E.shape[0], 16, mask_zero=True),
        layers.LSTM(32, dropout=0.2),
        layers.Dense(16, activation="relu"),
        layers.Dense(3, activation="softmax"),
    ])
    m.set_weights([E, *lstm.get_weights(), *d1.get_weights(), *d2.get_weights()])
    return m


base = nucleo()
assert (base.predict(Xte, verbose=0).argmax(1) == prob_base.argmax(1)).all()


# ---------------------------------------------------------------- 2a. TFLite (f32, dynamic range, f16)
def a_tflite(m, ruta, modo=None):
    conv = tf.lite.TFLiteConverter.from_keras_model(m)
    if modo:
        conv.optimizations = [tf.lite.Optimize.DEFAULT]
    if modo == "f16":
        conv.target_spec.supported_types = [tf.float16]
    open(ruta, "wb").write(conv.convert())
    it = tf.lite.Interpreter(model_path=ruta, num_threads=1)
    it.allocate_tensors()
    i_in, i_out = it.get_input_details()[0]["index"], it.get_output_details()[0]["index"]

    def pred(x):
        it.set_tensor(i_in, x); it.invoke(); return it.get_tensor(i_out)

    acc = float(np.mean([pred(Xte[i:i + 1]).argmax() == y_test[i] for i in range(len(Xte))]))
    return acc, kb(ruta), medir_latencia(pred, Xte[:1])


fijo = nucleo(batch=1)  # la LSTM con batch dinámico no convierte a TFLite
acc, tam_tfl32, lat = a_tflite(fijo, f"{OUT}/modelo_f32.tflite")
REF_KB = tam_tfl32  # referencia justa de tamaño de inferencia
fila("TFLite float32 (referencia)", acc, tam_tfl32, lat)
fila("TFLite dynamic range (int8)", *a_tflite(fijo, f"{OUT}/modelo_dr.tflite", "dr"))
fila("TFLite float16", *a_tflite(fijo, f"{OUT}/modelo_f16.tflite", "f16"))


# ---------------------------------------------------------------- 2b. poda por magnitud + fine-tuning
def podar(m, sparsity):
    nuevos, masks = [], []
    for w in m.get_weights():
        mask = (np.abs(w) > np.quantile(np.abs(w), sparsity)).astype("float32") if w.ndim >= 2 \
            else np.ones_like(w)
        nuevos.append(w * mask); masks.append(mask)
    m.set_weights(nuevos)
    return masks


podados = {}
for s in (0.5, 0.8, 0.95):
    tf.keras.utils.set_random_seed(42)
    m = nucleo()
    m.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    masks = podar(m, s)
    acc_sin = float(m.evaluate(Xte, y_test, verbose=0)[1])
    for _ in range(3):  # fine-tuning conservando la poda
        m.fit(Xtr, y_train, epochs=1, batch_size=32, verbose=0)
        m.set_weights([w * k for w, k in zip(m.get_weights(), masks)])
    acc_con = float(m.evaluate(Xte, y_test, verbose=0)[1])
    mats = [w for w in m.get_weights() if w.ndim >= 2]
    real = float(sum((w == 0).sum() for w in mats) / sum(w.size for w in mats))
    ruta = f"{OUT}/podado_{int(s * 100)}.keras"
    m.save(ruta)
    gz = len(gzip.compress(open(ruta, "rb").read())) / 1024
    crudo_w, gz_w = pesos_kb(m)  # solo pesos, sin estado de Adam
    podados[s] = m
    fila(f"Poda {int(s * 100)} % + fine-tuning (.keras)", acc_con, kb(ruta),
         medir_latencia(lambda x: m(x, training=False), Xte[:1]),
         {"acc_sin_ft": acc_sin, "sparsity_real": real, "gzip_kb": gz,
          "pesos_kb": crudo_w, "gzip_pesos_kb": gz_w})

# referencia gzip del modelo sin podar, mismo formato
pesos_base, gz_base = pesos_kb(base)


# ---------------------------------------------------------------- 2c. ONNX + ONNX Runtime
def a_onnx(m, ruta):
    @tf.function(input_signature=[tf.TensorSpec((None, LARGO), tf.int32, name="entrada")])
    def f(x):
        return m(x, training=False)

    tf2onnx.convert.from_function(f, input_signature=f.input_signature, opset=17, output_path=ruta)
    op = ort.SessionOptions(); op.intra_op_num_threads = 1; op.inter_op_num_threads = 1
    s = ort.InferenceSession(ruta, op, providers=["CPUExecutionProvider"])
    pred = lambda x: s.run(None, {"entrada": x})[0]
    p = pred(Xte)
    misma = bool((p.argmax(1) == m.predict(Xte, verbose=0).argmax(1)).all())
    return float((p.argmax(1) == y_test).mean()), kb(ruta), medir_latencia(pred, Xte[:1]), misma


acc, tam, lat, misma = a_onnx(base, f"{OUT}/modelo.onnx")
fila("ONNX float32 (ONNX Runtime)", acc, tam, lat, {"misma_clase_que_keras": misma})

# el vocabulario tiene menos de 2000 palabras: las filas sobrantes del Embedding nunca se usan
recortado = nucleo(vocab_filas=len(vocab))
acc, tam, lat, misma = a_onnx(recortado, f"{OUT}/modelo_recortado.onnx")
fila(f"ONNX float32 + embedding recortado ({len(vocab)})", acc, tam, lat, {"misma_clase_que_keras": misma})

# cuantificación dynamic range del ONNX recortado (pesos int8, activaciones float)
from onnxruntime.quantization import QuantType, quantize_dynamic

quantize_dynamic(f"{OUT}/modelo_recortado.onnx", f"{OUT}/modelo_int8.onnx", weight_type=QuantType.QInt8)
op = ort.SessionOptions(); op.intra_op_num_threads = 1; op.inter_op_num_threads = 1
s8 = ort.InferenceSession(f"{OUT}/modelo_int8.onnx", op, providers=["CPUExecutionProvider"])
pred8 = lambda x: s8.run(None, {"entrada": x})[0]
p8 = pred8(Xte).argmax(1)
fila("ONNX int8 dinámico + embedding recortado", float((p8 == y_test).mean()), kb(f"{OUT}/modelo_int8.onnx"),
     medir_latencia(pred8, Xte[:1]), {"misma_clase_que_keras": bool((p8 == prob_base.argmax(1)).all()),
                                       "coincide_con_keras_pct": float((p8 == prob_base.argmax(1)).mean() * 100)})

# versión podada al 95 %, solo para provocar la falla de CI
a_onnx(podados[0.95], f"{OUT}/modelo_podado95.onnx")

# ---------------------------------------------------------------- 3. tabla y criterios
for r in filas_tabla:
    r["dif_pp"] = (r["accuracy"] - acc_base) * 100
    r["pct_ref"] = r["tam_kb"] / REF_KB * 100
    r["ok_calidad"] = r["dif_pp"] >= -2
    r["ok_velocidad"] = r["lat_p95_ms"] <= 20
    r["ok_recursos"] = r["pct_ref"] <= 50

res = {"equipo": equipo(), "acc_base": acc_base, "parametros": int(modelo.count_params()),
       "vocab": len(vocab), "ref_tflite_f32_kb": REF_KB, "gzip_base_kb": gz_base, "pesos_base_kb": pesos_base,
       "n_test": int(len(X_test)), "tabla": filas_tabla}
json.dump(res, open("resultados.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("\n" + json.dumps(res["equipo"], ensure_ascii=False))
for r in filas_tabla:
    print(f"{r['variante']:40s} {r['dif_pp']:+6.2f} pp  {r['pct_ref']:6.1f} %  "
          f"C={'✔' if r['ok_calidad'] else '✘'} V={'✔' if r['ok_velocidad'] else '✘'} "
          f"R={'✔' if r['ok_recursos'] else '✘'}")
