---
description: Envía una tarea a la IA Factory
allowed-tools: Bash(node factory/conductor/cli.mjs *)
---
Crea la tarea en la fábrica sin modificar el pedido:

`node factory/conductor/cli.mjs nueva "$ARGUMENTS"`

Si el humano mencionó que depende de otras tareas (por ejemplo "depende de T-003"), agrega `--depende T-003`. No escribas la spec ni el código: eso lo hace la fábrica. Responde solo con el ID creado y cómo procesarla: `node factory/conductor/cli.mjs correr`.
