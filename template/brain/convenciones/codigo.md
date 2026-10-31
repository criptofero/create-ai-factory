# Convenciones de código

Reglas del dueño del proyecto. Son obligatorias: el builder las cumple y el revisor de código las verifica en cada función y clase del diff. Cualquiera las puede ampliar; para cambiar una, se edita este archivo.

## 1. Comentarios en español que explican para qué sirve cada función y cada clase
- **Cada función y cada método** lleva un comentario que explica **para qué sirve**: qué problema resuelve o qué papel cumple, no cómo lo hace línea por línea.
- **Cada clase** lleva un comentario que explica para qué sirve la clase y qué representa.
- Todos los comentarios van **en español**.
- El comentario va **pegado a la definición**, en el formato de documentación estándar del lenguaje, para que el editor lo muestre al pasar el mouse:
  - JavaScript y TypeScript: bloque `/** ... */` justo encima.
  - Java, C#, Kotlin, PHP: bloque de documentación justo encima.
  - Go: comentario `//` justo encima, empezando por el nombre.
  - Python: docstring en la primera línea del cuerpo (es el estándar de Python y lo que leen los editores).
- Si la función recibe parámetros o devuelve algo que no es obvio por el nombre, el comentario lo explica.
- No vale repetir el nombre: el comentario debe enseñar algo que el nombre no dice.

Malo:
```python
def calcular_total(pedido):
    """Calcula el total."""
```

Bueno:
```python
def calcular_total(pedido):
    """Suma el precio de los productos del pedido y aplica el descuento vigente del cliente.

    Devuelve el total en pesos, ya con IVA, listo para cobrar.
    """
```

```typescript
/**
 * Representa una conversación de WhatsApp con un cliente: sus mensajes,
 * el agente que la atiende y si las respuestas automáticas están activas.
 */
class Conversacion { ... }
```

## Otras preferencias
<!-- Agrega aquí tus demás gustos: nombres en español o inglés, largo máximo de funciones, manejo de errores, etc. -->
