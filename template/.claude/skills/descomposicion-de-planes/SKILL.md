---
name: descomposicion-de-planes
description: Método para descomponer un plan, un brief o un MVP en tareas pequeñas con dependencias - cortes verticales, orden por dependencias, paralelismo, trazabilidad a la fuente y señales de una mala descomposición. Úsala cuando entre un plan completo a la fábrica.
---
# Descomposición de planes

Un plan describe un resultado; la fábrica ejecuta tareas. Tu trabajo es el puente: cada tarea debe poder construirse, probarse y revisarse sola, en el orden correcto, sin que nadie invente lo que el plan no dice.

## Principios
1. **Trazabilidad.** Cada tarea apunta a la parte del plan de la que sale. Si no encuentras de dónde sale, no es una tarea: es una invención.
2. **Cortes verticales.** Prefiere tareas que entregan un comportamiento completo y pequeño (de la entrada a la base de datos) antes que capas sueltas ("todos los modelos", "toda la API"). Un corte vertical se puede probar y demostrar.
3. **Tamaño de un PR.** Una tarea cabe en una revisión razonable: una regla de negocio, un endpoint, una pantalla, un conector. Si su pedido necesita la palabra "y" tres veces, divídela.
4. **La base primero.** El esqueleto del proyecto, el modelo de datos y la autenticación van antes que lo que depende de ellos.
5. **Dependencias reales, no de orden.** Una tarea depende de otra solo si no puede construirse sin ella. Todo lo demás queda libre para correr en paralelo.
6. **El pedido no es la spec.** Describe qué lograr y por qué, en 2 a 6 frases, con los datos del plan que importan. El spec-writer escribirá el detalle cuando la tarea se desbloquee y pueda leer el código que ya exista.

## Cómo cortar
| Señal en el plan | Corte |
|---|---|
| Una entidad con sus reglas | Una tarea para el modelo y las reglas; otra por cada caso de uso que la usa. |
| Una integración externa (API, webhook) | Una tarea para recibir o enviar lo mínimo, otra por cada evento o regla adicional. |
| Una pantalla | Una tarea por flujo de la pantalla, después de la API que necesita. |
| Una métrica o reporte | Después de las tareas que producen los datos. |
| Algo marcado "después", "fase 2" o "futuro" | Fuera de este plan. No lo conviertas en tarea. |

## Camino de cada tarea
- `spec`: comportamiento visible, contratos (API, datos, eventos), reglas de negocio, permisos, datos personales.
- `rapido`: ajustes pequeños sin decisión de por medio (textos, estilos, configuración).
La mayoría de las tareas de un MVP van por `spec`.

## Señales de una mala descomposición
- Una tarea que nadie puede probar sola.
- Dependencias en cadena para todo (nada corre en paralelo) sin una razón técnica.
- Tareas que repiten algo que ya está en `brain/specs/` o en el código.
- Tecnologías o proveedores que el plan ni el brain mencionan.
- Más de 40 tareas: el plan es demasiado grande para una sola descomposición; propón la primera fase y deja el resto fuera.

## Autorrevisión antes de entregar
- [ ] Cada tarea tiene una `fuente` que es un título del plan o una cita textual.
- [ ] Ninguna tarea inventa funcionalidades, tecnologías ni reglas.
- [ ] Las dependencias son reales y no forman ciclos.
- [ ] Lo independiente no depende de nada.
- [ ] Cada pedido se entiende sin leer el plan completo.
- [ ] Lo que falta y cambia la descomposición está en `preguntas`.
