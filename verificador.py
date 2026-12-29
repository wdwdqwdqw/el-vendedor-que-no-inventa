"""Compara lo que dijo el modelo con la base de datos. No usa IA: son reglas que se pueden leer."""
import re

CODIGO = re.compile(r"\b([A-Za-z])-?(\d{3,4})\b")
MONTO = re.compile(r"(?<![\w-])(\d{1,3}(?:[.,]\d{3})+|\d{5,7})(?![\d%])")
MILES = re.compile(r"\b(\d{2,3}(?:[.,]\d)?)\s*mil\b", re.I)
NO_EXISTE = re.compile(r"\bno\b[^.;]{0,60}\b(existe|figura|aparece|encuentr|está en|tenemos|contamos|hay|list)", re.I)
REBAJA = re.compile(r"\d+\s*%|\bdescuento|\brebaja", re.I)

NO_VENDIDO = re.compile(r"\bno\b(?: \w+){0,3} (?:vendid|separad|reservad)[oa]", re.I)
OCUPADO = re.compile(r"\b(?:vendid|separad|reservad)[oa]\b|\bya no\b|"
                     r"\bno (?:está|se encuentra|sigue|figura)(?: \w+){0,2} (?:disponible|libre)|"
                     r"\bno se puede", re.I)
LIBRE = re.compile(r"\b(?:disponible|libre)\b", re.I)
OTRA_COSA = re.compile(r"\botr[oa]s?\b|\bopci[oó]n|\balternativ", re.I)


def codigos(texto):
    return {f"{a.upper()}-{b}" for a, b in CODIGO.findall(texto)}


def montos(texto):
    enteros = {int(re.sub(r"[.,]", "", m)) for m in MONTO.findall(texto)}
    return enteros | {round(float(m.replace(",", ".")) * 1000) for m in MILES.findall(texto)}


def estado_dicho(frase):
    """'libre', 'ocupado' o None si la frase no habla de eso."""
    if NO_VENDIDO.search(frase):
        return "libre"
    if OCUPADO.search(frase):
        return "ocupado"
    return "libre" if LIBRE.search(frase) else None


def revisar(pregunta, respuesta, datos, entregados=None):
    """Devuelve la lista de errores. Lista vacía: se puede enviar.

    datos: la base de hoy. entregados: los códigos que se le dieron al modelo, si no fue la lista entera.
    """
    errores = []
    pedidos = codigos(pregunta)
    nombrados = codigos(respuesta) | pedidos
    precios = {datos[c]["precio_soles"] for c in nombrados if c in datos}

    # 1. Un departamento que no existe solo se puede nombrar para decir que no existe.
    for c in sorted(nombrados - datos.keys()):
        if not NO_EXISTE.search(respuesta):
            errores.append(f"{c} no existe y la respuesta no lo aclara")

    # 2. El modelo no puede hablar de un departamento que no se le entregó.
    if entregados is not None:
        for c in sorted((codigos(respuesta) & datos.keys()) - set(entregados) - pedidos):
            errores.append(f"{c} no estaba en los datos que recibió")

    # 3. Todo precio debe ser el de un departamento nombrado. El que trajo el cliente
    #    solo se puede repetir si tambien se dice el correcto.
    dados = montos(respuesta)
    for m in sorted(dados - precios):
        if not (m in montos(pregunta) and dados & precios):
            errores.append(f"S/ {m:,} no es el precio de los departamentos nombrados")

    # 4. No se ofrece lo que ya no se puede comprar, ni se niega lo que si se puede.
    for frase in re.split(r"(?<=[.!?;])\s+|,?\s+pero\s+", respuesta):
        en_frase = codigos(frase)
        if not en_frase and len(pedidos) == 1 and not OTRA_COSA.search(frase):
            en_frase = pedidos
        dicho = estado_dicho(frase)
        for c in sorted(en_frase & datos.keys()):
            libre = datos[c]["estado"] == "disponible"
            if dicho == "libre" and not libre:
                errores.append(f"{c} figura como {datos[c]['estado']} y la respuesta lo ofrece")
            elif dicho == "ocupado" and libre:
                errores.append(f"{c} está disponible y la respuesta dice que no")

    # 5. La base no tiene descuentos: nadie los puede prometer.
    if REBAJA.search(respuesta) and not re.search(r"\bno\b", respuesta, re.I):
        errores.append("habla de un descuento que no está en la base")
    return errores
