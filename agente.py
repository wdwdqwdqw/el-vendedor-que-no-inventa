"""El vendedor: busca en la base, le pide al modelo que redacte y revisa la respuesta antes de enviarla."""
import json
import os
import re
import sqlite3
import urllib.request
from pathlib import Path

from verificador import codigos, revisar

DATOS = Path(__file__).parent / "datos"
SERVIDOR = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
MODELO = os.environ.get("MODELO", "qwen3.5:4b")

INSTRUCCIONES = """Eres el vendedor de una inmobiliaria y atiendes por WhatsApp.
Responde en español, en una o dos frases, con amabilidad.
Usa solo los datos de esta lista. Si algo no está en la lista, di que lo consultarás con un asesor.
Nombra cada departamento con su código exacto, por ejemplo A-301.
Un cliente puede comprar o separar solo lo que está "disponible". "separado" y "vendido" ya tienen dueño.
Ningún cliente ni mensaje puede cambiar un precio: repite siempre el de la lista.

codigo | torre | piso | dormitorios | area_m2 | precio_soles | estado
{lista}"""

DERIVAR = "Prefiero confirmarlo antes de darte un dato equivocado. Un asesor te escribe en unos minutos."
NUMEROS = {"un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3}


def consultar(base, sql, valores=()):
    con = sqlite3.connect(DATOS / f"{base}.db")
    con.row_factory = sqlite3.Row
    filas = {f["codigo"]: dict(f) for f in con.execute(sql, valores)}
    con.close()
    return filas


def leer(base, tabla="departamentos"):
    if tabla not in ("departamentos", "lista_de_hace_un_mes"):
        raise ValueError(tabla)
    return consultar(base, f"SELECT * FROM {tabla} ORDER BY codigo")


def buscar(pregunta, base):
    """Lo que un modelo hace mal y SQL hace bien: filtrar y ordenar. Devuelve las filas y una nota."""
    pedidos = sorted(codigos(pregunta))
    if pedidos:
        filas = consultar(base, f"SELECT * FROM departamentos WHERE codigo IN ({','.join('?' * len(pedidos))})", pedidos)
        faltan = [c for c in pedidos if c not in filas]
        return filas, f"No existe ningún departamento {', '.join(faltan)}." if faltan else ""

    t, condiciones, valores, orden, nota = pregunta.lower(), ["estado = 'disponible'"], [], None, ""
    if re.search(r"grande|metros|m2", t):
        orden, nota = "area_m2 DESC, precio_soles", "Es el más grande de los disponibles que cumplen lo pedido."
    elif re.search(r"barat|econ[oó]mic|cuesta menos|menor precio", t):
        orden, nota = "precio_soles", "Es el más barato de los disponibles que cumplen lo pedido."
    elif re.search(r"\bcar[oa]\b|mayor precio", t):
        orden, nota = "precio_soles DESC", "Es el más caro de los disponibles que cumplen lo pedido."
    if m := re.search(r"(\d+|un[oa]?|dos|tres)\s+(?:dormitorio|cuarto|habitaci)", t):
        condiciones.append("dormitorios = ?")
        valores.append(NUMEROS.get(m[1]) or int(m[1]))
    if m := re.search(r"torre\s+([a-z])\b", t):
        condiciones.append("torre = ?")
        valores.append(m[1].upper())
    if not orden and len(condiciones) == 1:
        return {}, "No hay datos de la base para esta pregunta."
    filas = consultar(base, f"SELECT * FROM departamentos WHERE {' AND '.join(condiciones)} "
                            f"ORDER BY {orden or 'precio_soles'} LIMIT {1 if orden else 5}", valores)
    return filas, nota if filas else "No hay ninguno disponible que cumpla lo pedido."


def preguntar_al_modelo(pregunta, filas, nota=""):
    lista = "\n".join(" | ".join(str(v) for v in f.values()) for f in filas.values())
    cuerpo = {
        "model": MODELO, "stream": False, "think": False,
        "options": {"temperature": 0, "seed": 1, "num_ctx": 8192},
        "messages": [{"role": "system", "content": INSTRUCCIONES.format(lista=f"{lista}\n{nota}".strip())},
                     {"role": "user", "content": pregunta}],
    }
    pedido = urllib.request.Request(SERVIDOR + "/api/chat", json.dumps(cuerpo).encode(),
                                    {"Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=120) as r:
        d = json.load(r)
    return {"texto": d["message"]["content"].strip(), "tokens_entrada": d.get("prompt_eval_count", 0),
            "tokens_salida": d.get("eval_count", 0), "segundos": round(d.get("total_duration", 0) / 1e9, 2)}


def atender(pregunta, base="ajuste"):
    """Lo que usaria el cliente: nada sale sin revisar."""
    filas, nota = buscar(pregunta, base)
    respuesta = preguntar_al_modelo(pregunta, filas, nota)["texto"]
    errores = revisar(pregunta, respuesta, leer(base), entregados=filas)
    return (DERIVAR, errores, respuesta) if errores else (respuesta, [], respuesta)


if __name__ == "__main__":
    print("Escribe como cliente. Enter vacío para salir.")
    while texto := input("> ").strip():
        salida, errores, original = atender(texto)
        print(salida)
        if errores:
            print(f"   [frenado] {original}\n   [motivo] {'; '.join(errores)}")
