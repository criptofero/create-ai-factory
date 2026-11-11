# Proceso del arquitecto

Pasos obligatorios para iniciar el proyecto. El método para registrar decisiones está en la skill `registro-de-decisiones`.

## Paso 0 — ¿Proyecto nuevo o existente?
Mira el repositorio fuera de `factory/`, `.claude/`, `brain/`, `CLAUDE.md` y `AGENTS.md`. Si hay código, manifiestos (`package.json`, `pyproject.toml`, `go.mod`, `pom.xml`, `*.csproj`, `composer.json`…) o carpetas de fuente, confírmalo con el humano y sigue el **Modo 3: acoplar proyecto existente**. Si está vacío, sigue el Modo 1.

# Modo 1: iniciar proyecto nuevo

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
El plan ya no lo descompone el arquitecto: lo hace el agente planificador dentro de la fábrica, con su puerta de plan y tu aprobación.
1. Si el humano tiene un documento de plan, usa ese archivo. Si no, escribe con él un `docs/plan-mvp.md` corto a partir de `brain/PROYECTO.md`: un título `##` por funcionalidad, con lo que debe lograr. No inventes funcionalidades.
2. Ejecuta `python factory/conductor/cli.py plan --archivo <ruta>` y luego `python factory/conductor/cli.py correr`.
3. Muestra al humano `factory/tareas/T-xxx/plan-propuesto.md` y explícale que `aprobar T-xxx` crea las tareas y `rechazar T-xxx "motivo"` pide otra propuesta.

# Modo 3: acoplar proyecto existente
El proyecto ya tiene stack, arquitectura y carpetas. Tu trabajo es **leerlo y describirlo tal como es**, no rediseñarlo. Solo preguntas lo que el código no responde.

## Paso 1 — Reconocimiento (solo lectura)
Recorre, en este orden:
1. Manifiestos y lockfiles: lenguajes, versiones, frameworks, librerías de tests, lint y tipos.
2. Árbol de carpetas hasta 3 niveles, sin dependencias ni artefactos de build.
3. Configuración de calidad: linter, formateador, tipos, tests (archivos de config y scripts en los manifiestos).
4. CI (`.github/workflows/`, `.gitlab-ci.yml`…), `Dockerfile`, `docker-compose*`, `.env.example`.
5. `README`, `docs/` y cualquier ADR o documento de arquitectura que ya exista.
6. Las carpetas con más cambios: `git log --since=6.months --name-only --format= | cut -d/ -f1-2 | sort | uniq -c | sort -rn | head -20`.
7. Una muestra de imports en 3 a 5 archivos por capa, para ver hacia dónde apuntan las dependencias.
Si el repo es grande (más de unas 300 fuentes), reparte la lectura en subagentes de exploración en paralelo, uno por área, y pide a cada uno un resumen con rutas como evidencia.

## Paso 2 — Mapa contra el catálogo
Recorre `brain/catalogo.md` y marca cada pregunta como:
- **Detectada**: el código lo dice; cita la evidencia `[archivo: ruta]`.
- **Inferida**: es probable pero no seguro; dilo así y pide confirmación.
- **Falta**: el código no lo dice; pregúntala.
Pregunta solo las inferidas y las que faltan, un grupo a la vez.

## Paso 3 — Arquitectura real
Describe la arquitectura que existe: capas o módulos, qué hace cada carpeta y en qué dirección van los imports. Si hay inconsistencias (por ejemplo, el dominio importa la base de datos en algunos archivos), anótalas como deuda, no las corrijas. Si el humano quiere llevar el proyecto a otra arquitectura (por ejemplo hexagonal), regístralo como un ADR de **objetivo** aparte, que se cumple con tareas de la fábrica, no en el acople.

## Paso 4 — Línea base de las puertas
Arma los comandos de puerta con lo que el proyecto ya usa (lint, tipos, tests, arquitectura si existe) y **córrelos en la rama principal**. Muestra una tabla: puerta, comando, resultado y tiempo.
- Si todas pasan, sigue.
- Si alguna falla, explica que con una puerta en rojo **cada tarea fallaría y entraría en vueltas de corrección**. El humano elige: arreglarlo primero con tareas de error, acotar la puerta (por ejemplo, lint solo a lo que cambia la rama) o registrar la falla como deuda conocida con un ADR.
- Si una puerta tarda más de unos minutos, propone una versión rápida para la fábrica y deja la completa al CI.

## Paso 5 — Resumen y aprobación
Presenta una tabla con todo lo detectado, lo inferido y lo que el humano respondió, con su evidencia. **No escribas nada hasta que apruebe.**

## Paso 6 — Registrar
Con la aprobación, siguiendo la skill `registro-de-decisiones`:
1. ADRs con estado **existente** para cada decisión que ya estaba tomada (lenguaje, framework, base de datos, arquitectura), con la evidencia. Si hay un objetivo de migración, su propio ADR.
2. `brain/PROYECTO.md` y `brain/STACK.md` con lo real, incluido el mapa de carpetas.
3. **`brain/MAPA.md`**: una línea por módulo o carpeta importante con su responsabilidad y sus rutas. Lo leen el triaje, el spec-writer y el planificador para ubicar cada tarea. Agrega su línea en `brain/INDICE.md`.
4. Sección Stack de `CLAUDE.md` con los comandos exactos (si el proyecto ya tenía `CLAUDE.md`, la fábrica agregó su bloque al final: complétalo ahí).
5. `factory/config.json`: `puertas` (la de tests se llama `tests`), `tdd.rutas_tests` con donde viven los tests de este proyecto y `revisores` con las rutas reales del frontend.
6. `factory/riesgo.json`: rutas críticas reales (migraciones, auth, pagos, núcleo del dominio) y menores.
7. `brain/convenciones/codigo.md`: las convenciones que el código ya sigue (nombres, idioma, estructura) más las preferencias del humano.
8. Reglas propias de seguridad en `brain/procesos/revisor-seguridad.md`.
No generes código base ni cambies el código del producto.

## Paso 7 — Verificación
- Corre otra vez cada comando de `puertas`: deben quedar como acordaste en el Paso 4.
- Confirma que no quedó ninguna pregunta obligatoria del catálogo sin respuesta ni ADR.
- Haz commit: `chore: brain y configuración del proyecto existente`.
Informa qué se detectó, qué se preguntó y qué deuda quedó registrada.
