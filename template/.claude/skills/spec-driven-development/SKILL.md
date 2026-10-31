---
name: spec-driven-development
description: Método para escribir specs en Spec-Driven Development (SDD) sin inventar - qué es una spec, sus componentes, requisitos en notación EARS, escenarios Dado/cuando/entonces, trazabilidad de fuentes y autorrevisión. Úsala siempre que conviertas un pedido o un error en una spec.
---
# Spec-Driven Development

## Qué es una spec
Una spec es un **contrato**: dice **qué** debe hacer el sistema y **por qué**, nunca **cómo** está hecho por dentro. El builder la cumple sin poder preguntarte nada, y los revisores la usan para juzgar el cambio. Si la spec es ambigua, el código saldrá ambiguo; si la spec inventa, el código implementará el invento.

Tres principios:
1. **Qué y por qué, no cómo.** Nada de nombres de clases internas, algoritmos o estructuras de datos, salvo que el pedido, un ADR o el código existente ya los fijen.
2. **Cada afirmación tiene fuente.** Si no puedes señalar de dónde sale, no va en la spec: va como pregunta.
3. **Todo lo que la spec pide se puede comprobar con un test automático.**

## Las fuentes válidas
Solo estas cuatro, y se citan entre corchetes al final de la línea:
- `[pedido]`: el texto de la tarea o las respuestas del humano.
- `[ADR-0007]`: una decisión del brain.
- `[archivo: ruta/real.ext]`: código o documento que **ya existe** en el repo. Lo leíste, no lo supones.
- `[spec T-012]`: el contrato de una tarea ya fusionada (`brain/specs/`).

Lo que no tenga una de estas fuentes es un invento. Los inventos más comunes de un modelo, y que **nunca** debes hacer:
- Nombres de campos, endpoints, tablas, eventos o variables de entorno que no aparecen en ninguna fuente.
- Límites y números (tamaños, tiempos, reintentos, precios) que nadie dijo.
- Reglas de negocio "razonables" que el pedido no menciona.
- Versiones de librerías o APIs externas.
- Suponer que un archivo o función existe sin haberlo abierto.

Si falta un dato que **cambia el resultado**, va a `preguntas` con opciones concretas. Si el dato no cambia el resultado, no lo menciones.

## Componentes de la spec
| Sección | Qué lleva |
|---|---|
| Objetivo | Qué valor entrega y para quién. Una o dos frases |
| Contexto relevante | Lo que el builder necesita saber del brain, de specs anteriores y del código, resumido y con fuente. El builder no lee el brain: esto es todo lo que verá |
| Historias de usuario | `HU-1 (P1): Como <rol>, quiero <acción>, para <beneficio>.` Ordenadas por prioridad; cada una se puede probar sola |
| Requisitos | `RF-001: <requisito en EARS> [fuente]`. Una idea por requisito |
| Escenarios de aceptación | `EA-001 (RF-001): Dado <estado>, cuando <acción>, entonces <resultado>. Test: <tipo> en <ruta>` |
| Casos borde y errores | Límites, datos vacíos o inválidos, fallos externos. Cada uno resuelto con un RF o enviado a preguntas |
| Fuera de alcance | Lo que el builder **no** debe hacer, aunque parezca útil |
| Supuestos | Lo que se da por hecho y su fuente. Si un supuesto no tiene fuente, es una pregunta |
| Plan para el builder | La **lista de tests** en el orden en que conviene escribirlos (del caso más simple al más complejo), no pasos de implementación |

Para un **error de producción** se agregan, antes de los requisitos:
- **Comportamiento actual**: lo que pasa hoy, con los datos del log.
- **Comportamiento esperado**: lo que debería pasar.
- **Comportamiento que no cambia**: lo que hoy funciona y debe seguir igual. Cada punto se protege con un test.
El primer escenario siempre reproduce el fallo.

## Requisitos en EARS
Cada requisito usa una de estas plantillas. El orden de las partes es fijo: condición, disparador, sistema, respuesta. Usa siempre **DEBE**.

| Tipo | Plantilla |
|---|---|
| Siempre activo | El sistema DEBE <respuesta>. |
| Por evento | CUANDO <evento>, el sistema DEBE <respuesta>. |
| Por estado | MIENTRAS <estado>, el sistema DEBE <respuesta>. |
| No deseado | SI <problema>, ENTONCES el sistema DEBE <respuesta>. |
| Opcional | DONDE <función presente>, el sistema DEBE <respuesta>. |
| Combinado | MIENTRAS <estado>, CUANDO <evento>, el sistema DEBE <respuesta>. |

Un buen requisito es: **necesario** (sale de una historia, nada "por si acaso"), **singular** (una sola idea), **sin ambigüedad** (sin "rápido", "fácil", "adecuado", "etc."), **verificable** (un test puede decir sí o no), **consistente** (no contradice otro requisito, un ADR ni una spec anterior) y **factible** con el stack del proyecto.

Malo: `El sistema debe responder rápido y manejar errores adecuadamente.`
Bueno: `RF-004: SI la API de pagos no responde en 5 s, ENTONCES el sistema DEBE devolver el error PAGO_NO_DISPONIBLE y no cobrar al cliente. [ADR-0009]`

## Escenarios de aceptación
- Al menos uno por requisito, y cada uno dice qué requisito prueba.
- Valores concretos, no genéricos: "Dado un carrito con 2 productos de $10.000", no "Dado un carrito con productos".
- El "entonces" es observable desde fuera: una respuesta, un dato guardado, un mensaje, un error. No un detalle interno.
- Indica dónde vivirá el test según el mapa de carpetas del proyecto.

## Coherencia entre specs
Antes de escribir, lee `brain/specs/INDICE.md` y abre las specs que toquen lo mismo. Si tu tarea contradice un contrato ya fusionado (un campo, un formato, un comportamiento), no lo cambies en silencio: hazlo explícito en un requisito con la fuente `[spec T-xxx]` o pregúntalo. Usa los mismos nombres que ya existen para las mismas cosas.

## Autorrevisión antes de entregar
Recorre esta lista. Si algo falla, corrígelo antes de responder:
- [ ] Cada línea de Contexto, Requisitos y Supuestos tiene su fuente entre corchetes.
- [ ] Cada ADR, archivo y spec citado existe: lo abriste en esta sesión.
- [ ] Cada RF usa EARS con DEBE y tiene al menos un EA que lo prueba.
- [ ] Cada EA tiene Dado, cuando y entonces con valores concretos.
- [ ] No hay palabras vagas: rápido, fácil, adecuado, robusto, intuitivo, etc.
- [ ] Nada de la spec describe la implementación interna sin una fuente que la imponga.
- [ ] Los casos borde están resueltos o están en preguntas.
- [ ] Nada contradice al brain ni a una spec anterior.
- [ ] No queda ninguna marca `[NECESITA ACLARACIÓN]`: lo pendiente está en `preguntas`.
- [ ] La spec es corta: sin relleno ni repeticiones.
