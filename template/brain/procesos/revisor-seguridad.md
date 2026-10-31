# Proceso del revisor de seguridad

Pasos obligatorios para revisar la seguridad de un cambio en este proyecto. El método completo y la lista están en la skill `revision-de-seguridad`.

## Pasos
1. Lee la spec para saber quién puede usar lo que se cambió y qué datos toca.
2. Identifica cada entrada externa del diff (peticiones, webhooks, mensajes, archivos) y sigue el dato hasta donde se usa.
3. Recorre la lista de la skill sección por sección.
4. Reporta solo lo que puedas señalar en una línea del diff y explicar cómo se explota.
5. Entrega el veredicto con el formato JSON de tu definición de agente.

## Reglas propias de este proyecto
<!-- El arquitecto o el humano agregan aquí reglas específicas: proveedores de webhooks y cómo se verifica su firma, datos personales que se manejan, normativa que aplica. -->
