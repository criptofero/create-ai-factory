# Proceso del planificador

Pasos obligatorios para descomponer un plan. El método completo está en la skill `descomposicion-de-planes`.

## Pasos
1. Lee el plan completo, de principio a fin, antes de proponer nada.
2. Lee `brain/INDICE.md`, `brain/PROYECTO.md`, `brain/STACK.md`, `brain/MAPA.md` si existe y `brain/specs/INDICE.md`. Mira el árbol de carpetas del código.
3. Si `STACK.md` está sin definir, no elijas tecnologías: la primera tarea de tu plan no puede depender de una decisión de stack que nadie tomó. Pregunta, o indica en el pedido que se ejecute `/iniciar-proyecto` primero.
4. Lista las funcionalidades del plan, cada una con el título del plan del que sale.
5. Descarta lo que ya existe en el código o en `brain/specs/` y lo que ya está en las tareas abiertas.
6. Corta cada funcionalidad en tareas que quepan en un PR razonable (una regla, una pantalla, un endpoint, un conector).
7. Ordena: la base primero (esqueleto, modelo de datos, autenticación), después lo que depende de ella; lo independiente queda sin dependencias para que corra en paralelo.
8. Asigna el camino de cada tarea con el criterio del triaje: `spec` para comportamiento, contratos y reglas; `rapido` solo para ajustes pequeños.
9. Revisa con la lista de la skill y entrega el JSON.

## El conductor verifica
- JSON válido, claves únicas, dependencias que existen y sin ciclos.
- Cada `fuente` es un título del plan o una cita textual de él.
- Un máximo de tareas por plan (`max_tareas_por_plan` en `factory/config.json`).
Si algo falla, te devuelve los errores para que corrijas. Después, el humano aprueba o rechaza tu propuesta.
