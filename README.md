# create-ai-factory

Crea un proyecto de software nuevo dentro de una **IA Factory**: un harness con reglas, memoria (brain), agentes especializados y un conductor en código que lleva cada tarea de punta a punta, en paralelo, con verificación determinista y aprobación humana solo en lo crítico.

Inspirado en "Programar con agentes ya no basta: monta tu Software Factory" (Eric Risco).

## Uso

```bash
uvx --from git+https://github.com/criptofero/create-ai-factory create-ai-factory mi-proyecto
```

Requisitos: Python 3.10+, [uv](https://docs.astral.sh/uv/), git y [Claude Code](https://code.claude.com) con sesión iniciada en el terminal (`claude /login`).

Después:
1. Abre `mi-proyecto` en VS Code con Claude Code.
2. `/iniciar-proyecto` — el agente arquitecto te entrevista con `brain/catalogo.md` (o lee tu arquitectura ya definida), registra cada decisión como ADR y levanta la base técnica.
3. `/planificar-mvp` — el MVP como grafo de tareas con dependencias.
4. `python factory/conductor/cli.py correr` — la fábrica procesa la cola.

El conductor usa solo la librería estándar de Python: no hay nada que instalar en el proyecto. El lenguaje del software que construye la fábrica lo eliges tú en el paso 2.

## Cómo funciona

```
Tarea (texto, log de error o issue)
  → spec-writer      lee el índice del brain y solo las decisiones que aplican
  → builder          TDD en su propia rama y worktree
  → puertas          lint, tipos, tests: comandos, no IA
  → revisores        seguridad y código siempre; UX y UI solo si cambia el frontend
  → approver         solo si algún revisor rechaza
  → integración      trae main, repite puertas (de a una tarea a la vez)
  → riesgo           reglas de factory/riesgo.json; el agente solo si las reglas no deciden
  → fusión en main, o espera tu aprobación
```

- **Los agentes no hablan entre sí.** El conductor (`factory/conductor/`) lanza cada paso con `claude -p` en una sesión nueva y le pasa solo su paquete de contexto. El estado vive en `factory/tareas/T-xxx/`.
- **Paralelo con orden.** Hasta `max_carriles` tareas a la vez (con `asyncio`). Una tarea espera si depende de otra que aún no está en `main`, o si toca los mismos módulos que otra en curso.
- **Errores de producción.** `nueva --archivo error.log --origen error --huella <id>` crea una tarea; si la huella ya tiene una tarea abierta, solo suma la ocurrencia.
- **Límites.** Vueltas máximas de corrección, presupuesto por tarea y diario, y tiempo máximo por paso, en `factory/config.json`. Cada paso registra costo y tokens.

## Comandos del conductor

```bash
python factory/conductor/cli.py ayuda
```

## Desarrollo de este paquete

```bash
python -m unittest discover -s tests
```

Las pruebas corren el conductor completo con agentes simulados, git y puertas reales, sin gastar tokens.
