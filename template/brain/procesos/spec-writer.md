# Proceso del spec-writer

Pasos obligatorios para escribir una spec en este proyecto. El método completo está en la skill `spec-driven-development` (y `depuracion-sistematica` si la tarea es un error). Este proceso se puede ajustar; los **títulos de las secciones no**, porque la puerta de spec del conductor los verifica.

## Pasos
1. Lee la tarea completa, incluidas las respuestas del humano y las ocurrencias si es un error.
2. Lee `brain/INDICE.md` y abre **solo** los ADR y documentos relacionados con la tarea.
3. Lee `brain/specs/INDICE.md` y abre las specs ya fusionadas que toquen lo mismo. Usa sus mismos nombres y no contradigas sus contratos.
4. Busca con Glob y Grep el código que la tarea va a tocar o imitar, y abre solo esos archivos.
5. Si la tarea es un error: aplica los pasos 1 a 4 de `depuracion-sistematica` (evidencia, reproducción, aislamiento, causa raíz con archivo y línea).
6. Escribe la spec con la plantilla de abajo. Cada línea de Contexto, Requisitos y Supuestos lleva su fuente entre corchetes.
7. Todo dato que falte y cambie el resultado va a `preguntas`, con opciones concretas.
8. Recorre la lista de autorrevisión de la skill y corrige antes de entregar.

## Plantilla
```markdown
# Spec T-xxx — título

## Objetivo
Una o dos frases: qué valor entrega y para quién.

## Contexto relevante
- Resumen de lo que obliga o informa. [ADR-0003]
- Archivo a tocar o a imitar y por qué. [archivo: ruta/existente.ext]
- Contrato previo que se debe respetar. [spec T-012]

## Historias de usuario
- HU-1 (P1): Como <rol>, quiero <acción>, para <beneficio>. [pedido]

## Requisitos
- RF-001: CUANDO <evento>, el sistema DEBE <respuesta>. [pedido]

## Escenarios de aceptación
- EA-001 (RF-001): Dado <estado concreto>, cuando <acción>, entonces <resultado observable>. Test: <tipo> en <ruta>.

## Casos borde y errores
- <caso>: cubierto por RF-00x, o enviado a preguntas.

## Fuera de alcance
- <lo que no se hace>.

## Supuestos
- <supuesto>. [fuente]

## Plan para el builder
1. Lista de tests en el orden en que conviene escribirlos, del más simple al más complejo.
```

Si la tarea es un **error**, agrega antes de "Requisitos" estas tres secciones (y "Historias de usuario" pasa a ser opcional):
```markdown
## Comportamiento actual
## Comportamiento esperado
## Comportamiento que no cambia
```

Termina siempre con el bloque JSON de metadatos que pide tu definición de agente.
