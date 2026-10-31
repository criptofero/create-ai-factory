---
name: depuracion-sistematica
description: Método para tareas que nacen de un error de producción o un log - reproducir, aislar, encontrar la causa raíz con evidencia, test que falla y arreglo mínimo sin romper lo que funciona. Úsala cuando la tarea tenga origen "error".
---
# Depuración sistemática

## Principio
Se arregla la **causa**, no el síntoma. Y nada se da por arreglado sin un test que antes fallaba y ahora pasa.

## Pasos
1. **Leer la evidencia completa.** Mensaje de error, traza, datos de entrada, hora, versión y cuántas veces ocurrió (las ocurrencias están en la tarea). Copia los datos exactos; no los resumas.
2. **Reproducir.** Escribe el caso mínimo que provoca el mismo error con los datos del log. Si no se puede reproducir, no se adivina el arreglo: se pregunta qué falta (datos, entorno, configuración).
3. **Aislar.** Sigue la traza hasta el primer punto donde el estado ya es incorrecto. Lee ese código. Pregúntate qué supuesto se rompió: un dato nulo, un formato distinto, un límite, una carrera entre procesos, un servicio externo que respondió otra cosa.
4. **Causa raíz con evidencia.** Escribe la causa en una frase y señala el archivo y la línea. Si hay varias hipótesis, di cuál tiene evidencia y cuál no. Nunca presentes una hipótesis como hecho.
5. **Test que falla.** El test reproduce el error con los datos reales del log y falla por la misma razón que en producción.
6. **Arreglo mínimo.** Cambia solo lo necesario para que el test pase. Nada de refactorizaciones grandes "ya que estamos": eso es otra tarea.
7. **Proteger lo que funciona.** Ejecuta todos los tests. Si el arreglo toca un camino compartido, agrega un test del comportamiento que no debe cambiar.
8. **Buscar hermanos.** Busca con Grep el mismo patrón en otros lugares. Si existe, no lo arregles en esta tarea: repórtalo en las notas para que se cree otra tarea.

## Lo que nunca se hace
- Envolver el error en un try/except o catch que lo silencia.
- Cambiar el test para que acepte el comportamiento incorrecto.
- Arreglar algo distinto a lo que muestra la evidencia.
