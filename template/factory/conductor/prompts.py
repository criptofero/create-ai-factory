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


def builder(id, spec, rama, correcciones=None):
    pendientes = f'## Correcciones pendientes (atiéndelas antes que nada)\n{correcciones}\n\n' if correcciones else ''
    return f"""Tarea {id}. Ya estás en la rama {rama}, en tu propio worktree.

{pendientes}## Spec
{spec}"""


def revisor(id, spec, diff, truncado, principal):
    nota = f' (recortado: usa `git diff {principal}...HEAD` para ver el resto)' if truncado else ''
    return f"""Revisa el cambio de la tarea {id}.

## Spec
{spec}

## Diff contra {principal}{nota}
```diff
{diff}
```"""


def approver(id, spec, veredictos):
    return f"""Tarea {id}. Al menos un revisor rechazó el cambio.

## Spec
{spec}

## Veredictos
```json
{json.dumps(veredictos, indent=2, ensure_ascii=False)}
```"""


def clasificador(id, spec, archivos, lineas, diff, truncado):
    lista = '\n'.join(f'- {a}' for a in archivos)
    return f"""Clasifica el riesgo de fusionar la tarea {id}.

## Spec
{spec}

## Archivos cambiados ({lineas} líneas)
{lista}

## Diff{' (recortado)' if truncado else ''}
```diff
{diff}
```"""
