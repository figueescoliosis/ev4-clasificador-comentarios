"""Prueba el servicio levantado (uvicorn app:app --port 8000) con los comentarios
propios de la Ev3 por HTTP real, más un par de entradas inválidas.

Ejecutar:  python demo_servicio.py
"""
import json
import urllib.error
import urllib.request

URL = "http://127.0.0.1:8000"
PROPIOS = [  # los mismos de probar.py en la Ev3
    ("Compré la juguera para mi mamá y quedó feliz, muele hielo sin problema", "bueno"),
    ("El producto no fue malo, fue excelente", "bueno"),
    ("El producto fue malo, no excelente", "malo"),
    ("Tres semanas esperando el despacho y al final me mandaron otro color", "malo"),
    ("Buenísimo el secador, si lo que querías era quemarte el pelo", "malo"),
    ("Los audífonos suenan decente, para el metro me sirven y ya", "neutro"),
    ("Me llegó ayer, todavía no lo pruebo bien así que no puedo opinar mucho", "neutro"),
    ("El refrigerador enfría bien pero suena como camión, no sé si quedármelo", "neutro"),
]


def post(cuerpo):
    req = urllib.request.Request(f"{URL}/clasificar", json.dumps(cuerpo).encode(),
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


with urllib.request.urlopen(f"{URL}/salud") as r:
    print("GET /salud ->", r.status, json.load(r), "\n")

aciertos = 0
for texto, esperado in PROPIOS:
    _, r = post({"texto": texto})
    ok = r["clase"] == esperado
    aciertos += ok
    p = r["probabilidades"]
    print(f"{'ACIERTO' if ok else 'FALLO  '} esperado={esperado:6s} predicho={r['clase']:6s} "
          f"b={p['bueno']:.2f} m={p['malo']:.2f} n={p['neutro']:.2f} | {texto}")
print(f"\nAciertos: {aciertos}/{len(PROPIOS)}\n")

for cuerpo in ({"texto": ""}, {"texto": "    "}, {}):
    status, r = post(cuerpo)
    print(f"POST /clasificar {json.dumps(cuerpo)} -> {status} {r['detail'][0]['msg']}")
