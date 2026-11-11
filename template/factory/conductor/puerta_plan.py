"""Puerta de plan: revisa con código, sin IA, que la descomposición de un plan en tareas sea un grafo válido
y que cada tarea salga de una parte real del plan."""
import re

from puerta_spec import normalizar

CAMINOS_HIJA = ('spec', 'rapido')
CLAVE = re.compile(r'^[A-Za-z][\w-]{0,15}$')


def titulos_del_plan(plan):
    """Devuelve los títulos markdown del plan (líneas que empiezan con #), normalizados."""
    return {normalizar(re.sub(r'^#+\s*', '', l)).strip(' :') for l in plan.splitlines() if re.match(r'^#{1,6}\s+\S', l)}


def fuente_existe(fuente, plan, titulos):
    """Una fuente vale si es un título del plan o una cita textual del plan de al menos 15 caracteres."""
    f = normalizar(fuente or '').strip(' :"«»')
    if not f:
        return False
    if f in titulos:
        return True
    texto = re.sub(r'\s+', ' ', normalizar(plan))
    return len(f) >= 15 and re.sub(r'\s+', ' ', f) in texto


def hay_ciclo(grafo):
    """Busca un ciclo en {clave: [dependencias]} y devuelve la clave donde se cierra, o None."""
    estado = {}

    def visitar(n):
        estado[n] = 'abierto'
        for d in grafo.get(n, []):
            if estado.get(d) == 'abierto':
                return d
            if d not in estado:
                ciclo = visitar(d)
                if ciclo:
                    return ciclo
        estado[n] = 'cerrado'
        return None

    for n in grafo:
        if n not in estado:
            ciclo = visitar(n)
            if ciclo:
                return ciclo
    return None


def orden_topologico(tareas):
    """Ordena las tareas para que cada una aparezca después de sus dependencias (el plan ya pasó la puerta)."""
    por_clave = {t['clave']: t for t in tareas}
    orden, vistos = [], set()

    def visitar(clave):
        if clave in vistos:
            return
        vistos.add(clave)
        for d in por_clave[clave].get('depende_de') or []:
            visitar(d)
        orden.append(por_clave[clave])

    for t in tareas:
        visitar(t['clave'])
    return orden


def verificar_plan(entrega, plan, max_tareas=40):
    """Devuelve la lista de errores de la descomposición; vacía si pasa la puerta."""
    if not isinstance(entrega, dict) or not isinstance(entrega.get('tareas'), list):
        return ['La entrega no trae el JSON con la lista "tareas".']
    tareas = entrega['tareas']
    if not tareas:
        return ['El plan no tiene ninguna tarea.']
    errores = []
    if len(tareas) > max_tareas:
        errores.append(f'El plan tiene {len(tareas)} tareas y el máximo es {max_tareas}: agrupa o deja fases para un plan posterior.')

    titulos = titulos_del_plan(plan)
    claves = [t.get('clave') for t in tareas if isinstance(t, dict)]
    if len(claves) != len(tareas):
        return ['Cada tarea debe ser un objeto JSON.']
    repetidas = sorted({c for c in claves if claves.count(c) > 1})
    if repetidas:
        errores.append(f'Claves repetidas: {", ".join(map(str, repetidas))}.')

    for t in tareas:
        clave = t.get('clave')
        nombre = clave or '(sin clave)'
        if not isinstance(clave, str) or not CLAVE.match(clave):
            errores.append(f'{nombre}: la clave debe ser corta y sin espacios, por ejemplo P1.')
        if not (t.get('titulo') or '').strip():
            errores.append(f'{nombre}: falta el título.')
        if len((t.get('pedido') or '').strip()) < 20:
            errores.append(f'{nombre}: el pedido está vacío o es demasiado corto para que el spec-writer o el builder lo entiendan.')
        if t.get('camino') not in CAMINOS_HIJA:
            errores.append(f'{nombre}: el camino debe ser "spec" o "rapido".')
        if not isinstance(t.get('modulos'), list):
            errores.append(f'{nombre}: "modulos" debe ser una lista de rutas.')
        deps = t.get('depende_de') or []
        if not isinstance(deps, list):
            errores.append(f'{nombre}: "depende_de" debe ser una lista de claves.')
            deps = []
        for d in deps:
            if d not in claves:
                errores.append(f'{nombre}: depende de {d}, que no está en el plan.')
            elif d == clave:
                errores.append(f'{nombre}: depende de sí misma.')
        if not fuente_existe(t.get('fuente'), plan, titulos):
            errores.append(
                f'{nombre}: la fuente "{t.get("fuente") or ""}" no es un título del plan ni una cita textual de él. '
                'Cada tarea debe salir de una parte real del plan.'
            )

    if not errores:
        ciclo = hay_ciclo({t['clave']: list(t.get('depende_de') or []) for t in tareas})
        if ciclo:
            errores.append(f'Las dependencias forman un ciclo que pasa por {ciclo}.')
    return errores
