---
name: revision-de-seguridad
description: Lista de revisión de seguridad basada en OWASP Top 10 para revisar un diff - control de acceso, inyección, secretos, validación de entrada, datos personales, dependencias y webhooks - con criterios de gravedad. Úsala al revisar la seguridad de un cambio.
---
# Revisión de seguridad

## Cómo revisar
1. Lee la spec para saber qué debería hacer el cambio y quién puede usarlo.
2. Recorre el diff completo. Para cada entrada externa (petición HTTP, webhook, mensaje, archivo, variable de entorno), sigue el dato hasta donde se usa.
3. Pasa la lista de abajo. Solo reporta lo que puedes señalar en una línea concreta del diff y explicar cómo se explota.

## Lista (basada en OWASP Top 10)
**Control de acceso**
- ¿Cada operación comprueba que el usuario puede hacerla **sobre ese recurso**? (que el cliente A no lea ni cambie datos del cliente B, aunque adivine el ID)
- ¿Hay rutas nuevas sin autenticación que deberían tenerla?

**Inyección**
- SQL o consultas construidas concatenando texto del usuario en vez de parámetros.
- Comandos de sistema, rutas de archivo o plantillas armadas con datos externos.
- HTML generado con datos del usuario sin escapar (XSS).

**Secretos**
- Claves, tokens o contraseñas en el código, los tests, los logs o los mensajes de error.
- Secretos nuevos que no se leen de variables de entorno o de un gestor de secretos.

**Validación de entrada**
- Datos externos usados sin validar tipo, tamaño y formato.
- Webhooks (por ejemplo, de WhatsApp o de pagos) aceptados sin verificar la firma del proveedor.

**Datos personales**
- ¿Se guardan o se muestran más datos personales de los necesarios? (teléfonos, documentos, direcciones)
- ¿Aparecen datos personales en logs?

**Errores y configuración**
- Mensajes de error que exponen trazas, consultas o rutas internas al usuario.
- Configuración insegura por defecto: CORS abierto, modo debug, cookies sin `HttpOnly` o `Secure`.

**Dependencias**
- Paquetes nuevos: ¿son necesarios, conocidos y mantenidos? ¿Hay uno parecido con nombre sospechoso?

## Gravedad
- **alta**: explotable hoy o expone datos de otros. Bloquea.
- **media**: debe corregirse en esta tarea, pero no es explotable directamente. Bloquea.
- **baja**: mejora recomendada. No bloquea.

## Lo que no se reporta
- Recomendaciones genéricas sin línea concreta ("considere agregar rate limiting").
- Riesgos de código que el diff no toca.
- Lo que ya resuelve un ADR del proyecto.
