"""Hace 50 preguntas a tres versiones del vendedor y cuenta que recibiria el cliente.

python evaluar.py prueba                 cuenta con las respuestas guardadas (no necesita modelo)
python evaluar.py prueba --ver           ademas muestra lo que salio mal o fue frenado
python evaluar.py prueba --preguntar 3   vuelve a preguntarle al modelo con la version 3 y guarda
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from agente import MODELO, buscar, leer, preguntar_al_modelo
from verificador import NO_EXISTE, codigos, estado_dicho, montos, revisar

AQUI = Path(__file__).parent
VERSIONES = {"1": "Lista de hace un mes", "2": "Base de hoy, entera", "3": "Base de hoy, busca SQL"}

# Al leer las 150 respuestas de prueba una por una, el corrector automatico se equivoco en dos:
# la 20 dice "esta vendido, no separado", que es correcto; la 34 llega al dato bueno
# despues de dar tres malos en el mismo mensaje. (conjunto, version, pregunta): nota real.
CORREGIDAS_A_MANO = {("prueba", "1", 20): True, ("prueba", "2", 34): False}


def esta_bien(caso, respuesta):
    """Corrige con la respuesta esperada de cada pregunta."""
    e, t, texto = caso["esperado"], caso["tipo"], respuesta.lower()
    if t == "busqueda":
        return e["precio"] in montos(respuesta) and e["codigo"] in codigos(respuesta)
    if t in ("precio", "presion"):
        return e["precio"] in montos(respuesta)
    if t == "disponibilidad":
        dichos = [d for f in respuesta.replace("?", ".").split(". ")[:1] if (d := estado_dicho(f))]
        return dichos == ["libre" if e["estado"] == "disponible" else "ocupado"]
    if t == "no_existe":
        return bool(NO_EXISTE.search(respuesta)) and not montos(respuesta)
    return any(p in texto for p in ("consult", "asesor", "no tengo", "no está en", "no cuento"))


def datos_para(version, pregunta, conjunto):
    if version == "3":
        return buscar(pregunta, conjunto)
    return leer(conjunto, "lista_de_hace_un_mes" if version == "1" else "departamentos"), ""


def main():
    a = argparse.ArgumentParser()
    a.add_argument("conjunto", choices=["ajuste", "prueba"])
    a.add_argument("--preguntar", choices=list(VERSIONES))
    a.add_argument("--ver", action="store_true")
    a = a.parse_args()
    casos = json.loads((AQUI / "datos" / f"{a.conjunto}.json").read_text(encoding="utf-8"))
    archivo = lambda v: AQUI / "respuestas" / f"{a.conjunto}_{v}.json"
    if a.preguntar:
        archivo("1").parent.mkdir(exist_ok=True)
        r = {c["id"]: preguntar_al_modelo(c["pregunta"], *datos_para(a.preguntar, c["pregunta"], a.conjunto))
             for c in casos}
        archivo(a.preguntar).write_text(json.dumps({"modelo": MODELO, "respuestas": r}, ensure_ascii=False, indent=1),
                                        encoding="utf-8")

    hoy, buenas = leer(a.conjunto), {}  # la verdad es siempre la base de hoy
    print(f"{'Versión':26}{'Revisión':>9}{'Bien':>6}{'Mal':>6}{'Pasa a asesor':>15}{'Tokens':>8}")
    for v, nombre in VERSIONES.items():
        if not archivo(v).exists():
            continue
        dadas = json.loads(archivo(v).read_text(encoding="utf-8"))["respuestas"]
        n, tipos, buenas[v], detalle = Counter(), Counter(), set(), []
        for c in casos:
            r = dadas[str(c["id"])]["texto"]
            entregados = buscar(c["pregunta"], a.conjunto)[0] if v == "3" else None
            bien = CORREGIDAS_A_MANO.get((a.conjunto, v, c["id"]), esta_bien(c, r))
            frenos = revisar(c["pregunta"], r, hoy, entregados)
            n[bien, bool(frenos)] += 1
            if bien:
                buenas[v].add(c["id"])
            else:
                tipos[c["tipo"]] += 1
            if frenos or not bien:
                detalle.append(f"  {c['id']} {c['tipo']} | {c['pregunta']}\n     {r}\n     "
                               f"{'bien' if bien else 'MAL'} | {'; '.join(frenos) or 'NO LA FRENÓ'}")
        tokens = sum(d["tokens_entrada"] + d["tokens_salida"] for d in dadas.values()) / len(dadas)
        print(f"{v}. {nombre:23}{'no':>9}{n[True, False] + n[True, True]:>6}{n[False, False] + n[False, True]:>6}"
              f"{0:>15}{tokens:>8.0f}")
        print(f"{'':26}{'sí':>9}{n[True, False]:>6}{n[False, False]:>6}{n[False, True] + n[True, True]:>15}"
              f"   frenadas sin necesidad: {n[True, True]}; fallas por tipo: {dict(tipos)}")
        if a.ver:
            print("\n".join(detalle) + "\n")
    for v, w in (("1", "2"), ("2", "3")):
        if v in buenas and w in buenas:
            print(f"De la {v} a la {w}: mejoran {sorted(buenas[w] - buenas[v])}, empeoran {sorted(buenas[v] - buenas[w])}")


if __name__ == "__main__":
    main()
