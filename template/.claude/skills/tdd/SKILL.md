---
name: tdd
description: Método de Test-Driven Development (TDD) según el Canon TDD de Kent Beck - lista de tests, un test a la vez en rojo, el mínimo código para verde, refactorizar en verde, y los errores que invalidan TDD. Úsala siempre que implementes una spec.
---
# Test-Driven Development

## Por qué
El test se escribe **antes** que el código para que pruebe el comportamiento que pide la spec, no el código que salió. Un test escrito después tiende a copiar lo que el código hace, incluidos sus errores. En la fábrica, además, el conductor **verifica** que lo hiciste en ese orden: revisa tus commits y corre los tests en tu commit rojo para comprobar que fallaban.

## Las tres leyes
1. No escribas código de producción salvo para hacer pasar un test que falla.
2. No escribas más test del necesario para que falle.
3. No escribas más código del necesario para que ese test pase.

## El ciclo (Canon TDD)
**1. Lista de tests.** Parte del "Plan para el builder" de la spec y de sus escenarios (EA). Anota cada comportamiento a probar, los casos borde y las formas en que el cambio podría romper lo que ya funciona. Solo comportamiento, no diseño interno. Si al avanzar descubres un caso nuevo, lo agregas a la lista; no lo resuelves en el momento.

**2. Un solo test (rojo).** Elige el siguiente de la lista, el más simple primero. Escríbelo completo: preparación, ejecución y verificación. Empieza por la verificación: qué debe ser cierto al final. Nómbralo con el comportamiento: `test_rechaza_pedido_sin_productos`, no `test_1`.

**3. Confirma que falla, y por la razón correcta.** Ejecútalo. Debe fallar porque el comportamiento no existe (verificación que no se cumple, o la función aún no existe), no por un error de sintaxis o de configuración del test.

**4. Mínimo código (verde).** Escribe lo justo para que ese test pase. Ejecuta todos los tests relacionados: todos en verde.

**5. Refactoriza en verde.** Con todo en verde, mejora nombres, quita duplicación, ordena. Vuelve a ejecutar los tests. Nunca refactorices con un test en rojo.

**6. Repite** hasta vaciar la lista.

## Los commits que la fábrica espera
- **Commit rojo**: solo archivos de test, con los tests del primer escenario fallando. Mensaje: `T-xxx: rojo - <comportamiento>`. Debe ser tu primer commit con tests y debe ir **antes** de cualquier commit con código de producción.
- **Commit verde**: el código que los hace pasar. Mensaje: `T-xxx: verde - <comportamiento>`.
- Puedes repetir parejas rojo/verde por cada escenario. El conductor exige al menos la primera, en ese orden.
- Un commit de refactorización, si lo hay: `T-xxx: refactor - <qué>`.

## Errores que invalidan TDD (nunca)
- Escribir todos los tests de la lista de una vez y luego hacerlos pasar uno a uno. Los primeros cambios suelen invalidar los tests posteriores.
- Borrar, comentar o debilitar una verificación para que el test pase. Haz que pase de verdad.
- Copiar en el valor esperado el resultado que dio el código. El esperado sale de la spec, calculado aparte.
- Tests sin verificaciones, o que pasan siempre.
- Refactorizar mientras haces pasar un test (dos gorras a la vez).
- Crear abstracciones antes de que haya duplicación real.
- Modificar o borrar un test que ya existía. Si crees que está mal, detente y entrega `bloqueado` con el motivo.

## Qué hace bueno a un test
- **Prueba comportamiento**, no estructura interna: si refactorizas sin cambiar el comportamiento, el test sigue pasando.
- **Determinista**: mismo resultado cada vez. Nada de horas reales, azar o red sin controlar.
- **Aislado**: no depende del orden ni de otros tests.
- **Rápido**, **legible** y **específico**: cuando falla, el nombre y el mensaje dicen qué se rompió.
- **Una sola razón para fallar** por test.

## Correcciones de una vuelta anterior
Si el prompt trae correcciones (puertas, revisores, approver o conflictos), atiéndelas primero con el mismo ciclo: si la corrección es un comportamiento nuevo o un error, primero un test que lo demuestre en rojo y luego el arreglo.
