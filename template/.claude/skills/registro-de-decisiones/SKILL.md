---
name: registro-de-decisiones
description: Método para registrar decisiones de arquitectura como ADR en el brain - cuándo escribir uno, cómo escribirlo para que otros agentes lo usen como fuente de verdad, cómo indexarlo y cómo reemplazarlo. Úsala al definir el stack o al cambiar una decisión.
---
# Registro de decisiones (ADR)

## Por qué importa
El brain es la **fuente de verdad** de los demás agentes. El spec-writer cita los ADR como fuente; si un ADR es vago, el spec-writer no tiene contra qué verificar y termina inventando. Un buen ADR es una regla que un agente puede aplicar sin interpretarla.

## Cuándo se escribe un ADR
- Cada decisión que afecta a más de una tarea: lenguaje, framework, base de datos, arquitectura, autenticación, formato de API, estrategia de tests, despliegue.
- Las decisiones menores relacionadas se agrupan en un solo ADR.
- No se escribe ADR para algo que solo afecta a un archivo.

## Cómo se escribe
Usa `brain/decisiones/ADR-0000-plantilla.md`. Numeración correlativa: `ADR-0001-titulo-corto.md`.
- **Contexto**: el problema y los datos que lo respaldan, incluidas las respuestas de negocio del humano.
- **Decisión**: en una o dos frases, sin "podría" ni "idealmente".
- **Alternativas descartadas**: opciones reales y por qué no.
- **Consecuencias**: aquí van las **reglas que deben seguir los agentes**, escritas como reglas comprobables.

Malo: "Usaremos una buena arquitectura por capas."
Bueno: "El dominio (`src/dominio/`) no importa nada de `src/infraestructura/`. Lo verifica el test de arquitectura `tests/arquitectura/test_capas.py`."

## Indexar
Cada ADR agrega una línea a `brain/INDICE.md`:
`- [ADR-0003 — Base de datos PostgreSQL](decisiones/ADR-0003-base-de-datos.md) · etiquetas: datos, persistencia · estado: vigente`
Las etiquetas son las palabras con las que otro agente lo buscaría. Pon pocas y precisas.

## Cambiar una decisión
Una decisión nunca se edita ni se borra. Se escribe un ADR nuevo que la reemplaza. En el viejo se cambia el estado a `reemplazada por ADR-xxxx`, y lo mismo en su línea del índice.

## Lo que nunca se hace
- Registrar una decisión que el humano no aprobó.
- Inventar datos de negocio para justificarla. Si falta un dato, el ADR lo dice como pendiente.
- Poner versiones de librerías sin haber verificado la versión estable vigente.
