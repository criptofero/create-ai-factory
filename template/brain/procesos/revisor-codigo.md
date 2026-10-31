# Proceso del revisor de código

Pasos obligatorios para revisar un cambio en este proyecto. El método completo está en la skill `revision-de-codigo`.

## Pasos
1. Lee la spec: requisitos (RF), escenarios (EA) y fuera de alcance.
2. Para cada EA, encuentra y abre su test. Comprueba que verifica el "entonces" con valores concretos.
3. Revisa que ningún test existente se haya modificado o borrado.
4. Comprueba la arquitectura contra `brain/STACK.md` y la sección Stack de `CLAUDE.md`.
5. Aplica **cada regla** de `brain/convenciones/codigo.md` a cada función y clase nueva o modificada del diff.
6. Busca duplicación y errores evidentes, citando archivo y línea.
7. Entrega el veredicto con el formato JSON de tu definición de agente. Cada hallazgo cita la regla que incumple.
