# create-ai-factory

Crea un proyecto de software nuevo dentro de una **IA Factory**: un harness con reglas, memoria (brain), agentes especializados y un conductor en código que lleva cada tarea de punta a punta, en paralelo, con verificación determinista y aprobación humana solo en lo crítico.

Inspirado en "Programar con agentes ya no basta: monta tu Software Factory" (Eric Risco).

<p align="center">
  <img src="docs/pipeline.svg" alt="Recorrido de una tarea en la IA Factory: entrada, spec writer, builder, puertas, revisores, approver, riesgo y fusión, con el brain arriba y el conductor abajo" width="100%">
</p>

> **Manual completo:** [docs/manual-ia-factory.html](docs/manual-ia-factory.html) explica el recorrido paso a paso, qué obliga a cumplir cada paso y cómo encaja una arquitectura hexagonal. Descárgalo y ábrelo en el navegador.

## Contenido

- [Inicio rápido](#inicio-rápido)
- [Qué trae cada proyecto](#qué-trae-cada-proyecto)
- [Cómo sabe cada agente hacer su trabajo](#cómo-sabe-cada-agente-hacer-su-trabajo)
- [El brain: la memoria del proyecto](#el-brain-la-memoria-del-proyecto)
- [El recorrido de una tarea](#el-recorrido-de-una-tarea)
- [Tres caminos de entrada](#tres-caminos-de-entrada)
- [Cómo evita los bucles](#cómo-evita-los-bucles)
- [Para qué sirven las puertas](#para-qué-sirven-las-puertas)
- [Cómo trabaja el conductor](#cómo-trabaja-el-conductor)
- [Por qué ahorra tokens](#por-qué-ahorra-tokens)
- [Cuándo te necesita](#cuándo-te-necesita)
- [Ejemplos reales](#ejemplos-reales)
- [Comandos del conductor](#comandos-del-conductor)
- [Desarrollo de este paquete](#desarrollo-de-este-paquete)

## Inicio rápido

Requisitos: Python 3.10+, [uv](https://docs.astral.sh/uv/), git y [Claude Code](https://code.claude.com) con sesión iniciada **en el terminal** (`claude /login`; es una sesión distinta de la app de escritorio).

```bash
uvx --from git+https://github.com/criptofero/create-ai-factory create-ai-factory mi-proyecto
```

¿El proyecto ya existe? Acopla la fábrica sin tocar tu código:

```bash
uvx --from git+https://github.com/criptofero/create-ai-factory create-ai-factory --existente ruta/al/proyecto
```

Trabaja en la rama `factory/acople` y no sobrescribe nada: si ya tienes `CLAUDE.md`, agrega el bloque de la fábrica al final, y fusiona `.gitignore` y `.claude/settings.json`. Revisas la rama y la fusionas tú.

Después:

1. Abre la carpeta en VS Code con Claude Code.
2. `/iniciar-proyecto`: el agente arquitecto detecta si el proyecto es nuevo o existente.
   - **Nuevo**: te entrevista con `brain/catalogo.md`, registra cada decisión como ADR y levanta la base técnica.
   - **Existente**: lee tu stack, tu arquitectura y tus carpetas, te pregunta solo lo que el código no dice, corre las puertas para verificar que partan en verde y escribe todo en el brain (incluido `brain/MAPA.md`, el mapa de módulos).
3. `/planificar-mvp docs/plan.md`: el planificador convierte tu plan en un grafo de tareas con dependencias; tú lo apruebas.
4. `python factory/conductor/cli.py correr`: la fábrica procesa la cola. Usa `python3` si `python` no existe.

El conductor usa solo la librería estándar de Python: no hay nada que instalar en el proyecto. El lenguaje del software que construye la fábrica lo eliges tú en el paso 2.

## Qué trae cada proyecto

```
mi-proyecto/
├── CLAUDE.md            Reglas que todo agente respeta
├── AGENTS.md            Apunta a CLAUDE.md para otros agentes
├── brain/               Memoria del proyecto
│   ├── INDICE.md        Una línea por decisión: cada agente lee solo lo que le aplica
│   ├── decisiones/      Un ADR por decisión
│   ├── STACK.md         Stack, comandos y mapa de carpetas
│   ├── MAPA.md          Módulos y responsabilidad de cada uno (lo crea el arquitecto)
│   ├── PROYECTO.md      De qué trata el proyecto
│   ├── procesos/        Los pasos obligatorios de cada agente en este proyecto
│   ├── convenciones/    Tus reglas de código (por ejemplo, comentarios en español)
│   ├── specs/           Los contratos de las tareas ya fusionadas
│   └── catalogo.md      Guía de preguntas del agente arquitecto
├── .claude/
│   ├── agents/          Los 11 agentes, cada uno con su rol y formato de entrega
│   ├── skills/          El método de cada oficio: SDD, TDD, depuración, ADR, revisiones, planes
│   ├── commands/        /iniciar-proyecto, /planificar-mvp, /tarea, /estado
│   └── settings.json    Lo que ningún agente puede hacer (push, merge, leer .env…)
└── factory/
    ├── conductor/       El conductor en Python
    ├── config.json      Modelo y herramientas por agente, carriles, vueltas, presupuestos y puertas
    ├── riesgo.json      Qué rutas son críticas y cuáles son cambios menores
    └── tareas/          El expediente de cada tarea (no se sube a git)

mi-proyecto.carriles/    Fuera del repo: un worktree (rama propia) por cada tarea en curso
```

Hay dos clases de piezas:

- **Guías** (lo que los agentes leen antes de actuar): `CLAUDE.md` y `brain/`.
- **Ejecución** (lo que hace el trabajo): los agentes de `.claude/`, el conductor de `factory/` y los carriles.

Los 11 agentes son: triaje, planificador, spec-writer, builder, cuatro revisores (seguridad, código, UX y UI), approver, clasificador de riesgo y arquitecto.

## Cómo sabe cada agente hacer su trabajo

Cada agente recibe tres capas de instrucciones, y cada una tiene su lugar:

| Capa | Dónde vive | Qué dice | Quién la cambia |
|---|---|---|---|
| **Rol** | `.claude/agents/` | Quién es, qué puede tocar y el formato exacto de su entrega | Casi nunca: es el contrato con el conductor |
| **Método (skill)** | `.claude/skills/` | Cómo se hace bien el oficio, en cualquier proyecto: qué es una buena spec, cómo es TDD de verdad | Rara vez: es conocimiento general |
| **Proceso del proyecto** | `brain/procesos/` y `brain/convenciones/` | Los pasos obligatorios y las reglas de **este** proyecto, como tus gustos de código | Tú o el arquitecto, cuando quieran |

**El conductor se las entrega en cada invocación.** Antes de lanzar un agente, el conductor lee su skill y su proceso y los pone al inicio del prompt. Así el agente no depende de decidir leerlos: los recibe siempre. Lo hacemos así porque Claude Code no carga las skills de un agente cuando se lanza con `claude -p --agent`, que es como trabaja la fábrica (lo comprobamos en una prueba).

| Agente | Skill (método) | Proceso y reglas del proyecto |
|---|---|---|
| Triaje | — | `brain/procesos/triaje.md` (cuándo spec, cuándo camino rápido, cuándo plan) |
| Planificador | `descomposicion-de-planes` | `brain/procesos/planificador.md` |
| Spec-writer | `spec-driven-development` | `brain/procesos/spec-writer.md` (con la plantilla de la spec) |
| Builder | `tdd` | `brain/procesos/builder.md` y `brain/convenciones/codigo.md` |
| Revisor de código | `revision-de-codigo` | `brain/procesos/revisor-codigo.md` y `brain/convenciones/codigo.md` |
| Revisor de seguridad | `revision-de-seguridad` (OWASP Top 10) | `brain/procesos/revisor-seguridad.md` |
| Arquitecto | `registro-de-decisiones` | `brain/procesos/arquitecto.md` |
| Spec-writer y builder, si la tarea es un error | además `depuracion-sistematica` | — |

El approver, el clasificador de riesgo y los revisores de UX y UI trabajan con las instrucciones de su rol.

**Las skills se apoyan en investigación conocida:**
- **`spec-driven-development`**: GitHub Spec Kit, Kiro y la notación EARS de requisitos (Rolls-Royce). Exige que cada afirmación cite su fuente: el pedido, un ADR, un archivo existente o una spec anterior.
- **`tdd`**: el Canon TDD y la Test Desiderata de Kent Beck, más las tres leyes de TDD.
- **`revision-de-seguridad`**: OWASP Top 10.

**Tus convenciones de código** están en `brain/convenciones/codigo.md`. La primera regla es que cada función y cada clase lleve un comentario en español que explique para qué sirve. El builder la cumple y el revisor de código la verifica. Además, el arquitecto configura el linter para que una puerta la compruebe sin IA. Agrega ahí tus demás gustos.

## El brain: la memoria del proyecto

Los agentes de Claude **no recuerdan nada** de una sesión a otra: cada paso de la fábrica arranca en blanco. El brain es la memoria que les falta. Guarda lo que necesitaría saber cualquier persona nueva en el equipo antes de tocar el código: qué se decidió, con qué stack, para quién es el producto y qué reglas hay que respetar.

Vive en la carpeta `brain/`, dentro del repo y junto al código. Así viaja con el proyecto y git guarda la historia de cada decisión.

### Qué guarda

| Archivo | Qué contiene |
|---|---|
| `INDICE.md` | Una línea por documento o decisión, con etiquetas. Es lo único que los agentes leen completo |
| `decisiones/` | Un ADR por decisión: qué se eligió, qué alternativas había y por qué |
| `STACK.md` | Lenguajes, frameworks, comandos y mapa de carpetas |
| `PROYECTO.md` | De qué trata el producto, para quién es y el alcance del MVP |
| `procesos/` | Los pasos obligatorios de cada agente en este proyecto |
| `convenciones/` | Tus reglas de código |
| `specs/` | El contrato de cada tarea ya fusionada, con su índice |
| `catalogo.md` | Las preguntas que usa el arquitecto para decidir el stack |

### Cómo se lee: carga selectiva

Ningún agente carga el brain completo. Primero lee `INDICE.md`, que es corto, y luego abre **solo** los documentos relacionados con su tarea. Por ejemplo, para una tarea de login abre la decisión de autenticación, pero no la de diseño visual. Así el contexto de cada agente es pequeño y cada paso cuesta poco, aunque el proyecto acumule cientos de decisiones.

### Quién lo lee

| Agente | Qué lee del brain |
|---|---|
| Spec-writer | El índice, los ADR que aplican y las specs anteriores que tocan lo mismo. Copia un resumen en la sección "Contexto relevante" de la spec |
| Builder | Solo su proceso y tus convenciones, que le entrega el conductor. El resto le llega ya filtrado dentro de la spec |
| Revisor de código | Su proceso, tus convenciones y `STACK.md`, para comprobar la arquitectura y el mapa de carpetas |
| Revisor de UX | La sección "Para quién" de `PROYECTO.md` |
| Arquitecto | Todo lo que necesite, porque es quien lo escribe |
| Seguridad, UI, approver y riesgo | Nada: trabajan solo con la spec y el diff |

El builder no busca en el brain a propósito. Es el agente que más trabaja, así que conviene que reciba una sola vez lo que necesita, ya filtrado por el spec-writer, en lugar de buscarlo por su cuenta.

### Quién lo escribe

- El **arquitecto**, en `/iniciar-proyecto`: registra un ADR por cada decisión, completa `STACK.md` y `PROYECTO.md` y agrega cada línea al índice.
- **Tú**, cuando cambia algo importante: una decisión no se borra, se escribe un ADR nuevo que la reemplaza. También ajustas los procesos y tus convenciones cuando quieras.
- El **conductor**, al fusionar cada tarea: guarda su spec en `brain/specs/` como contrato. Así la siguiente spec no contradice lo que ya existe.
- Los agentes de la fábrica **no pueden** modificarlo. El builder tiene prohibido editar `brain/`, y los demás solo tienen permiso de lectura.

### Dos memorias distintas

| | Brain | Expediente de la tarea |
|---|---|---|
| Dónde | `brain/` | `factory/tareas/T-xxx/` |
| Qué recuerda | El proyecto: decisiones, stack y producto | Una tarea: pedido, spec, revisiones, costo e historial |
| Cuánto dura | Siempre; está en git | Mientras dura la tarea; no se sube a git |
| Quién lo usa | Los agentes, como contexto | El conductor, para saber en qué va cada tarea |

Entre los agentes no hay una tercera memoria: ninguno hereda la conversación de otro. Todo lo que un agente necesita saber está en el brain o en el expediente de su tarea.

## El recorrido de una tarea

El diagrama del inicio muestra las estaciones por las que pasa una tarea. Se lee de izquierda a derecha:

1. **Entrada**: la tarea llega como texto, como log de error, como issue o como un plan completo, y espera en cola a que se fusionen sus dependencias.
2. **Triaje**: un agente barato (Sonnet, unos centavos) decide el camino. Ver [Tres caminos de entrada](#tres-caminos-de-entrada).
3. **Spec writer** (solo en el camino spec): consulta la memoria del proyecto (el brain) y escribe la spec con el contexto que aplica, los módulos que tocará y sus preguntas, si las tiene. La **puerta de spec** la revisa con código antes de seguir. En el camino rápido no hay spec: el builder recibe una **ficha** corta con el objetivo y los criterios de aceptación.
4. **Builder**: implementa con TDD en su propio worktree, guiándose solo por la spec o la ficha. Antes de entregar corre él mismo las puertas. La **puerta TDD** comprueba en sus commits que escribió el test antes que el código.
5. **Puertas**: corren los tests y el lint del proyecto como comandos.
6. **Revisores**: seguridad y código revisan siempre; UX y UI solo si el cambio toca el frontend. Trabajan en paralelo.
7. **Approver**: solo entra si algún revisor rechazó. Decide si las correcciones van o si fueron falsos positivos.
8. **¿Riesgo?**: antes, la integración trae `main` a la rama y repite las puertas. Luego `riesgo.json` decide primero, y el agente clasifica solo si las reglas no alcanzan.
9. **Salida**: un cambio menor se fusiona solo en `main`; uno crítico espera tu aprobación. Esto vale igual para el camino rápido: si toca algo crítico, te pregunta.
10. **Producción**: desde `main` despliega el CI/CD de tu proyecto (por ejemplo, GitHub Actions). La fábrica entrega el código en `main`; el despliegue lo configuras en tu proyecto, y `.github/**` es ruta crítica, así que cualquier cambio al despliegue pasa por tu aprobación.

La línea roja es el ciclo de corrección. Si fallan las puertas o el approver pide correcciones, la tarea vuelve al builder con el error exacto. Ver [Cómo evita los bucles](#cómo-evita-los-bucles).

Los pasos marcados con ✳ los hace un agente de Claude (Opus o Sonnet) y cuestan tokens. Las puertas, la integración y las reglas de riesgo las hace el código del conductor y no cuestan nada.

## Tres caminos de entrada

No todo lo que entra necesita una spec. La spec es para funcionalidades; una corrección pequeña no la necesita, pero igual pasa por su rama, TDD, puertas, revisión y riesgo. El triaje decide:

| Camino | Cuándo | Qué pasa |
|---|---|---|
| **Spec** | Cambia un comportamiento visible, un contrato (API, datos, eventos), una regla de negocio, permisos o datos personales, o toca varios módulos | Spec-writer → puerta de spec → builder → … La spec queda en `brain/specs/` como contrato |
| **Rápido** | Corrección acotada, texto, estilo, configuración o refactor sin cambio de comportamiento | Ficha corta → builder (con test de regresión si es un error) → puertas → revisores → riesgo. La ficha no va al brain |
| **Plan** | Un plan completo, un brief o un MVP con varias funcionalidades | Planificador → **puerta de plan** → tu aprobación → se crean todas las tareas con sus dependencias y su camino ya decidido |

- **Ante la duda, spec.** Una spec de más cuesta centavos; un cambio grande por el camino rápido termina en vueltas.
- **Escape de seguridad.** Si el builder descubre que una tarea "rápida" es grande, entrega `necesita_spec` y la tarea pasa sola al camino spec.
- **Puedes forzar el camino**: `nueva "…" --camino spec` o `--camino rapido`, y `plan --archivo docs/plan.md`.

**La puerta de plan** revisa con código que el grafo sea válido (claves únicas, dependencias que existen, sin ciclos, un máximo de 40 tareas) y que **cada tarea cite un título o una frase textual del plan**. Igual que la puerta de spec, así se caza una tarea inventada. Las tareas del plan no se crean hasta que apruebas `plan-propuesto.md`, y cada spec se escribe justo cuando su tarea se desbloquea, leyendo el código que ya existe.

## Cómo evita los bucles

Una tarea que da vueltas gasta tiempo y dinero sin avanzar. La fábrica ataca las causas, no solo pone un límite:

| Causa del bucle | Cómo se evita |
|---|---|
| El builder entrega sin probar | Recibe los comandos de las puertas y los corre él mismo antes de entregar. Las puertas del conductor quedan como verificación |
| Los revisores encuentran algo nuevo en cada vuelta | Desde la segunda vuelta, los que aprobaron no vuelven a revisar. Los que rechazaron solo **verifican sus hallazgos anteriores**; algo nuevo bloquea solo si es grave. Lo demás queda como nota en `notas.md` |
| El mismo error se repite | **Detector de sin progreso**: si un fallo se repite igual en dos vueltas seguidas, la tarea se detiene y te pide ayuda en vez de gastar otra vuelta |
| Preguntas sin fin | Tras dos rondas de respuestas, si sigue con dudas, la tarea se detiene: el pedido necesita reescribirse |
| Límites gruesos | Límites por camino en `factory/config.json` (tabla de abajo), más 20 minutos por paso |

| Camino | Vueltas | Presupuesto | Tiempo de trabajo |
|---|---|---|---|
| Rápido | 2 | US$ 1,5 | 30 min |
| Spec | 3 | US$ 5 | 90 min |
| Plan | — | US$ 3 | 30 min |

El tiempo de trabajo cuenta solo agentes y puertas, no el tiempo que la tarea espera por ti. Cuando una tarea se detiene, el conductor escribe `diagnostico.md` con lo que pasó en cada paso, cuánto costó y qué hacer ahora.

## Para qué sirven las puertas

Las puertas son los controles que deciden si el código funciona **sin preguntarle a una IA**. Cada puerta es un comando de tu proyecto, como los tests o el linter. Si el comando termina bien, la puerta pasa; si falla, no pasa. No hay opiniones de por medio.

Existen porque un agente puede decir "listo" y equivocarse. El builder puede creer que su código funciona cuando no es así; un test que falla no se puede convencer de lo contrario. Por eso la fábrica no confía en lo que dice el builder: confía en lo que dicen los comandos.

**Qué aportan:**

- **Verdad objetiva.** O pasan o no pasan. Es el sensor más confiable del harness.
- **Cuestan cero tokens.** Corren en tu PC como cualquier comando.
- **Protegen a los revisores.** Las puertas corren antes que los revisores, así que ningún agente gasta tokens revisando código que ni siquiera pasa los tests.
- **Dan el error exacto.** Si una puerta falla, el conductor le pasa al builder la salida del comando (los últimos 4.000 caracteres) para que corrija justo eso. El builder tiene prohibido modificar los tests para que pasen.
- **Cuidan `main`.** Las puertas se repiten después de traer los últimos cambios de `main` a la rama de la tarea. Así, dos tareas que funcionan por separado no rompen nada al juntarse.

**Dos puertas más que vienen con la fábrica.** Además de las puertas de tu proyecto, el conductor trae dos propias, que vigilan que los agentes sigan su método:

| Puerta | Cuándo corre | Qué comprueba | Si falla |
|---|---|---|---|
| **Spec** | Después del spec-writer, antes del builder | Que estén todas las secciones de la plantilla. Que cada requisito tenga ID, notación EARS ("DEBE") y al menos un escenario Dado/cuando/entonces. Que cada línea cite su fuente. Que cada ADR, archivo y spec citado **exista de verdad**. Que no queden dudas sin pasar a preguntas | La spec vuelve al spec-writer con la lista de errores (máximo 2 veces; luego la tarea se detiene) |
| **TDD** | Después del builder, antes de las demás puertas | Que el primer commit con tests vaya **solo con tests** y antes de cualquier código. Además, corre la puerta `tests` en ese commit para comprobar que de verdad fallaban | Se descarta el trabajo de la rama y el builder empieza de nuevo, esta vez con TDD |

La puerta de spec es la que frena la invención: una referencia inventada no pasa, porque el conductor busca el archivo y no lo encuentra.

**Cómo se configuran.** El agente arquitecto las define en `/iniciar-proyecto` según el stack que elijas, y quedan en `factory/config.json`. Por ejemplo, para un backend en Python:

```json
"puertas": [
  { "nombre": "lint",  "comando": "ruff check ." },
  { "nombre": "tipos", "comando": "mypy src" },
  { "nombre": "tests", "comando": "pytest -q" }
]
```

Corren en orden y se detienen en la primera que falle. Cada resultado queda en `factory/tareas/T-xxx/puertas.log`. Si no hay ninguna puerta configurada, la fábrica sigue, pero avisa en cada tarea que está trabajando sin verificación.

## Cómo trabaja el conductor

El conductor **no es IA**. Son unas 1.700 líneas de Python que siguen reglas fijas, como el capataz de una fábrica. No escribe ni una línea de tu software: decide qué agente trabaja, cuándo y con qué información. También lee lo que el agente entrega y decide el siguiente paso.

Cuando ejecutas `python factory/conductor/cli.py correr`, el conductor repite este ciclo:

1. **Revisa todas las tareas** en `factory/tareas/` y mira en qué estado está cada una.
2. **Decide cuáles pueden avanzar.** Una tarea espera si:
   - depende de otra que aún no está en `main` (queda `bloqueada`);
   - toca los mismos módulos que otra en curso;
   - ya hay 3 tareas trabajando (`max_carriles` en `config.json`);
   - se acabó el presupuesto del día (`presupuesto_usd_diario`).
3. **Lanza el paso que toca** a cada tarea libre, en paralelo. Cada agente es un `claude -p` nuevo y sin memoria. Recibe solo su paquete: la spec, el diff o los veredictos.
4. **Lee la entrega.** Cada agente termina con un bloque JSON, por ejemplo `{"aprobado": false, "hallazgos": [...]}`. El conductor lo guarda en el expediente de la tarea y decide el siguiente paso con reglas fijas.
5. **Repite** hasta que no quede nada que avanzar. Entonces muestra la tabla de estado y lo que costó.

Todo lo que el conductor sabe de una tarea está en su expediente, `factory/tareas/T-001/`:

| Archivo | Qué guarda |
|---|---|
| `tarea.md` | El pedido original y tus respuestas |
| `triaje.json` | El camino que eligió el triaje y por qué |
| `spec.md` o `ficha.md` | La spec del spec-writer, o la ficha del camino rápido |
| `plan-propuesto.md` | En un plan: la tabla de tareas que apruebas |
| `estado.json` | Estado, dependencias, módulos, vueltas, costo y el historial de cada paso con sus tokens |
| `revisiones/` | El veredicto de cada revisor y del approver, por vuelta |
| `puertas.log` | La salida de los tests y el lint |
| `riesgo.json` | La clasificación de riesgo y quién la decidió |
| `notas.md` | Observaciones menores de los revisores que no bloquearon |
| `diagnostico.md` | Si la tarea se detuvo: qué pasó y qué hacer |
| `bitacora.log` | Todo lo que pasó, con hora |

Si cierras el conductor a mitad de camino, al volver a correrlo retoma cada tarea desde su expediente.

## Por qué ahorra tokens

Ningún agente arrastra la conversación de otro. La memoria vive en archivos (`tarea.md`, `spec.md`, `estado.json`, `revisiones/`), no en el contexto de un agente. Por eso cada paso cuesta centavos.

Además, todo lo que se puede verificar sin IA lo verifica el código:

- las **puertas** corren tests y lint como comandos;
- **`riesgo.json`** decide primero qué es crítico, y el agente clasificador solo entra si las reglas no alcanzan a decidir;
- el **camino rápido** se salta el spec-writer y la puerta de spec en las correcciones pequeñas;
- desde la segunda vuelta, solo **verifican** los revisores que rechazaron;
- el **approver** solo se llama si algún revisor rechazó el cambio;
- los **revisores de UX y UI** solo se llaman si el cambio toca el frontend.

## Cuándo te necesita

La fábrica solo se detiene por ti en estos casos:

| Caso | Estado de la tarea | Qué haces |
|---|---|---|
| El spec-writer, el planificador o el builder tienen una duda | `esperando_humano` | `responder T-001 "…"` |
| Un plan está listo para revisar | `esperando_aprobacion` | Lees `plan-propuesto.md` y `aprobar T-001` o `rechazar T-001 "motivo"` |
| El cambio toca algo crítico (auth, migraciones, dependencias…) | `esperando_aprobacion` | `aprobar T-001` o `rechazar T-001 "motivo"` |
| Sin progreso, o se pasó de vueltas, tiempo o presupuesto | `detenida` | Lees `diagnostico.md` y `reintentar T-001` o `descartar T-001` |

Para ver qué está pendiente: `python factory/conductor/cli.py estado`, o `/estado` dentro de Claude Code.

## Ejemplos reales

Tareas corridas con agentes reales de Claude:

**Una tarea con preguntas** (versión en JavaScript del conductor, US$ 0,46). El spec-writer no inventó: se detuvo con 2 preguntas (qué hacer con NaN e infinito, y si arrancar sin stack definido). Con las respuestas escribió la spec. El builder hizo TDD: primero un commit con las pruebas en rojo y luego otro con el código en verde. Los dos revisores aprobaron, el riesgo salió menor y se fusionó sola.

**Una tarea con ciclo de corrección** (versión en Python, US$ 0,57). Pasó por la flecha de "vuelve al builder":

1. El revisor de código rechazó el cambio y el de seguridad lo aprobó.
2. El approver revisó los dos veredictos y encontró un bug real: `suma(10**400, 1)` fallaba con `OverflowError`. Además descartó una observación menor del revisor de seguridad.
3. El builder escribió primero una prueba que reproducía el fallo y después lo corrigió.
4. En la segunda vuelta todos aprobaron, el riesgo salió menor y la tarea se fusionó sola.

**Una corrección y un plan con los tres caminos** (v0.3, US$ 2,37 en total, 0 vueltas de corrección):

| Tarea | Camino | Qué pasó | Costo | Tiempo |
|---|---|---|---|---|
| T-001: "el saludo dice 'Hola mundo' sin coma" | rápido | El triaje lo vio acotado y escribió la ficha con 3 criterios. Builder con rojo → verde, revisores, riesgo menor y fusión. Sin spec | US$ 0,30 | ~1 min |
| T-002: plan de una calculadora de envíos | plan | El planificador propuso 2 tareas, cada una con su sección del plan como fuente y P2 dependiendo de P1. Se crearon al aprobar | US$ 0,11 | ~30 s |
| T-003: costo por peso | spec | El spec-writer preguntó 3 cosas que el plan no decía (nombre de la función, tipo de error, NaN e infinito). Luego 4 parejas rojo → verde | US$ 0,85 | ~4 min |
| T-004: envío gratis | spec | Esperó a que T-003 estuviera en `main`, preguntó 3 cosas más y entregó 4 parejas rojo → verde | US$ 1,11 | ~2,5 min |

## Comandos del conductor

```bash
python factory/conductor/cli.py ayuda
```

| Comando | Qué hace |
|---|---|
| `nueva "<pedido>" [--depende T-001,T-002] [--camino spec\|rapido]` | Crea una tarea; el triaje decide el camino, salvo que lo fuerces |
| `nueva --archivo error.log --origen error --huella <id>` | Crea una tarea desde un log de error; si la huella ya tiene una tarea abierta, solo suma la ocurrencia |
| `plan --archivo docs/plan.md` | Descompone un plan o MVP en tareas; las crea cuando apruebas |
| `correr` | Procesa la cola hasta que no quede nada que avanzar |
| `estado [T-001]` | Tabla de tareas (con su camino), o el detalle de una |
| `responder T-001 "<respuesta>"` | Responde las preguntas de una tarea en espera |
| `aprobar T-001` | Fusiona una tarea de riesgo crítico, o crea las tareas de un plan |
| `rechazar T-001 "<motivo>"` | Devuelve una tarea crítica al builder, o un plan al planificador |
| `reintentar T-001` | Reanuda una tarea detenida (reinicia vueltas, tiempo y presupuesto) |
| `descartar T-001` | Descarta una tarea y borra su rama |

## Desarrollo de este paquete

```bash
python -m unittest discover -s tests
```

Las pruebas corren el conductor completo con agentes simulados, git y puertas reales, sin gastar tokens.
