# Índice del brain

Una línea por documento o decisión. Es lo único del brain que los agentes leen completo; desde aquí abren solo lo que su tarea necesita.

Formato: `- [ID — título](ruta) · etiquetas: a, b · estado: vigente|reemplazada por ADR-xxxx`

## Proyecto
- [Qué es el proyecto](PROYECTO.md) · etiquetas: negocio, usuarios, alcance
- [Stack técnico](STACK.md) · etiquetas: stack, comandos, versiones
<!-- En un proyecto acoplado, el arquitecto agrega aquí: - [Mapa del código](MAPA.md) · etiquetas: módulos, carpetas, responsabilidades -->
- [Convenciones de código](convenciones/codigo.md) · etiquetas: estilo, comentarios, convenciones
- [Specs fusionadas](specs/INDICE.md) · etiquetas: contratos, specs anteriores

## Procesos de los agentes
El conductor se los entrega a cada agente en cada invocación; no hace falta abrirlos para una tarea.
- [Triaje](procesos/triaje.md) · [Planificador](procesos/planificador.md) · [Spec-writer](procesos/spec-writer.md) · [Builder](procesos/builder.md) · [Revisor de código](procesos/revisor-codigo.md) · [Revisor de seguridad](procesos/revisor-seguridad.md) · [Arquitecto](procesos/arquitecto.md)

## Decisiones (ADR)
<!-- El agente arquitecto y el spec-writer agregan aquí cada decisión nueva. -->
