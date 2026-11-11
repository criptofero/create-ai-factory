# Proceso del triaje

Decides por qué camino entra una tarea. El costo de equivocarse no es igual en los dos sentidos: una spec de más cuesta unos centavos; un cambio grande por el camino rápido termina en vueltas de corrección. Ante la duda, spec.

## Pasos
1. Lee el pedido completo.
2. Lee `brain/INDICE.md` y, si existe, `brain/MAPA.md` para saber qué módulos toca.
3. Si el pedido nombra archivos, funciones o pantallas, ábrelos para medir el tamaño real del cambio.
4. Elige el camino con la tabla de abajo.
5. Si es rápido, escribe la ficha: objetivo, criterios de aceptación verificables y, si es un error, comportamiento actual y esperado.
6. Entrega el JSON de tu definición de agente.

## Criterio
| Camino | Cuándo | Ejemplos |
|---|---|---|
| `plan` | El texto describe varias funcionalidades, fases o un MVP completo. | Un documento de plan, un brief con varias pantallas y reglas. |
| `spec` | Agrega o cambia un comportamiento que el usuario ve, un contrato (API, datos, eventos, webhooks), una regla de negocio, permisos o datos personales, o toca más de un módulo. | Nuevo filtro de pedidos, nuevo campo en la API, cambiar cómo se calcula un precio. |
| `rapido` | Corrección acotada de un error en un módulo, un texto, un estilo, una configuración o un refactor sin cambio de comportamiento. | Un botón mal alineado, un mensaje con un error de ortografía, un error con su log que apunta a una función. |

## Señales de que no es rápido
- El arreglo de un error cambia lo que el sistema promete hacer (no solo lo corrige).
- Hace falta decidir algo que el pedido no dice.
- Toca autenticación, pagos, migraciones o datos personales.
- No puedes escribir los criterios de aceptación sin inventar.

En cualquiera de estos casos, el camino es `spec`.
