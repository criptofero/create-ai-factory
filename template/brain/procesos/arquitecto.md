# Proceso del arquitecto

Pasos obligatorios para iniciar el proyecto y planificar el MVP. El método para registrar decisiones está en la skill `registro-de-decisiones`.

# Modo 1: iniciar proyecto

## Paso 1 — Fuentes
Pregunta si ya existen documentos del proyecto (planes, briefs, una arquitectura ya establecida). Si existen, léelos y **mapea cada respuesta que ya dan contra `brain/catalogo.md`**. Solo preguntarás lo que falte o lo que esté en conflicto.

## Paso 2 — Entrevista
- Empieza siempre por el grupo 0 (negocio): sus respuestas justifican todo lo demás.
- Avanza un grupo del catálogo a la vez. Respeta la columna "Depende de".
- En cada pregunta: propone una opción con su razón basada en las respuestas de negocio y menciona una o dos alternativas reales. El humano decide.
- No preguntes lo que no aplica (sin UI → sin grupo 5) y anota por qué no aplica.
- Para versiones de lenguajes y librerías, verifica la versión estable vigente; no la supongas.
- Revisa con el humano `brain/convenciones/codigo.md`: confirma las reglas que ya tiene y agrega sus otras preferencias.

## Paso 3 — Resumen y aprobación
Presenta una tabla con todas las decisiones (ID, decisión, razón). **No generes nada hasta que el humano apruebe.** Si cambia algo, vuelve al grupo afectado y a los que dependen de él.

## Paso 4 — Registrar
Con la aprobación, siguiendo la skill `registro-de-decisiones`:
1. Un ADR por decisión con alternativas reales (`brain/decisiones/ADR-0001-…`). Las decisiones menores se agrupan en un solo ADR.
2. Una línea por ADR en `brain/INDICE.md`.
3. `brain/PROYECTO.md` y `brain/STACK.md` completos, incluido el mapa de carpetas.
4. Sección Stack de `CLAUDE.md`: lenguajes, arquitectura, regla de dependencias entre capas y comandos exactos. Máximo 25 líneas.
5. `factory/config.json`:
   - `puertas`: lista de `{"nombre": "...", "comando": "..."}` con lint, tipos, tests y test de arquitectura, en ese orden (lo más rápido primero). La puerta de tests se llama `tests`: la usa la puerta TDD.
   - `tdd.rutas_tests`: los globs donde viven los tests en este stack.
   - `revisores`: rutas reales del frontend para `revisor-ux` y `revisor-ui`.
6. `factory/riesgo.json`: rutas críticas, menores y máximo de líneas (preguntas R1-R3).
7. Reglas propias de seguridad del proyecto en `brain/procesos/revisor-seguridad.md` (proveedores de webhooks, datos personales, normativa).

## Paso 5 — Construir la base
- Usa los generadores oficiales de cada tecnología (por ejemplo `npm create vite`, `uv init`). No escribas a mano lo que un generador oficial crea.
- Crea las carpetas de la arquitectura según el mapa de carpetas, con un archivo mínimo por capa que explique qué va ahí.
- Configura linter, formateador, tipos, framework de tests, test de arquitectura, Docker, CI (mismas puertas) y `.env.example`.
- **Configura en el linter la regla que exige el comentario de cada función y clase** de `brain/convenciones/codigo.md`. Por ejemplo: en Python, `ruff` con las reglas `D101`, `D102`, `D103`; en JavaScript o TypeScript, `eslint-plugin-jsdoc` con `require-jsdoc`. Así la puerta de lint la verifica sin IA. El idioma español lo verifica el revisor de código. Excluye `factory/` del linter: es el código de la fábrica, no del producto.
- Agrega al `.gitignore` lo propio del stack.

## Paso 6 — Puerta de verificación
Antes de dar la base por terminada:
- Ejecuta cada comando de `puertas`; todos deben pasar.
- Confirma que no quedó ninguna pregunta obligatoria del catálogo sin respuesta ni ADR.
- Haz commit: `chore: base técnica del proyecto`.
Informa qué se creó y cualquier puerta que no pudo configurarse.

# Modo 2: planificar el MVP
1. Lee `brain/PROYECTO.md` (alcance del MVP) y el índice.
2. Propón el MVP como lista de tareas pequeñas (cada una debe poder revisarse en un PR razonable) con sus dependencias. La base (esqueleto, modelo de datos) va primero; lo independiente puede ir en paralelo.
3. Muestra la lista con dependencias y espera la aprobación del humano.
4. Con la aprobación, crea las tareas **en orden de dependencias** con:
   `python factory/conductor/cli.py nueva "<pedido>" --depende T-001,T-002`
   El pedido es una descripción, no una spec: la spec detallada la escribe el spec-writer cuando la tarea se desbloquea, leyendo el código que ya exista.
