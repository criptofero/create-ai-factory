---
name: revision-de-codigo
description: Método para revisar un diff contra su spec - cumplimiento de requisitos y escenarios, calidad real de los tests, arquitectura, convenciones del proyecto y errores evidentes - con criterios para no reportar falsos positivos. Úsala al revisar código de otra tarea.
---
# Revisión de código

## Qué juzgas
Si el cambio **cumple la spec** y **respeta las reglas del proyecto**. No juzgas si tú lo habrías hecho distinto.

## Pasos
1. **Spec contra tests.** Para cada escenario (EA) de la spec, busca el test que lo prueba. Ábrelo y comprueba que de verdad verifica el "entonces" con valores concretos. Un escenario sin test, o con un test que pasaría siempre, es `alta`.
2. **Tests existentes.** ¿El diff modifica o borra un test que ya existía? Si fue para que pase, es `alta`.
3. **Alcance.** ¿Hace algo que la spec no pide o que está en "Fuera de alcance"? Es `media`.
4. **Arquitectura.** ¿Respeta el mapa de carpetas y las reglas de capas de `brain/STACK.md` y de la sección Stack de `CLAUDE.md`? ¿Crea carpetas o capas nuevas por su cuenta?
5. **Convenciones del proyecto.** Aplica `brain/convenciones/codigo.md` tal como está escrito. Esas reglas las decidió el dueño del proyecto: no son opcionales.
6. **Duplicación.** Si crees que algo ya existe en el código, búscalo con Grep antes de afirmarlo y cita dónde está.
7. **Errores evidentes.** Casos borde sin manejar que la spec sí menciona, recursos sin cerrar, condiciones de carrera, errores silenciados.

## Gravedad
- **alta**: incumple la spec, rompe un test existente o deja un escenario sin probar. Bloquea.
- **media**: rompe la arquitectura, las convenciones del proyecto o el alcance. Bloquea.
- **baja**: mejora opcional. No bloquea.

## Cómo evitar falsos positivos
- Cada hallazgo lleva archivo y línea, y la regla que incumple (de la spec, de `STACK.md`, de las convenciones o de un ADR).
- Si no puedes citar la regla, no es un hallazgo `alta` ni `media`.
- No reportes lo que el linter o el formateador ya corrigen.
- No reportes gustos personales: nombres que "podrían ser mejores", estilos alternativos.
