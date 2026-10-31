# {{NOMBRE}} — reglas del proyecto (IA Factory)

Este proyecto trabaja dentro de una IA Factory. Este archivo es corto a propósito: se carga en cada sesión y cada palabra cuesta tokens.

## Cómo se trabaja aquí
- Cada cambio de código entra como **tarea** a la fábrica: `/tarea <pedido>` o `python factory/conductor/cli.py nueva "<pedido>"` (usa `python3` si `python` no existe). Puedes cambiar código fuera de la fábrica solo si el humano lo pide así de forma explícita.
- El conductor (`factory/conductor/`) es código, no un agente. Lanza cada paso con un agente nuevo que solo lee su paquete de archivos. Los agentes no hablan entre sí: se comunican con archivos en `factory/tareas/T-xxx/`.
- Flujo: spec-writer → builder (TDD, en su propia rama y worktree) → puertas deterministas → revisores → approver → integración → clasificador de riesgo → fusión, o espera de aprobación humana.

## Siempre
- Antes de una decisión técnica, lee `brain/INDICE.md` y abre **solo** las decisiones relacionadas. Nunca cargues todo `brain/`.
- Si algo es ambiguo o falta un dato, pregunta. No inventes requisitos, APIs, versiones, nombres de campos ni datos.
- Una decisión nueva de arquitectura o de stack se registra como ADR en `brain/decisiones/` y se agrega una línea en `brain/INDICE.md`.
- Respeta las decisiones que ya están en `brain/`. Para cambiar una, se escribe un ADR nuevo que la reemplaza; nunca se ignora en silencio.

## Nunca
- Nunca hagas push, merge ni rebase sobre `main`. Fusionar es tarea del conductor o del humano.
- Nunca modifiques ni borres un test para que pase. Si un test está mal, dilo y explica por qué.
- Nunca leas, escribas ni muestres secretos (`.env` y similares).
- Nunca cambies `factory/riesgo.json`, `factory/config.json` ni `.claude/settings.json` salvo que el humano lo pida o seas el agente arquitecto.

## Stack
<!-- Lo completa el agente arquitecto con /iniciar-proyecto: lenguajes, arquitectura y comandos exactos. -->
Sin definir. Ejecuta `/iniciar-proyecto` antes de crear tareas.
