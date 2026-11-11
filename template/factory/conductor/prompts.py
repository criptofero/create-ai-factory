"""Paquete de contexto de cada paso. Cada agente recibe solo lo que necesita: así se ahorran tokens."""
import json


def spec(id, tarea, abiertas):
    if abiertas:
        lista = '\n'.join(
            f'- {a["id"]} [{a["estado"]}] {a["pedido"]}' + (f' · módulos: {", ".join(a["modulos"])}' if a['modulos'] else '')
            for a in abiertas
        )
    else:
        lista = '- ninguna'
    return f"""Tarea {id}.

{tarea}

## Tareas abiertas en la fábrica
Úsalas para detectar dependencias y para no declarar módulos que otra tarea ya está tocando.
{lista}

Escribe la spec con tu formato de entrega. Usa {id} como identificador."""


def spec_correccion(id, tarea, abiertas, spec_anterior, errores):
    lista = '\n'.join(f'- {e}' for e in errores)
    return f"""{spec(id, tarea, abiertas)}

## Tu spec anterior no pasó la puerta de spec
Corrige **todos** estos errores y entrega la spec completa otra vez. No inventes fuentes para pasar la puerta: si algo no tiene fuente, quítalo o conviértelo en pregunta.
{lista}

### Spec anterior
{spec_anterior}"""


def triaje(id, tarea, abiertas):
    lista = '\n'.join(f'- {a["id"]} [{a["estado"]}] {a["pedido"]}' for a in abiertas) or '- ninguna'
    return f"""Clasifica la tarea {id}: decide si va por spec, por el camino rápido o si es un plan para descomponer.

{tarea}

## Tareas abiertas en la fábrica
{lista}

Responde con tu formato de entrega."""


def planificador(id, plan, abiertas, errores=None, entrega_anterior=None):
    lista = '\n'.join(f'- {a["id"]} [{a["estado"]}] {a["pedido"]}' for a in abiertas) or '- ninguna'
    correccion = ''
    if errores:
        detalle = '\n'.join(f'- {e}' for e in errores)
        correccion = f"""

## Tu descomposición anterior no pasó la puerta de plan
Corrige **todos** estos errores y entrega el JSON completo otra vez. No inventes fuentes: cada tarea sale de un título o una cita del plan.
{detalle}

### Entrega anterior
```json
{entrega_anterior}
```"""
    return f"""Tarea {id}: descompón este plan en tareas para la fábrica.

{plan}

## Tareas que ya existen en la fábrica
No las repitas; si una tarea nueva depende de algo que ya está, dilo en su pedido.
{lista}{correccion}"""


def builder(id, documento, rama, correcciones=None, puertas=None, rapido=False):
    pendientes = f'## Correcciones pendientes (atiéndelas antes que nada)\n{correcciones}\n\n' if correcciones else ''
    comandos = '\n'.join(f'- {p["nombre"]}: `{p["comando"]}`' for p in puertas or [])
    verificar = (
        f'## Antes de entregar\nCorre tú mismo estas puertas en tu worktree y no entregues hasta que todas pasen. '
        f'El conductor las vuelve a correr: si fallan allá, pierdes una vuelta.\n{comandos}\n\n'
    ) if comandos else ''
    if rapido:
        return f"""Tarea {id} por el camino rápido (sin spec). Ya estás en la rama {rama}, en tu propio worktree.

{pendientes}{verificar}## Ficha
{documento}

Si al leer el código ves que el cambio es grande (toca un contrato, una regla de negocio o varios módulos), no lo hagas: entrega {{"estado": "necesita_spec", "motivo": "…"}} y la tarea pasará por el spec-writer."""
    return f"""Tarea {id}. Ya estás en la rama {rama}, en tu propio worktree.

{pendientes}{verificar}## Spec
{documento}"""


def revisor(id, documento, diff, truncado, principal, rotulo='Spec'):
    nota = f' (recortado: usa `git diff {principal}...HEAD` para ver el resto)' if truncado else ''
    return f"""Revisa el cambio de la tarea {id}.

## {rotulo}
{documento}

## Diff contra {principal}{nota}
```diff
{diff}
```"""


def revisor_verificacion(id, documento, diff, truncado, principal, previos, rotulo='Spec'):
    return f"""{revisor(id, documento, diff, truncado, principal, rotulo)}

## Esta es una revisión de verificación
En la revisión anterior rechazaste el cambio con estos hallazgos. El builder ya intentó corregirlos.
```json
{json.dumps(previos, indent=2, ensure_ascii=False)}
```
- Verifica **solo** si cada hallazgo anterior quedó corregido. Si sigue sin corregir, repítelo con `"previo": true`.
- No busques problemas nuevos. Si ves uno nuevo de gravedad `alta`, inclúyelo con `"previo": false`; lo demás va como `baja`.
- Cada hallazgo de tu entrega lleva el campo `"previo"`."""


def approver(id, spec, veredictos, rotulo='Spec'):
    return f"""Tarea {id}. Al menos un revisor rechazó el cambio.

## {rotulo}
{spec}

## Veredictos
```json
{json.dumps(veredictos, indent=2, ensure_ascii=False)}
```"""


def clasificador(id, spec, archivos, lineas, diff, truncado, rotulo='Spec'):
    lista = '\n'.join(f'- {a}' for a in archivos)
    return f"""Clasifica el riesgo de fusionar la tarea {id}.

## {rotulo}
{spec}

## Archivos cambiados ({lineas} líneas)
{lista}

## Diff{' (recortado)' if truncado else ''}
```diff
{diff}
```"""
