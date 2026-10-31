# Proceso del builder

Pasos obligatorios para implementar una spec en este proyecto. El método completo está en la skill `tdd` (y `depuracion-sistematica` si la tarea es un error). Las convenciones de código están en `brain/convenciones/codigo.md` y también son obligatorias.

## Pasos
1. Lee la spec completa. Es tu único contrato: no amplíes el alcance ni leas el brain por tu cuenta.
2. Si hay **correcciones** de una vuelta anterior, atiéndelas primero.
3. Arma la lista de tests a partir del "Plan para el builder" y de los escenarios (EA).
4. Para el primer escenario:
   1. Escribe su test y ejecútalo: debe fallar por la razón correcta.
   2. Commit **solo con el test**: `T-xxx: rojo - <comportamiento>`.
   3. Escribe el mínimo código para que pase, con los comentarios que piden las convenciones.
   4. Ejecuta los tests: todo en verde.
   5. Commit: `T-xxx: verde - <comportamiento>`.
5. Repite el paso 4 con cada escenario siguiente. Refactoriza solo con todo en verde, en su propio commit: `T-xxx: refactor - <qué>`.
6. Ejecuta los comandos de test, lint y tipos de la sección Stack de `CLAUDE.md`. Todo debe pasar.
7. Revisa que cada función y clase nueva o modificada cumpla las convenciones de código.
8. Entrega con el bloque JSON que pide tu definición de agente.

## El conductor verifica
- Que exista un commit rojo **solo con tests** antes de cualquier commit con código.
- Que esos tests de verdad fallaban en ese commit.
Si alguna de las dos cosas no se cumple, la tarea vuelve contigo.
