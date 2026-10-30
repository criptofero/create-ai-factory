---
description: Muestra en qué paso va cada tarea de la IA Factory y cuánto ha costado
allowed-tools: Bash(node factory/conductor/cli.mjs *)
---
Ejecuta `node factory/conductor/cli.mjs estado $ARGUMENTS` y muestra la salida tal cual. Si alguna tarea está en `esperando_humano` o `esperando_aprobacion`, di qué necesita del humano y el comando para responder (`responder`, `aprobar` o `rechazar`).
