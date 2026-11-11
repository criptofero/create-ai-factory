"""Utilidades sin dependencias externas: globs, JSON en texto de agentes, archivos y comandos de shell."""
import asyncio
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone


def glob_a_regex(patron):
    re_ = ''
    i = 0
    while i < len(patron):
        c = patron[i]
        if c == '*':
            if i + 1 < len(patron) and patron[i + 1] == '*':
                i += 1
                if i + 1 < len(patron) and patron[i + 1] == '/':
                    i += 1
                    re_ += '(?:.*/)?'
                else:
                    re_ += '.*'
            else:
                re_ += '[^/]*'
        elif c == '?':
            re_ += '[^/]'
        else:
            re_ += re.escape(c)
        i += 1
    return re.compile(f'^{re_}$')


def coincide(ruta, patrones=()):
    normal = ruta.replace('\\', '/')
    return any(glob_a_regex(p).match(normal) for p in patrones)


def modulos_se_cruzan(a=(), b=()):
    """Dos listas de módulos (rutas o globs) se pisan si alguna ruta de una coincide con la otra
    o si comparten prefijo de carpeta."""

    def base(p):
        return p.replace('\\', '/').split('*')[0].rstrip('/')

    for x in a:
        for y in b:
            bx, by = base(x), base(y)
            if not bx or not by:
                return True
            if bx == by or bx.startswith(f'{by}/') or by.startswith(f'{bx}/') or coincide(x, [y]) or coincide(y, [x]):
                return True
    return False


def extraer_json(texto=''):
    """Los agentes terminan su respuesta con un bloque JSON. Se toma el último bloque ```json;
    si no hay, el último objeto {...} que se pueda parsear."""
    texto = texto or ''
    for bloque in reversed(re.findall(r'```json\s*([\s\S]*?)```', texto)):
        try:
            return json.loads(bloque)
        except ValueError:
            pass
    fin = texto.rfind('}')
    if fin < 0:
        return None
    ini = texto.rfind('{', 0, fin + 1)
    while ini >= 0:
        try:
            return json.loads(texto[ini:fin + 1])
        except ValueError:
            ini = texto.rfind('{', 0, ini)
    return None


def quitar_bloque_meta(texto=''):
    return re.sub(r'```json\s*[\s\S]*?```\s*\Z', '', texto or '').strip()


def git(args, cwd):
    r = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        raise subprocess.CalledProcessError(r.returncode, ['git', *args], r.stdout, r.stderr)
    return r.stdout.strip()


def git_seguro(args, cwd):
    try:
        return {'ok': True, 'salida': git(args, cwd)}
    except subprocess.CalledProcessError as e:
        return {'ok': False, 'salida': f'{e.stdout or ""}{e.stderr or ""}'.strip()}


async def ejecutar_shell(comando, cwd, timeout_s=None):
    hijo = await asyncio.create_subprocess_shell(
        comando, cwd=cwd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
    )
    try:
        salida, _ = await asyncio.wait_for(hijo.communicate(), timeout_s)
    except asyncio.TimeoutError:
        hijo.kill()
        try:
            salida, _ = await asyncio.wait_for(hijo.communicate(), 5)
        except asyncio.TimeoutError:
            salida = b''
        salida = (salida or b'') + f'\n(cortado: superó {timeout_s} s)'.encode()
    texto = (salida or b'').decode('utf-8', 'replace')[-20000:]
    return {'ok': hijo.returncode == 0, 'codigo': hijo.returncode, 'salida': texto}


def cola(texto, maximo=4000):
    return f'…(recortado)\n{texto[-maximo:]}' if len(texto) > maximo else texto


def ahora():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def segundos_entre(inicio, fin):
    """Duración en segundos entre dos marcas de ahora(); 0 si alguna falta o no se puede leer."""
    try:
        a = datetime.fromisoformat(inicio.replace('Z', '+00:00'))
        b = datetime.fromisoformat(fin.replace('Z', '+00:00'))
    except (AttributeError, ValueError):
        return 0
    return max((b - a).total_seconds(), 0)


def huella_de_fallo(texto):
    """Resume un fallo en una huella estable: ignora números (tiempos, líneas, puertos), rutas temporales
    y espacios, para reconocer que el mismo error se repitió aunque cambien esos detalles."""
    normal = (texto or '').lower()
    normal = re.sub(r'[a-z]:[\\/][^\s]*|/tmp/[^\s]*', '<ruta>', normal)
    normal = re.sub(r'\d+', '0', normal)
    normal = re.sub(r'\s+', ' ', normal).strip()[:3000]
    return hashlib.sha1(normal.encode('utf-8')).hexdigest()[:16]


# Archivos siempre en UTF-8 y con saltos de línea LF, también en Windows.
def escribir_texto(ruta, contenido, modo='w'):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, modo, encoding='utf-8', newline='') as f:
        f.write(contenido)


def leer_texto(ruta):
    with open(ruta, encoding='utf-8') as f:
        return f.read()
