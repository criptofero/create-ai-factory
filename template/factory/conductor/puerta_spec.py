"""Puerta de spec: revisa con código, sin IA, que una spec cumpla la plantilla y no cite fuentes que no existen."""
import glob
import os
import re
import unicodedata

SECCIONES = [
    'Objetivo', 'Contexto relevante', 'Historias de usuario', 'Requisitos', 'Escenarios de aceptación',
    'Casos borde y errores', 'Fuera de alcance', 'Supuestos', 'Plan para el builder',
]
SECCIONES_ERROR = ['Comportamiento actual', 'Comportamiento esperado', 'Comportamiento que no cambia']
CON_FUENTE = ['Contexto relevante', 'Requisitos', 'Supuestos']
FUENTE = re.compile(r'\[(pedido|ADR-\d{4}|archivo:\s*[^\]]+|spec T-\d+)\]', re.I)
VACIO = re.compile(r'^-\s*(ninguno|ninguna|no aplica|n/a|—|-)\.?\s*$', re.I)


def normalizar(texto):
    """Quita tildes y mayúsculas para comparar títulos sin importar cómo se escribieron."""
    sin_tildes = unicodedata.normalize('NFD', texto)
    return ''.join(c for c in sin_tildes if unicodedata.category(c) != 'Mn').lower().strip()


def secciones(texto):
    """Divide la spec en secciones de nivel 2 y devuelve {título normalizado: líneas}."""
    resultado, actual = {}, None
    for linea in texto.splitlines():
        if linea.startswith('## '):
            actual = normalizar(linea[3:])
            resultado[actual] = []
        elif actual is not None:
            resultado[actual].append(linea)
    return resultado


def vinetas(lineas):
    """Devuelve las viñetas de una sección, sin las vacías tipo 'Ninguno'."""
    return [l.strip() for l in lineas if l.strip().startswith('- ') and not VACIO.match(l.strip())]


def verificar_spec(texto, raiz, es_error=False):
    """Devuelve la lista de errores de la spec; vacía si la spec pasa la puerta."""
    errores = []
    partes = secciones(texto)
    requeridas = SECCIONES + SECCIONES_ERROR if es_error else SECCIONES
    for titulo in requeridas:
        if es_error and titulo == 'Historias de usuario':
            continue
        if normalizar(titulo) not in partes:
            errores.append(f'Falta la sección "## {titulo}".')

    if '[NECESITA ACLARACI' in texto.upper():
        errores.append('Quedan marcas [NECESITA ACLARACIÓN]: muévelas a "preguntas" en el bloque JSON.')

    for titulo in CON_FUENTE:
        for v in vinetas(partes.get(normalizar(titulo), [])):
            if not FUENTE.search(v):
                errores.append(f'En "{titulo}" esta línea no cita su fuente ([pedido], [ADR-xxxx], [archivo: ruta] o [spec T-xxx]): {v[:120]}')

    requisitos = {}
    for v in vinetas(partes.get(normalizar('Requisitos'), [])):
        m = re.match(r'-\s*\**(RF-\d{3})\**', v)
        if not m:
            errores.append(f'Cada requisito empieza con su ID RF-001, RF-002…: {v[:120]}')
            continue
        requisitos[m.group(1)] = v
        if 'DEBE' not in v:
            errores.append(f'{m.group(1)} no está en notación EARS con "DEBE".')
    if not requisitos and normalizar('Requisitos') in partes:
        errores.append('No hay requisitos RF-xxx.')

    cubiertos = set()
    escenarios = vinetas(partes.get(normalizar('Escenarios de aceptación'), []))
    for v in escenarios:
        m = re.match(r'-\s*\**(EA-\d{3})\**\s*\(([^)]*)\)', v)
        if not m:
            errores.append(f'Cada escenario empieza con su ID y el requisito que prueba, por ejemplo "EA-001 (RF-001):": {v[:120]}')
            continue
        refs = re.findall(r'RF-\d{3}', m.group(2))
        for rf in refs:
            if rf not in requisitos:
                errores.append(f'{m.group(1)} prueba {rf}, que no existe en Requisitos.')
        cubiertos.update(refs)
        bajo = normalizar(v)
        if not all(p in bajo for p in ('dado', 'cuando', 'entonces')):
            errores.append(f'{m.group(1)} no tiene la forma "Dado …, cuando …, entonces …".')
    for rf in requisitos:
        if rf not in cubiertos:
            errores.append(f'{rf} no tiene ningún escenario de aceptación que lo pruebe.')

    for adr in sorted(set(re.findall(r'\[(ADR-\d{4})\]', texto))):
        if not glob.glob(os.path.join(raiz, 'brain', 'decisiones', f'{adr}*.md')):
            errores.append(f'Cita {adr}, pero no existe en brain/decisiones/.')
    for ruta in sorted(set(m.strip() for m in re.findall(r'\[archivo:\s*([^\]]+)\]', texto))):
        if not os.path.exists(os.path.join(raiz, ruta)):
            errores.append(f'Cita el archivo {ruta}, pero no existe en el repo. Solo se citan archivos existentes.')
    for tarea in sorted(set(re.findall(r'\[spec (T-\d+)\]', texto))):
        if not os.path.exists(os.path.join(raiz, 'brain', 'specs', f'{tarea}.md')):
            errores.append(f'Cita la spec {tarea}, pero no está en brain/specs/.')
    return errores
