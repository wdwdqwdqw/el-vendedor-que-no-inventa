# El vendedor que no inventa

Un agente que contesta por chat el precio y la disponibilidad de departamentos.
Antes de enviar cada respuesta, un programa la compara con la base de datos.
Si algo no coincide, el mensaje no sale y pasa a un asesor.

Lo hice para estudiar un problema concreto: un cliente reclama porque el agente le dio un precio que no existe.

Todos los datos son inventados: un edificio de 40 departamentos y 50 preguntas de clientes.

## Resultado

50 preguntas nuevas, que escribió otra IA sin ver el programa, usadas una sola vez.
Modelo: `qwen3.5:4b`, pequeño, gratis y en mi propia PC.

| Versión | Qué lee el modelo | Bien | Mal | Tokens por mensaje |
|---|---|---|---|---|
| 1 | La lista de precios de hace un mes | 27 | 23 | 1,356 |
| 2 | La base de hoy, los 40 departamentos | 44 | 6 | 1,361 |
| 3 | La base de hoy, solo las filas que encontró SQL | **49** | **1** | **253** |

Y si además se revisa cada respuesta antes de enviarla:

| Versión | Llega bien al cliente | Llega mal | Pasa a un asesor |
|---|---|---|---|
| 1 | 26 | 3 | 21 |
| 2 | 44 | 3 | 3 |
| 3 | **48** | **1** | 1 |

## Lo que aprendí

1. **El modelo casi no inventaba: repetía datos viejos.** Con las mismas instrucciones, cambiar la lista por la base de hoy bajó los errores de 23 a 6.
2. **Buscar "el más barato" no es trabajo para el modelo.** Los 6 errores de la versión 2 fueron búsquedas. SQL filtra y ordena; el modelo solo redacta. De paso, cada mensaje usa cinco veces menos tokens.
3. **El verificador ayuda, pero no arregla datos malos.** Con la lista vieja frenó casi todo, a costa de mandar 21 de 50 clientes a un asesor.

## Cómo funciona

1. `agente.py` busca en la base lo que pide el cliente y le da al modelo solo esas filas.
2. El modelo redacta la respuesta.
3. `verificador.py` la revisa con reglas, sin IA: que el departamento exista, que el precio sea el suyo, que no se ofrezca uno vendido y que no se prometan descuentos.
4. Si hay un error, el cliente recibe: "Prefiero confirmarlo antes de darte un dato equivocado".

## Cómo correrlo

Python 3.10 o más. No hay que instalar librerías.

```
python -m unittest pruebas          # siembra errores conocidos y mira si se frenan
python evaluar.py prueba --ver      # la tabla de arriba, con las respuestas guardadas
```

Para conversar con él hace falta [Ollama](https://ollama.com):

```
ollama pull qwen3.5:4b
python agente.py
```

## Límites

- Son 50 preguntas, un edificio inventado y un solo modelo. No lo ha usado ningún cliente real.
- 18 de las 50 preguntas apuntan a departamentos que cambiaron de precio o de dueño en el último mes, 16 de ellas a propósito. Por eso los 23 errores de la versión 1 no dicen cuánto falla una lista vieja en la vida real.
- La falla que queda: "¿Cuál sale más cómodo de precio?". El buscador no conoce esa forma de decir barato, le entregó cinco opciones al modelo y este eligió por tamaño. El verificador no la frenó, porque el precio era correcto.
- El verificador revisa códigos, precios, estado y descuentos. No revisa áreas ni otras promesas, como "te agendo una visita". También frena de más: en la versión 3 detuvo una respuesta buena.
- No lo retoqué después de ver las 50 respuestas de la prueba. Solo corregí dos notas del corrector automático al leerlas una por una; están anotadas en `evaluar.py`.

## Quién lo hizo

Daniel Sandoval Estrada. El código y la prueba se escribieron con Claude.
